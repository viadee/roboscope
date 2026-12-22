"""#107: a run that prints a secret value of its environment leaves it nowhere.

Not in a stored file (output, log, report, stdout, stderr, anything in the output
directory), not in a run or report endpoint's answer, export or zip, not in the
live output a browser receives. A real Robot Framework run through the
orchestrator, as the failure-digest test runs it.
"""

from __future__ import annotations

import base64
import contextlib
import html
import io
import os
import re
import subprocess
import sys
import uuid
import zipfile
import zlib
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock, patch
from xml.sax.saxutils import escape

import pytest
from sqlalchemy.orm import Session

from src.auth.service import create_access_token
from src.encryption import encrypt_value
from src.environments.models import Environment, EnvironmentVariable
from src.execution.models import ExecutionRun, RunnerType, RunStatus
from src.reports.models import Report
from src.reports.models import TestResult as StoredResult
from src.repos.models import Repository
from tests.conftest import auth_header

pytestmark = pytest.mark.slow

SECRET = "s3cr3t-Pa55&<word>"
SHORT = "abc"  # below the four-character floor: stays readable, as in the assistant

SUITE = """\
*** Settings ***
Library    OperatingSystem

*** Test Cases ***
Login Works
    Log To Console    console:%{SHOP_PW}
    Log To Console    error:%{SHOP_PW}    stream=STDERR
    Log    logged:%{SHOP_PW} short:%{SHOP_PIN}
    Create File    ${OUTPUT DIR}/note.txt    note:%{SHOP_PW}
    Should Be Equal    buyer:%{SHOP_PW}    guess
"""


@contextmanager
def _same_session(db: Session):
    """The orchestrator and the report parser open their own sessions: give them the test's."""

    @contextmanager
    def reuse():
        yield db

    with (
        patch("src.execution.tasks.get_sync_session", reuse),
        patch("src.reports.tasks.get_sync_session", reuse),
    ):
        yield


@pytest.fixture
def secret_run(tmp_path, db_session: Session, admin_user, monkeypatch) -> ExecutionRun:
    monkeypatch.setattr("src.config.settings.REPORTS_DIR", str(tmp_path / "reports"))
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / "login.robot").write_text(SUITE)
    repo = Repository(
        name="mask-repo",
        repo_type="local",
        local_path=str(checkout),
        default_branch="main",
        created_by=admin_user.id,
    )
    env = Environment(name="team", created_by=admin_user.id)
    db_session.add_all([repo, env])
    db_session.flush()
    db_session.add_all(
        [
            EnvironmentVariable(
                environment_id=env.id, key="SHOP_PW", value=encrypt_value(SECRET), is_secret=True
            ),
            EnvironmentVariable(
                environment_id=env.id, key="SHOP_PIN", value=encrypt_value(SHORT), is_secret=True
            ),
        ]
    )
    run = ExecutionRun(
        repository_id=repo.id,
        environment_id=env.id,
        target_path="login.robot",
        branch="main",
        status=RunStatus.PENDING,
        runner_type=RunnerType.SUBPROCESS,
        triggered_by=admin_user.id,
    )
    db_session.add(run)
    # Committed (into the test's savepoint): the run's websocket rolls its session back.
    db_session.commit()
    return run


def _readable(data: bytes) -> bytes:
    """The bytes plus what log.html and report.html hold compressed (base64 zlib strings)."""
    out = [data]
    for token in re.findall(rb'"([A-Za-z0-9+/=]{8,})"', data):
        with contextlib.suppress(ValueError, zlib.error):
            out.append(zlib.decompress(base64.b64decode(token)))
    return b"".join(out)


def _stored_files(run: ExecutionRun) -> dict[str, bytes]:
    return {
        str(p.relative_to(run.output_dir)): _readable(p.read_bytes())
        for p in Path(run.output_dir).rglob("*")
        if p.is_file()
    }


