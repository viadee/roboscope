"""Server mode (#85): `roboscope run --branch` starts a team run of a pushed branch through
the normal run endpoint and prints what a local run prints; `roboscope keywords --env`
reads the team environment's cached keyword list.

The CLI runs as a real subprocess against the app on a real localhost port. The run
executes synchronously inside the request (dispatch is patched), with a real git origin
and a real Robot Framework subprocess.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
import uvicorn

from src.auth.constants import Role
from src.auth.models import User
from src.auth.service import hash_password
from src.environments.models import Environment, EnvironmentKeywordCache
from src.execution.models import ExecutionRun
from src.main import app
from src.repos.models import ProjectMember, Repository
from src.webhooks.service import create_api_token
from tests.conftest import symlink_or_skip

pytestmark = pytest.mark.slow

ROBOSCOPE = str(Path(sys.executable).parent / "roboscope")

GREEN = """\
*** Test Cases ***
Checkout Works
    Should Be Equal    paid    paid
"""

RED = """\
*** Test Cases ***
Checkout Works
    Should Be Equal    unpaid    paid

Search Works
    No Operation
"""


def git(cwd, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def project(tmp_path, db_session, admin_user):
    """A Git origin whose main is green and whose branch `fix` is red; the server's
    checkout of it (on main) as a RoboScope repository; and the agent's clone on `fix`."""
    seed = tmp_path / "seed"
    (seed / "tests").mkdir(parents=True)
    (seed / "tests" / "shop.robot").write_text(GREEN)
    git(seed, "init", "-q", "-b", "main")
    git(seed, "add", ".")
    git(seed, "commit", "-q", "-m", "green")
    origin = tmp_path / "origin.git"
    git(tmp_path, "clone", "-q", "--bare", str(seed), str(origin))
    server_checkout = tmp_path / "server-checkout"
    git(tmp_path, "clone", "-q", str(origin), str(server_checkout))
    agent = tmp_path / "agent"
    git(tmp_path, "clone", "-q", str(origin), str(agent))
    git(agent, "checkout", "-q", "-b", "fix")
    (agent / "tests" / "shop.robot").write_text(RED)
    git(agent, "commit", "-q", "-am", "red")
    git(agent, "push", "-q", "origin", "fix")
    repo = Repository(
        name="shop",
        repo_type="git",
        git_url=str(origin),
        default_branch="main",
        local_path=str(server_checkout),
        created_by=admin_user.id,
    )
    db_session.add(repo)
    db_session.flush()
    return SimpleNamespace(repo=repo, agent=agent, server_checkout=server_checkout)


@pytest.fixture
def server(client, db_session, tmp_path):
    """The app on a real localhost port; runs execute synchronously in the request."""
    from src.execution.tasks import execute_test_run

    @contextmanager
    def same_session():
        yield db_session

    def dispatch(fn, *args):
        fn(*args)
        return SimpleNamespace(id="sync")

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, lifespan="off", log_level="error")
    )
    audited = []
    with (
        patch("src.execution.router.dispatch_task", dispatch),
        patch("src.execution.tasks.get_sync_session", same_session),
        patch("src.execution.tasks._broadcast_run_status"),
        patch("src.reports.tasks.parse_report"),
        patch("src.config.settings.REPORTS_DIR", str(tmp_path / "reports")),
        patch("src.config.settings.WORKSPACE_DIR", str(tmp_path / "workspace")),
        patch(
            "src.audit.middleware._log_audit_in_background",
            lambda **kw: audited.append(kw),
        ),
    ):
        thread = threading.Thread(target=srv.run, daemon=True)
        thread.start()
        while not srv.started:
            time.sleep(0.01)
        yield SimpleNamespace(url=f"http://127.0.0.1:{port}", audited=audited)
        srv.should_exit = True
        thread.join(5)
    assert execute_test_run  # imported before patching so the patch targets resolve


