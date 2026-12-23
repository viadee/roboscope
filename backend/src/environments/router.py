"""Environment management API endpoints."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.auth.constants import ROLE_HIERARCHY, Role
from src.auth.dependencies import get_current_user, require_role
from src.auth.models import User
from src.database import get_db
from src.environments.models import Environment, EnvironmentKeywordCache, EnvironmentPackage
from src.environments.schemas import (
    DockerfileUpdate,
    EnvCreate,
    EnvResponse,
    EnvUpdate,
    EnvVarCreate,
    EnvVarResponse,
    EnvVarUpdate,
    KeywordCacheResponse,
    PackageCreate,
    PackageResponse,
    PyPISearchResult,
)
from src.environments.service import (
    add_package,
    add_variable,
    clone_environment,
    create_environment,
    delete_environment,
    delete_variable,
    generate_dockerfile,
    get_environment,
    get_keyword_cache,
    get_variable,
    keyword_cache_is_fresh,
    list_environments,
    list_packages,
    list_variables,
    pip_list_installed,
    remove_package,
    search_pypi,
    update_environment,
    update_variable,
    variable_key_taken,
)
from src.governance.dependencies import require_package_op
from src.task_executor import TaskDispatchError, dispatch_task

logger = logging.getLogger("roboscope.environments")

router = APIRouter()


@router.get("", response_model=list[EnvResponse])
def get_environments(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """List all environments."""
    return list_environments(db)


@router.post("", response_model=EnvResponse, status_code=status.HTTP_201_CREATED)
def add_environment(
    data: EnvCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.EDITOR)),
):
    """Create a new environment."""
    from src.environments.venv_utils import (
        PythonVersionError,
        check_python_version_compatibility,
        validate_python_version,
    )

    # Validate and normalize python version
    try:
        data.python_version = validate_python_version(data.python_version)
    except PythonVersionError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)) from e

    # Pointing an environment at an arbitrary interpreter on the server
    # (RoboScope's own, or an imported venv path) is a host-level decision:
    # ADMIN only, and the path must hold a runnable Python.
    if (
        data.venv_mode != "managed"
        and ROLE_HIERARCHY.get(Role(current_user.role), -1) < ROLE_HIERARCHY[Role.ADMIN]
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can use the RoboScope interpreter or import an existing venv",
        )
    try:
        env = create_environment(db, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)) from e

    if data.venv_mode != "managed":
        # Imported / own interpreter: used as-is, nothing to create or seed.
        db.commit()
        return EnvResponse.model_validate(env)

    # Eagerly create the venv (which also seeds the vendored
    # RoboScopeHeal library — HEAL-VENDORED promises heal on day one
    # for EVERY fresh environment, not only `/setup-default`).
    # Without this, the venv only materialises lazily on the first
    # package install, which skips the heal seed entirely.
    # Commit BEFORE dispatch: the background thread uses its own
    # session and would not see the uncommitted row.
    db.commit()
    try:
        from src.environments.tasks import create_venv

        dispatch_task(create_venv, env.id)
    except TaskDispatchError as e:
        logger.error("Failed to dispatch venv creation for env %d: %s", env.id, e)

    # Check for compatibility warnings
    warning = check_python_version_compatibility(data.python_version)
    response = EnvResponse.model_validate(env)
    if warning:
        response.python_version_warning = warning.message
    return response


# Default RF packages for quick setup (batteries = no Node.js needed; Chromium is downloaded after the install)
DEFAULT_RF_PACKAGES = [
    "robotframework",
    "robotframework-seleniumlibrary",
    "robotframework-browser-batteries",
    "robotframework-requests",
]


@router.post("/setup-default", response_model=EnvResponse, status_code=status.HTTP_201_CREATED)
def setup_default_environment(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_package_op("install")),
):
    """Create a default environment with essential Robot Framework libraries."""
    # Check if roboscope-default already exists
    result = db.execute(select(Environment).where(Environment.name == "roboscope-default"))
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Default environment 'roboscope-default' already exists",
        )

    env = create_environment(
        db,
        EnvCreate(
            name="roboscope-default",
            python_version="3.12",
            is_default=True,
            description="Default environment with essential Robot Framework libraries",
        ),
        current_user.id,
    )

    for pkg_name in DEFAULT_RF_PACKAGES:
        add_package(db, env.id, PackageCreate(package_name=pkg_name))

    # Detect Docker availability and configure accordingly
    docker_available = _is_docker_available()
    if docker_available:
        env.default_runner_type = "docker"
        logger.info("Docker detected — default environment will use Docker runner")

    db.commit()

    # Dispatch venv creation first, then package installs (FIFO queue)
    try:
        from src.environments.tasks import (
            build_docker_image,
            create_venv,
        )
        from src.environments.tasks import (
            install_package as install_package_task,
        )

        dispatch_task(create_venv, env.id)
        for pkg_name in DEFAULT_RF_PACKAGES:
            dispatch_task(install_package_task, env.id, pkg_name, None)

        # If Docker is available, queue a Docker image build after packages
        if docker_available:
            dispatch_task(build_docker_image, env.id)
    except TaskDispatchError as e:
        logger.error("Failed to dispatch default env tasks: %s", e)

    return env


def _is_docker_available() -> bool:
    """Check if Docker is available on this system."""
    import subprocess as _sp

    try:
        result = _sp.run(
            ["docker", "info"],
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0
    except Exception:
        return False


@router.get("/{env_id}", response_model=EnvResponse)
def get_env(
    env_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Get environment details."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    return env


@router.patch("/{env_id}", response_model=EnvResponse)
def patch_env(
    env_id: int,
    data: EnvUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.EDITOR)),
):
    """Update an environment."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    # Story V15.5: choosing which image runs the tests is the same trust level
    # as building one — gate changes to the image behind the docker_build op.
    changes = data.model_dump(exclude_unset=True)
    image_changed = any(
        k in changes and changes[k] != getattr(env, k)
        for k in ("docker_image", "docker_image_custom")
    )
    if image_changed:
        require_package_op("docker_build")(request, db, current_user)
    if changes.get("docker_image_custom") and not changes.get("docker_image", env.docker_image):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A custom image requires an image reference",
        )
    return update_environment(db, env, data)


