"""Server mode (#84): `GET /runs/{id}/failures` returns the failure digest of a
team run, and `roboscope failures --run` prints it exactly as the local command
prints the digest of the same output.xml.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from sqlalchemy.orm import Session

from src.auth.models import User
from src.execution.models import ExecutionRun, RunStatus
from src.main import app
from src.repos.models import Repository
from src.webhooks.service import create_api_token, revoke_token
from tests.conftest import auth_header

# Every test runs Robot Framework as a real subprocess.
pytestmark = pytest.mark.slow

ENDPOINT = "/api/v1/runs/{}/failures"
ROBOSCOPE = str(Path(sys.executable).parent / "roboscope")

# Stands in for RoboScopeHeal's `Heal Click`: records a swap next to output.xml.
FAKE_HEAL = """
import json
from datetime import datetime, timezone
from pathlib import Path
from robot.libraries.BuiltIn import BuiltIn

def heal_click(selector):
    variables = BuiltIn().get_variables()
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "test_name": variables["${TEST NAME}"],
        "keyword": "Click",
        "original_selector": selector,
        "healed_selector": "[data-testid=login]",
        "confidence": 0.9,
        "source": "transposition",
    }
    with open(Path(variables["${OUTPUT DIR}"]) / "heal_audit.jsonl", "a") as f:
        f.write(json.dumps(record) + "\\n")
"""

SUITE = """\
*** Settings ***
Library    FakeHeal.py

*** Test Cases ***
Login Works
    Heal Click    id=old-login

Checkout Works
    Pay    button.buy

Search Works
    No Operation

*** Keywords ***
Pay
    [Arguments]    ${locator}
    Should Be Equal    ${locator}    paid    msg=locator('${locator}') not found