def user(db_session, role, project=None):
    """An API token of a user with `role`, a member of the project's repository."""
    u = User(
        email=f"{role}@agent.test",
        username=f"agent-{role}",
        hashed_password=hash_password("pw123456"),
        role=role,
    )
    db_session.add(u)
    db_session.flush()
    if project is not None:
        db_session.add(ProjectMember(user_id=u.id, repository_id=project.repo.id, role=role))
        db_session.flush()
    return create_api_token(db_session, "agent", role, u.id)[1]


def roboscope(*args, cwd, url, token):
    env = {**os.environ, "ROBOSCOPE_URL": url, "ROBOSCOPE_TOKEN": token}
    return subprocess.run(
        [ROBOSCOPE, *args], check=False, capture_output=True, encoding="utf-8", cwd=cwd, env=env
    )


def test_branch_run_prints_what_a_local_run_of_the_branch_prints(server, project, db_session):
    token = user(db_session, Role.EDITOR, project)

    remote = roboscope(
        "run", "tests/shop.robot", "--branch", "fix", cwd=project.agent, url=server.url, token=token
    )
    local = roboscope("run", "tests/shop.robot", cwd=project.agent, url="", token="")

    assert remote.returncode == 1, remote.stderr
    assert remote.stderr == ""
    assert remote.stdout.splitlines()[0] == "1 of 2 tests failed, 1 cause"
    without_log = [line for line in remote.stdout.splitlines() if not line.startswith("log:")]
    assert without_log == [
        line for line in local.stdout.splitlines() if not line.startswith("log:")
    ]
    assert "tests/shop.robot:2  Shop.Checkout Works" in remote.stdout
    assert token not in remote.stdout + remote.stderr
    # The server ran the pushed branch without switching its own working copy.
    assert (project.server_checkout / "tests" / "shop.robot").read_text() == GREEN
    # The run went through the normal endpoint, so the audit middleware logged it.
    assert [(a["method"], a["path"], a["status_code"]) for a in server.audited] == [
        ("POST", "/api/v1/runs", 201)
    ]
    assert server.audited[0]["auth_header_value"] == f"Bearer {token}"


def test_green_branch_run_prints_one_line(server, project, db_session):
    token = user(db_session, Role.EDITOR, project)
    git(project.agent, "checkout", "-q", "main")

    remote = roboscope(
        "run", "tests", "--branch", "main", "--json", cwd=project.agent, url=server.url, token=token
    )
    plain = roboscope(
        "run", "tests", "--branch", "main", cwd=project.agent, url=server.url, token=token
    )

    assert remote.returncode == 0, remote.stderr
    assert json.loads(remote.stdout)["failed"] == 0
    assert plain.returncode == 0, plain.stderr
    assert plain.stdout.startswith("1 test passed  run: ")
    assert plain.stdout.endswith(" on branch main\n")


def test_unpushed_changes_are_named_and_not_uploaded(server, project, db_session):
    token = user(db_session, Role.EDITOR, project)
    (project.agent / "tests" / "shop.robot").write_text(GREEN)  # fixed locally, not pushed

    remote = roboscope(
        "run", "tests/shop.robot", "--branch", "fix", cwd=project.agent, url=server.url, token=token
    )

    assert remote.returncode == 1  # the server ran what is pushed: still red
    assert "not pushed there are not part of this run" in remote.stderr


def test_branch_the_server_cannot_fetch_is_a_one_line_error(server, project, db_session):
    token = user(db_session, Role.EDITOR, project)

    remote = roboscope(
        "run", "tests", "--branch", "nope", cwd=project.agent, url=server.url, token=token
    )

    assert remote.returncode == 2
    assert remote.stdout == ""
    assert "error: branch 'nope' cannot be fetched from origin" in remote.stderr
    assert remote.stderr.count("\n") <= 2  # the run line plus the unpushed note


