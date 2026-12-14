"""Report access follows the repository's roles: reading is open to every role, like
reading the repository's files; deleting needs the effective EDITOR role on the
report's repository, so a per-project grant counts and a grant elsewhere does not."""

import io
import zipfile

from src.config import settings
from src.reports.models import Report
from src.repos.models import ProjectMember, Repository
from tests.conftest import auth_header
from tests.reports.test_router import _setup_report


def _grant(db, user, repo_id, role):
    db.add(ProjectMember(user_id=user.id, repository_id=repo_id, role=role))
    db.flush()


def _repo_of(db, report):
    from src.execution.models import ExecutionRun

    return db.get(ExecutionRun, report.execution_run_id).repository_id


def test_project_editor_may_delete_its_repositorys_report(
    client, db_session, admin_user, viewer_user
):
    report = _setup_report(db_session, admin_user)
    _grant(db_session, viewer_user, _repo_of(db_session, report), "editor")

    r = client.delete(f"/api/v1/reports/{report.id}", headers=auth_header(viewer_user))
    assert r.status_code == 204, r.text


def test_editor_grant_on_another_repository_does_not_count(
    client, db_session, admin_user, viewer_user
):
    report = _setup_report(db_session, admin_user)
    other = Repository(name="other", local_path="/tmp/other", created_by=admin_user.id)
    db_session.add(other)
    db_session.flush()
    _grant(db_session, viewer_user, other.id, "editor")

    r = client.delete(f"/api/v1/reports/{report.id}", headers=auth_header(viewer_user))
    assert r.status_code == 403, r.text


def test_viewer_without_grant_may_read(client, db_session, admin_user, viewer_user):
    report = _setup_report(db_session, admin_user)
    h = auth_header(viewer_user)

    listed = client.get("/api/v1/reports", headers=h)
    assert [x["id"] for x in listed.json()] == [report.id]
    for path in ("", "/tests", "/export?format=json"):
        r = client.get(f"/api/v1/reports/{report.id}{path}", headers=h)
        assert r.status_code == 200, (path, r.text)


def _upload(client, user):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("output.xml", "<robot generator='roboscope-test'/>")
    files = {"file": ("r.zip", buf.getvalue(), "application/zip")}
    return client.post("/api/v1/reports/upload", files=files, headers=auth_header(user))


def test_uploading_a_report_needs_the_runner_role(
    client, db_session, viewer_user, runner_user, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "REPORTS_DIR", str(tmp_path))

    assert _upload(client, viewer_user).status_code == 403
    assert db_session.query(Report).count() == 0
    assert _upload(client, runner_user).status_code == 201


def test_report_detail_names_its_repository(client, db_session, admin_user, viewer_user):
    report = _setup_report(db_session, admin_user)
    upload = Report(execution_run_id=None, archive_name="x", output_xml_path="/nope/o.xml")
    db_session.add(upload)
    db_session.flush()
    h = auth_header(viewer_user)

    detail = client.get(f"/api/v1/reports/{report.id}", headers=h).json()
    assert detail["repository_id"] == _repo_of(db_session, report)
    assert client.get(f"/api/v1/reports/{upload.id}", headers=h).json()["repository_id"] is None
