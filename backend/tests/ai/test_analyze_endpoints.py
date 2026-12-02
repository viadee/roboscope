"""`/api/v1/ai/{analyze,status}` endpoint coverage (Story TEST-4), and the
removal of the single-prompt generation (#115).

`/analyze` validates the report, dispatches a background task via
`task_executor` (mocked here, so no model is called) and returns the seed
job row. `/status` is shared with the removed generation jobs: their old
rows stay in the table and must still read.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.orm import Session

from src.ai.models import AiJob, AiProvider
from src.ai.schemas import AiProviderCreate
from src.ai.service import create_provider
from src.assistant import actions
from src.main import app
from tests.conftest import auth_header

# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def provider(db_session: Session, admin_user) -> AiProvider:
    """A default provider so the endpoints have something to resolve."""
    return create_provider(
        db_session,
        AiProviderCreate(
            name="test-provider",
            provider_type="openai",
            model_name="gpt-4o-mini",
            api_key="sk-test",
            is_default=True,
        ),
        admin_user.id,
    )


@pytest.fixture
def report_with_failures(db_session, admin_user, tmp_path):
    """A Report row that already has failed_tests > 0."""
    from src.execution.models import ExecutionRun
    from src.reports.models import Report
    from src.repos.models import Repository

    local = tmp_path / "report-repo"
    local.mkdir()
    repo = Repository(
        name="ai-report-repo",
        repo_type="git",
        git_url="https://example.com/r.git",
        local_path=str(local),
        default_branch="main",
        created_by=admin_user.id,
    )
    db_session.add(repo)
    db_session.flush()
    run = ExecutionRun(
        repository_id=repo.id,
        target_path="t.robot",
        branch="main",
        status="failed",
        triggered_by=admin_user.id,
    )
    db_session.add(run)
    db_session.flush()
    report = Report(
        execution_run_id=run.id,
        output_xml_path=str(local / "out" / "output.xml"),
        total_tests=3,
        passed_tests=2,
        failed_tests=1,
        skipped_tests=0,
        total_duration_seconds=1.5,
    )
    db_session.add(report)
    db_session.flush()
    db_session.refresh(report)
    return report


def _mock_dispatch():
    """`dispatch_task` is imported at module load into `src.ai.router`,
    so we patch the local binding (not the source module) — otherwise
    the router still calls the original.
    """
    mock = MagicMock(return_value=MagicMock(id="task-id"))
    return patch("src.ai.router.dispatch_task", mock), mock


# ---------------------------------------------------------------------------
# POST /analyze
# ---------------------------------------------------------------------------


class TestAnalyze:
    def test_happy_path(self, client, admin_user, report_with_failures, provider):
        patcher, mock = _mock_dispatch()
        with patcher:
            resp = client.post(
                "/api/v1/ai/analyze",
                headers=auth_header(admin_user),
                json={
                    "report_id": report_with_failures.id,
                    "provider_id": provider.id,
                },
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["job_type"] == "analyze"
        called_fn = mock.call_args.args[0]
        assert called_fn.__name__ == "run_analyze"

    def test_unknown_report_404(self, client, admin_user, provider):
        resp = client.post(
            "/api/v1/ai/analyze",
            headers=auth_header(admin_user),
            json={"report_id": 99999, "provider_id": provider.id},
        )
        assert resp.status_code == 404

    def test_report_with_no_failures_400(
        self,
        client,
        admin_user,
        db_session,
        provider,
    ):
        # Build a clean report (failed_tests=0).
        from src.execution.models import ExecutionRun
        from src.reports.models import Report
        from src.repos.models import Repository

        repo = Repository(
            name="clean-repo",
            repo_type="git",
            git_url="https://example.com/c.git",
            local_path="/tmp/clean",
            default_branch="main",
            created_by=admin_user.id,
        )
        db_session.add(repo)
        db_session.flush()
        run = ExecutionRun(
            repository_id=repo.id,
            target_path="t",
            branch="main",
            status="passed",
            triggered_by=admin_user.id,
        )
        db_session.add(run)
        db_session.flush()
        clean_report = Report(
            execution_run_id=run.id,
            output_xml_path="/tmp/clean/out.xml",
            total_tests=2,
            passed_tests=2,
            failed_tests=0,
            skipped_tests=0,
            total_duration_seconds=0.5,
        )
        db_session.add(clean_report)
        db_session.flush()

        resp = client.post(
            "/api/v1/ai/analyze",
            headers=auth_header(admin_user),
            json={
                "report_id": clean_report.id,
                "provider_id": provider.id,
            },
        )
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# GET /status/{job_id}
# ---------------------------------------------------------------------------


class TestJobStatus:
    def test_an_old_generation_job_still_reads(self, client, admin_user, provider, db_session):
        """Rows of the removed job types stay in existing databases."""
        job = AiJob(
            job_type="generate",
            status="completed",
            repository_id=0,
            provider_id=provider.id,
            spec_path="tests/demo.roboscope",
            target_path="tests/demo.robot",
            triggered_by=admin_user.id,
            result_preview="```patch\n--- a/x\n+++ b/x\n```",
        )
        db_session.add(job)
        db_session.flush()

        resp = client.get(f"/api/v1/ai/status/{job.id}", headers=auth_header(admin_user))

        assert resp.status_code == 200
        assert resp.json()["job_type"] == "generate"
        assert resp.json()["suggested_patches"] == []

    def test_404_unknown(self, client, admin_user):
        resp = client.get(
            "/api/v1/ai/status/99999",
            headers=auth_header(admin_user),
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# The single-prompt generation is gone (#115)
# ---------------------------------------------------------------------------

REMOVED = [
    ("POST", "/ai/generate"),
    ("POST", "/ai/reverse"),
    ("POST", "/ai/accept"),
    ("POST", "/ai/validate"),
    ("GET", "/ai/drift/{repo_id}"),
]


@pytest.mark.parametrize(("method", "path"), REMOVED)
def test_a_removed_generation_endpoint_is_gone(client, admin_user, method, path):
    schema = app.openapi()["paths"].get("/api/v1" + path, {})
    assert method.lower() not in schema

    resp = client.request(
        method, "/api/v1" + path.replace("{repo_id}", "1"), headers=auth_header(admin_user), json={}
    )
    assert resp.status_code in (404, 405)


@pytest.mark.parametrize(("method", "path"), REMOVED)
def test_the_assistant_catalog_no_longer_lists_a_removed_endpoint(method, path):
    name = f"{method} {path}"
    assert name not in actions.CLASSIFICATION
    assert name not in actions.EXCLUDED_VIEWS
