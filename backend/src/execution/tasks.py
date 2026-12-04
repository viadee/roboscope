"""Background tasks for test execution."""

import asyncio
import json
import logging
import shutil
import sys
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

# Import all models so SQLAlchemy can resolve foreign keys.
import src.auth.models  # noqa: F401
import src.repos.models  # noqa: F401
from src.assistant.operations import finishes
from src.config import settings
from src.database import get_sync_session
from src.environments.models import Environment, EnvironmentPackage
from src.environments.service import resolve_env_vars
from src.environments.tasks import _is_browser_package
from src.environments.venv_utils import check_rfbrowser_initialized, get_python_path
from src.execution.masking import mask_output_dir, secret_values, secrets_masker
from src.execution.models import ExecutionRun, RunnerType, RunStatus, RunType
from src.execution.runners.subprocess_runner import SubprocessRunner

logger = logging.getLogger("roboscope.execution.tasks")

# Registry of currently running runners, keyed by run_id.
# Allows cancel_run() to actually kill the spawned process.
_active_runners: dict[int, "AbstractRunner"] = {}  # type: ignore[name-defined]  # noqa: F821
_active_runners_lock = threading.Lock()


def _export_run_branch(run: ExecutionRun, repo) -> str:
    """#85 — the directory a run of a non-default branch executes in.

    The branch is run as fetched from origin, in its own copy (`branch_checkout`,
    removed when the run ends); the shared working copy is not touched. A branch that
    cannot be fetched fails the run (BranchExportError): silently running another branch
    would report a result for code that was not tested. Runs started through POST /runs
    do this; scheduled and webhook-triggered runs keep running the working copy, as before.
    """
    from src.execution.service import branch_checkout
    from src.repos.service import BranchExportError, export_branch

    if repo.repo_type != "git":
        raise BranchExportError(
            f"repository '{repo.name}' is not a Git repository; it has no branch '{run.branch}'"
        )
    commit = export_branch(
        repo.local_path, run.branch, branch_checkout(run), default_branch=repo.default_branch
    )
    logger.info("run %d: branch %s at %s", run.id, run.branch, commit[:8])
    return str(branch_checkout(run))


def reconcile_interrupted_runs() -> int:
    """Mark runs left in a non-terminal state (PENDING/RUNNING) as ERROR on
    startup (H4 — orphan-run reaper).

    The `_active_runners` registry is in-memory only, so after a backend
    restart (crash, redeploy, OOM-killed worker) it is empty: any run still
    persisted as PENDING/RUNNING is an orphan whose worker thread died with
    the previous process. Nothing will ever move it to a terminal state, so
    the UI shows a permanently-spinning run and `cancel_active_run` can't
    help. Reconcile them to ERROR at startup. Returns the count reconciled.
    """
    with get_sync_session() as session:
        rows = (
            session.execute(
                select(ExecutionRun).where(
                    ExecutionRun.status.in_([RunStatus.PENDING, RunStatus.RUNNING])
                )
            )
            .scalars()
            .all()
        )
        for run in rows:
            run.status = RunStatus.ERROR
            run.error_message = (
                "Run interrupted by a backend restart (no live worker was "
                "tracking it). Re-run to try again."
            )
            run.finished_at = datetime.now(UTC)
        if rows:
            session.commit()
            logger.info("startup: reconciled %d interrupted run(s) to ERROR", len(rows))
        return len(rows)


_PLAYWRIGHT_HINTS = [
    "could not connect to the playwright process",
    "playwright process",
    "browser library requires",
    "browser library cannot connect",
    "rfbrowser",
    "calling method '_end_test' of listener 'browser' failed",
    "calling method '_end_suite' of listener 'browser' failed",
    "econnrefused",
]


def _enrich_error_with_hints(
    error_msg: str,
    combined_output: str,
    runner_type: str,
) -> str:
    """Append actionable hints when Browser/Playwright errors are detected."""
    lower = (error_msg + " " + combined_output).lower()
    if not any(hint in lower for hint in _PLAYWRIGHT_HINTS):
        return error_msg

    hints = [error_msg] if error_msg else []
    hints.append(
        "Hint: The Browser library's Playwright process could not be reached. "
        "Ensure Node.js 18+ is installed and 'rfbrowser init' has been run in the environment."
    )
    if runner_type == RunnerType.DOCKER:
        hints.append(
            "Docker: Your Docker image may be missing Node.js or browser binaries. "
            "Rebuild the image in Package Manager to include the required dependencies."
        )
    return " | ".join(hints)


