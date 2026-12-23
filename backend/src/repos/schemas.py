"""Pydantic schemas for repository management."""

import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


def derive_repo_name_from_git_url(git_url: str) -> str:
    """Pull the repo basename out of a Git URL.

    Handles the three common URL shapes:
      - https://github.com/viadee/roboscope.git
      - git@github.com:viadee/roboscope.git
      - ssh://git@host/owner/repo

    Strips a trailing `.git` and any trailing slash, then returns the
    final path segment. Raises ValueError if no usable segment can be
    extracted (e.g. the URL is just a hostname).
    """
    cleaned = git_url.strip().rstrip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    # SSH-shorthand `git@host:owner/repo` — split on the last `:`.
    if ":" in cleaned and "://" not in cleaned:
        cleaned = cleaned.split(":", 1)[1]
    # Take the last path segment.
    name = cleaned.replace("\\", "/").rsplit("/", 1)[-1].strip()  # a Windows path has "\\"
    # Defensive: filesystem-unsafe chars get replaced with `-` so the
    # derived name can be used as a workspace directory.
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-._")
    if not name:
        raise ValueError(
            "Could not derive a repository name from the Git URL — please provide one explicitly."
        )
    return name


def check_repo_name(name: str) -> str:
    """A repository name is one plain path segment: a Git repository is cloned
    into ``WORKSPACE_DIR/<name>``, so separators, ``.``/``..``, a leading dot
    (``.branch-runs`` lives there) and control characters are refused."""
    if (
        not name.strip()
        or name != name.strip()
        or name.startswith(".")
        or any(c in name for c in '/\\:*?"<>|')  # separators, and what Windows refuses
        or any(ord(c) < 32 or ord(c) == 127 for c in name)
    ):
        raise ValueError(
            'name must be a plain folder name: no / \\ : * ? " < > |, control characters, '
            "leading dot or surrounding spaces"
        )
    return name


class RepoCreate(BaseModel):
    # `name` is optional for git repos: when omitted we derive it from
    # the git URL basename (e.g. `viadee/roboscope.git` → `roboscope`).
    # For local repos a name is still required because the path may
    # not have a filesystem-usable basename (`/`, mounted shares).
    name: str | None = Field(default=None, max_length=255)
    repo_type: Literal["git", "local"] = "git"
    git_url: str | None = Field(default=None, max_length=500)
    local_path: str | None = Field(default=None, max_length=500)
    default_branch: str = Field(default="main", max_length=100)
    auto_sync: bool = True
    sync_interval_minutes: int = Field(default=15, ge=1, le=1440)
    pre_run_sync: bool = False
    environment_id: int | None = None

    @model_validator(mode="after")
    def validate_type_fields(self):
        if self.repo_type == "git" and not self.git_url:
            raise ValueError("git_url is required for git repositories")
        if self.repo_type == "local" and not self.local_path:
            raise ValueError("local_path is required for local repositories")
        # Derive name from git_url when not explicitly provided. We do
        # this in the validator so downstream code (service layer,
        # response shaping) can rely on `self.name` being set.
        if not self.name and self.repo_type == "git" and self.git_url:
            self.name = derive_repo_name_from_git_url(self.git_url)
        if not self.name:
            raise ValueError("name is required for local repositories")
        check_repo_name(self.name)
        return self


class RepoUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    default_branch: str | None = None
    auto_sync: bool | None = None
    sync_interval_minutes: int | None = None
    pre_run_sync: bool | None = None
    environment_id: int | None = None
    # Publishing a change (#118). Set by an editor in the repository's settings,
    # never by the assistant (`assistant.actions.WITHHELD`). The token is stored
    # encrypted and never returned; empty or null clears it, absent keeps it.
    hosting_token: str | None = Field(default=None, max_length=500)
    # For a self-hosted GitHub or GitLab; empty or null: known by name or none.
    hosting_kind: Literal["github", "gitlab", ""] | None = None
    # Unattended repair (#119): on records the editor switching it as the user
    # repairs act as; off clears it. Withheld from the assistant.
    repair: bool | None = None

    @field_validator("name")
    @classmethod
    def _plain_name(cls, v: str | None) -> str | None:
        return None if v is None else check_repo_name(v)


class RepoResponse(BaseModel):
    id: int
    name: str
    repo_type: str
    git_url: str | None = None
    default_branch: str
    local_path: str
    last_synced_at: datetime | None = None
    auto_sync: bool
    sync_interval_minutes: int
    pre_run_sync: bool = False
    sync_status: str | None = "idle"
    sync_error: str | None = None
    created_by: int
    environment_id: int | None = None
    team_id: int | None = None
    hosting_kind: str | None = None
    hosting_token_set: bool = False  # the token itself is never returned
    repair_user_id: int | None = None  # unattended repair on, acting as this user
    repair_username: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RepoTeamAssignRequest(BaseModel):
    """Body of PUT /repos/{id}/team — assign or clear the owning team."""

    team_id: int | None = None


