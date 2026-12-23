"""The assistant's conversations: create, list, reopen, and post a message whose
answer streams back as server-sent events.

A turn runs inside the request (Starlette iterates the stream in its thread
pool), never on the single background worker. Conversations are private: any
other user, administrators included, gets 404.
"""

import logging
import threading
import weakref
from collections.abc import Iterator
from contextlib import contextmanager
from itertools import chain

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from git import GitCommandError
from sqlalchemy import case, delete, func, select
from sqlalchemy.orm import Session

from src.ai.models import AiProvider
from src.assistant import (
    actions,  # noqa: F401  (registers the action tools)
    approval,
    autonomous,
    budget,
    desktop,
    lease,
    publish,
    recordings,
    repair,  # noqa: F401  (registers the repair's own tools)
    sessions,
    workspace,
    workspace_runs,
)
from src.assistant.loop import (
    SYSTEM_PROMPT,
    action_data,
    actions_of,
    messages_of,
    run_turn,
    sse,
)
from src.assistant.masking import mask_calls, masker
from src.assistant.models import Conversation, Message, PendingAction, UsageDay
from src.assistant.schemas import (
    ActionEdit,
    ActionResponse,
    AutonomousSwitch,
    ConversationRename,
    ConversationResponse,
    ConversationSummary,
    DecisionIn,
    MessageIn,
    MessageResponse,
    ProviderInUse,
    RecordingIn,
    RecordingSaved,
    SessionStart,
    SessionState,
    UsageRow,
    WorkspaceAccept,
    WorkspacePublish,
    WorkspaceRun,
    WorkspaceState,
)
from src.assistant.tools import ToolContext
from src.auth.constants import Role
from src.auth.dependencies import get_current_user, require_effective_role, require_role
from src.auth.models import User
from src.database import get_db
from src.execution.models import ExecutionRun
from src.execution.schemas import RunResponse
from src.governance.dependencies import _audit_block, _role_at_least, require_feature
from src.governance.flags import resolve_flag
from src.repos.models import Repository
from src.settings.service import get_setting_value

logger = logging.getLogger("roboscope.assistant")

FLAG = "assistant"
# Lowest role that may use the chat; every role by default, since each action
# enforces its own floor.
ROLE_KEY = "features.assistant.role"
NO_PROVIDER = (
    "No AI provider is opted in for the assistant, or the opted-in ones cannot call tools "
    "(a model that cannot call tools cannot drive the assistant). An administrator opts "
    "one in in the AI provider settings."
)
# The interface locales; the assistant is told to answer in the user's.
LANGUAGES = {"en": "English", "de": "German", "fr": "French", "es": "Spanish", "zh": "Chinese"}
# Sessions in the user's browser (#117, ADR-0009); the second sentence is a fact of
# this server (`GET /recordings/sessions/capabilities`).
BROWSER = (
    "A session with runs_in 'browser' runs in a tab of the user's own browser: after the user "
    "approves it, nothing happens until the user attaches a tab in the RoboScope extension "
    "(open the extension, open the target in a tab, click 'Attach this tab'); tell the user "
    "so. Propose it when the user asks for their browser."
)
NO_DISPLAY = (
    "This server cannot show a browser window: for a web target, offer the user a session in "
    "their own browser (runs_in 'browser') and say why."
)


def _system_prompt(
    locale: str | None, building: bool = False, alone: bool = False, accepts: bool = False
) -> str:
    """`building`: the test-building tools are offered, with their instructions;
    `alone`: autonomous building is on; `accepts`: and takes a proven change over."""
    prompt = SYSTEM_PROMPT
    if building:
        from src.recording.router import _web_playwright_viable

        display = "" if _web_playwright_viable() else f" {NO_DISPLAY}"
        prompt = f"{SYSTEM_PROMPT} {workspace_runs.INSTRUCTIONS} {BROWSER}{display}"
        if alone:
            prompt = f"{prompt} {workspace_runs.AUTONOMOUS}"
        if accepts:
            prompt = f"{prompt} {workspace_runs.ACCEPTING}"
    language = LANGUAGES.get(locale or "")
    return f"{prompt} Answer in {language}." if language else prompt


def _on_this_computer(request: Request) -> bool:
    from src.recording.router import _on_this_computer as here

    return here(request)