"""


@pytest.fixture
def team_run(tmp_path, db_session: Session, admin_user: User) -> ExecutionRun:
    """A failed run whose output.xml is a real Robot Framework result, and its repo."""
    checkout = tmp_path / "checkout"
    (checkout / "tests").mkdir(parents=True)
    (checkout / "tests" / "shop.robot").write_text(SUITE)
    (checkout / "tests" / "FakeHeal.py").write_text(FAKE_HEAL)
    out = tmp_path / "runs" / "1"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "robot",
            "--outputdir",
            str(out),
            "--consolecolors",
            "off",
            str(checkout / "tests" / "shop.robot"),
        ],
        check=False,
        capture_output=True,
        cwd=checkout,
    )
    assert (out / "output.xml").is_file()
    repo = Repository(
        name="digest-repo",
        git_url="https://github.com/x/y.git",
        default_branch="main",
        local_path=str(checkout),
        created_by=admin_user.id,
    )
    db_session.add(repo)
    db_session.flush()
    run = ExecutionRun(
        repository_id=repo.id,
        target_path="tests",
        branch="main",
        status=RunStatus.FAILED,
        output_dir=str(out),
        triggered_by=admin_user.id,
    )
    db_session.add(run)
    db_session.flush()
    db_session.refresh(run)
    return run


def local(*args, cwd):
    """The local command, standing in the project checkout like an agent would."""
    return subprocess.run(
        [ROBOSCOPE, "failures", *args], check=False, capture_output=True, encoding="utf-8", cwd=cwd
    )


def test_endpoint_returns_the_digest_the_cli_builds_locally(client, team_run, admin_user):
    checkout = Path(team_run.output_dir).parents[1] / "checkout"
    output_xml = Path(team_run.output_dir) / "output.xml"

    resp = client.get(ENDPOINT.format(team_run.id), headers=auth_header(admin_user))

    assert resp.status_code == 200, resp.text
    expected = json.loads(local(str(output_xml), "--json", cwd=checkout).stdout)
    assert resp.json() == expected
    assert resp.json()["causes"][0]["source"] == "tests/shop.robot"
    assert resp.json()["heals"]["entries"][0]["file"] == "tests/shop.robot"


def test_viewer_token_may_read_the_digest(client, db_session, team_run, viewer_user):
    _, token = create_api_token(db_session, "agent", "viewer", viewer_user.id)

    resp = client.get(ENDPOINT.format(team_run.id), headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 200
    assert resp.json()["failed"] == 1


def test_revoked_token_is_refused(client, db_session, team_run, admin_user):
    api_token, token = create_api_token(db_session, "agent", "editor", admin_user.id)
    revoke_token(db_session, api_token.id)

    resp = client.get(ENDPOINT.format(team_run.id), headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 401


def test_unknown_run_is_404(client, admin_user):
    resp = client.get(ENDPOINT.format(99999), headers=auth_header(admin_user))

    assert resp.status_code == 404


def test_run_without_output_xml_is_404(client, db_session, team_run, admin_user):
    (Path(team_run.output_dir) / "output.xml").unlink()

    resp = client.get(ENDPOINT.format(team_run.id), headers=auth_header(admin_user))

    assert resp.status_code == 404
    assert "output.xml" in resp.json()["detail"]


def test_digest_masks_the_run_environments_secret_values(
    client, db_session, tmp_path, team_run, admin_user
):
    from src.encryption import encrypt_value
    from src.environments.models import Environment, EnvironmentVariable

    secret = "s3cr3t-Pa55word"
    env = Environment(name="team", created_by=admin_user.id)
    db_session.add(env)
    db_session.flush()
    db_session.add_all(
        [
            EnvironmentVariable(
                environment_id=env.id, key="SHOP_PW", value=encrypt_value(secret), is_secret=True
            ),
            EnvironmentVariable(environment_id=env.id, key="SHOP_USER", value="buyer"),
        ]
    )
    suite = tmp_path / "secret" / "login.robot"
    suite.parent.mkdir()
    suite.write_text(
        "*** Test Cases ***\nLogin Works\n    Should Be Equal    buyer:%{SHOP_PW}    guess\n"
    )
    out = tmp_path / "runs" / "secret"
    subprocess.run(
        [sys.executable, "-m", "robot", "--outputdir", str(out), str(suite)],
        check=False,
        capture_output=True,
        env={**os.environ, "SHOP_PW": secret},
    )
    team_run.environment_id = env.id
    team_run.output_dir = str(out)
    db_session.flush()

    resp = client.get(ENDPOINT.format(team_run.id), headers=auth_header(admin_user))

    assert resp.status_code == 200, resp.text
    assert secret not in resp.text
    assert "buyer:*** != guess" in resp.text  # a non-secret value stays readable


@pytest.fixture
def server(client):
    """The app (with the test DB from `client`) on a real localhost port."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, lifespan="off", log_level="error")
    )
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    while not srv.started:
        time.sleep(0.01)
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    thread.join(5)


def server_mode(run_id, url, token, cwd):
    env = {**os.environ, "ROBOSCOPE_URL": url, "ROBOSCOPE_TOKEN": token}
    return subprocess.run(
        [ROBOSCOPE, "failures", "--run", str(run_id)],
        check=False,
        capture_output=True,
        encoding="utf-8",
        cwd=cwd,
        env=env,
    )


def test_server_mode_prints_exactly_what_local_mode_prints(
    server, db_session, team_run, admin_user
):
    _, token = create_api_token(db_session, "agent", "editor", admin_user.id)
    checkout = Path(team_run.output_dir).parents[1] / "checkout"
    output_xml = Path(team_run.output_dir) / "output.xml"

    remote = server_mode(team_run.id, server, token, checkout)

    assert remote.returncode == 0, remote.stderr
    assert remote.stdout == local(str(output_xml), cwd=checkout).stdout
    assert "tests/shop.robot:8" in remote.stdout
    assert "tests/shop.robot:6" in remote.stdout  # the confirmed heal
    assert token not in remote.stdout + remote.stderr


def test_server_mode_refusal_is_one_line_without_traceback(
    server, db_session, team_run, admin_user
):
    api_token, token = create_api_token(db_session, "agent", "editor", admin_user.id)
    revoke_token(db_session, api_token.id)

    remote = server_mode(team_run.id, server, token, Path(team_run.output_dir))

    assert remote.returncode != 0
    assert remote.stdout == ""
    assert remote.stderr.count("\n") == 1, remote.stderr
    assert "Traceback" not in remote.stderr
    assert "revoked" in remote.stderr
    assert token not in remote.stderr
