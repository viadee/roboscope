"""Background tasks for environment operations."""

import asyncio
import logging
import subprocess
from datetime import UTC
from pathlib import Path

from sqlalchemy import select

import src.auth.models  # noqa: F401
from src.assistant.operations import finishes
from src.database import get_sync_session
from src.environments.models import Environment, EnvironmentPackage
from src.environments.venv_utils import (
    PythonVersionError,
    check_rfbrowser_initialized,
    create_venv_cmd,
    get_venv_bin_dir,
    is_managed_venv,
    pip_install_cmd,
    pip_show_cmd,
    pip_uninstall_cmd,
    rfbrowser_init_cmd,
)

logger = logging.getLogger("roboscope.environments.tasks")

# Track active package install/upgrade tasks so we can detect stuck packages.
# Key: (env_id, package_name), value: True while task is running.
_active_package_tasks: dict[tuple[int, str], bool] = {}


def _vendored_heal_path() -> Path:
    """Absolute path to the vendored `robotframework-roboscopeheal`
    source tree shipped with this RoboScope checkout. Used to seed
    every freshly-created project venv with the heal library so the
    user's `.robot` tests can use `Library RoboScopeHeal` + the
    `Heal *` keywords on day one — without waiting for the PyPI
    publication of the standalone package.

    Resolves to `backend/vendor/robotframework-roboscopeheal/`
    relative to THIS file: `backend/src/environments/tasks.py` →
    `backend/vendor/...`.
    """
    base = Path(__file__).resolve().parent.parent.parent
    source = base / "vendor" / "robotframework-roboscopeheal"
    if not source.is_dir():  # a release bundle ships the built wheel instead
        wheels = sorted(base.glob("wheels/robotframework_roboscopeheal-*.whl"))
        if wheels:
            return wheels[-1]
    return source


# Registry of packages that ship vendored inside RoboScope.
#
# When a user asks the UI to install one of these by NAME (no
# explicit version), the install path resolves to the on-disk
# vendor tree under `backend/vendor/<dir>/` instead of going to
# PyPI. An explicit version request still goes to PyPI — that's
# the "I want to upgrade past what RoboScope ships" override path.
#
# Add entries here when vendoring a new library. The directory
# name MUST be the on-disk folder under `backend/vendor/` and
# needs a `pyproject.toml` at its root so `uv pip install <path>`
# can build a wheel from source.
_SHIPPED_VENDOR_PACKAGES: dict[str, str] = {
    "robotframework-roboscopeheal": "robotframework-roboscopeheal",
}


def _harness_source() -> Path | None:
    """The harness `robotframework-roboscope` (top-level `cli/`, ADR-0004) RoboScope
    runs with, for a session's environment (#113); it is not on PyPI until its
    owner registers it. Tried in this order: the wheel a bundle ships in
    `wheels/` beside `src/`; the source tree beside the backend (development,
    and Docker's `/cli`); else None, and the install asks the index by name."""
    base = Path(__file__).resolve().parents[2]  # backend/, or a bundle's root
    wheels = sorted(base.glob("wheels/robotframework_roboscope-*.whl"))
    if wheels:
        return wheels[-1]
    cli = base.parent / "cli"
    return cli if (cli / "pyproject.toml").is_file() else None


def _shipped_vendor_path(package_name: str) -> Path | None:
    """Return the vendored source path for a shipped package, or
    None when the package isn't shipped with RoboScope OR the
    vendor directory is missing on disk (defensive — a stripped
    release tree shouldn't break PyPI installs of OTHER packages).

    Normalised to lowercase to match `pip`'s case-insensitive
    distribution-name handling.
    """
    if package_name.lower() == "robotframework-roboscope":
        return _harness_source()
    vendor_dir = _SHIPPED_VENDOR_PACKAGES.get(package_name.lower())
    if vendor_dir is None:
        return None
    if vendor_dir == "robotframework-roboscopeheal":
        path = _vendored_heal_path()  # the source tree, or the built wheel in a release bundle
    else:
        path = Path(__file__).resolve().parents[2] / "vendor" / vendor_dir
    if not path.exists():
        logger.warning(
            "_shipped_vendor_path: %s registered but vendor dir "
            "missing at %s — falling back to PyPI",
            package_name,
            path,
        )
        return None
    return path


