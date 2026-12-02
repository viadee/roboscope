"""Pydantic schemas for test execution."""

import re
from datetime import datetime
from typing import Literal

from apscheduler.triggers.cron import CronTrigger
from pydantic import BaseModel, Field, field_validator, model_validator

from src.execution.models import RunnerType, RunStatus, RunType

_BRANCH = re.compile(r"[A-Za-z0-9._/-]{1,255}")


class RunCreate(BaseModel):
    repository_id: int
    environment_id: int | None = None
    # Not `workspace`: such a run is staged at its approval in the assistant (#114).
    run_type: Literal["single", "folder", "batch", "scheduled"] = RunType.SINGLE
    runner_type: RunnerType = RunnerType.SUBPROCESS
    target_path: str = Field(..., min_length=1, max_length=500)
    # None: the repository's default branch. Another branch is run as fetched from
    # origin (#85), so a fixed "main" default would fail every `master` repository.
    branch: str | None = None
    tags_include: str | None = None
    tags_exclude: str | None = None
    variables: dict | None = None
    # EXEC.3: optional advanced execution config {"args": [...],
    # "prerun_modifiers": [...]}. Gated + validated server-side (governed by the
    # executionAdvancedArgs flag + EDITOR role + three-zone deny-list).
    advanced_config: dict | None = None
    parallel: bool = False
    max_retries: int = Field(default=0, ge=0, le=5)
    timeout_seconds: int = Field(default=3600, ge=30, le=86400)

    @field_validator("branch")
    @classmethod
    def _plain_branch_name(cls, value: str | None) -> str | None:
        # A branch other than the default is fetched with git (#85): never an option.
        # export_branch re-checks with git itself for runs created elsewhere.
        if value is None:
            return None
        if not _BRANCH.fullmatch(value) or value.startswith("-") or ".." in value:
            raise ValueError("branch must be a plain Git branch name")
        return value

    @model_validator(mode="after")
    def _v15_3_run_options(self) -> "RunCreate":
        # V15.3: pabot is out of scope; `false` stays accepted for old clients.
        if self.parallel:
            raise ValueError("Parallel execution is not supported")
        # Auto-retry runs in the background without request context, so it can
        # never re-pass gate_advanced_execution: refuse the combination.
        if self.max_retries > 0 and self.advanced_config:
            raise ValueError("Retries are not available with advanced options")
        return self


class RunResponse(BaseModel):
    id: int
    repository_id: int
    environment_id: int | None = None
    run_type: RunType
    runner_type: RunnerType
    status: RunStatus
    target_path: str
    branch: str
    tags_include: str | None = None
    tags_exclude: str | None = None
    parallel: bool
    retry_count: int
    max_retries: int
    timeout_seconds: int
    task_id: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_seconds: float | None = None
    triggered_by: int
    error_message: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class RunListResponse(BaseModel):
    items: list[RunResponse]
    total: int
    page: int
    page_size: int


class ScheduleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    cron_expression: str = Field(..., min_length=5, max_length=100)
    repository_id: int
    environment_id: int | None = None
    target_path: str
    branch: str = "main"
    runner_type: RunnerType = RunnerType.SUBPROCESS
    tags_include: str | None = None
    tags_exclude: str | None = None

    @field_validator("cron_expression")
    @classmethod
    def _valid_cron(cls, v: str) -> str:
        return _validate_cron(v)


def _validate_cron(v: str) -> str:
    v = v.strip()
    try:
        CronTrigger.from_crontab(v)
    except ValueError as e:
        raise ValueError(f"Invalid cron expression: {e}") from None
    return v


class ScheduleUpdate(BaseModel):
    name: str | None = None
    cron_expression: str | None = None
    target_path: str | None = None
    branch: str | None = None
    runner_type: RunnerType | None = None
    tags_include: str | None = None
    tags_exclude: str | None = None
    is_active: bool | None = None

    @field_validator("cron_expression")
    @classmethod
    def _valid_cron(cls, v: str | None) -> str | None:
        return None if v is None else _validate_cron(v)


class ScheduleResponse(BaseModel):
    id: int
    name: str
    cron_expression: str
    repository_id: int
    environment_id: int | None = None
    target_path: str
    branch: str
    runner_type: RunnerType
    tags_include: str | None = None
    tags_exclude: str | None = None
    is_active: bool
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    created_by: int
    created_at: datetime

    model_config = {"from_attributes": True}
