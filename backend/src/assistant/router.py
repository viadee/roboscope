"""The assistant's conversations: create, list, reopen, and post a message whose
answer streams back as server-sent events.

A turn runs inside the request (Starlette iterates the stream in its thread
pool), never on the single background worker. Conversations are private: any
other user, administrators included, gets 404.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.ai.router import _resolve_provider
from src.assistant.loop import messages_of, run_turn, sse, stop_requested
from src.assistant.models import Conversation, Message
from src.assistant.schemas import ConversationResponse, ConversationSummary, MessageIn
from src.assistant.tools import ToolContext
from src.auth.dependencies import get_current_user
from src.auth.models import User
from src.database import get_db
from src.governance.dependencies import require_feature

logger = logging.getLogger("roboscope.assistant")

FLAG = "assistant"

router = APIRouter(dependencies=[Depends(require_feature(FLAG))])


def _own_conversation(db: Session, user: User, conversation_id: int) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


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
    return ConversationResponse.model_validate(
        {
            **ConversationSummary.model_validate(conv).model_dump(),
            "messages": messages_of(db, conv.id),
        }
    )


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
    provider = _resolve_provider(db, None)  # 400 when none is configured
    if not provider.supports_tools:
        raise HTTPException(
            status_code=400,
            detail=f"The provider '{provider.name}' cannot call tools, so it cannot drive "
            "the assistant. Choose a model with tool calling in the AI provider settings.",
        )
    db.add(Message(conversation_id=conv.id, role="user", content=body.content))
    conv.title = conv.title or body.content[:200]
    conv.provider_name = provider.name
    conv.updated_at = func.now()
    db.commit()
    stop_requested.discard(conv.id)
    ctx = ToolContext(db=db, user=user, conversation=conv)

    def turn():
        try:
            yield from run_turn(db, conv, provider, ctx)
        except (RuntimeError, ValueError) as e:
            db.rollback()
            yield sse("error", {"detail": str(e)})
        except Exception:
            db.rollback()
            logger.exception("Assistant turn failed in conversation %s", conv.id)
            yield sse("error", {"detail": "The assistant failed to answer."})
        finally:
            stop_requested.discard(conv.id)

    return StreamingResponse(
        turn(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@router.post("/conversations/{conversation_id}/stop", status_code=204)
def stop_answer(
    conversation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> None:
    """Stop the running answer at its next piece, or before its next tool call."""
    _own_conversation(db, user, conversation_id)
    stop_requested.add(conversation_id)