def _broadcast_run_status(run_id: int, status: str, run: "ExecutionRun | None" = None) -> None:
    """Broadcast a run status change from a sync background thread."""
    from src.main import _event_loop
    from src.websocket.manager import ws_manager

    coro = ws_manager.broadcast_run_status(run_id, status)

    if _event_loop and _event_loop.is_running():
        asyncio.run_coroutine_threadsafe(coro, _event_loop)
    else:
        logger.warning("No event loop available to broadcast run %d status", run_id)

    # Dispatch outbound webhooks for run status events
    _dispatch_run_webhook(run_id, status, run)


def _broadcast_run_output(run_id: int, line: str) -> None:
    """Send a (masked) line of live output to the run's watchers, from the run's thread."""
    from src.main import _event_loop
    from src.websocket.manager import ws_manager

    if _event_loop and _event_loop.is_running():
        asyncio.run_coroutine_threadsafe(ws_manager.send_run_output(run_id, line), _event_loop)


def _dispatch_run_webhook(
    run_id: int,
    status: str,
    run: "ExecutionRun | None" = None,
) -> None:
    """Fire outbound webhooks for run status changes."""
    event = f"run.{status}"
    try:
        from src.webhooks.schemas import VALID_EVENTS

        if event not in VALID_EVENTS:
            return

        payload = {
            "event": event,
            "run_id": run_id,
            "status": status,
        }
        repository_id = None
        if run:
            payload.update(
                {
                    "repository_id": run.repository_id,
                    "target_path": run.target_path,
                    "branch": run.branch,
                    "triggered_by": run.triggered_by,
                    "duration_seconds": run.duration_seconds,
                    "error_message": run.error_message,
                }
            )
            repository_id = run.repository_id

        from src.webhooks.service import dispatch_webhook_event

        dispatch_webhook_event(event, payload, repository_id=repository_id)
    except Exception:
        logger.warning("Failed to dispatch webhook for run %d", run_id, exc_info=True)


def cancel_active_run(run_id: int) -> bool:
    """Cancel the runner for a currently executing run.

    Returns True if a runner was found and cancelled, False otherwise.
    """
    with _active_runners_lock:
        runner = _active_runners.get(run_id)
    if runner is not None:
        logger.info("Cancelling active runner for run %d", run_id)
        runner.cancel()
        return True
    return False


def _get_runner(runner_type: str, env_config: dict | None = None):
    """Factory function to get the appropriate runner."""
    if runner_type == RunnerType.DOCKER:
        from src.execution.runners.docker_runner import DockerRunner

        image = env_config.get("docker_image") if env_config else None
        extra_env = env_config.get("env_vars") if env_config else None
        return DockerRunner(image=image, extra_env=extra_env)
    else:
        venv_path = env_config.get("venv_path") if env_config else None
        extra_env = env_config.get("env_vars") if env_config else None
        return SubprocessRunner(venv_path=venv_path, extra_env=extra_env)


def _format_modifiers(entries: list) -> list[str] | None:
    """Resolve persisted modifier entries to ``robot`` modifier specs (EXEC.10).

    A curated registry key (Tier A/B) resolves to its registered class-path spec
    via the modifier registry; a non-registered reference is Tier-C user-code
    (already ADMIN-gated at request time) and is emitted as given. Entry shape:
    ``{key|name, args}`` dict or a bare string.
    """
    from src.execution.modifiers import build_modifier_spec, is_curated_key

    out: list[str] = []
    for m in entries:
        if isinstance(m, dict):
            key = (m.get("key") or m.get("name") or "").strip()
            margs = m.get("args") or []
        else:
            key, margs = str(m).strip(), []
        if not key:
            continue
        if is_curated_key(key):
            try:
                out.append(build_modifier_spec(key, margs))
            except KeyError:
                # Curated at request time but its registry entry vanished before
                # execution (config/entry-point reload). Skip rather than crash
                # the run; the gate already authorized it as curated.
                logger.warning("curated modifier %r no longer registered; skipping", key)
        else:
            out.append(":".join([key, *(str(a) for a in margs)]) if margs else key)
    return out or None


