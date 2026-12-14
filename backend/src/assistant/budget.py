"""Token usage and budgets of the assistant (#95).

Usage is counted per model call, on the conversation and on the owner's
`UsageDay` for the current UTC day (the server stores naive UTC, so the day
budget resets at 00:00 UTC). Budgets are settings; 0 means no limit.
"""

import json
import math
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from src.assistant.models import Conversation, UsageDay
from src.settings.service import get_setting_value

CONVERSATION_KEY = "assistant_tokens_per_conversation"
DAY_KEY = "assistant_tokens_per_user_day"
# Model calls in one answer: each tool call the model makes costs one.
STEPS_KEY = "assistant_steps_per_answer"
DEFAULTS = {CONVERSATION_KEY: 200_000, DAY_KEY: 1_000_000, STEPS_KEY: 40}
# Fallback when a provider reports no usage: ~4 characters per token over
# everything sent and received in the step.
CHARS_PER_TOKEN = 4


def today():
    return datetime.now(UTC).date()


def limit(db: Session, key: str) -> int:
    try:
        return max(int(get_setting_value(db, key, str(DEFAULTS[key]))), 0)
    except ValueError:
        return DEFAULTS[key]


def day_tokens(db: Session, user_id: int) -> int:
    # A column read, not an entity: the upsert below bypasses the identity map.
    tokens = db.scalar(
        select(UsageDay.tokens).where(UsageDay.user_id == user_id, UsageDay.day == today())
    )
    return tokens or 0


def reached(db: Session, conv: Conversation) -> dict | None:
    """The budget this conversation has reached, or None: `{budget, limit, detail}`."""
    conv_limit = limit(db, CONVERSATION_KEY)
    if conv_limit and conv.tokens_used >= conv_limit:
        return {
            "budget": "conversation",
            "limit": conv_limit,
            "detail": f"This conversation has used its budget of {conv_limit} tokens. "
            "Start a new conversation to continue.",
        }
    day_limit = limit(db, DAY_KEY)
    if day_limit and day_tokens(db, conv.owner_id) >= day_limit:
        return {
            "budget": "day",
            "limit": day_limit,
            "detail": f"You have used your budget of {day_limit} tokens for today. "
            "It renews at midnight UTC.",
        }
    return None


def estimate(*sent_and_received) -> int:
    return math.ceil(len(json.dumps(sent_and_received, default=str)) / CHARS_PER_TOKEN)


def count(db: Session, conv: Conversation, tokens: int, estimated: bool) -> None:
    """Add a step's tokens to the conversation and the owner's day. Not committed."""
    conv.tokens_used += tokens
    conv.tokens_estimated = conv.tokens_estimated or estimated
    # One atomic upsert, so concurrent turns of one user neither lose tokens nor
    # collide on the first row of the day (the backend runs SQLite or PostgreSQL).
    dialect = postgresql if db.get_bind().dialect.name == "postgresql" else sqlite
    row = dialect.insert(UsageDay).values(
        user_id=conv.owner_id, day=today(), tokens=tokens, estimated=estimated
    )
    db.execute(
        row.on_conflict_do_update(
            index_elements=["user_id", "day"],
            set_={
                "tokens": UsageDay.tokens + row.excluded.tokens,
                "estimated": or_(UsageDay.estimated, row.excluded.estimated),
            },
        )
    )
