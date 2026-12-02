"""The conversation lease and the stop request (#105), stored in the
conversation's row: one turn or execution at a time per conversation.

The holder is a random token; `lease_renewed_at` is renewed while its turn
makes progress (each piece of the model's answer, `stopped`). A lease not
renewed for `LEASE_SECONDS` is free: a holder that died, or hangs, gives its
conversation back without a restart, and stops at its next step if it ever
goes on (its lease is lost). The fixed time is longer than the provider's read
timeout (120 s), the longest silence of a streaming answer.
ponytail: renewed only while the model answers; one tool call or approved
execution that takes longer than the fixed time loses the lease (long work goes
to the task worker, so none should). Renew between steps if one ever does.

Each call uses a session of its own, committed at once, so other requests see
it whichever session they use. The application is one process (README); the
lease needs no in-process state of its own.
"""

import time
import uuid

from sqlalchemy import or_, select, update

from src.assistant.models import Conversation
from src.database import SessionLocal

LEASE_SECONDS = 180
RENEW_SECONDS = 15  # at most one write per this time while a turn runs
clock = time.time  # wall clock: seconds since the epoch, comparable across processes


def _set(conversation_id: int, *where, **values) -> bool:
    """Update the conversation's row where `where` holds; whether it did.
    `updated_at` stays: the lease is no activity of the conversation."""
    with SessionLocal() as db:
        done = db.execute(
            update(Conversation)
            .where(Conversation.id == conversation_id, *where)
            .values(**values, updated_at=Conversation.updated_at)
        ).rowcount
        db.commit()
    return done == 1


def _free_now():
    return or_(
        Conversation.lease_holder.is_(None),
        Conversation.lease_renewed_at < clock() - LEASE_SECONDS,
    )


def take(conversation_id: int) -> str | None:
    """The conversation's lease, or None while another holder has it."""
    token = uuid.uuid4().hex
    taken = _set(conversation_id, _free_now(), lease_holder=token, lease_renewed_at=clock())
    return token if taken else None


def free(conversation_id: int, token: str) -> bool:
    """Release the lease if `token` still holds it; whether it did."""
    return _set(
        conversation_id,
        Conversation.lease_holder == token,
        lease_holder=None,
        lease_renewed_at=None,
    )


def held(conversation_id: int) -> bool:
    with SessionLocal() as db:
        where = [Conversation.id == conversation_id, ~_free_now()]
        return db.scalar(select(Conversation.id).where(*where)) is not None


def stopped(conversation_id: int, token: str, renew: bool = False) -> bool:
    """Whether the turn holding `token` must stop: the user asked, or its lease
    ran out and may be another's. `renew`: also renew the lease when due; only
    where the caller's own session holds no uncommitted write (SQLite allows
    one writer)."""
    with SessionLocal() as db:
        row = db.execute(
            select(
                Conversation.lease_holder,
                Conversation.lease_renewed_at,
                Conversation.stop_requested,
            ).where(Conversation.id == conversation_id)
        ).first()
    if row is None or row.lease_holder != token or row.stop_requested:
        return True
    now = clock()
    if now - row.lease_renewed_at >= LEASE_SECONDS:
        return True  # free for anyone already
    if renew and now - row.lease_renewed_at >= RENEW_SECONDS:
        return not _set(conversation_id, Conversation.lease_holder == token, lease_renewed_at=now)
    return False


def request_stop(conversation_id: int) -> None:
    """Ask the running turn to stop at its next step."""
    _set(conversation_id, stop_requested=True)


def clear_stop(conversation_id: int, token: str) -> None:
    """Clear the stop request, as the holder of `token` only: a turn that lost
    its lease leaves its successor's alone."""
    _set(conversation_id, Conversation.lease_holder == token, stop_requested=False)