def _merge_listeners(system: list[str] | None, user: list[str] | None) -> list[str] | None:
    """Merge system-injected listeners (e.g. the quarantine-skip listener) with
    user/org listeners (EXEC.11). System listeners ALWAYS come first and are never
    dropped/reordered; user listeners are appended, de-duplicated (a user entry
    equal to an already-present spec is skipped so it can't double a system
    listener's callbacks). Returns None when both are empty."""
    merged: list[str] = []
    for spec in (*(system or []), *(user or [])):
        if spec not in merged:
            merged.append(spec)
    return merged or None


def _get_env_config(session: Session, env_id: int | None) -> dict | None:
    """Load environment configuration."""
    if env_id is None:
        return None
    env = session.execute(select(Environment).where(Environment.id == env_id)).scalar_one_or_none()
    if env is None:
        return None
    # Load installed packages so SubprocessRunner can bootstrap a new venv
    packages = (
        session.execute(
            select(EnvironmentPackage)
            .where(EnvironmentPackage.environment_id == env_id)
            .where(EnvironmentPackage.install_status == "installed")
        )
        .scalars()
        .all()
    )
    pkg_specs = []
    for p in packages:
        if p.installed_version:
            pkg_specs.append(f"{p.package_name}=={p.installed_version}")
        elif p.version:
            pkg_specs.append(f"{p.package_name}=={p.version}")
        else:
            pkg_specs.append(p.package_name)

    return {
        "name": env.name,
        "python_version": env.python_version,
        "venv_path": env.venv_path,
        "docker_image": env.docker_image,
        "default_runner_type": env.default_runner_type,
        "packages": pkg_specs,
        # Decrypted secrets — never log env_config.
        "env_vars": resolve_env_vars(session, env_id),
    }


def _maybe_auto_retry(session: Session, run: ExecutionRun) -> None:
    """V15.3: re-run a FAILED/TIMEOUT run while retry_count < max_retries.

    Never touches advanced_config: RunCreate refuses max_retries together with
    advanced_config, and retry_run does not copy it (gate bypass otherwise).
    ponytail: no backoff, the retry queues right behind this run; add a delay
    if flaky-infra retries fail too quickly.
    """
    if run.status not in (RunStatus.FAILED, RunStatus.TIMEOUT):
        return
    if run.retry_count >= run.max_retries:
        return
    from src.execution.service import retry_run
    from src.task_executor import TaskDispatchError, dispatch_task

    new_run = retry_run(session, run, run.triggered_by)
    # Keep the schedule's overlap guard (V14.1 AC3) aware of the retry.
    new_run.schedule_id = run.schedule_id
    session.commit()  # the background session must see the row
    try:
        new_run.task_id = dispatch_task(execute_test_run, new_run.id).id
    except TaskDispatchError as e:
        # Never strand the committed retry in PENDING (mirrors start_run H3).
        new_run.status = RunStatus.ERROR
        new_run.error_message = f"Task dispatch failed: {e}"
    session.commit()
    logger.info(
        "Run %d %s: auto-retry %d/%d queued as run %d",
        run.id,
        run.status,
        new_run.retry_count,
        run.max_retries,
        new_run.id,
    )


