"""Approval of changing actions and plans (ADR-0007): enforced here, never by the model.

A changing action the model calls is stored as a `PendingAction` and does not
run (`propose`); several in an order are stored as a plan (`propose_plan`). They
run only through `approve` / `approve_plan`, called by the approval endpoints
for the conversation's owner, with that user's rights at that moment, built from
the values stored here (which only the user can edit, `edit`). The model has no
tool and no parameter that reaches these functions: the assistant's own
endpoints are outside the action catalog.

A plan's steps run in order. Approving the plan accepts its changing steps; an
irreversible step is accepted only by approving it on its own. A step whose
turn comes runs when it is accepted and waits otherwise. A failed or declined
step ends the plan: the steps left are skipped.

The outcome goes back into the conversation as a call of the action and its
result, so the model reads it as data when the conversation continues.
"""

import json
import logging
import re

from fastapi import HTTPException, Request
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from src.assistant import actions, autonomous, operations
from src.assistant.models import Conversation, Message, PendingAction
from src.assistant.schemas import digest
from src.assistant.tools import TOOLS, Tool, ToolContext
from src.audit.middleware import audit
from src.audit.service import log_audit
from src.auth.models import User

logger = logging.getLogger("roboscope.assistant")

MAX_VALUES_CHARS = 4000  # what a person can read and judge before approving
MAX_STEPS = 10

WAITING = (
    "Not run yet: pending action #{id} waits for the user, who approves or declines it "
    "in the conversation. Do not call it again and do not try another way. End your answer here."
)
PLAN_WAITING = (
    "Not run yet: plan #{id} with steps {steps} waits for the user, who approves it, or single "
    "steps, or declines. Do not propose it again and do not try another way. End your answer here."
)
APPROVED = "The user approved pending action #{id}. The application answered: {result}"
AUTOMATIC = (
    "Run as action #{id} without asking the user: autonomous building is on in this "
    "conversation. The application answered: {result}"
)
DECLINED = (
    "The user declined pending action #{id}; it was not run. Stop this path: do not try it, "
    "or anything to the same effect, another way. Ask the user what they want instead."
)
SKIPPED = (
    "Not run: pending action #{id} is step {step} of plan #{plan}, which ended because {why}. "
    "Do not try it another way; tell the user where the plan stands."
)
UNKNOWN = (
    "Result unknown: the server stopped while this action ran. Check in the application "
    "whether it took effect before trying again."
)

# A value that takes an earlier step's outcome: {"from_step": 1, "field": "id"}.
_REF_KEYS = {"from_step", "field"}
_FIELD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")


def references(values: dict, step: int | None) -> set[str]:
    """The names of `values` that take an earlier step's outcome, each checked
    to point to a step before `step` of the same plan (`None`: not a plan)."""
    refs = set()
    for name, value in values.items():
        if not (isinstance(value, dict) and "from_step" in value):
            continue
        if step is None:
            raise ValueError(f"'{name}' takes a step's outcome: only a step of a plan can")
        n, field = value.get("from_step"), value.get("field")
        if set(value) != _REF_KEYS or not isinstance(field, str) or not _FIELD.fullmatch(field):
            raise ValueError(
                f"'{name}': a reference is {{\"from_step\": <number of an earlier step>, "
                '"field": <a top-level name in its result, e.g. "id">}'
            )
        if type(n) is not int or not 1 <= n < step:
            raise ValueError(f"'{name}' may refer only to an earlier step of this plan")
        refs.add(name)
    return refs


def check_kinds(steps: list[tuple[str, dict]]) -> None:
    """A reference takes only the `id` of the object an earlier step answers
    with, for a parameter that names an object of that same kind, both read off
    the API schema (`actions.returns`, `actions.names_kind`): a repository's id
    from a step that adds a repository, never an environment's id."""
    for i, (_, values) in enumerate(steps, 1):
        for param in references(values, i):
            n, field = values[param]["from_step"], values[param]["field"]
            source = steps[n - 1][0]
            gives, wants = actions.returns(source), actions.names_kind(param)
            if field != "id" or wants is None or gives != wants:
                raise ValueError(
                    f"step {i}: '{param}' takes only the id of {wants or 'no object'} from an "
                    f"earlier step that answers with one; step {n} ({source}) answers with "
                    f"{gives or 'no object'}"
                )