@router.delete("/{env_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_env(
    env_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Delete an environment."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    delete_environment(db, env)


@router.post("/{env_id}/clone", response_model=EnvResponse, status_code=status.HTTP_201_CREATED)
def clone_env(
    env_id: int,
    new_name: str = Query(..., min_length=1, max_length=255),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.EDITOR)),
):
    """Clone an environment."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    return clone_environment(db, env, new_name, current_user.id)


# --- Docker Image ---


@router.get("/{env_id}/dockerfile", response_class=PlainTextResponse)
def get_dockerfile(
    env_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(Role.EDITOR)),
):
    """Return the environment's Dockerfile: the user override when set,
    otherwise one generated from the packages."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    if env.dockerfile_override:
        return PlainTextResponse(env.dockerfile_override)

    packages = list_packages(db, env_id)
    if not packages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Environment has no packages",
        )

    pkg_specs = []
    for pkg in packages:
        if pkg.version:
            pkg_specs.append(f"{pkg.package_name}=={pkg.version}")
        else:
            pkg_specs.append(pkg.package_name)

    content = generate_dockerfile(
        python_version=env.python_version or "3.12",
        packages=pkg_specs,
    )
    return PlainTextResponse(content)


@router.put("/{env_id}/dockerfile", response_model=EnvResponse)
def put_dockerfile(
    env_id: int,
    data: DockerfileUpdate,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_package_op("docker_build")),
):
    """Save a user-edited/imported Dockerfile (Story V15.5); null or empty
    content resets to the generated one. Gated like a build: the Dockerfile's
    RUN steps execute on the Docker host at build time."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    env.dockerfile_override = data.content
    db.commit()
    db.refresh(env)
    return env


@router.post("/{env_id}/docker-build")
def docker_build(
    env_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_package_op("docker_build")),
):
    """Build a Docker image for this environment."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")

    # 2.3: skip re-dispatch if a build is already in flight — without
    # this, rapid double-clicks (or a slow first click retried) queue
    # duplicate build tasks on the single-worker executor. Mirrors the
    # keyword-introspection 120s in-flight guard; Docker builds run much
    # longer, so the window is wider.
    if env.docker_build_status == "building" and env.updated_at is not None:
        from datetime import UTC, datetime, timedelta

        age = datetime.now(UTC) - env.updated_at.replace(tzinfo=UTC)
        if age < timedelta(seconds=600):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A Docker build is already in progress for this environment.",
            )

    if not env.dockerfile_override and not list_packages(db, env_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Environment has no packages",
        )

    db.commit()

    safe_name = env.name.lower().replace(" ", "-")
    image_tag = f"roboscope/{safe_name}:latest"

    try:
        from src.environments.tasks import build_docker_image

        dispatch_task(build_docker_image, env_id)
    except TaskDispatchError as e:
        logger.error("Failed to dispatch Docker build: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Task dispatch failed: {e}",
        ) from e

    return {"status": "building", "image_tag": image_tag}