@finishes("run")  # the assistant's conversations waiting for it go on (#99)
def execute_test_run(run_id: int) -> dict:
    """Execute a test run in a background thread."""
    with get_sync_session() as session:
        run = session.execute(
            select(ExecutionRun).where(ExecutionRun.id == run_id)
        ).scalar_one_or_none()

        if run is None:
            logger.error("Run %d not found", run_id)
            return {"status": "error", "message": "Run not found"}

        # Update status to RUNNING
        run.status = RunStatus.RUNNING
        run.started_at = datetime.now(UTC)
        session.commit()
        _broadcast_run_status(run_id, RunStatus.RUNNING)

        # Prepare output directory
        output_dir = str(Path(settings.REPORTS_DIR) / f"run_{run.id}_{uuid.uuid4().hex[:8]}")
        run.output_dir = output_dir
        session.commit()

        # Get environment config
        env_config = _get_env_config(session, run.environment_id)

        if run.environment_id and env_config is None:
            run.status = RunStatus.ERROR
            run.error_message = (
                f"Environment #{run.environment_id} no longer exists. "
                "Please retry with a valid environment."
            )
            run.finished_at = datetime.now(UTC)
            session.commit()
            _broadcast_run_status(run_id, RunStatus.ERROR)
            return {"status": "error", "message": run.error_message}

        # Determine effective runner type: use env default if run still has subprocess default
        effective_runner_type = run.runner_type
        workspace_run = run.run_type == RunType.WORKSPACE
        if workspace_run:  # the guard runs only here (the docker runner refuses a map)
            effective_runner_type = RunnerType.SUBPROCESS
        elif (
            env_config
            and env_config.get("default_runner_type") == RunnerType.DOCKER
            and run.runner_type == RunnerType.SUBPROCESS
        ):
            effective_runner_type = RunnerType.DOCKER

        # Fail early if Docker runner requested but no Docker image configured
        if effective_runner_type == RunnerType.DOCKER and (
            not env_config or not env_config.get("docker_image")
        ):
            env_name = env_config.get("name", f"#{run.environment_id}") if env_config else "None"
            run.status = RunStatus.ERROR
            run.error_message = (
                f'Runner type is Docker but environment "{env_name}" has no Docker image. '
                "Build a Docker image in Package Manager first, or switch to Subprocess runner."
            )
            run.finished_at = datetime.now(UTC)
            session.commit()
            _broadcast_run_status(run_id, RunStatus.ERROR)
            return {"status": "error", "message": run.error_message}

        # Pre-run check: verify rfbrowser init if Browser library is installed
        if (
            effective_runner_type == RunnerType.SUBPROCESS
            and env_config
            and env_config.get("venv_path")
        ):
            has_browser = any(
                _is_browser_package(p.split("==")[0]) for p in (env_config.get("packages") or [])
            )
            if has_browser and not check_rfbrowser_initialized(env_config["venv_path"]):
                run.status = RunStatus.ERROR
                run.error_message = (
                    "robotframework-browser is installed but not initialized. "
                    "The Browser library requires 'rfbrowser init' to download "
                    "Playwright browsers and Node.js dependencies. "
                    "Go to Package Manager, remove and re-install the package, "
                    "or ensure Node.js 18+ is installed and run 'rfbrowser init' "
                    "manually in the environment's venv."
                )
                run.finished_at = datetime.now(UTC)
                session.commit()
                _broadcast_run_status(run_id, RunStatus.ERROR)
                return {"status": "error", "message": run.error_message}

        # #107: the secret values of the run's environment leave the run masked.
        secrets = secret_values(session, run.environment_id)
        mask = secrets_masker(secrets)

        # Get runner
        runner = _get_runner(effective_runner_type, env_config)
        runner.workspace = workspace_run

        # Register runner so cancel_active_run() can kill the process
        with _active_runners_lock:
            _active_runners[run_id] = runner

        try:
            # Prepare runner
            from src.repos.models import Repository

            repo = session.execute(
                select(Repository).where(Repository.id == run.repository_id)
            ).scalar_one_or_none()

            if repo is None:
                run.status = RunStatus.ERROR
                run.error_message = "Repository not found"
                run.finished_at = datetime.now(UTC)
                session.commit()
                _broadcast_run_status(run_id, RunStatus.ERROR)
                return {"status": "error", "message": "Repository not found"}

            run_root = repo.local_path
            from src.execution.service import runs_own_branch

            if workspace_run:
                # #114: staged in the run's own folder when it was approved.
                from src.execution.service import branch_checkout

                run_root = str(branch_checkout(run))
                if not Path(run_root).is_dir():
                    run.status = RunStatus.ERROR
                    run.error_message = "The workspace's files of this run are gone."
                    run.finished_at = datetime.now(UTC)
                    session.commit()
                    _broadcast_run_status(run_id, RunStatus.ERROR, run)
                    return {"status": "error", "message": run.error_message}
                pre_status, pre_detail = "skipped", "workspace run"
            elif runs_own_branch(run, repo.default_branch):
                from src.repos.service import BranchExportError

                try:
                    run_root = _export_run_branch(run, repo)
                except BranchExportError as e:
                    run.status = RunStatus.ERROR
                    run.error_message = str(e)
                    run.finished_at = datetime.now(UTC)
                    session.commit()
                    _broadcast_run_status(run_id, RunStatus.ERROR, run)
                    return {"status": "error", "message": run.error_message}
                pre_status, pre_detail = "skipped", "branch run"
            else:
                # Story REPO-3 — best-effort pre-run sync. Never raises;
                # on failure the run continues with whatever's on disk.
                # The helper itself flips `sync_status` (see review fix M2)
                # so the REPO-2 auto-sync scheduler can't race us.
                from src.repos.service import sync_for_run

                pre_status, pre_detail = sync_for_run(repo, session)
            if pre_status == "ok":
                logger.info(
                    "pre-run sync for repo %d (%s): %s",
                    repo.id,
                    repo.name,
                    pre_detail,
                )
                repo.last_synced_at = datetime.now(UTC)
                session.commit()
            elif pre_status in ("error", "timeout"):
                logger.warning(
                    "pre-run sync %s for repo %d (%s): %s — running with on-disk state",
                    pre_status,
                    repo.id,
                    repo.name,
                    pre_detail,
                )

            runner.prepare(run_root, run.target_path, env_config)

            # Parse variables
            variables = json.loads(run.variables) if run.variables else None

            # EXEC.3/EXEC.7/EXEC.10 — apply persisted advanced execution config.
            # Everything here was validated + gated + audited at request time
            # (the router's gate_advanced_execution). Curated modifier keys are
            # resolved to their registry class-path specs; non-curated (Tier-C
            # user-code) references are emitted as given (already ADMIN-gated).
            advanced_args: list[str] | None = None
            prerun_modifiers: list[str] | None = None
            prerebot_modifiers: list[str] | None = None
            user_listeners: list[str] | None = None
            python_paths: list[str] | None = None
            variable_files: list[str] | None = None
            if run.advanced_config:
                adv = json.loads(run.advanced_config)
                advanced_args = adv.get("args") or None
                prerun_modifiers = _format_modifiers(adv.get("prerun_modifiers") or [])
                prerebot_modifiers = _format_modifiers(adv.get("prerebot_modifiers") or [])
                user_listeners = _format_modifiers(adv.get("listeners") or [])
                python_paths = [
                    str(p).strip() for p in (adv.get("python_paths") or []) if str(p).strip()
                ] or None
                variable_files = [
                    str(p).strip() for p in (adv.get("variable_files") or []) if str(p).strip()
                ] or None

            # Story FLAKY-2 — if this repo has quarantine entries, dump
            # them into a snapshot file and register the
            # QuarantineSkipListener so Robot Framework skips those
            # tests at start_test time. Zero overhead when the repo
            # has no quarantine rows (no file, no listener).
            listeners: list[str] | None = None
            from src.stats.models import FlakyQuarantine

            quarantine_rows = (
                session.execute(
                    select(FlakyQuarantine).where(
                        FlakyQuarantine.repository_id == run.repository_id
                    )
                )
                .scalars()
                .all()
            )
            if quarantine_rows:
                from src.execution.runners.quarantine_listener import (
                    write_quarantine_snapshot,
                )

                snapshot_path = write_quarantine_snapshot(
                    Path(output_dir),
                    [
                        {
                            "suite_name": r.suite_name,
                            "test_name": r.test_name,
                            "reason": r.reason or "",
                        }
                        for r in quarantine_rows
                    ],
                )
                listeners = [
                    f"src.execution.runners.quarantine_listener."
                    f"QuarantineSkipListener:{snapshot_path}"
                ]

            # EXEC.11 — merge curated/org custom listeners AFTER the system
            # listeners (the quarantine-skip listener built above). System-first
            # + additive + de-duplicated: a user listener can never drop or
            # reorder the system ones; they were already gated + audited at
            # request time.
            listeners = _merge_listeners(listeners, user_listeners)

            # Execute
            result = runner.execute(
                repo_path=run_root,
                target_path=run.target_path,
                output_dir=output_dir,
                variables=variables,
                tags_include=run.tags_include,
                tags_exclude=run.tags_exclude,
                timeout=run.timeout_seconds,
                listeners=listeners,
                advanced_args=advanced_args,
                prerun_modifiers=prerun_modifiers,
                prerebot_modifiers=prerebot_modifiers,
                python_paths=python_paths,
                variable_files=variable_files,
                on_output=lambda line: _broadcast_run_output(run_id, mask(line)),
            )

            # #107: mask before anything is stored, parsed or broadcast. The rebot that
            # produces log and report again uses the Robot Framework that wrote them.
            result.stdout, result.stderr = mask(result.stdout), mask(result.stderr)
            result.error_message = mask(result.error_message)
            venv = (env_config or {}).get("venv_path")
            local_venv = effective_runner_type == RunnerType.SUBPROCESS and venv
            python = get_python_path(venv) if local_venv and Path(venv).exists() else sys.executable
            mask_output_dir(output_dir, secrets, python)

            # Re-read run status — it may have been set to CANCELLED while we were executing
            session.refresh(run)
            # Honor BOTH the DB flag and the runner's own cancelled result:
            # the runner short-circuits when a cancel landed during
            # prepare()/sync, and that signal must win even if the cancelling
            # request's commit hasn't propagated to this session yet (C1).
            if run.status == RunStatus.CANCELLED or result.cancelled:
                logger.info(
                    "Run %d was cancelled (db=%s, result=%s)", run_id, run.status, result.cancelled
                )
                run.status = RunStatus.CANCELLED
                run.finished_at = datetime.now(UTC)
                run.duration_seconds = result.duration_seconds
                session.commit()
                _broadcast_run_status(run_id, RunStatus.CANCELLED, run)
                return {"status": "cancelled", "run_id": run.id}

            # Update run with results
            run.duration_seconds = result.duration_seconds
            run.finished_at = datetime.now(UTC)

            if result.success:
                run.status = RunStatus.PASSED
            elif result.timed_out:
                # H1: classify from the explicit flag, not by sniffing the
                # message for "timeout" — the inactivity-timeout message says
                # "hung", which the old substring check mis-filed as FAILED.
                run.status = RunStatus.TIMEOUT
                run.error_message = result.error_message
            else:
                run.status = RunStatus.FAILED
                raw_error = result.error_message or (
                    result.stderr[:1000] if result.stderr else None
                )
                combined = (result.stdout or "") + (result.stderr or "")
                run.error_message = _enrich_error_with_hints(
                    raw_error or "",
                    combined,
                    effective_runner_type,
                )[:1000]

            session.commit()
            _broadcast_run_status(run_id, run.status, run)

            # Save stdout/stderr to files in output_dir
            out_path = Path(output_dir)
            out_path.mkdir(parents=True, exist_ok=True)
            if result.stdout:
                (out_path / "stdout.log").write_text(result.stdout, encoding="utf-8")
            if result.stderr:
                (out_path / "stderr.log").write_text(result.stderr, encoding="utf-8")

            # Parse report if output.xml exists
            if result.output_xml_path and Path(result.output_xml_path).exists():
                try:
                    from src.reports.tasks import parse_report

                    parse_report(run.id, result.output_xml_path)
                except Exception as report_exc:
                    logger.warning(
                        "Failed to parse report for run %d: %s",
                        run.id,
                        report_exc,
                    )

            # V15.3 — after parse_report so each attempt keeps its own report.
            try:
                _maybe_auto_retry(session, run)
            except Exception:
                logger.exception("Auto-retry failed for run %d", run.id)
                session.rollback()
            # #119: a failed scheduled or webhook run may start an unattended repair,
            # here, where it is masked, its report parsed and no retry follows.
            if run.status == RunStatus.FAILED and run.retry_count >= run.max_retries:
                from src.assistant import repair

                repair.trigger(run.id)  # never raises; the repair runs off this worker

            return {
                "status": run.status,
                "run_id": run.id,
                "duration": result.duration_seconds,
                "exit_code": result.exit_code,
            }

        except Exception as e:
            logger.exception("Error executing run %d", run.id)
            # Don't overwrite CANCELLED status
            session.refresh(run)
            if run.status != RunStatus.CANCELLED:
                run.status = RunStatus.ERROR
                run.error_message = mask(str(e))[:1000]
            run.finished_at = datetime.now(UTC)
            try:  # whatever the run wrote before it broke is masked too (#107)
                mask_output_dir(output_dir, secrets)
            except Exception:
                logger.exception("Masking the output of run %d failed", run.id)
            session.commit()
            _broadcast_run_status(run_id, run.status, run)
            return {"status": "error", "message": str(e)}

        finally:
            from src.execution.service import branch_checkout

            # A branch run's own checkout (#85) ends with the run, whatever its outcome.
            # ponytail: a server killed mid-run leaves it behind (retention only sweeps
            # run output); sweep WORKSPACE_DIR/.branch-runs at startup if that matters.
            shutil.rmtree(branch_checkout(run), ignore_errors=True)
            with _active_runners_lock:
                _active_runners.pop(run_id, None)
            runner.cleanup()