def resolved(db: Session, pending: PendingAction) -> dict:
    """The values of a plan step's references whose earlier step has run, as
    they will be taken: shown on the card in place of the pointer."""
    refs = references(pending.values, pending.step) if pending.step else set()
    if not refs:
        return {}
    steps, out = _steps(db, pending.plan_id), {}
    for name in refs:
        ref = pending.values[name]
        source = steps[ref["from_step"] - 1]
        value = (source.result_fields or {}).get(ref["field"])
        if source.state == "executed" and value is not None:
            out[name] = value
    return out


def check(name: str, values: dict, step: int | None = None) -> None:
    """Values the action accepts, before they are stored: from the model or the user."""
    if len(json.dumps(values)) > MAX_VALUES_CHARS:
        raise ValueError(f"the values are longer than {MAX_VALUES_CHARS} characters")
    actions._prepare(actions._action(name), values, references(values, step))


def _pending(ctx: ToolContext, name: str, values: dict, **fields) -> PendingAction:
    pending = PendingAction(
        conversation_id=ctx.conversation.id,
        tool_call_id=ctx.call_id,
        action=name,
        values=values,
        classification=actions.classify(name, values),
        **{"state": "pending", **fields},
    )
    ctx.db.add(pending)
    return pending


def _attended(ctx: ToolContext, name: str) -> None:
    """Nothing becomes pending in an unattended repair (ADR-0008): nobody is there
    to approve it, and an approval given later by habit would be a hole."""
    if ctx.envelope is not None:
        raise ValueError(
            f"{name} is refused: in an unattended repair only reading actions run, and "
            "nothing that changes anything can be proposed."
        )


def propose(ctx: ToolContext, name: str, values: dict) -> str:
    """Store a changing action as pending; the turn ends after this step."""
    _attended(ctx, name)
    check(name, values)
    autonomous.hold(ctx, name, values)
    auto, why = autonomous.decide(ctx, name, values)
    if auto:
        return _automatic(ctx, [_pending(ctx, name, values, state="approved", automatic=True)])
    pending = _pending(ctx, name, values, outcome=why)  # why it asks after all, on its card
    ctx.db.flush()  # committed with the step that proposed it
    ctx.proposed.append(pending)
    return f"{why} {WAITING.format(id=pending.id)}" if why else WAITING.format(id=pending.id)


def _automatic(ctx: ToolContext, rows: list[PendingAction]) -> str:
    """Run actions without the user's click (autonomous building, ADR-0010): as
    the conversation's owner, through the same `_execute` an approval uses, so
    every check of the action holds. Stored like approved ones, marked
    automatic, and audited as approved by the owner, automatically. A plan's
    steps run in order (`_run`); a step after one that started a long operation
    waits for it, as in an approved plan. Returns the outcomes for the model."""
    db, user, conv = ctx.db, ctx.user, ctx.conversation
    db.flush()
    for row in rows:
        log_audit(
            db,
            user_id=user.id,
            username=user.username,
            action="approved",
            resource_type="assistant_action",
            resource_id=row.id,
            detail={
                "conversation_id": conv.id,
                "action": row.action,
                "values": row.values,
                "automatic": True,
            },
        )
    ctx.automatic.extend(rows)
    # Before the action is sent: it runs in a request of its own, whose writes
    # would wait for this session's open write (SQLite locks the whole file).
    db.commit()
    if rows[0].plan_id is None:
        done = [_execute(db, user, conv, rows[0], [])]
    else:
        done = _run(db, user, conv, rows)
    _audit_refused(db, None, user, conv, [p for p, _, _ in done])
    db.commit()
    return "\n".join(text for _, _, text in done)