def _install_vendored_heal_into_venv(venv_path: str, env_id: int) -> None:
    """Seed `robotframework-roboscopeheal` into a freshly-created
    project venv. Non-fatal — heal is opt-in test ergonomics, not a
    runtime requirement for RF itself, so a failure here logs a
    warning instead of failing the whole `create_venv` flow.

    Why install at venv-create time (not at every refresh): users
    who explicitly remove the heal package from their venv via the
    package-management UI shouldn't have it silently re-added on
    every backend restart. Doing this only on the create path makes
    the install user-overridable.

    Why install from the vendored path instead of `pip install
    robotframework-roboscopeheal`: until v0.2 lands on PyPI, the
    name doesn't resolve. Pointing pip at the local source tree is
    the only way to actually get the wheel built and dropped into
    the project venv.
    """
    vendor_path = _vendored_heal_path()
    if not vendor_path.exists():
        # Source-tree-broken edge case (build artefact stripped, dev
        # accidentally deleted the directory) — log and move on.
        # `backend/tests/test_vendored_rfheal_present.py` is the
        # regression watchdog for this; if we reached production
        # without that directory, something more serious is off.
        logger.warning(
            "vendored heal lib missing at %s — skipping auto-install into env %d",
            vendor_path,
            env_id,
        )
        return
    try:
        result = subprocess.run(
            pip_install_cmd(venv_path, str(vendor_path)),
            capture_output=True,
            text=True,
        )
    except Exception:
        logger.warning(
            "vendored heal install raised in env %d; venv usable, user can install manually later",
            env_id,
            exc_info=True,
        )
        return
    if result.returncode != 0:
        logger.warning(
            "vendored heal install failed in env %d (rc=%d): %s",
            env_id,
            result.returncode,
            (result.stderr or result.stdout or "")[:400],
        )
        return
    logger.info("seeded robotframework-roboscopeheal into env %d", env_id)


def is_package_task_active(env_id: int, package_name: str) -> bool:
    """Check whether an install/upgrade task is currently running for this package."""
    return _active_package_tasks.get((env_id, package_name), False)


def _broadcast_package_status(env_id: int, package_name: str, status: str, **extra) -> None:
    """Broadcast a package status change from a sync background thread."""
    from src.main import _event_loop
    from src.websocket.manager import ws_manager

    coro = ws_manager.broadcast_package_status(env_id, package_name, status, **extra)

    if _event_loop and _event_loop.is_running():
        asyncio.run_coroutine_threadsafe(coro, _event_loop)
    else:
        logger.warning("No event loop available to broadcast package %s status", package_name)


def _mark_packages_changed(session, env_id: int) -> None:
    """Update packages_changed_at timestamp on the environment."""
    from datetime import datetime

    env = session.execute(select(Environment).where(Environment.id == env_id)).scalar_one_or_none()
    if env:
        env.packages_changed_at = datetime.now(UTC)


BROWSER_PACKAGE_NAMES = {"robotframework-browser", "robotframework_browser"}
BATTERIES_PACKAGE_NAMES = {"robotframework-browser-batteries", "robotframework_browser_batteries"}
ALL_BROWSER_VARIANTS = BROWSER_PACKAGE_NAMES | BATTERIES_PACKAGE_NAMES


def _is_browser_package(package_name: str) -> bool:
    """Check if a package name refers to robotframework-browser (standard)."""
    return package_name.lower().replace("_", "-") in BROWSER_PACKAGE_NAMES


def _is_batteries_package(package_name: str) -> bool:
    """Check if a package name refers to robotframework-browser-batteries."""
    return package_name.lower().replace("_", "-") in BATTERIES_PACKAGE_NAMES


def _is_any_browser_variant(package_name: str) -> bool:
    """Check if a package is any Browser library variant."""
    normalized = package_name.lower().replace("_", "-")
    return normalized in BROWSER_PACKAGE_NAMES or normalized in BATTERIES_PACKAGE_NAMES


def _get_conflicting_browser_package(env_id: int, package_name: str, session) -> str | None:
    """Return the name of a conflicting browser variant already installed, or None."""
    if not _is_any_browser_variant(package_name):
        return None
    pkgs = (
        session.execute(
            select(EnvironmentPackage).where(
                EnvironmentPackage.environment_id == env_id,
                EnvironmentPackage.install_status.in_(["installed", "installing", "pending"]),
            )
        )
        .scalars()
        .all()
    )
    for p in pkgs:
        if p.package_name.lower().replace("_", "-") != package_name.lower().replace(
            "_", "-"
        ) and _is_any_browser_variant(p.package_name):
            return p.package_name
    return None


