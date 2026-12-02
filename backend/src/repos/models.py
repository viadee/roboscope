"""Repository models."""

from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

import src.environments.models  # noqa: F401 — FK resolution
import src.teams.models  # noqa: F401 — FK resolution for repositories.team_id -> teams.id
from src.database import Base, TimestampMixin


class Repository(Base, TimestampMixin):
    """Repository configuration — git remote or local folder."""

    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    repo_type: Mapped[str] = mapped_column(String(20), default="git")
    git_url: Mapped[str | None] = mapped_column(String(500), nullable=True, default=None)
    default_branch: Mapped[str] = mapped_column(String(100), default="main")
    local_path: Mapped[str] = mapped_column(String(500))
    last_synced_at: Mapped[datetime | None] = mapped_column(default=None)
    auto_sync: Mapped[bool] = mapped_column(Boolean, default=True)
    sync_interval_minutes: Mapped[int] = mapped_column(Integer, default=15)
    pre_run_sync: Mapped[bool] = mapped_column(Boolean, default=False)
    sync_status: Mapped[str | None] = mapped_column(String(20), nullable=True, default="idle")
    sync_error: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    environment_id: Mapped[int | None] = mapped_column(
        ForeignKey("environments.id", ondelete="SET NULL"), nullable=True, default=None
    )
    team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, default=None, index=True
    )
    # Publishing a change (#118): a token for the host's API (pull requests) and
    # its pushes, Fernet-encrypted (`src.encryption`), never returned; and which
    # kind of host a self-hosted remote is ("github", "gitlab"; github.com and
    # gitlab.com are known by name). `src.assistant.publish`.
    hosting_token: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    hosting_kind: Mapped[str | None] = mapped_column(String(20), nullable=True, default=None)
    # Unattended repair (#119): the user its repairs act as, recorded when an
    # editor switches it on; null: off. Never set by the assistant.
    repair_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), default=None)
    repair_user = relationship("User", foreign_keys=[repair_user_id])

    @property
    def repair_username(self) -> str | None:
        return self.repair_user.username if self.repair_user else None

    @property
    def hosting_token_set(self) -> bool:
        return bool(self.hosting_token)


class ProjectMember(Base, TimestampMixin):
    """User membership in a project (repository) with per-project role."""

    __tablename__ = "project_members"
    __table_args__ = (UniqueConstraint("user_id", "repository_id", name="uq_project_member"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(20), default="viewer")