def propose_plan(args: dict, ctx: ToolContext) -> str:
    """Store the steps as one plan, or none of them; the turn ends after this step."""
    _attended(ctx, "a plan")
    steps = args.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise ValueError(f"steps must be a list of 1 to {MAX_STEPS} steps")
    checked = []
    for i, s in enumerate(steps, 1):
        name = str(s.get("name", "")).strip() if isinstance(s, dict) else ""
        values = (s.get("params") or {}) if isinstance(s, dict) else None
        if name not in actions.PROPOSABLE:
            raise ValueError(
                f"step {i}: '{name}' cannot be a step of a plan. A plan holds changing actions "
                "that describe_action lists as changing; reading ones run at once with call_action."
            )
        if not isinstance(values, dict):
            raise ValueError(f"step {i}: params must be an object of parameter names and values")
        try:
            actions.gate(ctx, name, audit=True)
            check(name, values, i)
            autonomous.hold(ctx, name, values)
        except ValueError as e:
            raise ValueError(f"step {i}: {e}") from e
        checked.append((name, values))
    check_kinds(checked)
    # Every step inside the allow-list: the plan runs without the click; one
    # outside, and the whole plan is proposed as always.
    auto = all(autonomous.decide(ctx, name, values) == (True, None) for name, values in checked)
    fields = {"state": "accepted", "automatic": True} if auto else {}
    rows = [
        _pending(ctx, name, values, step=i, **fields) for i, (name, values) in enumerate(checked, 1)
    ]
    ctx.db.flush()
    for row in rows:
        row.plan_id = rows[0].id
    if auto:
        return _automatic(ctx, rows)
    ctx.db.flush()  # committed with the step that proposed it
    ctx.proposed.extend(rows)
    listed = ", ".join(f"{r.step}. #{r.id} {r.action}" for r in rows)
    return PLAN_WAITING.format(id=rows[0].id, steps=listed)


TOOLS["propose_plan"] = Tool(
    name="propose_plan",
    description=(
        "Propose a plan: changing actions that run in this order once the user approves "
        "them. Use it when a wish needs more than one changing action; nothing runs before "
        "the user agrees, and an irreversible step is approved on its own. A later step can "
        'take the id of what an earlier step creates: {"from_step": 1, "field": "id"} as '
        "the value of a parameter that names that kind of object (a repository's id for "
        "repo_id or repository_id, an environment's for env_id or environment_id)."
    ),
    parameters={
        "type": "object",
        "properties": {
            "steps": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "The action, e.g. 'POST /repos'"},
                        "params": {"type": "object", "description": "As describe_action lists"},
                    },
                    "required": ["name"],
                },
            }
        },
        "required": ["steps"],
    },
    run=propose_plan,
)


# --- deciding ---------------------------------------------------------------------


def _get(db: Session, conv: Conversation, action_id: int) -> PendingAction:
    pending = db.get(PendingAction, action_id)
    if pending is None or pending.conversation_id != conv.id:
        raise HTTPException(status_code=404, detail="Action not found")
    return pending


def _steps(db: Session, plan_id: int) -> list[PendingAction]:
    return list(
        db.scalars(
            select(PendingAction)
            .where(PendingAction.plan_id == plan_id)
            .order_by(PendingAction.step)
        )
    )


def _claim(db: Session, where, to: str) -> int:
    """Move the matching actions to state `to` atomically: of two concurrent
    decisions exactly one moves an action."""
    n = db.execute(update(PendingAction).where(*where).values(state=to)).rowcount
    db.commit()
    return n


def _already(db: Session, pending: PendingAction) -> HTTPException:
    db.refresh(pending)
    return HTTPException(status_code=409, detail=f"The action is already {pending.state}.")


def _unchanged(actions_: list[PendingAction], seen: dict[str, str]) -> None:
    """409 when the values of an action being approved differ from the ones the
    user saw (`seen`: digests by action id; a missing one differs). Edits and
    approvals both hold the conversation's lease, so nothing changes after this."""
    if any(seen.get(str(a.id)) != digest(a.values) for a in actions_):
        raise HTTPException(
            status_code=409,
            detail="The values were changed since they were shown (in another tab?). "
            "Look at them again before approving.",
        )


def approve(
    db: Session,
    request: Request,
    user: User,
    conv: Conversation,
    action_id: int,
    seen: dict[str, str],
) -> tuple[list[PendingAction], bool]:
    """Approve one pending action: a single one runs now; a step of a plan is
    accepted and the plan runs as far as it can. Returns the actions to show and
    whether anything ran (the conversation then continues)."""
    pending = _get(db, conv, action_id)
    _unchanged([pending], seen)
    if pending.state == "pending" and pending.classification == actions.IRREVERSIBLE:
        # Its own approval names exactly its target: not before every value it
        # takes from an earlier step is known, and shown (`resolved`).
        unknown = references(pending.values, pending.step) - set(resolved(db, pending))
        if unknown:
            n = min(pending.values[p]["from_step"] for p in unknown)
            raise HTTPException(
                status_code=409,
                detail=f"This irreversible step takes its target from step {n}: approve it "
                f"once step {n} has run and its value is shown here.",
            )
    to = "accepted" if pending.plan_id else "approved"
    if not _claim(db, [PendingAction.id == action_id, PendingAction.state == "pending"], to):
        raise _already(db, pending)
    db.refresh(pending)
    if pending.plan_id is None:
        _record(db, request, user, conv, [_execute(db, user, conv, pending, [])])
        return [pending], True
    return _advance(db, request, user, conv, pending.plan_id, {pending.id})


