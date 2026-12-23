"""Stored conversations between a user and the assistant."""

from datetime import date

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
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
    # True once any step's tokens were estimated because the provider reported none.
    tokens_estimated: Mapped[bool] = mapped_column(Boolean, default=False)
    # The interface language of the last message or approval: a turn continued
    # without a request (`operations`) answers in it.
    locale: Mapped[str | None] = mapped_column(String(10), nullable=True)
    # The lease (`lease`): who runs a turn or an execution in it now, and when
    # that holder last showed progress; and the user's request to stop it.
    lease_holder: Mapped[str | None] = mapped_column(String(40), nullable=True)
    lease_renewed_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_requested: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=False)
    # An unattended repair (#119, `repair`): the failed run it repairs. Set only
    # by the repair's trigger; the owner is the user who switched repair on.
    repair_run_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    # Autonomous building (ADR-0010, `autonomous`): set only by the owner through
    # its endpoint, outside the action catalog; off for every new conversation.
    autonomous: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=False)
    # And, with it, that a proven change goes into the project without a click (ADR-0011).
    auto_accept: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=False)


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


class PendingAction(Base, TimestampMixin):
    """A changing action the model proposed, waiting for its user (ADR-0007).

    It executes only through the approval endpoint, as the conversation's owner,
    built from `values` as stored here: never from anything the model sends later.
    State: pending, then approved (claimed, executing), then executed or failed;
    or pending, then declined. A step of a plan goes pending, accepted (the
    user approved it, it waits for the steps before it), approved, executed or
    failed; a step left when its plan stopped (a step failed or was declined)
    becomes skipped. `outcome` is the application's answer.

    An executed action that started a long operation (a run, an environment
    build, a repository clone or sync: `operations`) is `running` until that
    operation ends, then executed or failed; a plan waits for it. `operation`
    names it, e.g. "run:12".

    A plan is the steps sharing `plan_id` (the id of its first step), in the
    order of `step` (1, 2, ...): rows of this table, so whatever deletes a
    conversation's actions deletes its plans.
    """

    __tablename__ = "assistant_actions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("assistant_conversations.id", ondelete="CASCADE"), index=True
    )
    tool_call_id: Mapped[str] = mapped_column(String(100))  # the call that proposed it
    action: Mapped[str] = mapped_column(String(200))  # "POST /runs"
    values: Mapped[dict] = mapped_column(JSON)  # parameters by name: path, query, body
    classification: Mapped[str] = mapped_column(String(20))
    state: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)
    plan_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # The response's top-level single values that are no secret, for later
    # steps' references (`actions.execute`); `outcome` is masked and may be cut.
    result_fields: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    operation: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    # Approved automatically as the conversation's owner (autonomous building,
    # ADR-0010), not by a click.
    automatic: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=False)


class UsageDay(Base):
    """Tokens one user's conversations used on one UTC day. Holds no content and
    outlives deleted conversations, so deleting one does not refill the budget."""

    __tablename__ = "assistant_usage_days"
    __table_args__ = (UniqueConstraint("user_id", "day"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    day: Mapped[date] = mapped_column(Date)
    tokens: Mapped[int] = mapped_column(Integer, default=0)
    estimated: Mapped[bool] = mapped_column(Boolean, default=False)


class AssistantSession(Base, TimestampMixin):
    """A Session (GLOSSARY) of a conversation on the server (#113, `sessions`): at
    most one per conversation. Stored so that the next start of the application
    ends what the previous process left running.

    `engine` is the module that runs it (`roboscope.engine`, or a stand-in in the
    tests); `handle` is what that engine returned, `{"pid", "port", "session_id"}`
    for rf-mcp. `used_at` (seconds since the epoch) is renewed by every step and
    observation; a session unused for the idle time ends.
    """

    __tablename__ = "assistant_sessions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("assistant_conversations.id", ondelete="CASCADE"), unique=True
    )
    repo_id: Mapped[int] = mapped_column(Integer)
    environment_id: Mapped[int] = mapped_column(Integer)
    target: Mapped[str] = mapped_column(String(200))
    engine: Mapped[str] = mapped_column(String(200))
    handle: Mapped[dict] = mapped_column(JSON)
    used_at: Mapped[float] = mapped_column(Float)
