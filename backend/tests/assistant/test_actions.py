"""The action catalog (#92, ADR-0007), through the chat's HTTP API with the stand-in
model, plus the classification checked against the real API schema."""

import json

import pytest

from src.assistant import actions
from src.audit.models import AuditLog
from src.config import settings
from src.execution.models import ExecutionRun
from src.main import app
from src.repos.models import Repository
from tests.assistant.conftest import new_conversation, say
from tests.conftest import auth_header


def act(id: str, tool: str, **arguments) -> dict:
    return {"tool_call": {"id": id, "name": tool, "arguments": arguments}}


def results(events) -> dict[str, str]:
    return {d["id"]: d["content"] for e, d in events if e == "tool_result"}


def ask(client, standin, user, *parts) -> dict[str, str]:
    """One turn: the stand-in makes the given tool calls, then answers."""
    standin.replies = [list(parts), [{"text": "done"}]]
    return results(say(client, user, new_conversation(client, user), "question"))


def endpoints() -> list[tuple[str, str]]:
    prefix = settings.API_V1_PREFIX
    return [
        (f"{m.upper()} {p.removeprefix(prefix)}", p.removeprefix(prefix))
        for p, ops in app.openapi()["paths"].items()
        if p.startswith(prefix + "/")
        for m in ops
    ]


def is_excluded(name: str, path: str) -> bool:
    return bool(actions.excluded_area(path)) or actions.CLASSIFICATION.get(name) == actions.EXCLUDED


# --- The classification against the real API schema ---


def test_every_endpoint_is_classified_or_deliberately_left_out():
    undecided = [
        name
        for name, path in endpoints()
        if not actions.excluded_area(path) and name not in actions.CLASSIFICATION
    ]
    assert undecided == [], (
        "Classify these endpoints in src/assistant/actions.py (CLASSIFICATION) or leave "
        f"their area out (EXCLUDED_AREAS): {undecided}"
    )


def test_every_classification_names_a_real_endpoint():
    real = {name for name, _ in endpoints()}
    assert sorted(set(actions.CLASSIFICATION) - real) == []
    assert all(
        v in {"read", "change", "irreversible", "excluded"} for v in actions.CLASSIFICATION.values()
    )


@pytest.mark.parametrize(
    "path",
    [
        "/auth/login",
        "/auth/users",
        "/auth/idp-providers",
        "/settings/sso-emergency-bypass",
        "/webhooks/tokens",
        "/teams",
        "/repos/{repo_id}/members",
        "/ai/providers",
        "/assistant/conversations",
    ],
)
def test_sensitive_areas_are_left_out(path):
    assert actions.excluded_area(path)


def test_the_catalog_holds_reading_endpoints_and_the_proposable_changes():
    catalog = actions.catalog()
    assert catalog, "the catalog is empty"
    changing = {n for n in catalog if actions.CLASSIFICATION[n] != actions.READ}
    assert changing == actions.PROPOSABLE
    assert all(name.startswith("GET ") for name in set(catalog) - changing)


# --- Through the chat ---


def test_a_reading_question_is_answered_from_the_application(
    client, standin, admin_user, db_session
):
    db_session.add(
        Repository(
            name="order-tests", repo_type="local", local_path="/tmp/o", created_by=admin_user.id
        )
    )
    db_session.flush()
    audit_before = db_session.query(AuditLog).count()

    out = ask(
        client,
        standin,
        admin_user,
        act("f", "find_action", query="which repositories exist"),
        act("d", "describe_action", name="GET /runs"),
        act("c", "call_action", name="GET /repos"),
    )

    assert "GET /repos:" in out["f"]
    assert len(out["f"].splitlines()) <= actions.FIND_LIMIT
    assert out["d"].startswith("GET /runs:")
    assert "- repository_id (query" in out["d"]
    assert "order-tests" in out["c"]
    # Three tool schemas, not one per endpoint.
    assert {t["name"] for t in standin.calls[0]["tools"]} >= {
        "find_action",
        "describe_action",
        "call_action",
    }
    # Reading leaves no audit entry.
    assert db_session.query(AuditLog).count() == audit_before


def test_find_points_at_the_failure_digest_not_the_raw_output(client, standin, admin_user):
    out = ask(client, standin, admin_user, act("f", "find_action", query="why did the run fail"))
    assert "GET /runs/{run_id}/failures" in out["f"]
    assert "/output" not in out["f"]


def test_a_viewer_gets_the_same_refusal_as_at_the_endpoint(client, standin, viewer_user):
    direct = client.get("/api/v1/audit", headers=auth_header(viewer_user))
    assert direct.status_code == 403

    out = ask(client, standin, viewer_user, act("c", "call_action", name="GET /audit"))

    assert out["c"].startswith("Error: the application refused with HTTP 403")
    assert direct.json()["detail"] in out["c"]


def test_a_viewer_sees_through_the_chat_what_the_endpoint_shows_them(
    client, standin, admin_user, viewer_user, db_session
):
    db_session.add(
        Repository(name="private", repo_type="local", local_path="/tmp/p", created_by=admin_user.id)
    )
    db_session.flush()
    direct = client.get("/api/v1/repos", headers=auth_header(viewer_user)).json()

    out = ask(client, standin, viewer_user, act("c", "call_action", name="GET /repos"))

    assert json.loads(out["c"]) == direct


