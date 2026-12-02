"""Long operations (#99, #100, ADR-0006): the conversation continues when one ends.

Some changing actions answer before their work is done: they dispatch a
background task on the single task worker (a run, an environment build, a
clone, a package install, a Docker build, ...). Which ones is not listed: an
action is long when, while it was sent, it dispatched a task wrapped with
`finishes(kind)`. Such an action is executed as usual, then `running`
(`approval._execute`): the turn ends, a plan waits.

Each wait is bound to the tasks its action dispatched, not to the objects they
work on: `approval._execute` sends the action under a fresh `Sent` in the
`origin` context variable; `task_executor.dispatch_task` runs the task in a
copy of the dispatching request's context and tells the task it was dispatched
(`dispatched`), so the key, e.g. "repo:3@9f2c4e1a0b", names this instance. The
same task started elsewhere (the auto-sync, another user's sync of the same
repository) carries another tag or none and continues nothing. An action that
dispatches several tasks (setup-default: a venv build, four installs, maybe a
Docker build) ends when all of them ended, and fails if any failed, named.

The tasks' end is the completion event: `finishes(kind)` calls `ended` on the
task worker after each task, however it ended. `ended` only reads which
conversations wait, then hands each over to a thread of the event loop's thread
pool (`schedule`), like a request's: never the task worker, which would hold
every run and build of every user for the length of a model call. There
`continue_after` takes the conversation's lease (while a turn of the user runs,
it returns at once and is scheduled again when that turn ends, so no thread
waits), reads the outcome as the conversation's owner with their rights at
that moment (for a run its failure digest, never raw output), records it, runs
the plan's next steps, and runs a turn with it. If the owner lost the chat
meanwhile, it stops and the conversation says why.

In-process, like the task worker: the application is one process (README),
and a task's end reaches only the process that ran it.
"""

import asyncio
import functools
import inspect
import json
import logging
import threading
import time
import uuid
from contextvars import ContextVar
from dataclasses import dataclass, field

import anyio.to_thread
from sqlalchemy import select

import src.auth.models  # noqa: F401 — 'users', which conversations point to (task worker)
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
CRASHED = (
    "The assistant could not continue after it ended: an internal error. Check in the "
    "application before trying again."
)
# What each kind of task works on, by the id it takes first.
WHAT = {
    "run": "run #{id}",
    "environment": "the build of environment #{id}",
    "repo": "the clone or sync of repository #{id}",
    "package": "the package change in environment #{id}",
    "docker": "the Docker image build of environment #{id}",
    "rfbrowser": "the Browser library setup (rfbrowser init) of environment #{id}",
    "analysis": "analysis #{id}",
    "rf-mcp": "the start of the rf-mcp server",
}
RUN_NOT_ENDED = {"pending", "running"}
# A task's own result that means it worked (`rf-mcp` reports the server's state).
SUCCEEDED = {"success", "running"}


@dataclass
class Sent:
    """One action being sent: the tasks it dispatched, tagged with its own id, and
    each one's key and result as it ends. `closed` once the action is committed
    as waiting (`wait`): it dispatches no more, and its end may continue it."""

    tag: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    started: list[str] = field(default_factory=list)
    results: list[tuple[str, dict | None]] = field(default_factory=list)
    closed: bool = False
    at: float = field(default_factory=time.monotonic)

    def done(self) -> bool:
        return self.closed and len(self.results) >= len(self.started)


# The action `approval._execute` sends now, in the context of its request and of
# every task that request dispatches (`task_executor.dispatch_task`).
origin: ContextVar[Sent | None] = ContextVar("assistant_origin", default=None)

# The actions being sent or waiting, by tag (`track`).
# ponytail: kept a day; an action whose tasks run longer is not continued and
# stays running until the next start (`reconcile`) says its outcome is unknown.
KEEP = 24 * 3600
_groups: dict[str, Sent] = {}
_lock = threading.Lock()


def track(sent: Sent) -> None:
    """Before an action is sent: the ends of the tasks it dispatches are kept."""
    now = time.monotonic()
    with _lock:
        for tag in [t for t, s in _groups.items() if now - s.at > KEEP]:
            del _groups[tag]
        _groups[sent.tag] = sent