def test_viewer_token_cannot_start_a_run(server, project, db_session):
    token = user(db_session, Role.VIEWER, project)

    remote = roboscope(
        "run", "tests", "--branch", "fix", cwd=project.agent, url=server.url, token=token
    )

    assert remote.returncode == 2
    assert remote.stderr.startswith("roboscope run: server refused (403)")
    assert server.audited == []


def test_a_run_without_branch_runs_the_repositorys_default_branch(client, project, db_session):
    project.repo.default_branch = "master"  # a fixed "main" default would fail to fetch
    db_session.flush()
    token = user(db_session, Role.EDITOR, project)

    with patch("src.execution.router.dispatch_task", lambda *a: SimpleNamespace(id="x")):
        resp = client.post(
            "/api/v1/runs",
            json={"repository_id": project.repo.id, "target_path": "tests"},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 201, resp.text
    assert resp.json()["branch"] == "master"


def test_a_heal_of_a_branch_run_is_not_applied_to_the_shared_working_copy(
    server, project, db_session
):
    token = user(db_session, Role.EDITOR, project)
    roboscope("run", "tests", "--branch", "fix", cwd=project.agent, url=server.url, token=token)
    run_id = db_session.query(ExecutionRun).one().id

    resp = httpx.post(
        f"{server.url}/api/v1/runs/{run_id}/heal-report/0/apply",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 409
    assert "tested branch 'fix'" in resp.json()["detail"]


def test_branch_checkout_is_not_run_output_and_is_removed_when_the_run_ends(
    server, project, db_session, tmp_path
):
    token = user(db_session, Role.EDITOR, project)

    red = roboscope(
        "run", "tests", "--branch", "fix", cwd=project.agent, url=server.url, token=token
    )
    failing = roboscope(
        "run", "tests", "--branch", "nope", cwd=project.agent, url=server.url, token=token
    )

    assert red.returncode == 1 and failing.returncode == 2, red.stderr + failing.stderr
    # Reports, their ZIP and retention see only what robot wrote, never the source tree.
    for run in db_session.query(ExecutionRun).all():
        if run.output_dir and Path(run.output_dir).exists():
            assert not list(Path(run.output_dir).rglob("*.robot")), run.output_dir
    assert not list((tmp_path / "workspace").rglob("*.robot"))
    # The digest still names sources relative to the project, after the checkout is gone.
    again = roboscope(
        "failures", "--run", str(db_session.query(ExecutionRun).first().id),
        cwd=project.agent, url=server.url, token=token,
    )  # fmt: skip
    assert "tests/shop.robot:2  Tests.Shop.Checkout Works" in again.stdout, again.stderr


def test_branch_with_a_link_out_of_the_checkout_fails_the_run_and_leaves_nothing(
    server, project, db_session, tmp_path
):
    token = user(db_session, Role.EDITOR, project)
    git(project.agent, "checkout", "-q", "-b", "links")
    symlink_or_skip(project.agent / "tests" / "passwd", "/etc/passwd")
    git(project.agent, "add", ".")
    git(project.agent, "commit", "-q", "-m", "link")
    git(project.agent, "push", "-q", "origin", "links")

    remote = roboscope(
        "run", "tests", "--branch", "links", cwd=project.agent, url=server.url, token=token
    )

    assert remote.returncode == 2
    assert "error: branch 'links' cannot be written out" in remote.stderr, remote.stderr
    assert not [p for p in (tmp_path / "workspace").rglob("*") if not p.is_dir()]


def test_a_branch_is_run_whatever_run_type_the_client_names(server, project, db_session):
    token = user(db_session, Role.EDITOR, project)
    headers = {"Authorization": f"Bearer {token}"}
    body = {"repository_id": project.repo.id, "target_path": "tests", "branch": "fix"}

    folder = httpx.post(f"{server.url}/api/v1/runs", json={**body, "run_type": "folder"},
                        headers=headers)  # fmt: skip

    assert folder.status_code == 201, folder.text
    run = db_session.get(ExecutionRun, folder.json()["id"])
    assert (run.branch, run.status) == ("fix", "failed")  # fix is red, main is green
    # Batch and scheduled runs run the working copy (webhooks, schedules): never with
    # another branch than the default, so no run records a branch it did not run.
    for run_type in ("batch", "scheduled"):
        refused = httpx.post(f"{server.url}/api/v1/runs", json={**body, "run_type": run_type},
                             headers=headers)  # fmt: skip
        assert refused.status_code == 422, (run_type, refused.text)
        assert "branch" in refused.text


def test_a_branch_that_is_not_on_origin_names_the_default_branch(server, project, db_session):
    project.repo.default_branch = "fix"  # as for a `master` repository asked for `main`
    db_session.flush()
    token = user(db_session, Role.EDITOR, project)

    remote = roboscope(
        "run", "tests", "--branch", "trunk", cwd=project.agent, url=server.url, token=token
    )

    assert remote.returncode == 2
    assert "default branch is 'fix'" in remote.stderr, remote.stderr


def test_option_shaped_branch_is_refused(client, project, db_session):
    token = user(db_session, Role.EDITOR, project)

    resp = client.post(
        "/api/v1/runs",
        json={
            "repository_id": project.repo.id,
            "target_path": "tests",
            "branch": "--upload-pack=x",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 422


def test_advanced_args_from_an_agent_token_are_refused_while_the_flag_is_off(
    client, project, db_session, monkeypatch
):
    monkeypatch.delenv("ROBOSCOPE_FEATURE_EXECUTION_ADVANCED_ARGS", raising=False)
    token = user(db_session, Role.EDITOR, project)

    resp = client.post(
        "/api/v1/runs",
        json={
            "repository_id": project.repo.id,
            "target_path": "tests",
            "branch": "fix",
            "advanced_config": {"args": ["--randomize", "all"]},
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 403
    from src.audit.models import AuditLog

    blocked = db_session.query(AuditLog).filter(AuditLog.action == "blocked").all()
    assert any("feature_disabled:executionAdvancedArgs" in (r.detail or "") for r in blocked)


def test_keywords_come_from_the_team_environment(server, project, db_session, admin_user):
    env = Environment(name="team", python_version="3.12", created_by=admin_user.id)
    db_session.add(env)
    db_session.flush()
    keywords = [
        {"name": "Click", "library": "Browser", "args": ["selector: str"], "shortdoc": "Clicks."},
        {"name": "Log", "library": "BuiltIn", "args": ["message"], "shortdoc": "Logs."},
    ]
    db_session.add(
        EnvironmentKeywordCache(
            environment_id=env.id,
            status="ready",
            keywords_json=json.dumps(keywords),
            updated_at=datetime.now(UTC),
        )
    )
    db_session.flush()
    (project.agent / "tests" / "shop.robot").write_text(
        "*** Settings ***\nLibrary    Browser\nLibrary    NotInTeamEnv\n\n" + GREEN
    )
    token = user(db_session, Role.VIEWER, project)

    search = roboscope(
        "keywords", "click", "--env", str(env.id), cwd=project.agent, url=server.url, token=token
    )
    overview = roboscope(
        "keywords", "--env", str(env.id), cwd=project.agent, url=server.url, token=token
    )
    doc = roboscope(
        "keywords",
        "--doc",
        "Click",
        "--env",
        str(env.id),
        cwd=project.agent,
        url=server.url,
        token=token,
    )

    assert search.returncode == 0, search.stderr
    assert search.stdout == "Click  selector: str  [Browser]\n"
    assert overview.stdout.splitlines() == [
        "Browser  1",
        "NotInTeamEnv  not importable: not installed in the server environment",
        "BuiltIn  1",
    ]
    assert doc.stdout.startswith("Click  [Browser]\nArguments: selector: str\n\nClicks.")
