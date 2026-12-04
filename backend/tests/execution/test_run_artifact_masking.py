"""#107: a run that prints a secret value of its environment leaves it nowhere.

Not in a stored file (output, log, report, stdout, stderr, anything in the output
directory), not in a run or report endpoint's answer, export or zip, not in the
live output a browser receives. A real Robot Framework run through the
orchestrator, as the failure-digest test runs it.
"""

from __future__ import annotations

import base64
import contextlib
import io
import re
import uuid
import zipfile
import zlib
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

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