def _run_rfbrowser_init(
    venv_path: str,
    env_id: int,
    package_name: str,
    pkg,
    session,
) -> None:
    """Run 'rfbrowser init' after robotframework-browser install/upgrade.

    Downloads Playwright Node.js dependencies and browser binaries.
    On failure, marks the package as failed with an informative error.
    """
    import os

    logger.info("Running rfbrowser init for env %d ...", env_id)
    _broadcast_package_status(env_id, package_name, "initializing")

    try:
        env_vars = os.environ.copy()
        bin_dir = get_venv_bin_dir(venv_path)
        env_vars["PATH"] = bin_dir + os.pathsep + env_vars.get("PATH", "")

        result = subprocess.run(
            rfbrowser_init_cmd(venv_path),
            capture_output=True,
            text=True,
            timeout=600,
            env=env_vars,
        )
        if result.returncode != 0:
            raise subprocess.CalledProcessError(
                result.returncode,
                rfbrowser_init_cmd(venv_path),
                output=result.stdout,
                stderr=result.stderr,
            )

        # Verify node_modules was actually created
        if not check_rfbrowser_initialized(venv_path):
            error_msg = (
                "rfbrowser init completed (exit code 0) but Browser wrapper's "
                "node_modules directory was not created. This usually means "
                "Node.js/npm is installed but failed silently. "
                "Try running 'rfbrowser init' manually in the venv to see details."
            )
            logger.error(error_msg)
            if pkg:
                pkg.install_status = "failed"
                pkg.install_error = error_msg
                session.commit()
                _broadcast_package_status(
                    env_id,
                    package_name,
                    "failed",
                    error=error_msg[:500],
                )
            return  # Don't raise — the install itself succeeded

        logger.info("rfbrowser init completed for env %d", env_id)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        stderr = getattr(exc, "stderr", "") or ""
        raw = stderr or str(exc)
        if any(hint in raw.lower() for hint in ("node", "npm", "npx", "enoent")):
            error_msg = (
                "rfbrowser init failed: Node.js is required but was not found. "
                "Install Node.js 18+ from https://nodejs.org/ — Details: " + raw
            )
        else:
            error_msg = f"rfbrowser init failed: {raw}"
        logger.error(error_msg)
        if pkg:
            pkg.install_status = "failed"
            pkg.install_error = error_msg[:2000]
            session.commit()
            _broadcast_package_status(
                env_id,
                package_name,
                "failed",
                error=error_msg[:500],
            )
        raise


