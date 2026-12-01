"""Long operations (#99, ADR-0006): the conversation continues when one ends.

Some changing actions answer before their work is done: they dispatch a
background task on the single task worker. Starting a run (`POST /runs`),
creating a managed environment (`POST /environments`, the venv build), adding a
Git repository (`POST /repos`, the clone) and syncing one
(`POST /repos/{repo_id}/sync`). Such an action is executed as usual, then
`running` (`approval._execute`): the turn ends, a plan waits.

The task's end is the completion event: the task functions are wrapped with
`finishes(kind)`, which calls `ended` on the task worker after the task, however
it ended (a cancelled run's task ends too). `ended` only reads which
conversations wait, then hands each over to a thread of the event loop's thread
pool (`schedule`), like a request's: never the task worker, which would hold
every run and build of every user for the length of a model call. There
`continue_after` takes the conversation's lease (waiting while a turn of the
user runs), reads the outcome as the conversation's owner with their rights at
that moment (for a run its failure digest, never raw output), records it, runs
the plan's next steps, and runs a turn with it. If the owner lost the chat
meanwhile, it stops and the conversation says why.

ponytail: in-process, like the task worker and the conversation lease: with
more than one server process, a task's end reaches only the process that ran
it. A shared queue if the backend ever runs several.
"""

import asyncio
import functools
import json
import logging
import threading
import time

import anyio.to_thread
from sqlalchemy import select

from src.assistant.models import Conversation, Message, PendingAction
from src.database import SessionLocal

logger = logging.getLogger("roboscope.assistant")

STARTED = (
    " It started {what}, which is still going. The conversation continues by itself when it "
    "ends: do not check on it, end your answer here."
)
ENDED = "Pending action #{id}: {what} has ended. {result}"
UNKNOWN = (
    "Its outcome is unknown: the server stopped while it ran. Check in the application "
    "before trying again."
)
WHAT = {
    "run": "run #{id}",
    "environment": "the build of environment #{id}",
    "repo": "the clone or sync of repository #{id}",
}
RUN_NOT_ENDED = {"pending", "running"}

# Operations that ended, by key, with when and the task's result. An action
# that records its operation after the task already ended finds it here.
# ponytail: kept an hour; enough for the moment between a request and its commit.
KEEP = 3600
_ended: dict[str, tuple[float, dict | None]] = {}
_lock = threading.Lock()
# Continuations scheduled and not finished (tests wait for them).
inflight: set = set()


def started(name: str, values: dict, fields: dict) -> str | None:
    """The long operation an executed action started, e.g. "run:12", or None:
    from the action's values and its response's single values."""
    if name == "POST /runs" and fields.get("status") in RUN_NOT_ENDED:
        return f"run:{fields['id']}"
    if name == "POST /environments" and values.get("venv_mode", "managed") == "managed":
        return f"environment:{fields['id']}"
    if name == "POST /repos" and fields.get("repo_type") == "git":
        return f"repo:{fields['id']}"
    if name == "POST /repos/{repo_id}/sync" and fields.get("status") == "syncing":
        return f"repo:{values['repo_id']}"
    return None


def what(key: str) -> str:
    kind, oid = key.split(":")
    return WHAT[kind].format(id=oid)


def finishes(kind: str):
    """Wrap a task whose first argument is the id of what it works on: its end,
    whatever the outcome, continues the conversations waiting for it."""

    def wrap(task):
        @functools.wraps(task)
        def run(object_id, *args, **kwargs):
            result = None
            try:
                result = task(object_id, *args, **kwargs)
                return result
            finally:
                try:
                    ended(f"{kind}:{object_id}", result)
                except Exception:
                    logger.exception("Could not continue the conversations of %s", kind)

        return run

    return wrap


def ended(key: str, result: dict | None) -> None:
    """An operation ended: schedule each conversation waiting for it. Runs on the
    task worker, so it only reads."""
    now = time.monotonic()
    with _lock:
        for k in [k for k, (t, _) in _ended.items() if now - t > KEEP]:
            del _ended[k]
        _ended[key] = (now, result)
    # After the entry above: an action committed as running before this read
    # is found here, one committed after finds the entry (`wait`).
    with SessionLocal() as db:
        waiting = set(
            db.scalars(
                select(PendingAction.conversation_id).where(
                    PendingAction.operation == key, PendingAction.state == "running"
                )
            )
        )
    for conversation_id in waiting:
        schedule(conversation_id, key, result)


def wait(pending: PendingAction, since: float) -> None:
    """Call once `pending` is committed as running: an operation that ended
    since `since` (before the action was sent) continues it now. Both this and
    `ended` may schedule it; the continuation runs once (`_continue`)."""
    with _lock:
        hit = _ended.get(pending.operation)
    if hit and hit[0] >= since:
        schedule(pending.conversation_id, pending.operation, hit[1])