# Continuations scheduled and not finished (tests wait for them).
inflight: set = set()


def _key(kind: str, object_id) -> str | None:
    """The key of this task instance, or None when no action of the assistant
    dispatched it."""
    sent = origin.get()
    return f"{kind}:{object_id}@{sent.tag}" if sent else None


def parse(key: str) -> tuple[str, str]:
    """The kind and the object id of a key."""
    kind, rest = key.split(":", 1)
    return kind, rest.split("@", 1)[0]


def what(key: str) -> str:
    kind, oid = parse(key)
    return WHAT[kind].format(id=oid)


def finishes(kind: str):
    """Wrap a task whose first argument is the id of what it works on: its end,
    whatever the outcome, continues the conversations waiting for it."""

    def wrap(task):
        first = next(iter(inspect.signature(task).parameters))

        def key(args, kwargs) -> str | None:
            return _key(kind, args[0] if args else kwargs.get(first))

        @functools.wraps(task)
        def run(*args, **kwargs):
            k, result = key(args, kwargs), None
            # What this task dispatches in turn (an auto-retry) is no action's.
            token = origin.set(None)
            try:
                result = task(*args, **kwargs)
                return result
            except Exception as e:
                result = {"status": "error", "message": f"{type(e).__name__}: {e}"}
                raise
            finally:
                origin.reset(token)
                if k:
                    try:
                        ended(k, result)
                    except Exception:
                        logger.exception("Could not continue the conversations of %s", k)

        def dispatched(*args, **kwargs):
            """Called by `dispatch_task` in the dispatching request."""
            if k := key(args, kwargs):
                origin.get().started.append(k)

        run.dispatched = dispatched
        return run

    return wrap


Results = list[tuple[str, dict | None]] | None  # each task's key and result; None: lost


def ended(key: str, result: dict | None) -> None:
    """A task ended: once every task of its action has, schedule each
    conversation waiting for it. Runs on the task worker, so it only reads."""
    with _lock:
        sent = _groups.get(key.split("@", 1)[-1])
        if sent is None:
            return  # no action of this process waits for it
        sent.results.append((key, result))
        if not sent.done():
            return
        results, operation = list(sent.results), sent.started[-1]
    # Closed: the action is committed as running and found here; one not yet
    # closed is continued by `wait` when it is.
    with SessionLocal() as db:
        waiting = set(
            db.scalars(
                select(PendingAction.conversation_id).where(
                    PendingAction.operation == operation, PendingAction.state == "running"
                )
            )
        )
    for conversation_id in waiting:
        schedule(conversation_id, operation, results)


def wait(pending: PendingAction, sent: Sent) -> None:
    """Call once the action is committed (running, or not long): it dispatches
    no more. If all its tasks ended already, it continues now. Both this and
    `ended` may schedule it; the continuation runs once (`_continue`)."""
    with _lock:
        sent.closed = True
        if not pending.operation:
            _groups.pop(sent.tag, None)
            return
        done, results = sent.done(), list(sent.results)
    if done:
        schedule(pending.conversation_id, pending.operation, results)