def test_a_run_printing_a_secret_leaves_it_nowhere(client, db_session, secret_run, admin_user):
    from src.execution.tasks import execute_test_run

    headers = auth_header(admin_user)
    token = create_access_token(admin_user.id, admin_user.role)
    with (
        client.websocket_connect(f"/ws/runs/{secret_run.id}?token={token}") as browser,
        _same_session(db_session),
    ):
        outcome = execute_test_run(secret_run.id)
        live = []
        while not (live and f'"status": "{outcome["status"]}"' in live[-1]):
            live.append(browser.receive_text())

    # Live output: the lines arrived, masked.
    assert any("console:***" in m for m in live), live
    assert not [m for m in live if "s3cr3t" in m]

    db_session.refresh(secret_run)
    assert secret_run.status == RunStatus.FAILED
    files = _stored_files(secret_run)
    assert {"output.xml", "log.html", "report.html", "stdout.log", "stderr.log"} <= set(files)
    leaks = [name for name, data in files.items() if b"s3cr3t" in data]
    assert leaks == []
    assert "logged:*** short:abc" in files["output.xml"].decode()
    assert "error:***" in files["stderr.log"].decode()
    assert b"logged:*** short:abc" in files["log.html"]  # the log, produced again, is readable

    report = db_session.query(Report).filter_by(execution_run_id=secret_run.id).one()
    assert report.log_html_path and report.report_html_path  # produced again, not dropped
    stored = [
        r.error_message for r in db_session.query(StoredResult).filter_by(report_id=report.id)
    ]
    assert stored == ["buyer:*** != guess"]

    run_urls = [
        f"/api/v1/runs/{secret_run.id}",
        f"/api/v1/runs/{secret_run.id}/output?stream=stdout",
        f"/api/v1/runs/{secret_run.id}/output?stream=stderr",
        f"/api/v1/runs/{secret_run.id}/failures",
        f"/api/v1/runs/{secret_run.id}/heal-report",
        f"/api/v1/runs/{secret_run.id}/selector-health",
    ]
    report_urls = [
        f"/api/v1/reports/{report.id}",
        f"/api/v1/reports/{report.id}/xml-data",
        f"/api/v1/reports/{report.id}/tests",
        f"/api/v1/reports/{report.id}/export?format=csv",
        f"/api/v1/reports/{report.id}/export?format=json",
        f"/api/v1/reports/{report.id}/export?format=junit",
        *(f"/api/v1/reports/{report.id}/assets/{name}" for name in files),
    ]
    for url in run_urls + report_urls:
        resp = client.get(url, headers=headers)
        assert resp.status_code == 200, (url, resp.text)
        assert b"s3cr3t" not in _readable(resp.content), url
    html = client.get(f"/api/v1/reports/{report.id}/html", headers=headers)
    assert html.status_code == 200 and b"s3cr3t" not in html.content

    zipped = client.get(f"/api/v1/reports/{report.id}/zip", headers=headers)
    assert zipped.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zipped.content)) as zf:
        assert [n for n in zf.namelist() if b"s3cr3t" in _readable(zf.read(n))] == []


class _Container:
    """A container that runs the robot command on this machine, as the image would, and
    leaves a folder it owns (root inside, so not writable for the server) behind."""

    def __init__(self, workspace: str, output: str, environment: dict):
        out = Path(output)
        done = subprocess.run(
            [sys.executable, "-m", "robot", "--outputdir", output, "--consolecolors", "off",
             "login.robot"],
            cwd=workspace, env={**os.environ, **environment}, capture_output=True, check=False,
        )  # fmt: skip
        self._logs, self._code = done.stdout + done.stderr, done.returncode
        owned = out / "container-owned"
        owned.mkdir()
        (owned / "trace.txt").write_text(f"trace:{environment['SHOP_PW']}")
        owned.chmod(0o555)

    def logs(self, **_):
        yield self._logs

    def wait(self, **_):
        return {"StatusCode": self._code}

    def remove(self, **_):
        pass


def _run_container(*, volumes, environment, **_):
    (workspace,) = (k for k, v in volumes.items() if v["bind"] == "/workspace")
    (output,) = (k for k, v in volumes.items() if v["bind"] == "/output")
    return _Container(workspace, output, environment)


class _Docker:
    images = MagicMock()
    containers = MagicMock(run=_run_container)


