"""Pydantic schemas for the assistant's conversations."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MessageIn(BaseModel):
    content: str = Field(..., min_length=1, max_length=20000)
    # The interface language; an unknown code is ignored.
    locale: str | None = Field(None, max_length=10)


class ConversationRename(BaseModel):
    title: str = Field(..., max_length=200)

    @field_validator("title")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("title must not be blank")
        return v


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str  # user, assistant, tool
    content: str
    tool_calls: list[dict] | None = None  # assistant: [{id, name, arguments}]
    tool_call_id: str | None = None  # tool: the call this is the result of
    created_at: datetime


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    provider_name: str | None
    tokens_used: int
    tokens_estimated: bool = False
    created_at: datetime
    updated_at: datetime


class ConversationResponse(ConversationSummary):
    messages: list[MessageResponse]


class UsageRow(BaseModel):
    """One user's assistant usage for administrators: counts only, never content."""

    user_id: int
    username: str
    tokens_today: int
    tokens_total: int
    estimated: bool  # some of the tokens were estimated, the provider reported none
    conversations: int
