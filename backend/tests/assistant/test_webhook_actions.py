"""Webhook changes in the chat behind a flag and a role (#108), through the chat's
HTTP API with the stand-in model. Reading webhooks stays as it is."""

import pytest

from src.audit.models import AuditLog
from src.governance.flags import FEATURE_FLAGS, env_key, resolve_flag
from src.settings.models import AppSetting
from src.webhooks.models import Webhook
from tests.assistant.conftest import new_conversation, say
from tests.assistant.test_approval import act, actions_of, approve
from tests.assistant.test_plans import plan

FLAG = "assistantWebhooks"
ROLE_KEY = "features.assistantWebhooks.role"
WRITES = [
    ("POST /webhooks/hooks", {"name": "ci", "url": "https://hooks.example.com/r"}),
    ("PATCH /webhooks/hooks/{webhook_id}", {"webhook_id": 1, "name": "x"}),
    ("DELETE /webhooks/hooks/{webhook_id}", {"webhook_id": 1}),
    ("POST /webhooks/hooks/{webhook_id}/test", {"webhook_id": 1}),
]
ADD = WRITES[0]


@pytest.fixture(autouse=True)
def no_executor(held):
    """Dispatched tasks wait: nothing is sent."""


@pytest.fixture
def flag_on(monkeypatch):
    monkeypatch.setenv(env_key(FLAG), "true")


@pytest.fixture
def editor_user(db_session):
    from src.auth.constants import Role
    from src.auth.models import User

    user = User(email="ed@test.com", username="ed", hashed_password="x", role=Role.EDITOR)
    db_session.add(user)
    db_session.flush()
    return user


def floor(db_session, value: str) -> None:
    row = db_session.query(AppSetting).filter_by(key=ROLE_KEY).one_or_none()
    if row is None:
        db_session.add(AppSetting(key=ROLE_KEY, value=value, category="features"))
    else:
        row.value = value
    db_session.flush()


def turn(client, standin, user, *parts) -> tuple[int, dict[str, str], list[dict]]:
    standin.replies = [list(parts), [{"text": "done"}]]
    cid = new_conversation(client, user)
    events = say(client, user, cid, "set up a webhook")
    out = {d["id"]: d["content"] for e, d in events if e == "tool_result"}
    return cid, out, [d for e, d in events if e == "action"]


def blocked(db_session) -> list[AuditLog]:
    return (
        db_session.query(AuditLog)
        .filter_by(action="blocked", resource_type="assistant_action")
        .all()
    )


# --- default off -------------------------------------------------------------------


def test_the_flag_is_registered_off(db_session, monkeypatch):
    monkeypatch.delenv(env_key(FLAG), raising=False)
    assert FEATURE_FLAGS[FLAG] is False
    assert resolve_flag(db_session, FLAG).value is False


def test_the_settings_offer_the_flag_off_and_the_floor_at_admin(db_session):
    from src.settings.service import get_setting_value, seed_default_settings

    seed_default_settings(db_session)
    assert get_setting_value(db_session, f"features.{FLAG}") == "false"
    assert get_setting_value(db_session, ROLE_KEY) == "admin"


def test_the_env_override_locks_the_toggle(client, admin_user, monkeypatch):
    from tests.conftest import auth_header

    monkeypatch.setenv(env_key(FLAG), "true")
    r = client.get("/api/v1/config/features", headers=auth_header(admin_user)).json()
    assert (r["flags"][FLAG], r["locked"][FLAG]) == (True, True)


def test_with_the_flag_off_webhook_changes_are_unavailable_with_the_view(
    client, standin, admin_user, db_session
):
    calls = [act(f"c{i}", "call_action", name=n, params=p) for i, (n, p) in enumerate(WRITES)]
    descs = [act(f"d{i}", "describe_action", name=n) for i, (n, _) in enumerate(WRITES)]
    cid, out, pending = turn(
        client,
        standin,
        admin_user,
        act("f", "find_action", query="create a webhook"),
        *calls,
        *descs,
        plan({"name": ADD[0], "params": ADD[1]}),
        act("r", "call_action", name="GET /webhooks/hooks"),
    )

    for i, (name, _) in enumerate(WRITES):
        want = f"Error: {name} is not available in the chat (webhook changes are switched off"
        assert out[f"c{i}"].startswith(want), out[f"c{i}"]
        assert out[f"c{i}"].endswith("; open /settings")
        assert out[f"d{i}"] == out[f"c{i}"]
        assert f"{name}: " not in out["f"]
    assert "; not available in the chat; open /settings" in out["f"]
    assert out["p"].startswith(f"Error: step 1: {ADD[0]} is not available in the chat")
    assert pending == [] and actions_of(client, admin_user, cid) == []
    assert out["r"] == "[]"  # reading stays
    assert db_session.query(Webhook).count() == 0
    assert blocked(db_session) == []  # unavailable, like a left-out action: not a refusal