@router.post("/{env_id}/docker-build-dismiss")
def dismiss_docker_build_error(
    env_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(Role.EDITOR)),
):
    """Dismiss the Docker build error/success status."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    env.docker_build_status = None
    env.docker_build_error = None
    db.commit()
    return {"status": "ok"}


# --- Packages ---

# Popular Robot Framework libraries for quick install.
#
# `shipped_with_roboscope: True` marks libraries that ship vendored
# inside RoboScope itself — they're auto-installed into every fresh
# project venv (see `environments/tasks.py::create_venv`), so an
# explicit install request from the UI should resolve to the
# vendored source path rather than PyPI (which may not have the
# package yet, or may have a different / older version than what
# RoboScope was tested against). The frontend renders these with a
# "ships with RoboScope" badge instead of a regular install button.
POPULAR_RF_LIBRARIES = [
    {"name": "robotframework", "description": "Robot Framework core"},
    {"name": "robotframework-seleniumlibrary", "description": "Web testing with Selenium"},
    {
        "name": "robotframework-browser",
        "description": "Web testing with Playwright (requires Node.js + rfbrowser init)",
        "group": "browser",
        "variant": "standard",
    },
    {
        "name": "robotframework-browser-batteries",
        "description": "Web testing with Playwright — self-contained, no Node.js needed",
        "group": "browser",
        "variant": "batteries",
    },
    {
        "name": "robotframework-roboscopeheal",
        "description": (
            "Self-healing locators for Browser library — ships with RoboScope "
            "(auto-installed in every project venv), upgradable from PyPI once published"
        ),
        "shipped_with_roboscope": True,
    },
    {
        "name": "robotframework-platynui",
        "description": "Windows desktop testing — runs what the desktop recorder records",
    },
    {"name": "robotframework-requests", "description": "HTTP API testing"},
    {"name": "robotframework-databaselibrary", "description": "Database testing"},
    {"name": "robotframework-sshlibrary", "description": "SSH connections"},
    {"name": "robotframework-excellibrary", "description": "Excel file handling"},
    {"name": "robotframework-jsonlibrary", "description": "JSON handling"},
    {"name": "robotframework-faker", "description": "Test data generation"},
    {"name": "robotframework-pabot", "description": "Parallel test execution"},
    {"name": "robotframework-datadriver", "description": "Data-driven testing"},
    {"name": "robotframework-archiver", "description": "Test archiving"},
    {"name": "RESTinstance", "description": "REST API testing"},
    {"name": "robotframework-crypto", "description": "Encryption utilities"},
    {"name": "rpaframework", "description": "RPA libraries collection"},
]


@router.get("/packages/popular")
def get_popular_packages(
    _current_user: User = Depends(get_current_user),
):
    """Get list of popular Robot Framework libraries."""
    return POPULAR_RF_LIBRARIES


@router.get("/packages/search", response_model=list[PyPISearchResult])
def search_packages(
    q: str = Query(..., min_length=2, max_length=100),
    _current_user: User = Depends(get_current_user),
):
    """Search PyPI for packages."""
    return search_pypi(q)


@router.get("/{env_id}/packages", response_model=list[PackageResponse])
def get_packages(
    env_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """List packages in an environment."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")

    packages = list_packages(db, env_id)

    # Check rfbrowser init status for standard browser package
    from src.environments.tasks import _is_batteries_package, _is_browser_package
    from src.environments.venv_utils import (
        check_batteries_browser_installed,
        check_rfbrowser_initialized,
    )

    has_standard_browser = any(
        _is_browser_package(p.package_name) and p.install_status == "installed" for p in packages
    )
    rfbrowser_ok = (
        check_rfbrowser_initialized(env.venv_path)
        if has_standard_browser and env.venv_path
        else False
    )

    results = []
    for p in packages:
        resp = PackageResponse.model_validate(p)
        if p.install_status == "installed":
            if _is_browser_package(p.package_name):
                # Standard browser needs rfbrowser init
                resp.rfbrowser_status = "ok" if rfbrowser_ok else "needed"
                resp.needs_rfbrowser_init = not rfbrowser_ok
            elif _is_batteries_package(p.package_name):
                # Batteries brings Node.js but no browser: that is a download of its own
                ok = bool(env.venv_path) and check_batteries_browser_installed(env.venv_path)
                resp.rfbrowser_status = "ok" if ok else "needed"
                resp.needs_rfbrowser_init = not ok
        results.append(resp)

    return results