def test_feature_flags_bind_the_assistant_like_the_endpoint(
    client, standin, admin_user, monkeypatch
):
    # No reading endpoint is flag-governed yet, so a governed one is made callable
    # here to show the call passes through the endpoint's own flag gate.
    name = "POST /environments/{env_id}/packages/{package_name}/retry"
    monkeypatch.setitem(actions.CLASSIFICATION, name, actions.READ)
    monkeypatch.setenv("ROBOSCOPE_FEATURE_PACKAGE_MANAGEMENT", "false")
    direct = client.post(
        "/api/v1/environments/1/packages/requests/retry", headers=auth_header(admin_user)
    )
    assert direct.status_code == 403

    out = ask(
        client,
        standin,
        admin_user,
        act("c", "call_action", name=name, params={"env_id": 1, "package_name": "requests"}),
    )

    assert out["c"].startswith("Error: the application refused with HTTP 403")
    assert direct.json()["detail"] in out["c"]


def test_a_changing_action_outside_the_proposable_ones_is_not_callable(
    client, standin, admin_user, db_session
):
    repo = Repository(name="r", repo_type="local", local_path="/tmp/r", created_by=admin_user.id)
    db_session.add(repo)
    db_session.flush()

    out = ask(
        client,
        standin,
        admin_user,
        act("c", "call_action", name="POST /repos/{repo_id}/push", params={"repo_id": repo.id}),
        act("d", "describe_action", name="DELETE /environments/{env_id}"),
        act("f", "find_action", query="push publish commit"),
    )

    assert out["c"].startswith("Error: there is no action named 'POST /repos/{repo_id}/push'")
    assert out["d"].startswith("Error: there is no action")
    assert "POST " not in out["f"] and "DELETE " not in out["f"]
    assert db_session.query(ExecutionRun).count() == 0
    assert db_session.get(Repository, repo.id) is not None


def test_starting_a_run_is_described_with_its_body_and_the_approval(client, standin, admin_user):
    out = ask(client, standin, admin_user, act("d", "describe_action", name="POST /runs"))

    assert "waits for the user's approval" in out["d"]
    assert "- target_path (body, string, required)" in out["d"]
    assert "- run_type (body, single | folder | batch | scheduled, optional)" in out["d"]


def test_excluded_actions_are_not_callable_under_any_spelling(client, standin, admin_user):
    spellings = [
        "GET /auth/users",
        "get /auth/users",
        "GET /api/v1/auth/users",
        "GET /auth/users/",
        "GET /repos/../auth/users",
        "GET http://assistant/api/v1/auth/users",
        "GET /webhooks/tokens",
        "GET /settings/sso-emergency-bypass",
        "GET /runs/{run_id}/output",
        "GET /assistant/conversations",
    ]
    out = ask(
        client,
        standin,
        admin_user,
        *[act(str(i), "call_action", name=s) for i, s in enumerate(spellings)],
        act("f", "find_action", query="users tokens bypass identity provider members output"),
    )

    for i in range(len(spellings)):
        assert out[str(i)].startswith("Error: there is no action named"), spellings[i]
    for name, path in endpoints():
        if is_excluded(name, path):
            assert f"{name}:" not in out["f"]


@pytest.mark.parametrize(
    "name, params",
    [
        ("GET /repos/{repo_id}", {"repo_id": "../auth/users"}),
        ("GET /repos/{repo_id}", {"repo_id": "1/../../auth/users"}),
        ("GET /repos/{repo_id}", {"repo_id": "1%2F..%2Fauth"}),
        ("GET /repos/{repo_id}", {"repo_id": 1.5}),
        ("GET /repos/{repo_id}", {}),
        ("GET /ai/status/{job_id}", {"job_id": "../../auth/users"}),
        ("GET /ai/status/{job_id}", {"job_id": ".."}),
        ("GET /ai/status/{job_id}", {"job_id": "a%2Fb"}),
        ("GET /ai/status/{job_id}", {"job_id": {"x": 1}}),
        ("GET /runs", {"stream": "stderr"}),
        ("GET /runs", {"repository_id": {"$ne": 1}}),
    ],
)
def test_parameters_cannot_steer_a_call_elsewhere(client, standin, admin_user, name, params):
    out = ask(client, standin, admin_user, act("c", "call_action", name=name, params=params))
    assert out["c"].startswith("Error: "), out["c"]
    assert "refused with HTTP" not in out["c"]  # stopped before any request


def test_a_long_result_is_cut_with_a_note(client, standin, admin_user, db_session, monkeypatch):
    monkeypatch.setattr(actions, "CALL_CHARS", 100)
    for i in range(5):
        db_session.add(
            Repository(
                name=f"repo-{i}",
                repo_type="local",
                local_path=f"/tmp/{i}",
                created_by=admin_user.id,
            )
        )
    db_session.flush()

    out = ask(client, standin, admin_user, act("c", "call_action", name="GET /repos"))

    assert out["c"].startswith("[{")
    assert "[Cut: 100 of " in out["c"]
    assert len(out["c"]) < 300