def schedule(conversation_id: int, operation: str, results: Results) -> None:
    """Continue the conversation in a thread of the event loop's thread pool,
    where the in-process calls of `actions` work as in a request."""
    from src.main import _event_loop

    if not (_event_loop and _event_loop.is_running()):
        logger.warning(
            "No event loop to continue conversation %s; at the next start", conversation_id
        )
        return
    future = asyncio.run_coroutine_threadsafe(
        anyio.to_thread.run_sync(continue_after, conversation_id, operation, results),
        _event_loop,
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


def notify(owner_id: int, conversation_id: int, state: str) -> None:
    """Tell the owner's open browsers on the notification socket, and nobody
    else's: `working` or `idle`. Only the id goes out; the browser reloads the
    conversation."""
    from src.main import _event_loop
    from src.websocket.manager import ws_manager

    if _event_loop and _event_loop.is_running():
        message = {"type": "assistant_conversation", "conversation_id": conversation_id}
        asyncio.run_coroutine_threadsafe(
            ws_manager.broadcast({**message, "state": state}, user_id=owner_id), _event_loop
        )


def continue_after(conversation_id: int, key: str, results: Results) -> None:
    from src.assistant import router

    # One turn at a time, also of two operations. While a turn runs it returns
    # at once and runs again when that turn frees the conversation: no thread waits.
    token = router.occupy_or_defer(conversation_id, key, results)
    if token is None:
        return
    owner = None
    try:
        with SessionLocal() as db:
            try:
                if conv := db.get(Conversation, conversation_id):  # else deleted meanwhile
                    db.refresh(conv)
                    owner = conv.owner_id
                    _continue(db, conv, key, results, token)
            except Exception:
                db.rollback()
                logger.exception(
                    "Could not continue conversation %s after %s", conversation_id, key
                )
                _crashed(db, conversation_id, key)
    finally:
        router._free(conversation_id, token)
        if owner is not None:
            notify(owner, conversation_id, "idle")


def _crashed(db, conversation_id: int, key: str) -> None:
    """A continuation that failed unexpectedly: its actions still waiting end as
    failed, with an outcome saying so, instead of `running` until a restart."""
    from src.assistant import approval

    try:
        conv = db.get(Conversation, conversation_id)
        waiting = db.scalars(
            select(PendingAction).where(
                PendingAction.conversation_id == conversation_id,
                PendingAction.operation == key,
                PendingAction.state == "running",
            )
        ).all()
        done = []
        for p in waiting:
            p.state = "failed"
            p.outcome = f"{p.outcome}\n\n{CRASHED}" if p.outcome else CRASHED
            done.append((p, p.values, ENDED.format(id=p.id, what=what(key), result=CRASHED)))
            db.commit()
            if p.plan_id:
                done += approval._skip(db, approval._steps(db, p.plan_id), f"step {p.step} failed")
        if conv is not None:
            approval._record(db, None, None, conv, done, suffix="-end")
    except Exception:
        db.rollback()
        logger.exception("Could not end the actions of conversation %s", conversation_id)


def _continue(db, conv: Conversation, key: str, results: Results, token: str) -> None:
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
    notify(conv.owner_id, conv.id, "working")
    user = db.get(User, conv.owner_id)
    db.refresh(user)  # the rights at this moment
    ctx = ToolContext(db=db, user=user, conversation=conv)
    ok, text = _outcomes(ctx, key, results)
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
    for event in router._turn(db, user, conv, provider, conv.locale, token):
        if event.startswith("event: error"):
            detail = json.loads(event.split("data: ", 1)[1])["detail"]
            db.add(Message(conversation_id=conv.id, role="assistant", content=detail))
            db.commit()


def _outcomes(ctx, operation: str, results: Results) -> tuple[bool, str]:
    """The outcome of every task the action dispatched: the first that failed,
    named, else the last one's. Without results (a restart lost them), the
    outcome of the one it waits for."""
    if not results:
        return _outcome(ctx, operation, None)
    for key, result in results[:-1]:
        ok, text = _outcome(ctx, key, result)
        if not ok:
            return False, f"Of the {len(results)} tasks it started, {what(key)} failed. {text}"
    return _outcome(ctx, *results[-1])


def _outcome(ctx, key: str, result: dict | None) -> tuple[bool, str]:
    """Whether the operation succeeded, and what to tell the model: read as the
    conversation's owner, masked and cut like any action's result."""
    from src.assistant import actions

    kind, oid = parse(key)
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
    if kind == "analysis":  # its task returns nothing: the analysis holds the outcome
        fields = {}
        name = "GET /stats/analysis/{analysis_id}"
        status, text = actions.execute(ctx, name, {"analysis_id": int(oid)}, fields)
        if status < 400 and fields.get("status") == "completed":
            return True, f"It succeeded: {text}"
        return False, UNKNOWN if fields.get("status") in RUN_NOT_ENDED else f"It failed: {text}"
    if result is None:
        return False, UNKNOWN
    rest = {k: v for k, v in result.items() if k != "status"}
    text = result.get("message") or json.dumps(rest, default=str, ensure_ascii=False)
    text = ctx.mask(str(text)[: actions.CALL_CHARS])
    if result.get("status") in SUCCEEDED:
        return True, f"It succeeded: {text}"
    return False, f"It failed: {text}"