def approve_plan(
    db: Session,
    request: Request,
    user: User,
    conv: Conversation,
    plan_id: int,
    seen: dict[str, str],
) -> tuple[list[PendingAction], bool]:
    """Accept every pending changing step of the plan, then run it as far as it
    can. An irreversible step stays pending: only approving it on its own runs it."""
    steps = _steps(db, plan_id)
    if not steps or steps[0].conversation_id != conv.id:
        raise HTTPException(status_code=404, detail="Plan not found")
    ids = {s.id for s in steps if s.state == "pending" and s.classification != actions.IRREVERSIBLE}
    _unchanged([s for s in steps if s.id in ids], seen)
    where = [PendingAction.id.in_(ids), PendingAction.state == "pending"]
    if not ids or not _claim(db, where, "accepted"):
        raise HTTPException(
            status_code=409,
            detail="The plan has no step left to approve as a whole; an irreversible step is "
            "approved on its own.",
        )
    return _advance(db, request, user, conv, plan_id, ids)


def approve_all(
    db: Session, request: Request, user: User, conv: Conversation, seen: dict[str, str]
) -> tuple[list[PendingAction], bool]:
    """Approve everything the user sees waiting, with one click (ADR-0011), in the order it
    was proposed. The irreversible ones too: the click names them. Left waiting is only an
    irreversible step whose target is not known, and shown, yet."""
    waiting = db.scalars(
        select(PendingAction)
        .where(PendingAction.conversation_id == conv.id, PendingAction.state == "pending")
        .order_by(PendingAction.id)
    ).all()
    chosen = [
        p
        for p in waiting
        if p.classification != actions.IRREVERSIBLE
        or not references(p.values, p.step) - set(resolved(db, p))
    ]
    if not chosen:
        raise HTTPException(status_code=409, detail="Nothing waits for an approval.")
    _unchanged(chosen, seen)
    shown, ran = [], False
    plans: dict[int, set[int]] = {}
    for p in chosen:
        if p.plan_id:
            plans.setdefault(p.plan_id, set()).add(p.id)
    for p in chosen:
        if p.plan_id is None:
            if _claim(db, [PendingAction.id == p.id, PendingAction.state == "pending"], "approved"):
                db.refresh(p)
                _record(db, request, user, conv, [_execute(db, user, conv, p, [])])
                shown, ran = [*shown, p], True
        elif ids := plans.pop(p.plan_id, None):
            _claim(db, [PendingAction.id.in_(ids), PendingAction.state == "pending"], "accepted")
            steps, went = _advance(db, request, user, conv, p.plan_id, ids)
            shown, ran = [*shown, *steps], ran or went
    return shown, ran


def decline(
    db: Session, request: Request, user: User, conv: Conversation, action_id: int
) -> PendingAction:
    """Decline a pending action, or a step not yet run: its plan ends with it."""
    pending = _get(db, conv, action_id)
    where = [PendingAction.id == action_id, PendingAction.state.in_(("pending", "accepted"))]
    if not _claim(db, where, "declined"):
        raise _already(db, pending)
    db.refresh(pending)
    done = [(pending, pending.values, DECLINED.format(id=pending.id))]
    if pending.plan_id:
        done += _skip(db, _steps(db, pending.plan_id), f"step {pending.step} was declined")
    _record(db, request, user, conv, done)
    return pending


def edit(
    db: Session, request: Request, user: User, conv: Conversation, action_id: int, values: dict
) -> PendingAction:
    """Replace a pending action's values with the user's. It stays pending: what
    runs at approval is what is stored, and shown, then."""
    pending = _get(db, conv, action_id)
    try:
        check(pending.action, values, pending.step)
        if pending.plan_id:
            plan = _steps(db, pending.plan_id)
            check_kinds([(s.action, values if s.id == pending.id else s.values) for s in plan])
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    before = pending.values
    n = db.execute(
        update(PendingAction)
        .where(PendingAction.id == action_id, PendingAction.state == "pending")
        .values(values=values, classification=actions.classify(pending.action, values))
    ).rowcount
    if not n:
        db.rollback()
        raise _already(db, pending)
    audit(
        db,
        user,
        request,
        action="update",
        resource_type="assistant_action",
        resource_id=pending.id,
        detail={
            "conversation_id": conv.id,
            "action": pending.action,
            "values": values,
            "before": before,
        },
    )
    conv.updated_at = func.now()
    db.commit()
    db.refresh(pending)
    return pending


