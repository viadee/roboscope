"""Pydantic schemas for the assistant's conversations."""

import hashlib
import json
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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
    repair_run_id: int | None = None  # an unattended repair of this run (#119)
    autonomous: bool = False  # autonomous building switched on (ADR-0010)
    auto_accept: bool = False  # and a proven change accepted without a click (ADR-0011)
    created_at: datetime
    updated_at: datetime

    @field_validator("autonomous", "auto_accept", mode="before")
    @classmethod
    def _off(cls, v) -> bool:
        return bool(v)  # a conversation from before the column: off


class AutonomousSwitch(BaseModel):
    """The owner's switch of autonomous building for one conversation (ADR-0010)."""

    model_config = ConfigDict(extra="forbid")

    on: bool
    accept: bool = False  # a proven change goes into the project at once; only with `on`


class RecordingIn(BaseModel):
    """What the user recorded on the conversation's card (`recordings`)."""

    model_config = ConfigDict(extra="forbid")

    repo_id: int
    path: str = Field("flows/recording", max_length=300)
    flow: dict


class RecordingSaved(BaseModel):
    path: str  # in the conversation's workspace


class ActionResponse(BaseModel):
    """A changing action the assistant proposed, and what became of it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    tool_call_id: str  # the assistant's call that proposed it
    action: str  # "POST /runs"
    values: dict
    classification: str  # change, irreversible
    # pending, accepted (plan step waiting for earlier steps), approved
    # (executing), running (executed, the long operation it started goes on),
    # executed, failed, declined, skipped (its plan stopped)
    state: str
    status_code: int | None
    outcome: str | None  # the application's answer, once executed or failed
    plan_id: int | None = None  # the plan it is a step of
    step: int | None = None  # its place in the plan, from 1
    operation: str | None = None  # the long operation it started, e.g. "run:12"
    automatic: bool = False  # run without a click, autonomous building (ADR-0010)
    created_at: datetime
    updated_at: datetime
    # From the API schema, for the card: the action's summary and its fields' titles.
    summary: str = ""
    labels: dict[str, str] = Field(default_factory=dict)
    # Of the values as stored now: an approval sends back the digests it showed
    # (`DecisionIn.digests`), refused with 409 if they changed since.
    digest: str = ""
    # A plan step's values taken from earlier steps that have run, by name: what
    # the card shows instead of the pointer (`approval.resolved`).
    resolved: dict = Field(default_factory=dict)
    result_fields: dict | None = Field(default=None, exclude=True)
    link: str | None = None

    @field_validator("automatic", mode="before")
    @classmethod
    def _manual(cls, v) -> bool:
        return bool(v)

    @field_validator("operation")
    @classmethod
    def _without_tag(cls, v: str | None) -> str | None:
        return v and v.split("@", 1)[0]  # the instance tag is the server's own

    @model_validator(mode="after")
    def _labelled(self):
        from src.assistant.actions import labels
        from src.assistant.publish import PUBLISH

        self.summary, self.labels = labels(self.action)
        self.digest = digest(self.values)
        # A published change's pull request or compare link (#118): only from the
        # endpoint's answer (never the model's words), built there from the
        # repository's own host, and only an http(s) link.
        url = (self.result_fields or {}).get("url") if self.action == PUBLISH else None
        if isinstance(url, str) and url.startswith(("https://", "http://")):
            self.link = url
        return self


def digest(values: dict) -> str:
    """A short digest of an action's values, as shown on its card."""
    canonical = json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]


class DecisionIn(BaseModel):
    """Approving takes no values: what runs is what was stored and shown."""

    model_config = ConfigDict(extra="forbid")

    locale: str | None = Field(None, max_length=10)  # the language of the continued answer
    # The digest of each action the user saw and approves, by its id: required;
    # a value changed meanwhile (another tab's edit) refuses the approval with 409.
    digests: dict[str, str]


class ActionEdit(BaseModel):
    """The user's own values for a pending action, all of them."""

    model_config = ConfigDict(extra="forbid")

    values: dict


class ConversationResponse(ConversationSummary):
    messages: list[MessageResponse]
    actions: list[ActionResponse] = []
    # A turn runs now: the user's, or one continued after a long operation.
    working: bool = False
    # The owner may switch autonomous building on now (its flags and floors).
    autonomous_available: bool = False


class ProviderInUse(BaseModel):
    """The provider the chat sends to, named near the prompt (#96)."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    provider_type: str
    model_name: str


class UsageRow(BaseModel):
    """One user's assistant usage for administrators: counts only, never content."""

    user_id: int
    username: str
    tokens_today: int
    tokens_total: int
    estimated: bool  # some of the tokens were estimated, the provider reported none
    conversations: int


class WorkspaceState(BaseModel):
    """A workspace's diff against its base, for the diff block."""

    repo_id: int
    kind: Literal["git", "copy"]  # a worktree on `branch`, or a copy of a plain folder
    branch: str | None
    diff: str
    digest: str  # SHA-256 of `diff`: what an accept must name


class WorkspaceAccept(BaseModel):
    diff_sha256: str = Field(
        ..., title="Diff (SHA-256)", description="The digest of the diff being accepted"
    )


class WorkspaceRun(BaseModel):
    diff_sha256: str = Field(
        ..., title="Diff (SHA-256)", description="The digest of the workspace's diff being run"
    )
    path: str = Field("", title="Path", description="A test file or folder of the workspace")


class SessionStart(BaseModel):
    target: str = Field(
        ..., min_length=1, max_length=200, title="Target", description="A target of targets.toml"
    )
    runs_in: Literal["server", "browser", "desktop"] = Field(
        "server",
        title="Runs in",
        description="server: headless on the server; browser: in a tab of the user's own "
        "browser, attached through the RoboScope extension; desktop: a Windows program of the "
        "target on this computer's desktop",
    )


class SessionState(BaseModel):
    """The conversation's session (`sessions.state`)."""

    conversation_id: int
    repo_id: int
    environment_id: int
    target: str
    used_at: float  # seconds since the epoch of the last step or observation
    runs_in: str = "server"
    # server: running; browser: waiting (for a tab) or attached
    status: str = "running"
    note: str | None = None


class WorkspacePublish(BaseModel):
    diff_sha256: str = Field(
        ..., title="Diff (SHA-256)", description="The digest of the diff being published"
    )
    title: str = Field(..., min_length=1, max_length=250, title="Pull request title")
    body: str = Field("", max_length=3000, title="Pull request description")
    message: str = Field(..., min_length=1, max_length=1000, title="Commit message")