@router.get("/{env_id}/packages/installed")
def get_installed_packages(
    env_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """List all pip-installed packages in an environment's venv."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    return pip_list_installed(env.venv_path)


@router.get("/{env_id}/packages/rf-libraries")
def get_rf_libraries(
    env_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Scan installed packages and return those that are Robot Framework keyword libraries.

    Each result includes the PyPI package name, version, the RF library name
    to use in ``*** Settings ***``, and whether identification is ``known``
    or ``heuristic``.
    """
    from src.explorer.library_mapping import identify_rf_libraries

    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    installed = pip_list_installed(env.venv_path)
    return identify_rf_libraries(installed)


@router.get("/{env_id}/keywords", response_model=KeywordCacheResponse)
def get_environment_keywords(
    env_id: int,
    refresh: bool = Query(False, description="Force re-introspection"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Keywords (standard + third-party) discovered via ``robot.libdoc`` for an
    environment's installed libraries — offline-first, no rf-mcp required.

    Returns the cached result immediately when fresh. On a cache miss / stale
    digest / ``refresh=true`` it dispatches a background re-introspection and
    returns the current (possibly stale or empty) cache with status
    ``building`` so the caller can render what's there and poll for the rest.
    """
    import json

    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")

    cache = get_keyword_cache(db, env_id)
    fresh = keyword_cache_is_fresh(db, env, cache)

    if cache is not None and fresh and not refresh:
        return KeywordCacheResponse(
            status="ready",
            source_hash=cache.source_hash,
            updated_at=cache.updated_at,
            keywords=json.loads(cache.keywords_json or "[]"),
        )

    # Stale / missing / forced refresh → kick off a background rebuild and
    # return whatever we have right now. Skip the dispatch when a build is
    # already in flight (status "building", touched < 120s ago) so repeated
    # polls don't spawn a redundant introspection task on every request.
    from datetime import UTC, datetime, timedelta

    now = datetime.now(UTC)
    in_flight = False
    if (
        cache is not None
        and cache.status == "building"
        and cache.updated_at is not None
        and not refresh
    ):
        age = now - cache.updated_at.replace(tzinfo=UTC)
        in_flight = age < timedelta(seconds=120)

    if not in_flight:
        if cache is None:
            cache = EnvironmentKeywordCache(environment_id=env_id, status="building")
            db.add(cache)
        else:
            cache.status = "building"
        cache.updated_at = now  # stamp the dispatch so the in-flight guard works
        db.commit()
        from src.environments.tasks import introspect_keywords_task

        try:
            dispatch_task(introspect_keywords_task, env_id)
        except TaskDispatchError:
            logger.warning("Could not dispatch keyword introspection for env %s", env_id)

    return KeywordCacheResponse(
        status="building",
        source_hash=cache.source_hash or "",
        updated_at=cache.updated_at,
        keywords=json.loads(cache.keywords_json or "[]"),
    )


@router.post(
    "/{env_id}/packages", response_model=PackageResponse, status_code=status.HTTP_201_CREATED
)
def install_package(
    env_id: int,
    data: PackageCreate,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_package_op("install")),
):
    """Install a package in an environment."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")

    # Check for conflicting Browser library variants
    from src.environments.tasks import _get_conflicting_browser_package

    conflict = _get_conflicting_browser_package(env_id, data.package_name, db)
    if conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot install {data.package_name}: conflicting package '{conflict}' is already installed. "
            f"Uninstall '{conflict}' first.",
        )

    pkg = add_package(db, env_id, data)

    # Commit before dispatching so the background thread's separate session
    # can see the new record (per CLAUDE.md critical pattern).
    db.commit()

    # Trigger async installation
    try:
        from src.environments.tasks import install_package

        dispatch_task(install_package, env_id, data.package_name, data.version)
    except TaskDispatchError as e:
        logger.error("Failed to dispatch package install: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Task dispatch failed: {e}",
        ) from e

    return pkg


@router.post("/{env_id}/packages/{package_name}/upgrade", response_model=PackageResponse)
def upgrade_package(
    env_id: int,
    package_name: str,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_package_op("upgrade")),
):
    """Upgrade a package to its latest version."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")

    # Find existing package record
    pkg = (
        db.execute(
            select(EnvironmentPackage).where(
                EnvironmentPackage.environment_id == env_id,
                EnvironmentPackage.package_name == package_name,
            )
        )
        .scalars()
        .first()
    )
    if pkg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")

    # Clear version constraint and trigger upgrade
    pkg.version = None
    db.commit()

    try:
        from src.environments.tasks import upgrade_package

        dispatch_task(upgrade_package, env_id, package_name)
    except TaskDispatchError as e:
        logger.error("Failed to dispatch package upgrade: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Task dispatch failed: {e}",
        ) from e

    return pkg


@router.post("/{env_id}/packages/{package_name}/retry", response_model=PackageResponse)
def retry_package_install(
    env_id: int,
    package_name: str,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_package_op("install")),
):
    """Retry a failed package installation."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")

    pkg = (
        db.execute(
            select(EnvironmentPackage).where(
                EnvironmentPackage.environment_id == env_id,
                EnvironmentPackage.package_name == package_name,
            )
        )
        .scalars()
        .first()
    )
    if pkg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")

    pkg.install_status = "pending"
    pkg.install_error = None
    db.commit()

    try:
        from src.environments.tasks import install_package as install_package_task

        dispatch_task(install_package_task, env_id, package_name, pkg.version)
    except TaskDispatchError as e:
        logger.error("Failed to dispatch package retry: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Task dispatch failed: {e}",
        ) from e

    return pkg