# --- on, role met --------------------------------------------------------------------


def test_with_the_flag_on_an_admin_gets_an_irreversible_proposal_approved_on_its_own(
    client, standin, admin_user, db_session, flag_on
):
    cid, out, pending = turn(
        client,
        standin,
        admin_user,
        act("d", "describe_action", name=ADD[0]),
        act("c", "call_action", name=ADD[0], params=ADD[1]),
    )
    assert "Irreversible" in out["d"] and "secret" not in out["d"]
    assert pending[0]["classification"] == "irreversible"
    assert db_session.query(Webhook).count() == 0  # nothing before the approval

    standin.replies = [[{"text": "Set up."}]]
    status, _ = approve(client, admin_user, cid, pending[0]["id"])

    assert status == 200
    assert actions_of(client, admin_user, cid)[0]["state"] == "executed"
    assert db_session.query(Webhook).one().url == "https://hooks.example.com/r"


def test_the_secret_stays_withheld_with_the_flag_on(client, standin, admin_user, flag_on):
    _, out, pending = turn(
        client,
        standin,
        admin_user,
        act("c", "call_action", name=ADD[0], params={**ADD[1], "secret": "s3cr3t-value"}),
    )
    assert out["c"].startswith("Error: unknown parameter(s) ['secret']")
    assert pending == []


def test_a_configured_floor_lets_an_editor_propose(
    client, standin, editor_user, db_session, flag_on
):
    floor(db_session, "editor")
    _, out, pending = turn(
        client, standin, editor_user, act("c", "call_action", name=ADD[0], params=ADD[1])
    )
    assert len(pending) == 1, out


# --- on, role not met ------------------------------------------------------------------


@pytest.mark.parametrize("setting", [None, "admin", "editr"])  # default, set, invalid: admin
def test_below_the_floor_the_refusal_says_so_and_is_audited(
    client, standin, editor_user, db_session, flag_on, setting
):
    if setting:
        floor(db_session, setting)
    cid, out, pending = turn(
        client,
        standin,
        editor_user,
        act("c", "call_action", name=ADD[0], params=ADD[1]),
        plan({"name": ADD[0], "params": ADD[1]}),
    )

    assert out["c"] == (
        f"Error: {ADD[0]} is not available in the chat (webhook changes in the chat need "
        "the role admin or higher; yours is editor); open /settings"
    )
    assert out["p"] == f"Error: step 1: {out['c'].removeprefix('Error: ')}"
    assert pending == [] and actions_of(client, editor_user, cid) == []
    entries = blocked(db_session)
    assert len(entries) == 2
    assert all(e.user_id == editor_user.id and ADD[0] in e.detail for e in entries)


# --- at execution time -------------------------------------------------------------------


def test_switching_the_flag_off_before_the_approval_refuses_and_audits(
    client, standin, admin_user, db_session, flag_on, monkeypatch
):
    cid, _, pending = turn(
        client, standin, admin_user, act("c", "call_action", name=ADD[0], params=ADD[1])
    )
    monkeypatch.setenv(env_key(FLAG), "false")
    standin.replies = [[{"text": "It was refused."}]]

    approve(client, admin_user, cid, pending[0]["id"])

    action = actions_of(client, admin_user, cid)[0]
    assert action["state"] == "failed"
    assert "webhook changes are switched off" in action["outcome"]
    assert db_session.query(Webhook).count() == 0
    assert len(blocked(db_session)) == 1


def test_losing_the_role_before_the_approval_refuses_and_audits(
    client, standin, editor_user, db_session, flag_on
):
    floor(db_session, "editor")
    cid, _, pending = turn(
        client, standin, editor_user, act("c", "call_action", name=ADD[0], params=ADD[1])
    )
    floor(db_session, "admin")
    standin.replies = [[{"text": "It was refused."}]]

    approve(client, editor_user, cid, pending[0]["id"])

    action = actions_of(client, editor_user, cid)[0]
    assert action["state"] == "failed"
    assert "need the role admin or higher" in action["outcome"]
    assert db_session.query(Webhook).count() == 0
    assert len(blocked(db_session)) == 1


def test_the_endpoints_own_floor_still_applies_underneath(
    client, standin, viewer_user, db_session, flag_on
):
    floor(db_session, "viewer")  # the chat lets a viewer propose; the endpoint needs editor
    cid, _, pending = turn(
        client, standin, viewer_user, act("c", "call_action", name=ADD[0], params=ADD[1])
    )
    standin.replies = [[{"text": "Refused."}]]

    approve(client, viewer_user, cid, pending[0]["id"])

    action = actions_of(client, viewer_user, cid)[0]
    assert (action["state"], action["status_code"]) == ("failed", 403)
    assert db_session.query(Webhook).count() == 0