def _advance(
    db: Session, request: Request, user: User, conv: Conversation, plan_id: int, approved: set
) -> tuple[list[PendingAction], bool]:
    """Run the plan's accepted steps in order, until a step waits or one fails.

    `approved`: the steps this request approved. One left waiting is audited
    as approved here; one that ran is audited by the middleware as what it
    did, or, refused, by `_record`."""
    steps = _steps(db, plan_id)
    done = _run(db, user, conv, steps)
    for s in steps:
        if s.id in approved and s.state == "accepted":
            audit(
                db,
                user,
                request,
                action="approved",
                resource_type="assistant_action",
                resource_id=s.id,
                detail={"conversation_id": conv.id, "action": s.action, "values": s.values},
            )
    _record(db, request, user, conv, done)
    db.commit()
    return steps, bool(done)


def _run(db: Session, user: User, conv: Conversation, steps: list[PendingAction]) -> list[tuple]:
    """Run the plan's accepted steps in order, until a step waits or one fails."""
    done = []
    for s in steps:
        if s.state == "executed":
            continue
        if s.state == "accepted" and s.automatic and (why := _asks_now(db, user, conv, s)):
            done.append((s, s.values, f"{why} {WAITING.format(id=s.id)}"))
            break
        if s.state != "accepted" or not _claim(
            db, [PendingAction.id == s.id, PendingAction.state == "accepted"], "approved"
        ):
            break  # waits for the user, or the plan has ended
        db.refresh(s)
        done.append(_execute(db, user, conv, s, steps))
        if s.state == "failed":
            done += _skip(db, steps, f"step {s.step} failed")
            break
        if s.state == "running":
            break  # the next step waits for the operation this one started
    return done


OFF_NOW = (
    "Not run automatically: autonomous building no longer allows it. Approve it yourself "
    "if it is right."
)


def _asks_now(db: Session, user: User, conv: Conversation, step: PendingAction) -> str | None:
    """An automatic plan step whose turn comes after the operation of an earlier
    one ended: decided again now (the switch, the flags, the role, the change
    check of the workspace as it is now). Refused, it goes back to the user as
    pending, with the reason; returns that reason."""
    ctx = ToolContext(db=db, user=user, conversation=conv)
    auto, why = autonomous.decide(ctx, step.action, step.values)
    if auto:
        return None
    if _claim(db, [PendingAction.id == step.id, PendingAction.state == "accepted"], "pending"):
        db.refresh(step)
        step.automatic, step.outcome = False, why or OFF_NOW
        db.commit()
    return step.outcome


def _resolve(pending: PendingAction, steps: list[PendingAction]) -> dict:
    """The stored values with each reference replaced by the earlier step's
    outcome, then checked like any value: a resolved value reaches only the
    parameter it names, as a single value of that parameter's type. It comes
    from the earlier response's single values that are no secret
    (`result_fields`), never from the masked, possibly cut outcome text."""
    values = dict(pending.values)
    for name in references(values, pending.step):
        ref = values[name]
        source = steps[ref["from_step"] - 1]
        value = (source.result_fields or {}).get(ref["field"])
        if source.state != "executed" or value is None:
            raise ValueError(
                f"'{name}': the result of step {ref['from_step']} has no single value "
                f"'{ref['field']}'"
            )
        values[name] = value
    actions._prepare(actions._action(pending.action), values)
    return values