def role_floor(db: Session) -> Role:
    raw = get_setting_value(db, ROLE_KEY) or Role.VIEWER
    try:
        return Role(raw)
    except ValueError:
        return Role.ADMIN  # a mistyped floor closes the chat rather than opening it


def require_chat_role(
    request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> None:
    """403 below the chat's role floor. A refused change is audited here, since
    the audit middleware skips error responses; a refused read is not, like the
    middleware, which logs no reads (the start page asks on every visit).

    An API token is refused outright: the chat is for people in the browser, and
    its in-process calls act with the user's own rights, not the token's scope."""
    if getattr(user, "_auth_via_api_token", False):
        if request.method != "GET":
            _audit_block(db, request, user, "api_token:assistant", "assistant")
        raise HTTPException(
            status_code=403, detail="The assistant cannot be used with an API token."
        )
    if not _role_at_least(user, role_floor(db)):
        if request.method != "GET":
            _audit_block(db, request, user, f"insufficient_role:assistant:{user.role}", "assistant")
        raise HTTPException(status_code=403, detail="insufficient_role")


router = APIRouter(dependencies=[Depends(require_feature(FLAG)), Depends(require_chat_role)])


def _own_conversation(db: Session, user: User, conversation_id: int) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


# One turn or execution at a time per conversation: the lease stored in its row
# (`lease`). A stream frees it when it ends, or when its generator is collected
# without having run (`_while_occupied`); a holder that does neither loses it
# after the lease's fixed time.
# `_busy_lock` makes taking or deferring, and freeing with scheduling the
# deferred, one step each in this process.
_busy_lock = threading.Lock()
# Continuations that found their conversation busy, by conversation: run again
# when it is freed. They hold no thread while they wait (`occupy_or_defer`).
# ponytail: in-process, like the task worker: the application is one process
# (README). One deferred behind a holder that died waits for the next holder's end.
_deferred: dict[int, list[tuple]] = {}
# The lease this process took last, by conversation: a continuation defers
# behind it without writing to the database.
# ponytail: a holder here that never frees (hangs) keeps its continuations
# deferred past the stored lease's expiry, until a request takes the lease over.
_taken_here: dict[int, str] = {}


def _take(conversation_id: int) -> str | None:
    """`lease.take`, remembered in `_taken_here`. Call under `_busy_lock`."""
    if token := lease.take(conversation_id):
        _taken_here[conversation_id] = token
    return token


def _occupy(db: Session, conv: Conversation) -> str:
    """409 while the conversation has a running turn or execution; otherwise
    hold it until `_free` with the token returned."""
    with _busy_lock:
        token = _take(conv.id)
    if token is None:
        raise HTTPException(
            status_code=409,
            detail="The assistant is still working in this conversation. Wait until it "
            "has finished, or stop it.",
        )
    try:
        approval.recover(db, conv)  # nothing runs now: an action still executing was a crash's
    except BaseException:
        db.rollback()  # no uncommitted write may block the lease's own session
        _free(conv.id, token)
        raise
    return token


def _free(conversation_id: int, token: str) -> None:
    """Release the lease if `token` still holds it; continuations that waited
    for it are scheduled again."""
    from src.assistant import operations

    with _busy_lock:
        if not lease.free(conversation_id, token):
            return
        if _taken_here.get(conversation_id) == token:
            del _taken_here[conversation_id]
        waiting = _deferred.pop(conversation_id, [])
    for args in waiting:
        operations.schedule(conversation_id, *args)


def occupy_or_defer(conversation_id: int, *args) -> str | None:
    """Hold the conversation for a continuation after a long operation
    (`operations`), or, while a turn runs in it, None: the continuation is kept
    with `args` and scheduled again when the turn frees it, so a waiting
    continuation holds no thread of the shared pool."""
    with _busy_lock:
        token = None if conversation_id in _taken_here else _take(conversation_id)
        if token is None:
            _deferred.setdefault(conversation_id, []).append(args)
    return token


def refusal(db: Session, user: User, conv: Conversation) -> str | None:
    """Why the owner may not use the chat now, or None: what the endpoints
    check, for a turn continued without a request (`operations`)."""
    if not resolve_flag(db, FLAG).value:
        return "The assistant has been switched off, so it cannot go on here."
    if not user.is_active or not _role_at_least(user, role_floor(db)):
        return "Your role no longer allows using the assistant, so it cannot go on here."
    if over := budget.reached(db, conv):
        return over["detail"]
    if chat_provider(db) is None:
        return NO_PROVIDER
    return None


@contextmanager
def _occupied(db: Session, conv: Conversation) -> Iterator[None]:
    token = _occupy(db, conv)
    try:
        yield
    except BaseException:
        db.rollback()  # no uncommitted write may block the lease's own session
        raise
    finally:
        _free(conv.id, token)


def _while_occupied(conversation_id: int, token: str, events: Iterator[str]) -> Iterator[str]:
    """The stream holding the lease: freed when it ends, or, if it never ran
    (the client left before), when the generator is collected."""

    def stream() -> Iterator[str]:
        try:
            yield from events
        finally:
            free()  # once: not again when the generator is collected

    out = stream()
    free = weakref.finalize(out, _free, conversation_id, token)
    return out


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[Conversation]:
    return list(
        db.scalars(
            select(Conversation)
            .where(Conversation.owner_id == user.id)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        )
    )


@router.post("/conversations", response_model=ConversationSummary, status_code=201)
def create_conversation(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Conversation:
    conv = Conversation(owner_id=user.id, title="", tokens_used=0)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
def get_conversation(
    conversation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> ConversationResponse:
    conv = _own_conversation(db, user, conversation_id)
    with _busy_lock:  # held, not occupied: a message sent meanwhile waits, not 409
        working = lease.held(conv.id)
        if not working:
            approval.recover(db, conv)  # what a crash left executing
    # Masked again on the way to the browser, like on the way to the model (#96).
    mask = masker(db)
    messages = [
        MessageResponse.model_validate(m).model_copy(
            update={
                "content": m.content if m.role == "user" else mask(m.content),
                "tool_calls": mask_calls(m.tool_calls, mask),
            }
        )
        for m in messages_of(db, conv.id)
    ]
    return ConversationResponse.model_validate(
        {
            **ConversationSummary.model_validate(conv).model_dump(),
            "messages": messages,
            "actions": [
                ActionResponse.model_validate(a).model_copy(
                    update={"outcome": mask(a.outcome), "resolved": approval.resolved(db, a)}
                )
                for a in actions_of(db, conv.id)
            ],
            "working": working,
            "autonomous_available": autonomous.refusal(db, user) is None,
        }
    )


@router.patch("/conversations/{conversation_id}", response_model=ConversationSummary)
def rename_conversation(
    conversation_id: int,
    body: ConversationRename,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Conversation:
    conv = _own_conversation(db, user, conversation_id)
    conv.title = body.title
    db.commit()
    db.refresh(conv)
    return conv


@router.put("/conversations/{conversation_id}/autonomous", response_model=ConversationSummary)
def switch_autonomous(
    conversation_id: int,
    body: AutonomousSwitch,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Conversation:
    """Switch autonomous building of the conversation on or off, by its owner only
    (ADR-0010). Outside the action catalog (`/assistant`): the model never reaches
    it. On: 403, audited, with the flags or the role floor against it; off: always,
    also while a turn runs, whose next action then asks again. `accept`, only with it:
    a proven change goes into the project without a click (ADR-0011)."""
    conv = _own_conversation(db, user, conversation_id)
    if body.on and (why := autonomous.refusal(db, user)):
        kind = "feature_disabled" if "switched off" in why else f"insufficient_role:{user.role}"
        _audit_block(db, request, user, f"{kind}:assistant_autonomous_building", "assistant")
        raise HTTPException(status_code=403, detail=why)
    conv.autonomous, conv.auto_accept = body.on, body.on and body.accept
    db.commit()
    db.refresh(conv)
    return conv


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Response:
    """409 while a turn or an execution runs in it, like any other change."""
    conv = _own_conversation(db, user, conversation_id)
    with _occupied(db, conv):
        sessions.remove_conversation(db, conv.id)  # first: the row goes with the conversation
        # Explicit: SQLite enforces ON DELETE CASCADE only with the foreign_keys pragma.
        db.execute(delete(Message).where(Message.conversation_id == conv.id))
        db.execute(delete(PendingAction).where(PendingAction.conversation_id == conv.id))
        db.delete(conv)
        db.commit()
        workspace.remove_conversation(db, conv.id)
    return Response(status_code=204)


@router.post("/conversations/{conversation_id}/messages")
def post_message(
    conversation_id: int,
    body: MessageIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Store the user's message, then stream the turn (events: see `loop`), or
    `error` `{detail}` last. Completed steps stay stored; the failed one does not.
    """
    conv = _own_conversation(db, user, conversation_id)
    provider = _tool_provider(db)
    if over := budget.reached(db, conv):  # refused before the question is stored
        return _stream(iter([sse("error", over)]))
    token = _occupy(db, conv)
    try:
        db.add(Message(conversation_id=conv.id, role="user", content=body.content))
        conv.title = conv.title or body.content[:200]
        conv.provider_name = provider.name
        conv.locale = body.locale
        conv.updated_at = func.now()
        db.commit()
    except BaseException:
        db.rollback()
        _free(conv.id, token)
        raise
    turn = _turn(db, user, conv, provider, body.locale, token)
    return _stream(_while_occupied(conv.id, token, turn))


def chat_provider(db: Session) -> AiProvider | None:
    """The provider the chat uses: only ever one an administrator opted in for
    the assistant (#96) and that can call tools, the default first, else the
    oldest. Resolved at every turn, so a conversation whose provider lost its
    opt-in goes on with another opted-in provider, or is refused before anything
    is sent."""
    return db.scalars(
        select(AiProvider)
        .where(AiProvider.assistant_opt_in.is_(True), AiProvider.supports_tools.is_(True))
        .order_by(AiProvider.is_default.desc(), AiProvider.id)
    ).first()


@router.get("/provider", response_model=ProviderInUse | None)
def provider_in_use(db: Session = Depends(get_db)) -> AiProvider | None:
    """Where the chat's words go, named near the prompt; null when no provider
    is opted in, so the start page hides the prompt (and tells an administrator)."""
    return chat_provider(db)


@router.get("/test-building")
def test_building(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    """Whether the user may build and repair tests in the chat now (the start
    page shows its tiles then), and switch autonomous building on (its switch is
    beside the prompt before the first message, too)."""
    return {
        "available": sessions.refusal(db, user) is None,
        "autonomous": autonomous.refusal(db, user) is None,
    }


def _tool_provider(db: Session) -> AiProvider:
    provider = chat_provider(db)
    if provider is None:
        raise HTTPException(status_code=400, detail=NO_PROVIDER)
    return provider


def _stream(events: Iterator[str]) -> StreamingResponse:
    headers = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}
    return StreamingResponse(events, media_type="text/event-stream", headers=headers)


def _turn(
    db: Session,
    user: User,
    conv: Conversation,
    provider: AiProvider,
    locale: str | None,
    token: str,
) -> Iterator[str]:
    """The turn of the lease holder `token`; it stops when the stored stop
    request is set or the lease is lost (`lease.stopped`)."""
    lease.clear_stop(conv.id, token)
    ctx = ToolContext(db=db, user=user, conversation=conv, token=token)
    try:
        system = _system_prompt(
            locale, sessions.offered(ctx), autonomous.on(ctx), autonomous.accepts(ctx)
        )
        yield from run_turn(db, conv, provider, system, ctx, token)
    except (RuntimeError, ValueError) as e:
        db.rollback()
        yield sse("error", {"detail": ctx.mask(str(e))})  # any chat user reads it
    except Exception:
        db.rollback()
        logger.exception("Assistant turn failed in conversation %s", conv.id)
        yield sse("error", {"detail": "The assistant failed to answer."})
    except BaseException:  # the client left: no uncommitted write may block the lease's
        db.rollback()
        raise
    finally:
        lease.clear_stop(conv.id, token)


@router.post("/conversations/{conversation_id}/actions/{action_id}/approve")
def approve_action(
    conversation_id: int,
    action_id: int,
    request: Request,
    body: DecisionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Approve a pending action as its conversation's owner. A single action
    executes; a step of a plan is accepted and the plan runs as far as it can
    (`approval`). Streams `action` `{ActionResponse}` per action (for a plan,
    each step), then, when anything ran, the continued turn's events (see
    `loop`), else `done`.

    Actions run here, inside this request, before the stream starts: the
    in-process call needs this request's event loop (`actions._request`).
    """
    conv = _own_conversation(db, user, conversation_id)
    desktop.here.set(_on_this_computer(request))
    return _decided(
        db,
        user,
        conv,
        body,
        lambda: approval.approve(db, request, user, conv, action_id, body.digests),
    )


@router.post("/conversations/{conversation_id}/plans/{plan_id}/approve")
def approve_plan(
    conversation_id: int,
    plan_id: int,
    request: Request,
    body: DecisionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Approve a plan as a whole: its changing steps run in order; an
    irreversible step waits for its own approval. Streams like approving an action."""
    conv = _own_conversation(db, user, conversation_id)
    desktop.here.set(_on_this_computer(request))
    return _decided(
        db,
        user,
        conv,
        body,
        lambda: approval.approve_plan(db, request, user, conv, plan_id, body.digests),
    )


@router.post("/conversations/{conversation_id}/approve-all")
def approve_everything(
    conversation_id: int,
    request: Request,
    body: DecisionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Approve every action and plan waiting in the conversation, with one click of its
    owner, who sees them all (the digests). Streams like approving an action."""
    conv = _own_conversation(db, user, conversation_id)
    desktop.here.set(_on_this_computer(request))
    return _decided(
        db, user, conv, body, lambda: approval.approve_all(db, request, user, conv, body.digests)
    )


@router.post(
    "/conversations/{conversation_id}/recordings",
    response_model=RecordingSaved,
    status_code=201,
)
def save_recording(
    conversation_id: int,
    body: RecordingIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Save what the user recorded on the conversation's card as a test in its workspace;
    it reaches the project as an accepted change. 409 with the reason when it cannot."""
    conv = _own_conversation(db, user, conversation_id)
    if why := sessions.refusal(db, user):
        raise HTTPException(status_code=403, detail=why)
    with _occupied(db, conv), _refused():
        path = recordings.save(db, user, conv.id, body.repo_id, body.path, body.flow)
        return {"path": path}


def _decided(db, user, conv, body: DecisionIn, decide) -> StreamingResponse:
    token = _occupy(db, conv)
    try:
        shown, ran = decide()
        mask = masker(db)  # an earlier step's outcome too may hold a value marked secret since
        head = [
            sse(
                "action",
                {
                    **action_data(p),
                    "outcome": mask(p.outcome),
                    "resolved": approval.resolved(db, p),
                },
            )
            for p in shown
        ]
        if not ran:  # accepted only, waiting for an earlier step: nothing to answer about
            done = {"message_id": None, "stopped": False, "tokens_used": conv.tokens_used}
            tail = [sse("done", {**done, "tokens_estimated": conv.tokens_estimated})]
        else:
            try:
                provider = _tool_provider(db)
            except HTTPException as e:  # executed; only the answer about it is not possible
                tail = [sse("error", {"detail": e.detail})]
            else:
                conv.provider_name = provider.name
                conv.locale = body.locale
                db.commit()
                tail = _turn(db, user, conv, provider, body.locale, token)
    except BaseException:
        db.rollback()
        _free(conv.id, token)
        raise
    return _stream(_while_occupied(conv.id, token, chain(head, tail)))


@router.post(
    "/conversations/{conversation_id}/actions/{action_id}/decline", response_model=ActionResponse
)
def decline_action(
    conversation_id: int,
    action_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> PendingAction:
    """Decline a pending action, or a step of a plan not yet run, which ends its
    plan. The model reads it as declined, with the instruction to stop that
    path, at the conversation's next turn."""
    conv = _own_conversation(db, user, conversation_id)
    with _occupied(db, conv):
        return approval.decline(db, request, user, conv, action_id)


@router.patch("/conversations/{conversation_id}/actions/{action_id}", response_model=ActionResponse)
def edit_action(
    conversation_id: int,
    action_id: int,
    body: ActionEdit,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> PendingAction:
    """Replace a pending action's values with the user's (all of them), checked
    like the model's. It stays pending: approving runs what is stored then.
    422 when the action does not take them, 409 once it is no longer pending."""
    conv = _own_conversation(db, user, conversation_id)
    with _occupied(db, conv):
        return approval.edit(db, request, user, conv, action_id, body.values)


@router.post("/conversations/{conversation_id}/stop", status_code=204)
def stop_answer(
    conversation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> None:
    """Stop the running answer at its next piece, or before its next tool call:
    stored, so it reaches the turn whichever request runs it."""
    _own_conversation(db, user, conversation_id)
    lease.request_stop(conversation_id)


@router.get("/usage", response_model=list[UsageRow])
def usage_per_user(
    db: Session = Depends(get_db), _admin: User = Depends(require_role(Role.ADMIN))
) -> list[UsageRow]:
    """Token usage per user for administrators. Reads only counts: no message,
    title or other conversation content is selected."""
    today = budget.today()
    usage = {
        uid: (total, on_day, bool(est))
        for uid, total, on_day, est in db.execute(
            select(
                UsageDay.user_id,
                func.sum(UsageDay.tokens),
                func.sum(case((UsageDay.day == today, UsageDay.tokens), else_=0)),
                func.max(case((UsageDay.estimated, 1), else_=0)),
            ).group_by(UsageDay.user_id)
        )
    }
    convs = dict(
        db.execute(
            select(Conversation.owner_id, func.count(Conversation.id)).group_by(
                Conversation.owner_id
            )
        ).all()
    )
    users = db.scalars(select(User).where(User.id.in_(set(usage) | set(convs))))
    rows = []
    for u in users:
        total, on_day, est = usage.get(u.id, (0, 0, False))
        rows.append(
            UsageRow(
                user_id=u.id,
                username=u.username,
                tokens_today=on_day,
                tokens_total=total,
                estimated=est,
                conversations=convs.get(u.id, 0),
            )
        )
    return sorted(rows, key=lambda r: (-r.tokens_today, -r.tokens_total, r.username))


# --- workspaces (`workspace`) -----------------------------------------------------
# Outside `/assistant`, which the action catalog leaves out: accepting is an
# Action, changing, so it waits for the user's approval; the assistant proposes
# it with `propose_workspace_accept`.
workspaces = APIRouter(dependencies=router.dependencies)


@contextmanager
def _refused() -> Iterator[None]:
    try:
        yield
    except workspace.NoWorkspaceError as e:
        raise HTTPException(status_code=404, detail=str(e)) from None
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from None
    except GitCommandError as e:  # e.g. the repository's folder was cloned again under it
        raise HTTPException(status_code=409, detail=f"git failed: {e.stderr.strip()}") from None


@workspaces.get(
    "/{conversation_id}/{repo_id}",
    response_model=WorkspaceState,
    dependencies=[Depends(require_effective_role(Role.VIEWER))],
)
def get_workspace(
    conversation_id: int,
    repo_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """The assistant's workspace of a repository: its diff against its base. 404 when none."""
    _own_conversation(db, user, conversation_id)
    with _refused():
        return workspace.state(conversation_id, repo_id)


@workspaces.delete(
    "/{conversation_id}/{repo_id}",
    status_code=204,
    dependencies=[Depends(require_effective_role(Role.VIEWER))],
)
def discard_workspace(
    conversation_id: int,
    repo_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    """Throw the workspace away; the shared working copy is untouched."""
    conv = _own_conversation(db, user, conversation_id)
    with _occupied(db, conv):
        workspace.discard(db, conversation_id, repo_id)
    return Response(status_code=204)


@workspaces.post(
    "/{conversation_id}/{repo_id}/accept",
    summary="Accept the assistant's workspace",
    dependencies=[Depends(require_effective_role(Role.EDITOR))],
)
def accept_workspace(
    conversation_id: int,
    repo_id: int,
    body: WorkspaceAccept,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Bring the workspace's diff into the shared working copy (git: merged
    locally into its current branch, nothing pushed; a plain folder: the files
    written), then remove the workspace. 409, changing nothing, when the diff is
    not the one named, or the working copy moved or has conflicting changes."""
    conv = _own_conversation(db, user, conversation_id)
    repo = db.get(Repository, repo_id)
    with _refused():
        return {"detail": workspace.accept(db, repo, conv.id, user, body.diff_sha256)}


# --- sessions on the server (`sessions`) ----------------------------------------------
# Outside `/assistant` like the workspaces: starting is an Action, changing, that
# the assistant proposes with `propose_session_start` and the user approves.


def require_test_building(
    request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> None:
    """403 while test building is off or the user is below its role floor; a
    refused change is audited here (the middleware skips error responses)."""
    if why := sessions.refusal(db, user):
        if request.method != "GET":
            _audit_block(db, request, user, f"assistant_test_building:{user.role}", "assistant")
        raise HTTPException(status_code=403, detail=why)


# Stopping is outside the test-building gate: a session must be stoppable after
# the flag was switched off or the role lowered.
session_router = APIRouter(dependencies=router.dependencies)


@session_router.get(
    "/{conversation_id}",
    response_model=SessionState | None,
    dependencies=[Depends(require_test_building)],
)
def get_session(
    conversation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> dict | None:
    """The conversation's session on the server, or null."""
    _own_conversation(db, user, conversation_id)
    return sessions.state(db, conversation_id)


@session_router.post(
    "/{conversation_id}/{repo_id}",
    response_model=SessionState,
    summary="Start a session on the server or in the user's browser",
    dependencies=[
        Depends(require_test_building),
        Depends(require_effective_role(sessions.REPO_ROLE)),
    ],
)
def start_session(
    conversation_id: int,
    repo_id: int,
    body: SessionStart,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Start the conversation's headless session against a target of the
    repository's target map, on its environment's Python; or, with `runs_in`
    browser, one that waits for a tab of the user's browser (`browser`). 409 with the reason
    when there is no map, the target is not in it, the conversation has a
    session already, or the instance runs its limit of sessions."""
    _own_conversation(db, user, conversation_id)
    try:
        repo = db.get(Repository, repo_id)
        return sessions.start(db, conversation_id, repo, body.target, body.runs_in)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from None


@session_router.delete("/{conversation_id}", status_code=204)
def stop_session(
    conversation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Response:
    """End the conversation's session (no approval: it only stops)."""
    _own_conversation(db, user, conversation_id)
    sessions.stop(db, conversation_id)
    return Response(status_code=204)


@session_router.get(
    "/{conversation_id}/screenshots/{call_id}", dependencies=[Depends(require_test_building)]
)
def get_screenshot(
    conversation_id: int,
    call_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FileResponse:
    """The screenshot an observation took, for the conversation's owner only."""
    _own_conversation(db, user, conversation_id)
    path = sessions.screenshot(conversation_id, call_id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="No screenshot")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "private"})


# --- runs of the workspace (`workspace_runs`) -------------------------------------------


@workspaces.post(
    "/{conversation_id}/{repo_id}/runs",
    response_model=RunResponse,
    summary="Run the assistant's workspace",
    dependencies=[
        Depends(require_test_building),
        Depends(require_effective_role(sessions.REPO_ROLE)),
    ],
)
def run_workspace(
    conversation_id: int,
    repo_id: int,
    body: WorkspaceRun,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExecutionRun:
    """Run test files of the assistant's workspace as an ordinary run on the
    background worker, under the target map's guard. 409, running nothing, when
    the workspace's diff is not the one named."""
    _own_conversation(db, user, conversation_id)
    with _refused():
        return workspace_runs.start_run(
            db, user, conversation_id, repo_id, body.path, body.diff_sha256
        )


@workspaces.post(
    "/{conversation_id}/{repo_id}/publish",
    summary="Publish the assistant's workspace as a pull request",
    dependencies=[Depends(require_effective_role(Role.EDITOR))],
)
def publish_workspace(
    conversation_id: int,
    repo_id: int,
    body: WorkspacePublish,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Commit the workspace's diff on its branch as the user, push the branch to the
    repository's remote and open a pull request (GitHub) or merge request (GitLab)
    against the working copy's branch; without a hosting token, a link to open one.
    The workspace stays. 409 when the diff is not the one named, there is no
    remote, or git refuses."""
    conv = _own_conversation(db, user, conversation_id)
    repo = db.get(Repository, repo_id)
    with _refused():
        return publish.publish(
            db, repo, conv.id, user, body.title, body.body, body.message, body.diff_sha256
        )
