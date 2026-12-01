"""Pydantic schemas for the assistant's conversations."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MessageIn(BaseModel):
    content: str = Field(..., min_length=1, max_length=20000)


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
    created_at: datetime
    updated_at: datetime


class ConversationResponse(ConversationSummary):
    messages: list[MessageResponse]