class BranchResponse(BaseModel):
    name: str
    is_active: bool = False


class SyncResponse(BaseModel):
    status: str
    message: str
    task_id: str | None = None


# ---------------------------------------------------------------------------
# Story REPO-1 — non-Git-user save loop schemas
# ---------------------------------------------------------------------------


class RepoStatusResponse(BaseModel):
    """Snapshot of a git repo's working-tree state.

    Returned by `GET /repos/{id}/status`. Lists are repository-relative
    paths. `current_branch` is null when the repo is in detached-HEAD
    state. Non-git repos (`repo_type='local'`) return everything zeroed
    out + `is_dirty=false`.
    """

    current_branch: str | None = None
    ahead: int = 0
    behind: int = 0
    modified: list[str] = []
    staged: list[str] = []
    untracked: list[str] = []
    deleted: list[str] = []
    is_dirty: bool = False


class FileDiffResponse(BaseModel):
    """`GET /repos/{id}/diff?path=` — one file's diff against HEAD (V14.5).

    `status`: modified | untracked | deleted | binary | unchanged.
    `diff` is null for binaries; `truncated` when capped at 200 KB.
    """

    path: str
    status: str
    diff: str | None = None
    truncated: bool = False


class CommitRequest(BaseModel):
    """Body of `POST /repos/{id}/commit` and `POST /repos/{id}/publish`."""

    message: str = Field(..., min_length=1, max_length=500)
    # When `paths` is omitted, the service stages every dirty path it
    # finds (modified + untracked + deleted). Pass an explicit list to
    # commit a subset.
    paths: list[str] | None = None


class CommitResponse(BaseModel):
    commit_hash: str
    message: str
    files: list[str]


class PushResponse(BaseModel):
    branch: str
    remote_ref: str
    ahead_after: int = 0


class PublishResponse(BaseModel):
    """Returned by the combined `POST /repos/{id}/publish` endpoint
    on full success."""

    commit_hash: str
    message: str
    files: list[str]
    pushed: bool = True
    conflict: bool = False
    remote_ref: str


class PublishConflictResponse(BaseModel):
    """Returned with HTTP 409 when commit succeeded but push didn't.

    The local commit STAYS — the user can resolve the conflict (e.g.
    by hitting `/sync` and then `/push`) without losing their work.
    """

    commit_hash: str
    message: str
    files: list[str]
    pushed: bool = False
    conflict: bool = True
    detail: str


class ProjectMemberCreate(BaseModel):
    user_id: int
    role: Literal["viewer", "runner", "editor"] = "viewer"


class ProjectMemberUpdate(BaseModel):
    role: Literal["viewer", "runner", "editor"]


class ProjectMemberResponse(BaseModel):
    id: int
    user_id: int
    repository_id: int
    role: str
    username: str = ""
    email: str = ""
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Target map (#111): the fields of `roboscope.targets.FIELDS`; secrets are names ---

TargetName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]+$")]
SecretName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")]


class Target(BaseModel):
    """One target. `secrets` holds NAMES of environment variables, never values."""

    model_config = ConfigDict(extra="forbid")

    technology: str | None = Field(None, description="web, database, api, ...")
    access: str | None = Field(None, description="The agreed access approach")
    library: str | None = Field(None, description="The Robot Framework library used")
    addresses: list[str] = Field(
        [], description="The only addresses a session may touch: host, host:port, URL, file:PATH"
    )
    programs: list[Annotated[str, StringConstraints(max_length=1000)]] = Field(
        [],
        description="The only Windows programs a desktop session may drive: a file name or path, "
        "e.g. C:\\Program Files\\App\\app.exe",
    )
    secrets: list[SecretName] = Field(
        [], description="NAMES of environment variables holding its secrets, never values"
    )
    writes: bool = Field(False, description="A database target may take writing statements")


class TargetMapUpdate(BaseModel):
    targets: dict[TargetName, Target] = Field(
        description=(
            "The whole map by target name (letters, digits, _ and -), each an object, e.g. "
            '{"shop": {"technology": "web", "addresses": ["https://shop.example"]}}'
        )
    )


class TargetMapResponse(BaseModel):
    exists: bool = Field(description="Whether the repository has a target map (targets.toml)")
    targets: dict[str, dict] = {}
    has_comments: bool = Field(
        default=False,
        description="The file has comments of its own; replacing the map drops them",
    )