@pytest.mark.skipif(os.name == "nt", reason="chmod cannot make a folder unwritable on Windows")
def test_a_docker_run_is_masked_as_a_subprocess_run(
    client, db_session, secret_run, admin_user, monkeypatch
):
    """The docker runner's output is masked like any run's, also when the container left
    a folder the server cannot write in: masking goes on and log and report are produced
    again; what cannot be rewritten is masked on the way out."""
    from src.execution.tasks import execute_test_run

    env = db_session.get(Environment, secret_run.environment_id)
    env.docker_image = "robot:test"
    secret_run.runner_type = RunnerType.DOCKER
    db_session.commit()
    monkeypatch.setattr("src.execution.runners.docker_runner.get_docker_client", _Docker)
    try:
        with _same_session(db_session):
            execute_test_run(secret_run.id)
        db_session.refresh(secret_run)
        assert secret_run.status == RunStatus.FAILED, secret_run.error_message
        files = _stored_files(secret_run)
        assert {"output.xml", "log.html", "report.html", "stdout.log"} <= set(files)
        leaks = [n for n, d in files.items() if b"s3cr3t" in d]
        assert leaks == ["container-owned/trace.txt"]  # the server cannot rewrite it
        assert b"logged:*** short:abc" in files["log.html"]
        report = db_session.query(Report).filter_by(execution_run_id=secret_run.id).one()
        url = f"/api/v1/reports/{report.id}/assets/container-owned/trace.txt"
        resp = client.get(url, headers=auth_header(admin_user))
        assert resp.status_code == 200 and resp.text == "trace:***"
    finally:
        for p in Path(secret_run.output_dir).rglob("*"):
            if p.is_dir():
                p.chmod(0o755)


def test_roboscopes_credentials_do_not_reach_an_ordinary_run(db_session, secret_run, monkeypatch):
    """The signing key and the database's address stay out of every run; the rest of the
    server's environment still reaches an ordinary run (teams rely on it)."""
    from src.execution.tasks import execute_test_run

    monkeypatch.setenv("SECRET_KEY", "the-servers-key")
    monkeypatch.setenv("DATABASE_URL", "postgresql://rs:pw@db/rs")
    monkeypatch.setenv("TEAM_HOST", "qa.example")
    checkout = Path(db_session.get(Repository, secret_run.repository_id).local_path)
    (checkout / "login.robot").write_text(
        "*** Test Cases ***\nProbe\n"
        "    Should Be Equal    %{SECRET_KEY=absent}    absent\n"
        "    Should Be Equal    %{DATABASE_URL=absent}    absent\n"
        "    Should Be Equal    %{TEAM_HOST}    qa.example\n"
    )
    with _same_session(db_session):
        execute_test_run(secret_run.id)
    db_session.refresh(secret_run)
    assert secret_run.status == RunStatus.PASSED, secret_run.error_message