def _execute(
    db: Session, user: User, conv: Conversation, pending: PendingAction, steps: list
) -> tuple[PendingAction, dict, str]:
    """Run one claimed (`approved`) action as `user`: executed or failed, never
    left approved, since that state cannot be decided again."""
    ctx = ToolContext(db=db, user=user, conversation=conv)
    values, fields = pending.values, {}
    sent = operations.Sent()  # the tasks this action dispatches, bound to it
    operations.track(sent)
    token = operations.origin.set(sent)
    try:
        values = _resolve(pending, steps)
        status, text = actions.execute(ctx, pending.action, values, fields)
    except Exception as e:
        logger.warning("Approved action %s failed to execute: %s", pending.id, e)
        status, text = None, f"Error: {e}"
    finally:
        operations.origin.reset(token)
    pending.status_code = status
    pending.outcome = text = ctx.mask(text)  # stored, shown and sent masked (#96)
    pending.result_fields = fields or None
    pending.state = "executed" if status is not None and status < 400 else "failed"
    result = (AUTOMATIC if pending.automatic else APPROVED).format(id=pending.id, result=text)
    if pending.state == "executed" and sent.started:
        # Named by the last task it dispatched (the worker runs them in order);
        # it waits for all of them (`operations.ended`).
        key = sent.started[-1]
        pending.state, pending.operation = "running", key
        result += operations.STARTED.format(what=operations.what(key))
    db.commit()
    operations.wait(pending, sent)
    return pending, values, result


def _skip(db: Session, steps: list[PendingAction], why: str) -> list[tuple]:
    """End the plan: every step not run yet is skipped."""
    out = []
    for s in steps:
        if _claim(
            db,
            [PendingAction.id == s.id, PendingAction.state.in_(("pending", "accepted"))],
            "skipped",
        ):
            db.refresh(s)
            s.outcome = f"Not run: {why}."
            out.append((s, s.values, SKIPPED.format(id=s.id, step=s.step, plan=s.plan_id, why=why)))
    db.commit()
    return out


def recover(db: Session, conv: Conversation) -> None:
    """An action left `approved` (executing) is one the server stopped while it
    ran: it becomes failed with an unknown result and is never run again. Call
    only while no turn or execution runs in the conversation."""
    stuck = db.scalars(
        select(PendingAction).where(
            PendingAction.conversation_id == conv.id, PendingAction.state == "approved"
        )
    ).all()
    done = []
    for p in stuck:
        p.state, p.outcome = "failed", UNKNOWN
        done.append((p, p.values, f"Pending action #{p.id}: {UNKNOWN}"))
        log_audit(  # no request: found later, on behalf of the user who approved it
            db,
            user_id=conv.owner_id,
            action="failed",
            resource_type="assistant_action",
            resource_id=p.id,
            detail={"conversation_id": conv.id, "action": p.action, "outcome": UNKNOWN},
        )
        if p.plan_id:
            db.commit()
            done += _skip(db, _steps(db, p.plan_id), f"the result of step {p.step} is unknown")
    if done:
        _record(db, None, None, conv, done)


def _record(
    db: Session,
    request: Request | None,
    user: User | None,
    conv: Conversation,
    done: list[tuple[PendingAction, dict, str]],
    suffix: str = "",
) -> None:
    """Append what became of the actions to the conversation, as calls of them
    with their results, and audit the user's refused or declined ones.
    `suffix` keeps the call ids unique when an action is recorded again (the
    end of the operation it started)."""
    if not done:
        return
    _audit_refused(db, request, user, conv, [p for p, _, _ in done])
    calls = [
        {
            "id": f"action-{p.id}{suffix}",
            "name": "call_action",
            "arguments": {"name": p.action, "params": values},
        }
        for p, values, _ in done
    ]
    db.add(Message(conversation_id=conv.id, role="assistant", content="", tool_calls=calls))
    db.add_all(
        Message(
            conversation_id=conv.id,
            role="tool",
            tool_call_id=f"action-{p.id}{suffix}",
            content=text,
        )
        for p, _, text in done
    )
    conv.updated_at = func.now()
    db.commit()


def _audit_refused(
    db: Session,
    request: Request | None,
    user: User | None,
    conv: Conversation,
    done: list[PendingAction],
) -> None:
    """A refused or declined change: the audit middleware skips error responses
    and the assistant's own decision endpoints, and does not know a declined
    action, so the one entry is written here. An executed one is audited by the
    middleware, with the conversation."""
    for pending in done:
        if user is not None and pending.state in ("failed", "declined"):
            log_audit(  # without a request: a plan step run when an operation ended
                db,
                user_id=user.id,
                username=user.username,
                ip_address=request.client.host if request and request.client else None,
                action="declined" if pending.state == "declined" else "blocked",
                resource_type="assistant_action",
                resource_id=pending.id,
                detail={
                    "conversation_id": conv.id,
                    "action": pending.action,
                    "values": pending.values,
                    "status": pending.status_code,
                    "outcome": (pending.outcome or "")[:500],
                },
            )
