"""Approval of changing actions (ADR-0007): enforced here, never by the model.

A changing action the model calls is stored as a `PendingAction` and does not
run (`propose`). It runs only through `decide`, called by the approval endpoint
for the conversation's owner, with that user's rights at that moment, built from
the values stored at proposal. The model has no tool and no parameter that
reaches `decide`: the assistant's own endpoints are outside the action catalog.

The outcome goes back into the conversation as a call of the action and its
result, so the model reads it as data when the conversation continues.
"""

import json
import logging

from fastapi import HTTPException, Request
from sqlalchemy import func, update
from sqlalchemy.orm import Session

from src.assistant import actions
from src.assistant.models import Conversation, Message, PendingAction
from src.assistant.tools import ToolContext
from src.audit.middleware import audit
from src.auth.models import User

logger = logging.getLogger("roboscope.assistant")

MAX_VALUES_CHARS = 4000  # what a person can read and judge before approving

WAITING = (
    "Not run yet: pending action #{id} waits for the user, who approves or declines it "
    "in the conversation. Do not call it again and do not try another way. End your answer here."
)
APPROVED = "The user approved pending action #{id}. The application answered: {result}"
DECLINED = (
    "The user declined pending action #{id}; it was not run. Stop this path: do not try it, "
    "or anything to the same effect, another way. Ask the user what they want instead."
)


def propose(ctx: ToolContext, name: str, values: dict) -> str:
    """Store a changing action as pending; the turn ends after this step."""
    if len(json.dumps(values)) > MAX_VALUES_CHARS:
        raise ValueError(f"the values are longer than {MAX_VALUES_CHARS} characters")
    pending = PendingAction(
        conversation_id=ctx.conversation.id,
        tool_call_id=ctx.call_id,
        action=name,
        values=values,
        classification=actions.CLASSIFICATION[name],
        state="pending",
    )
    ctx.db.add(pending)
    ctx.db.flush()  # committed with the step that proposed it
    ctx.proposed.append(pending)
    return WAITING.format(id=pending.id)


def decide(
    db: Session,
    request: Request,
    user: User,
    conv: Conversation,
    action_id: int,
    approve: bool,
) -> PendingAction:
    """Approve (execute) or decline one pending action of `conv`, once.

    The caller has checked that `user` owns `conv`. 404 for an action of another
    conversation; 409 when it is no longer pending, so approving twice executes
    once and nothing follows a decline.
    """
    pending = db.get(PendingAction, action_id)
    if pending is None or pending.conversation_id != conv.id:
        raise HTTPException(status_code=404, detail="Action not found")
    # Claimed atomically: of two concurrent decisions exactly one leaves pending.
    claimed = db.execute(
        update(PendingAction)
        .where(PendingAction.id == action_id, PendingAction.state == "pending")
        .values(state="approved" if approve else "declined")
    ).rowcount
    db.commit()
    db.refresh(pending)
    if not claimed:
        raise HTTPException(status_code=409, detail=f"The action is already {pending.state}.")

    if approve:
        ctx = ToolContext(db=db, user=user, conversation=conv)
        try:
            status, text = actions.execute(ctx, pending.action, pending.values)
        except Exception as e:  # never left "approved": that state cannot be decided again
            logger.warning("Approved action %s failed to execute: %s", pending.id, e)
            status, text = None, f"Error: {e}"
        pending.status_code = status
        pending.outcome = text = ctx.mask(text)  # stored, shown and sent masked (#96)
        pending.state = "executed" if status is not None and status < 400 else "failed"
        result = APPROVED.format(id=pending.id, result=text)
    else:
        result = DECLINED.format(id=pending.id)
    if pending.state != "executed":
        # A refused or declined change: the audit middleware skips error
        # responses and does not know a declined action, so it is written here.
        # An executed one is audited by the middleware, with the conversation.
        audit(
            db,
            user,
            request,
            action="declined" if pending.state == "declined" else "blocked",
            resource_type="assistant_action",
            resource_id=pending.id,
            detail={
                "conversation_id": conv.id,
                "action": pending.action,
                "values": pending.values,
                "status": pending.status_code,
            },
        )
    call_id = f"action-{pending.id}"
    db.add_all(
        [
            Message(
                conversation_id=conv.id,
                role="assistant",
                content="",
                tool_calls=[
                    {
                        "id": call_id,
                        "name": "call_action",
                        "arguments": {"name": pending.action, "params": pending.values},
                    }
                ],
            ),
            Message(conversation_id=conv.id, role="tool", tool_call_id=call_id, content=result),
        ]
    )
    conv.updated_at = func.now()
    db.commit()
    db.refresh(pending)
    return pending
