"""The assistant's conversations: create, list, reopen, and post a message whose
answer streams back as server-sent events.

A turn runs inside the request (Starlette iterates the stream in its thread
pool), never on the single background worker. Conversations are private: any
other user, administrators included, gets 404.
"""

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from src.ai.router import _resolve_provider
from src.assistant.models import Conversation, Message
from src.assistant.providers import stream_reply
from src.assistant.schemas import (
    ConversationRename,
    ConversationResponse,
    ConversationSummary,
    MessageIn,
)
from src.auth.dependencies import get_current_user
from src.auth.models import User
from src.database import get_db
from src.governance.dependencies import require_feature

logger = logging.getLogger("roboscope.assistant")

FLAG = "assistant"
SYSTEM_PROMPT = (
    "You are the assistant of RoboScope, a web application for managing and running "
    "Robot Framework tests. Answer briefly and plainly."
)
# The interface locales; the assistant is told to answer in the user's.
LANGUAGES = {"en": "English", "de": "German", "fr": "French", "es": "Spanish", "zh": "Chinese"}


def _system_prompt(locale: str | None) -> str:
    language = LANGUAGES.get(locale or "")
    return f"{SYSTEM_PROMPT} Answer in {language}." if language else SYSTEM_PROMPT

router = APIRouter(dependencies=[Depends(require_feature(FLAG))])


def _own_conversation(db: Session, user: User, conversation_id: int) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


def _messages(db: Session, conversation_id: int) -> list[Message]:
    return list(
        db.scalars(
            select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)
        )
    )


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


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
            "messages": _messages(db, conv.id),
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


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Response:
    conv = _own_conversation(db, user, conversation_id)
    # Explicit: SQLite enforces ON DELETE CASCADE only with the foreign_keys pragma.
    db.execute(delete(Message).where(Message.conversation_id == conv.id))
    db.delete(conv)
    db.commit()
    return Response(status_code=204)


@router.post("/conversations/{conversation_id}/messages")
def post_message(
    conversation_id: int,
    body: MessageIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Store the user's message, then stream the answer.

    Events: `delta` `{text}` per piece of answer, then `done`
    `{message_id, tokens_used}` once the answer is stored, or `error` `{detail}`
    (the question stays stored, the partial answer does not).
    """
    conv = _own_conversation(db, user, conversation_id)
    provider = _resolve_provider(db, None)  # 400 when none is configured
    db.add(Message(conversation_id=conv.id, role="user", content=body.content))
    conv.title = conv.title or body.content[:200]
    conv.provider_name = provider.name
    conv.updated_at = func.now()
    db.commit()
    history = [{"role": m.role, "content": m.content} for m in _messages(db, conv.id)]
    system = _system_prompt(body.locale)

    def turn():
        text: list[str] = []
        tokens = 0
        try:
            for part in stream_reply(provider, system, history):
                if "text" in part:
                    text.append(part["text"])
                    yield _sse("delta", {"text": part["text"]})
                elif "usage" in part:
                    tokens += part["usage"]
        except (RuntimeError, ValueError) as e:
            yield _sse("error", {"detail": str(e)})
            return
        except Exception:
            logger.exception("Assistant turn failed in conversation %s", conv.id)
            yield _sse("error", {"detail": "The assistant failed to answer."})
            return
        answer = Message(conversation_id=conv.id, role="assistant", content="".join(text))
        db.add(answer)
        conv.tokens_used += tokens
        db.commit()
        yield _sse("done", {"message_id": answer.id, "tokens_used": conv.tokens_used})

    return StreamingResponse(
        turn(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
