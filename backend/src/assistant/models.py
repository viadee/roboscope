"""Stored conversations between a user and the assistant."""

from sqlalchemy import JSON, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base, TimestampMixin


class Conversation(Base, TimestampMixin):
    """One exchange between a user and the assistant, private to its owner."""

    __tablename__ = "assistant_conversations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    # Snapshot of the provider's name at the last turn, so the chat can name
    # where the words went even after the provider is renamed or removed.
    provider_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0)


class Message(Base, TimestampMixin):
    """One message of a conversation.

    `user` and `assistant` carry text; an assistant message may also carry the
    tool calls the model made, `[{"id", "name", "arguments"}]`. Each call's
    result is a `tool` message whose `tool_call_id` names the call.
    """

    __tablename__ = "assistant_messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("assistant_conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(20))  # user, assistant, tool
    content: Mapped[str] = mapped_column(Text, default="")
    tool_calls: Mapped[list | None] = mapped_column(JSON, nullable=True)
    tool_call_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