@router.post("/{env_id}/rfbrowser-init")
def run_rfbrowser_init(
    env_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_package_op("rfbrowser_init")),
):
    """Manually trigger 'rfbrowser init' for an environment."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    if not env.venv_path:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No venv configured")

    from src.environments.tasks import _is_any_browser_variant

    # Find the browser package record
    installed_packages = (
        db.execute(
            select(EnvironmentPackage).where(
                EnvironmentPackage.environment_id == env_id,
                EnvironmentPackage.install_status == "installed",
            )
        )
        .scalars()
        .all()
    )
    browser_pkg = next(
        (p for p in installed_packages if _is_any_browser_variant(p.package_name)),
        None,
    )
    if not browser_pkg:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="robotframework-browser is not installed in this environment",
        )

    try:
        from src.environments.tasks import rfbrowser_init_task

        dispatch_task(rfbrowser_init_task, env_id)
    except TaskDispatchError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Task dispatch failed: {e}",
        ) from e

    return {"status": "pending", "message": "rfbrowser init started"}


@router.delete("/{env_id}/packages/{package_name}", status_code=status.HTTP_204_NO_CONTENT)
def uninstall_package(
    env_id: int,
    package_name: str,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_package_op("uninstall")),
):
    """Remove a package from an environment."""
    env = get_environment(db, env_id)
    if env is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    from src.environments.venv_utils import venv_kind

    if venv_kind(env.venv_path) == "system":
        # Uninstalling from the interpreter RoboScope runs in can break
        # RoboScope itself (robotframework, fastapi, …).
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Packages cannot be uninstalled from RoboScope's own Python environment",
        )
    remove_package(db, env_id, package_name)

    try:
        from src.environments.tasks import uninstall_package

        dispatch_task(uninstall_package, env_id, package_name)
    except TaskDispatchError as e:
        logger.error("Failed to dispatch package uninstall: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Task dispatch failed: {e}",
        ) from e


# --- Variables ---


def _var_response(var) -> EnvVarResponse:
    """Serialize a variable, masking secrets. Never mutate the ORM row: the
    request session commits, so an in-place mask would overwrite the secret."""
    return EnvVarResponse(
        id=var.id,
        environment_id=var.environment_id,
        key=var.key,
        value="********" if var.is_secret else var.value,
        is_secret=var.is_secret,
    )


def _require_env(db: Session, env_id: int) -> None:
    if get_environment(db, env_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")


@router.get("/{env_id}/variables", response_model=list[EnvVarResponse])
def get_variables(
    env_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """List variables in an environment (secret values masked)."""
    _require_env(db, env_id)
    return [_var_response(v) for v in list_variables(db, env_id)]


@router.post(
    "/{env_id}/variables", response_model=EnvVarResponse, status_code=status.HTTP_201_CREATED
)
def create_variable(
    env_id: int,
    data: EnvVarCreate,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(Role.EDITOR)),
):
    """Add a variable to an environment."""
    _require_env(db, env_id)
    if variable_key_taken(db, env_id, data.key):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Variable key already exists"
        )
    return _var_response(add_variable(db, env_id, data))


@router.patch("/{env_id}/variables/{var_id}", response_model=EnvVarResponse)
def patch_variable(
    env_id: int,
    var_id: int,
    data: EnvVarUpdate,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(Role.EDITOR)),
):
    """Update a variable. An empty value on a secret keeps the stored value."""
    var = get_variable(db, env_id, var_id)
    if var is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variable not found")
    if data.key is not None and variable_key_taken(db, env_id, data.key, exclude_id=var_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Variable key already exists"
        )
    return _var_response(update_variable(db, var, data))


@router.delete("/{env_id}/variables/{var_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_variable(
    env_id: int,
    var_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(Role.EDITOR)),
):
    """Delete a variable."""
    var = get_variable(db, env_id, var_id)
    if var is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variable not found")
    delete_variable(db, var)