def schedule(conversation_id: int, key: str, result: dict | None) -> None:
    """Continue the conversation in a thread of the event loop's thread pool,
    where the in-process calls of `actions` work as in a request."""
    from src.main import _event_loop

    if not (_event_loop and _event_loop.is_running()):
        logger.warning(
            "No event loop to continue conversation %s; at the next start", conversation_id
        )
        return
    future = asyncio.run_coroutine_threadsafe(
        anyio.to_thread.run_sync(continue_after, conversation_id, key, result), _event_loop
    )
    inflight.add(future)
    future.add_done_callback(inflight.discard)


def reconcile() -> None:
    """At startup: actions still running wait for an operation of the previous
    process, whose end was never heard. A run's state is read when continuing
    (the reaper has ended it by then); any other's outcome is unknown."""
    with SessionLocal() as db:
        rows = db.execute(
            select(PendingAction.conversation_id, PendingAction.operation)
            .where(PendingAction.state == "running")
            .distinct()
        ).all()
    for conversation_id, key in rows:
        schedule(conversation_id, key, None)


def notify(conversation_id: int, state: str) -> None:
    """Tell open browsers on the notification socket: `working` or `idle`. Only
    the id goes out; the owner's browser reloads the conversation."""
    from src.main import _event_loop
    from src.websocket.manager import ws_manager

    if _event_loop and _event_loop.is_running():
        message = {"type": "assistant_conversation", "conversation_id": conversation_id}
        asyncio.run_coroutine_threadsafe(
            ws_manager.broadcast({**message, "state": state}), _event_loop
        )


def continue_after(conversation_id: int, key: str, result: dict | None) -> None:
    from src.assistant import router

    router.occupy_when_free(conversation_id)  # one turn at a time, also of two operations
    try:
        with SessionLocal() as db:
            try:
                if conv := db.get(Conversation, conversation_id):  # else deleted meanwhile
                    db.refresh(conv)
                    _continue(db, conv, key, result)
            except Exception:
                db.rollback()
                logger.exception(
                    "Could not continue conversation %s after %s", conversation_id, key
                )
    finally:
        router._free(conversation_id)
        notify(conversation_id, "idle")


def _continue(db, conv: Conversation, key: str, result: dict | None) -> None:
    from src.assistant import approval, router
    from src.assistant.tools import ToolContext
    from src.auth.models import User

    waiting = list(
        db.scalars(
            select(PendingAction).where(
                PendingAction.conversation_id == conv.id,
                PendingAction.operation == key,
                PendingAction.state == "running",
            )
        )
    )
    if not waiting:
        return  # continued already
    notify(conv.id, "working")
    user = db.get(User, conv.owner_id)
    db.refresh(user)  # the rights at this moment
    ctx = ToolContext(db=db, user=user, conversation=conv)
    ok, text = _outcome(ctx, key, result)
    done = []
    for p in waiting:
        p.state = "executed" if ok else "failed"
        p.outcome = ctx.mask(f"{p.outcome}\n\n{text}" if p.outcome else text)
        done.append((p, p.values, ENDED.format(id=p.id, what=what(key), result=text)))
        db.commit()
        if p.plan_id and not ok:
            done += approval._skip(db, approval._steps(db, p.plan_id), f"step {p.step} failed")
    approval._record(db, None, None, conv, done, suffix="-end")
    if why := router.refusal(db, user, conv):
        stopped = []
        for p in waiting:
            if p.plan_id:
                steps = approval._steps(db, p.plan_id)
                stopped += approval._skip(db, steps, f"the assistant could not go on: {why}")
        approval._record(db, None, None, conv, stopped, suffix="-end")
        db.add(Message(conversation_id=conv.id, role="assistant", content=why))
        db.commit()
        return
    for p in waiting:
        if p.plan_id and ok:
            approval._advance(db, None, user, conv, p.plan_id, set())
    provider = router.chat_provider(db)
    conv.provider_name = provider.name
    db.commit()
    for event in router._turn(db, user, conv, provider, conv.locale):
        if event.startswith("event: error"):
            detail = json.loads(event.split("data: ", 1)[1])["detail"]
            db.add(Message(conversation_id=conv.id, role="assistant", content=detail))
            db.commit()


def _outcome(ctx, key: str, result: dict | None) -> tuple[bool, str]:
    """Whether the operation succeeded, and what to tell the model: read as the
    conversation's owner, masked and cut like any action's result."""
    from src.assistant import actions

    kind, oid = key.split(":")
    if kind == "run":
        fields: dict = {}
        status, text = actions.execute(ctx, "GET /runs/{run_id}", {"run_id": int(oid)}, fields)
        if status >= 400:
            return False, f"Reading the run failed. {text}"
        state = fields.get("status")
        if state in RUN_NOT_ENDED:
            return False, UNKNOWN
        if state == "passed":
            return True, f"The run passed: {text}"
        _, digest = actions.execute(ctx, "GET /runs/{run_id}/failures", {"run_id": int(oid)})
        return False, f"The run ended {state}: {text}\nIts failure digest: {digest}"
    if result is None:
        return False, UNKNOWN
    message = ctx.mask(str(result.get("message", "")))
    if result.get("status") == "success":
        return True, f"It succeeded: {message}"
    return False, f"It failed: {message}"