@pytest.mark.skipif(os.name == "nt", reason="the secret's < and > are not allowed in names")
def test_a_secret_in_a_file_name_is_masked_and_its_reference_still_points_to_it(tmp_path):
    """Screenshots cannot be text-masked; their names and the log's references to them
    are. A name the platform refuses (`*` on Windows) removes the file instead."""
    from src.execution.masking import mask_output_dir

    shots = tmp_path / "browser" / f"shot-{SECRET}"
    shots.mkdir(parents=True)
    (shots / f"login-{SECRET}.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\xff")
    ref = f"browser/shot-{SECRET}/login-{SECRET}.png"
    (tmp_path / "output.xml").write_text(
        f'<robot><msg html="true">&lt;img src="{escape(ref)}"&gt;</msg></robot>'
    )

    mask_output_dir(str(tmp_path), [SECRET])

    names = [p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*")]
    assert [n for n in names if "s3cr3t" in n] == []
    (msg,) = re.findall(r'img src="([^"]+)"', html.unescape((tmp_path / "output.xml").read_text()))
    assert msg == "browser/shot-***/login-***.png"
    assert (tmp_path / msg).read_bytes() == b"\x89PNG\r\n\x1a\n\x00\xff"


def test_endpoints_mask_what_was_stored_before_masking(
    client, db_session, secret_run, admin_user, tmp_path
):
    """A run stored unmasked (before #107, or before the variable was marked secret):
    the text endpoints mask on the way out. A value that no longer decrypts (another
    SECRET_KEY) is skipped, not an error."""
    db_session.add(
        EnvironmentVariable(
            environment_id=secret_run.environment_id, key="OLD", value="gAAAA-not", is_secret=True
        )
    )
    out = tmp_path / "legacy"
    out.mkdir()
    (out / "stdout.log").write_text(f"console:{SECRET}\n")
    (out / "output.xml").write_text(f"<robot><msg>logged:{SECRET}</msg></robot>")
    secret_run.output_dir = str(out)
    secret_run.status = RunStatus.FAILED
    secret_run.error_message = f"buyer:{SECRET} != guess"
    report = Report(execution_run_id=secret_run.id, output_xml_path=str(out / "output.xml"))
    db_session.add(report)
    db_session.flush()
    db_session.add(
        StoredResult(
            report_id=report.id,
            suite_name="Login",
            test_name="Login Works",
            status="FAIL",
            error_message=f"buyer:{SECRET} != guess",
        )
    )
    db_session.flush()
    headers = auth_header(admin_user)

    for url in [
        f"/api/v1/runs/{secret_run.id}",
        f"/api/v1/runs/{secret_run.id}/output",
        f"/api/v1/reports/{report.id}",
        f"/api/v1/reports/{report.id}/tests",
        f"/api/v1/reports/{report.id}/export?format=csv",
        f"/api/v1/reports/{report.id}/export?format=json",
        f"/api/v1/reports/{report.id}/assets/output.xml",
        f"/api/v1/reports/{report.id}/assets/stdout.log",
        f"/api/v1/reports/{report.id}/zip",
    ]:
        resp = client.get(url, headers=headers)
        assert resp.status_code == 200, (url, resp.text)
        body = resp.content
        if url.endswith("/zip"):
            with zipfile.ZipFile(io.BytesIO(body)) as zf:
                body = b"".join(zf.read(n) for n in zf.namelist())
        assert b"s3cr3t" not in body, url
        assert b"***" in body, url


def test_an_admin_masks_the_output_of_runs_stored_before_masking(
    client, db_session, secret_run, admin_user, runner_user, tmp_path
):
    """Output stored unmasked (before #107, or before the variable was marked secret) is
    masked at rest on an admin's request, log.html's compressed data too."""
    out = tmp_path / "legacy"
    checkout = Path(db_session.get(Repository, secret_run.repository_id).local_path)
    subprocess.run(
        [sys.executable, "-m", "robot", "--outputdir", str(out), "--console", "none",
         "login.robot"],
        cwd=checkout, env={**os.environ, "SHOP_PW": SECRET, "SHOP_PIN": SHORT}, check=False,
    )  # fmt: skip
    secret_run.output_dir, secret_run.status = str(out), RunStatus.FAILED
    db_session.commit()
    assert b"s3cr3t" in _readable((out / "log.html").read_bytes())

    url = "/api/v1/audit/masking/run"
    assert client.post(url, headers=auth_header(runner_user)).status_code == 403
    assert b"s3cr3t" in (out / "output.xml").read_bytes()

    resp = client.post(url, headers=auth_header(admin_user))

    assert resp.status_code == 200, resp.text
    assert resp.json() == {"runs": 1}
    files = {p.name: _readable(p.read_bytes()) for p in out.rglob("*") if p.is_file()}
    assert {"output.xml", "log.html", "report.html", "note.txt"} <= set(files)
    assert [n for n, d in files.items() if b"s3cr3t" in d] == []
    assert b"logged:*** short:abc" in files["log.html"]

    # Masked once, left alone: no rebot (it could fail on another Robot Framework).
    log = (out / "log.html").read_bytes()
    assert client.post(url, headers=auth_header(admin_user)).json() == {"runs": 1}
    assert (out / "log.html").read_bytes() == log


def test_a_runs_output_is_refused_when_its_repository_is_gone(
    client, db_session, secret_run, admin_user, tmp_path
):
    """The read role is checked on the run's repository: without one, no output."""
    out = tmp_path / "out"
    out.mkdir()
    (out / "stdout.log").write_text("hello\n")
    secret_run.output_dir = str(out)
    db_session.flush()
    url = f"/api/v1/runs/{secret_run.id}/output"
    assert client.get(url, headers=auth_header(admin_user)).text == "hello\n"

    db_session.delete(db_session.get(Repository, secret_run.repository_id))
    db_session.flush()

    resp = client.get(url, headers=auth_header(admin_user))
    assert resp.status_code == 404
    assert "hello" not in resp.text


def test_zip_upload_refuses_an_entry_beside_the_target_with_a_shared_prefix(
    client, admin_user, monkeypatch, tmp_path
):
    """`archives/x_id` and `archives/x_id-evil` share a string prefix; only containment
    tells them apart."""
    monkeypatch.setattr("src.config.settings.REPORTS_DIR", str(tmp_path))
    monkeypatch.setattr("uuid.uuid4", lambda: uuid.UUID("a" * 32))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("output.xml", "<robot/>")
        zf.writestr("../x_aaaaaaaaaaaa-evil/planted.txt", "boo")
    resp = client.post(
        "/api/v1/reports/upload",
        files={"file": ("x.zip", buf.getvalue(), "application/zip")},
        headers=auth_header(admin_user),
    )
    assert resp.status_code == 400, resp.text
    assert not (tmp_path / "archives" / "x_aaaaaaaaaaaa-evil").exists()