@finishes("environment")  # the assistant's conversations waiting for it go on (#99)
def create_venv(env_id: int) -> dict:
    """Create a virtual environment."""
    from src.environments.venv_utils import validate_python_version

    with get_sync_session() as session:
        env = session.execute(
            select(Environment).where(Environment.id == env_id)
        ).scalar_one_or_none()

        if env is None or env.venv_path is None:
            return {"status": "error", "message": "Environment not found"}

        try:
            # Validate Python version before attempting venv creation
            if env.python_version:
                try:
                    validate_python_version(env.python_version)
                except PythonVersionError as e:
                    logger.error("Invalid Python version for env %d: %s", env_id, e)
                    return {"status": "error", "message": str(e)}

            venv_path = Path(env.venv_path)
            if not venv_path.exists():
                result = subprocess.run(
                    create_venv_cmd(str(venv_path), env.python_version),
                    capture_output=True,
                    text=True,
                )
                if result.returncode != 0:
                    error_msg = result.stderr or result.stdout or "Unknown error"
                    if "No interpreter found" in error_msg or "not found" in error_msg.lower():
                        error_msg = (
                            f"Python {env.python_version} could not be found or installed by uv. "
                            f"Either install Python {env.python_version} manually, or use a "
                            f"supported version (3.9\u20133.13). Details: {error_msg}"
                        )
                    elif "download" in error_msg.lower():
                        error_msg = (
                            f"Failed to download Python {env.python_version}. This version may "
                            f"not be available yet. Details: {error_msg}"
                        )
                    logger.error("venv creation failed for env %d: %s", env_id, error_msg)
                    return {"status": "error", "message": error_msg}

            # Install robotframework by default
            result = subprocess.run(
                pip_install_cmd(str(venv_path), "robotframework"),
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                error_msg = result.stderr or result.stdout or "Unknown error"
                if (
                    "No matching distribution" in error_msg
                    or "requires-python" in error_msg.lower()
                ):
                    error_msg = (
                        f"robotframework is not yet available for Python {env.python_version}. "
                        f"Consider using Python 3.12 or 3.13 instead. Details: {error_msg}"
                    )
                logger.error("robotframework install failed for env %d: %s", env_id, error_msg)
                return {"status": "error", "message": error_msg}

            # Story HEAL-VENDORED phase-2 — also seed the heal library
            # so the user's test cases can use `Library RoboScopeHeal` +
            # `Heal Click` immediately on a fresh project venv, without
            # an extra UI roundtrip. Installs from the vendored source
            # tree (`backend/vendor/robotframework-roboscopeheal/`) for
            # the same reason backend/pyproject.toml's
            # `[tool.uv.sources]` does: PyPI publication isn't done yet
            # and the vendored copy travels with every RoboScope clone /
            # release ZIP.
            #
            # Non-fatal: a failure here logs a warning but doesn't fail
            # the whole venv creation — the heal library is an
            # opt-in test ergonomics layer, not a runtime requirement
            # for RF itself. Users who explicitly removed it from
            # their venv have the option to keep it gone (we don't
            # re-add on subsequent installs; this branch runs only at
            # `create_venv` time, see `_install_vendored_heal_into_venv`
            # docstring).
            _install_vendored_heal_into_venv(str(venv_path), env_id)

            logger.info("Created venv at %s", venv_path)
            return {"status": "success", "message": f"Created venv at {venv_path}"}
        except Exception as exc:
            logger.exception("Failed to create venv for env %d", env_id)
            return {"status": "error", "message": str(exc)}


def _mark_install_failed(session, env_id: int, package_name: str, error: str) -> None:
    """Store why a package was not installed; without it the UI shows "installing" forever."""
    pkg = (
        session.execute(
            select(EnvironmentPackage).where(
                EnvironmentPackage.environment_id == env_id,
                EnvironmentPackage.package_name == package_name,
            )
        )
        .scalars()
        .first()
    )
    if pkg:
        pkg.install_status = "failed"
        pkg.install_error = error[:2000]
        session.commit()
        _broadcast_package_status(env_id, package_name, "failed", error=error[:500])


def _install_batteries_browser(venv_path: str, env_id: int, package_name: str) -> str | None:
    """Download Chromium for robotframework-browser-batteries; the error, or None.

    Never fails the package: the library is installed and usable with a browser of the
    host. Without a download the UI offers to run it again (`needs_rfbrowser_init`).
    """
    logger.info("Downloading Chromium for env %d ...", env_id)
    _broadcast_package_status(env_id, package_name, "initializing")
    error = None
    try:
        result = subprocess.run(
            rfbrowser_init_cmd(venv_path, batteries=True),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=600,
        )
        if result.returncode != 0:
            error = (result.stderr or result.stdout or "unknown error")[-2000:]
    except (OSError, subprocess.TimeoutExpired) as exc:
        error = str(exc)
    if error:
        logger.warning("Chromium download failed for env %d: %s", env_id, error)
    _broadcast_package_status(env_id, package_name, "installed")
    return error


def pinned(package_name: str) -> str:
    """The requirement for a package named without a version (`PINNED_VERSIONS`)."""
    from src.explorer.library_mapping import PINNED_VERSIONS

    version = PINNED_VERSIONS.get(package_name.lower().replace("_", "-"))
    return f"{package_name}=={version}" if version else package_name


@finishes("package")  # waiting conversations go on (#100)
def install_package(env_id: int, package_name: str, version: str | None = None) -> dict:
    """Install a pip package in an environment's virtualenv."""
    _active_package_tasks[(env_id, package_name)] = True
    try:
        return _install_package_inner(env_id, package_name, version)
    finally:
        _active_package_tasks.pop((env_id, package_name), None)


def _install_package_inner(env_id: int, package_name: str, version: str | None = None) -> dict:
    """Inner install logic."""
    with get_sync_session() as session:
        env = session.execute(
            select(Environment).where(Environment.id == env_id)
        ).scalar_one_or_none()

        if env is None or env.venv_path is None:
            return {"status": "error", "message": "Environment not found or no venv"}

        # Auto-create venv if it doesn't exist
        venv_path = Path(env.venv_path)
        if not venv_path.exists() and not is_managed_venv(env.venv_path):
            return {"status": "error", "message": f"Python environment not found: {venv_path}"}
        if not venv_path.exists():
            logger.info("venv missing for env %d, creating %s", env_id, venv_path)
            try:
                result = subprocess.run(
                    create_venv_cmd(str(venv_path), env.python_version),
                    capture_output=True,
                    text=True,
                )
                error = result.stderr or result.stdout if result.returncode != 0 else None
            except (OSError, PythonVersionError) as exc:  # e.g. uv not found
                error = str(exc)
            if error is not None:
                error_msg = f"Failed to create venv: {error}"
                logger.error(error_msg)
                _mark_install_failed(session, env_id, package_name, error_msg)
                return {"status": "error", "message": error_msg}
            # A venv we just created is FRESH by definition — seed the
            # vendored heal library like `create_venv` does, so the
            # HEAL-VENDORED day-one promise also holds when the venv
            # materialises lazily on the first package install. The
            # "don't re-add after the user removed it" rule only
            # applies to installs into EXISTING venvs, which this
            # branch never touches.
            _install_vendored_heal_into_venv(str(venv_path), env_id)

        # Mark as installing
        pkg = (
            session.execute(
                select(EnvironmentPackage).where(
                    EnvironmentPackage.environment_id == env_id,
                    EnvironmentPackage.package_name == package_name,
                )
            )
            .scalars()
            .first()
        )

        if pkg:
            pkg.install_status = "installing"
            pkg.install_error = None
            session.commit()
            _broadcast_package_status(env_id, package_name, "installing")

        try:
            # Shipped-with-RoboScope packages: when the UI asks for an
            # install with NO explicit version, resolve to the vendored
            # source tree on disk instead of going to PyPI. The package
            # may not be on PyPI yet (RoboScopeHeal isn't, today) OR
            # PyPI may have a version that diverges from what this
            # RoboScope release was tested against — the vendored copy
            # is the deterministic ship-with-RoboScope answer.
            # An explicit version request bypasses the vendor and goes
            # to PyPI as usual: that's the "I want to upgrade past what
            # RoboScope ships" path, and it should only succeed once
            # PyPI actually carries the package.
            shipped_path = _shipped_vendor_path(package_name) if version is None else None
            if shipped_path is not None:
                pkg_spec = str(shipped_path)
                logger.info(
                    "install_package: resolving %s (no version) to vendored source at %s (env %d)",
                    package_name,
                    shipped_path,
                    env_id,
                )
            else:
                pkg_spec = f"{package_name}=={version}" if version else pinned(package_name)

            subprocess.run(
                pip_install_cmd(
                    env.venv_path,
                    pkg_spec,
                    index_url=env.index_url,
                    extra_index_url=env.extra_index_url,
                ),
                check=True,
                capture_output=True,
                text=True,
            )

            # Get installed version
            show_result = subprocess.run(
                pip_show_cmd(env.venv_path, package_name),
                capture_output=True,
                text=True,
            )
            installed_version = None
            for line in show_result.stdout.splitlines():
                if line.startswith("Version:"):
                    installed_version = line.split(":", 1)[1].strip()
                    break

            # Update DB record — success
            if pkg:
                pkg.installed_version = installed_version
                pkg.install_status = "installed"
                pkg.install_error = None
                session.commit()
                _broadcast_package_status(
                    env_id,
                    package_name,
                    "installed",
                    installed_version=installed_version,
                )

            logger.info("Installed %s==%s in env %d", package_name, installed_version, env_id)
            _mark_packages_changed(session, env_id)
            session.commit()

            if _is_batteries_package(package_name):
                _install_batteries_browser(env.venv_path, env_id, package_name)
            # Auto-init rfbrowser after robotframework-browser install
            elif _is_browser_package(package_name):
                _run_rfbrowser_init(env.venv_path, env_id, package_name, pkg, session)
                # Warn if Docker image needs rebuild
                if env.docker_image:
                    _broadcast_package_status(
                        env_id,
                        package_name,
                        "warning",
                        warning=(
                            "robotframework-browser was initialized in the local venv, "
                            "but the Docker image needs rebuilding to include Node.js "
                            "and browser binaries. Go to Package Manager → Build Docker Image."
                        ),
                    )

            return {"status": "success", "package": package_name, "version": installed_version}
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr or str(e)
            logger.error("pip install failed: %s", error_msg)
            if pkg:
                pkg.install_status = "failed"
                pkg.install_error = error_msg[:2000]
                session.commit()
                _broadcast_package_status(
                    env_id,
                    package_name,
                    "failed",
                    error=error_msg[:500],
                )
            return {"status": "error", "message": error_msg}
        except Exception as exc:
            error_msg = str(exc)
            logger.exception("Failed to install package %s in env %d", package_name, env_id)
            if pkg:
                pkg.install_status = "failed"
                pkg.install_error = error_msg[:2000]
                session.commit()
                _broadcast_package_status(
                    env_id,
                    package_name,
                    "failed",
                    error=error_msg[:500],
                )
            return {"status": "error", "message": error_msg}


@finishes("package")  # waiting conversations go on (#100)
def upgrade_package(env_id: int, package_name: str) -> dict:
    """Upgrade a pip package to its latest version."""
    _active_package_tasks[(env_id, package_name)] = True
    try:
        return _upgrade_package_inner(env_id, package_name)
    finally:
        _active_package_tasks.pop((env_id, package_name), None)


def _upgrade_package_inner(env_id: int, package_name: str) -> dict:
    """Inner upgrade logic."""
    with get_sync_session() as session:
        env = session.execute(
            select(Environment).where(Environment.id == env_id)
        ).scalar_one_or_none()

        if env is None or env.venv_path is None:
            return {"status": "error", "message": "Environment not found or no venv"}

        # Mark as installing
        pkg = (
            session.execute(
                select(EnvironmentPackage).where(
                    EnvironmentPackage.environment_id == env_id,
                    EnvironmentPackage.package_name == package_name,
                )
            )
            .scalars()
            .first()
        )

        if pkg:
            pkg.install_status = "installing"
            pkg.install_error = None
            session.commit()
            _broadcast_package_status(env_id, package_name, "installing")

        try:
            subprocess.run(
                pip_install_cmd(
                    env.venv_path,
                    "--upgrade",
                    pinned(package_name),
                    index_url=env.index_url,
                    extra_index_url=env.extra_index_url,
                ),
                check=True,
                capture_output=True,
                text=True,
            )

            # Get installed version
            show_result = subprocess.run(
                pip_show_cmd(env.venv_path, package_name),
                capture_output=True,
                text=True,
            )
            installed_version = None
            for line in show_result.stdout.splitlines():
                if line.startswith("Version:"):
                    installed_version = line.split(":", 1)[1].strip()
                    break

            # Update DB record — success
            if pkg:
                pkg.installed_version = installed_version
                pkg.install_status = "installed"
                pkg.install_error = None
                session.commit()
                _broadcast_package_status(
                    env_id,
                    package_name,
                    "installed",
                    installed_version=installed_version,
                )

            logger.info("Upgraded %s to %s in env %d", package_name, installed_version, env_id)
            _mark_packages_changed(session, env_id)
            session.commit()

            if _is_batteries_package(package_name):  # a new Playwright wants its own Chromium
                _install_batteries_browser(env.venv_path, env_id, package_name)
            # Auto-init rfbrowser after robotframework-browser upgrade
            elif _is_browser_package(package_name):
                _run_rfbrowser_init(env.venv_path, env_id, package_name, pkg, session)
                # Warn if Docker image needs rebuild
                if env.docker_image:
                    _broadcast_package_status(
                        env_id,
                        package_name,
                        "warning",
                        warning=(
                            "robotframework-browser was initialized in the local venv, "
                            "but the Docker image needs rebuilding to include Node.js "
                            "and browser binaries. Go to Package Manager → Build Docker Image."
                        ),
                    )

            return {"status": "success", "package": package_name, "version": installed_version}
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr or str(e)
            logger.error("pip upgrade failed: %s", error_msg)
            if pkg:
                pkg.install_status = "failed"
                pkg.install_error = error_msg[:2000]
                session.commit()
                _broadcast_package_status(
                    env_id,
                    package_name,
                    "failed",
                    error=error_msg[:500],
                )
            return {"status": "error", "message": error_msg}
        except Exception as exc:
            error_msg = str(exc)
            logger.exception("Failed to upgrade %s in env %d", package_name, env_id)
            if pkg:
                pkg.install_status = "failed"
                pkg.install_error = error_msg[:2000]
                session.commit()
                _broadcast_package_status(
                    env_id,
                    package_name,
                    "failed",
                    error=error_msg[:500],
                )
            return {"status": "error", "message": error_msg}


def _check_docker_disk_space(
    client: "docker.DockerClient",  # type: ignore[name-defined]  # noqa: F821
    env_id: int,
    log_lines: list[str],
    has_browser: bool = False,
) -> None:
    """Check available disk space in Docker and warn if low."""
    try:
        result = client.containers.run(
            "alpine",
            "df -h /",
            remove=True,
            stderr=True,
        )
        # Parse output: "overlay  2.9G  2.4G  464.0M  84%  /"
        for raw_line in result.decode().strip().splitlines():
            parts = raw_line.split()
            if len(parts) >= 4 and parts[0] != "Filesystem":
                avail = parts[3]
                # Parse available space to MB
                avail_mb = 0.0
                if avail.endswith("G"):
                    avail_mb = float(avail[:-1]) * 1024
                elif avail.endswith("M"):
                    avail_mb = float(avail[:-1])
                elif avail.endswith("K"):
                    avail_mb = float(avail[:-1]) / 1024

                # Browser packages need ~1.5 GB, normal builds ~500 MB
                threshold_mb = 2048 if has_browser else 1024
                threshold_label = "2 GB" if has_browser else "1 GB"

                info = f"Docker disk: {avail} available"
                log_lines.append(info)
                _broadcast_docker_build_log(env_id, info)

                if avail_mb < threshold_mb:
                    warning = (
                        f"WARNING: Low disk space ({avail} free, "
                        f"recommended: >{threshold_label}"
                        f"{' for robotframework-browser' if has_browser else ''})."
                        " Run 'docker system prune -a' to free space."
                    )
                    log_lines.append(warning)
                    _broadcast_docker_build_log(env_id, warning)
                break
    except Exception:
        pass  # Non-critical — don't block the build


def _broadcast_docker_build_log(env_id: int, line: str, done: bool = False) -> None:
    """Broadcast a Docker build log line from a sync background thread."""
    from src.main import _event_loop
    from src.websocket.manager import ws_manager

    coro = ws_manager.broadcast_docker_build_log(env_id, line, done=done)

    if _event_loop and _event_loop.is_running():
        asyncio.run_coroutine_threadsafe(coro, _event_loop)
    else:
        logger.warning("No event loop available to broadcast docker build log for env %d", env_id)


@finishes("docker")  # waiting conversations go on (#100)
def build_docker_image(env_id: int) -> dict:
    """Build a Docker image for an environment with all its packages."""
    import io
    import tarfile

    with get_sync_session() as session:
        env = session.execute(
            select(Environment).where(Environment.id == env_id)
        ).scalar_one_or_none()

        if env is None:
            return {"status": "error", "message": "Environment not found"}

        # Mark as building, clear previous log
        env.docker_build_status = "building"
        env.docker_build_error = None
        env.docker_build_log = None
        session.commit()

        packages = (
            session.execute(
                select(EnvironmentPackage).where(EnvironmentPackage.environment_id == env_id)
            )
            .scalars()
            .all()
        )

        try:
            from src.environments.service import generate_dockerfile

            pkg_specs = []
            for pkg in packages:
                if pkg.version:
                    pkg_specs.append(f"{pkg.package_name}=={pkg.version}")
                else:
                    pkg_specs.append(pkg.package_name)

            # Always include robotframework — it's required to run tests
            if not any(s.split("==")[0].lower() == "robotframework" for s in pkg_specs):
                pkg_specs.insert(0, "robotframework")

            # Story V15.5: a user-edited/imported Dockerfile wins over the generated one.
            dockerfile_content = env.dockerfile_override or generate_dockerfile(
                python_version=env.python_version or "3.12",
                packages=pkg_specs,
            )

            # Story REFACTOR-1 — shared bootstrap helper.
            from src.docker_client import get_docker_client

            client = get_docker_client()

            # Build image from in-memory tarball
            dockerfile_bytes = dockerfile_content.encode("utf-8")
            f = io.BytesIO()
            with tarfile.open(fileobj=f, mode="w") as tar:
                info = tarfile.TarInfo(name="Dockerfile")
                info.size = len(dockerfile_bytes)
                tar.addfile(info, io.BytesIO(dockerfile_bytes))
            f.seek(0)

            safe_name = env.name.lower().replace(" ", "-")
            tag = f"roboscope/{safe_name}:latest"

            logger.info("Building Docker image %s for env %d", tag, env_id)

            # Pre-build info
            log_lines: list[str] = []
            # A saved Dockerfile decides its own base image — only the
            # generated one follows the package list.
            has_browser = not env.dockerfile_override and any(
                _is_browser_package(s.split("==")[0]) for s in pkg_specs
            )
            _check_docker_disk_space(client, env_id, log_lines, has_browser=has_browser)
            if has_browser:
                msg = (
                    "Using Playwright base image (~2 GB). "
                    "Step 1 may take several minutes on first build."
                )
                log_lines.append(msg)
                _broadcast_docker_build_log(env_id, msg)

            resp = client.api.build(
                fileobj=f,
                custom_context=True,
                tag=tag,
                rm=True,
                decode=True,
            )
            for chunk in resp:
                if "stream" in chunk:
                    line = chunk["stream"].rstrip("\n")
                    if line:
                        log_lines.append(line)
                        _broadcast_docker_build_log(env_id, line)
                elif "error" in chunk:
                    error_msg = chunk["error"].rstrip("\n")
                    log_lines.append(f"ERROR: {error_msg}")
                    _broadcast_docker_build_log(env_id, f"ERROR: {error_msg}")
                    raise RuntimeError(error_msg)

            # Clean up dangling images from previous builds
            try:
                pruned = client.images.prune(filters={"dangling": True})
                reclaimed = pruned.get("SpaceReclaimed", 0)
                if reclaimed > 0:
                    mb = reclaimed / 1024 / 1024
                    msg = f"Cleaned up old images ({mb:.0f} MB freed)"
                    log_lines.append(msg)
                    _broadcast_docker_build_log(env_id, msg)
            except Exception:
                pass  # Non-critical

            # Signal completion
            _broadcast_docker_build_log(env_id, "", done=True)

            # Update environment's docker_image in DB
            from datetime import datetime

            env.docker_image = tag
            env.docker_image_custom = False  # a RoboScope build switches back to managed
            env.docker_image_built_at = datetime.now(UTC)
            env.docker_build_status = "success"
            env.docker_build_error = None
            env.docker_build_log = "\n".join(log_lines)
            session.commit()

            logger.info("Built Docker image %s for env %d", tag, env_id)
            return {"status": "success", "image_tag": tag}

        except Exception as exc:
            logger.exception("Failed to build Docker image for env %d", env_id)
            error_msg = _enrich_docker_error(str(exc))
            env.docker_build_status = "error"
            env.docker_build_error = error_msg[:2000]
            env.docker_build_log = "\n".join(log_lines) if "log_lines" in locals() else None
            session.commit()
            _broadcast_docker_build_log(env_id, f"ERROR: {error_msg}", done=True)
            return {"status": "error", "message": error_msg}


def _enrich_docker_error(error: str) -> str:
    """Add actionable hints to common Docker errors."""
    lower = error.lower()
    if "no space left on device" in lower:
        # Try to get disk usage info
        disk_info = ""
        try:
            out = subprocess.check_output(
                [
                    "docker",
                    "system",
                    "df",
                    "--format",
                    "{{.Type}}: {{.Size}} ({{.Reclaimable}} reclaimable)",
                ],
                text=True,
                timeout=5,
            ).strip()
            disk_info = f"\n\nDocker disk usage:\n{out}"
        except Exception:
            pass
        return (
            f"{error}\n\n"
            "Docker has run out of disk space. "
            "Run 'docker system prune' in a terminal to free up space "
            "(removes stopped containers and unused images). "
            "For a more aggressive cleanup: 'docker system prune -a'"
            f"{disk_info}"
        )
    if "connection refused" in lower or "cannot connect" in lower:
        return f"{error}\n\nCannot connect to Docker. Make sure Docker Desktop is running."
    return error


@finishes("rfbrowser")  # waiting conversations go on (#100)
def rfbrowser_init_task(env_id: int) -> dict:
    """Run 'rfbrowser init' for an environment (standalone task)."""
    with get_sync_session() as session:
        env = session.execute(
            select(Environment).where(Environment.id == env_id)
        ).scalar_one_or_none()
        if env is None or env.venv_path is None:
            return {"status": "error", "message": "Environment not found"}

        installed_packages = (
            session.execute(
                select(EnvironmentPackage).where(
                    EnvironmentPackage.environment_id == env_id,
                    EnvironmentPackage.install_status == "installed",
                )
            )
            .scalars()
            .all()
        )
        browser_pkg = next(
            (p for p in installed_packages if _is_browser_package(p.package_name)),
            None,
        )
        batteries = next(
            (p for p in installed_packages if _is_batteries_package(p.package_name)), None
        )
        if browser_pkg is None and batteries is not None:
            error = _install_batteries_browser(env.venv_path, env_id, batteries.package_name)
            return {"status": "error", "message": error} if error else {"status": "success"}

        try:
            _run_rfbrowser_init(
                env.venv_path,
                env_id,
                browser_pkg.package_name if browser_pkg else "robotframework-browser",
                browser_pkg,
                session,
            )
            if browser_pkg:
                session.commit()
            return {"status": "success"}
        except Exception as exc:
            return {"status": "error", "message": str(exc)}


def introspect_keywords_task(env_id: int) -> dict:
    """Background task: run libdoc over the environment's installed libraries
    and persist the keyword cache (Story: Flow Editor — libdoc-per-environment
    discovery). Safe to call repeatedly; it only re-introspects what's there."""
    import json as _json

    from src.environments.service import rebuild_keyword_cache

    with get_sync_session() as session:
        cache = rebuild_keyword_cache(session, env_id)
        if cache is None:
            return {"status": "error", "message": "Environment not found"}
        try:
            count = len(_json.loads(cache.keywords_json or "[]"))
        except (ValueError, TypeError):
            count = 0
        return {"status": cache.status, "count": count}


@finishes("package")  # waiting conversations go on (#100)
def uninstall_package(env_id: int, package_name: str) -> dict:
    """Uninstall a pip package from an environment's virtualenv."""
    with get_sync_session() as session:
        env = session.execute(
            select(Environment).where(Environment.id == env_id)
        ).scalar_one_or_none()

        if env is None or env.venv_path is None:
            return {"status": "error", "message": "Environment not found or no venv"}

        try:
            subprocess.run(
                pip_uninstall_cmd(env.venv_path, package_name),
                check=True,
                capture_output=True,
                text=True,
            )
            logger.info("Uninstalled %s from env %d", package_name, env_id)
            _mark_packages_changed(session, env_id)
            session.commit()
            return {"status": "success", "message": f"Uninstalled {package_name}"}
        except subprocess.CalledProcessError as e:
            logger.error("pip uninstall failed: %s", e.stderr)
            return {"status": "error", "message": e.stderr}
