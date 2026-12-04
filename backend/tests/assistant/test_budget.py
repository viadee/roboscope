"""Budgets, usage, the chat's role floor and retention (#95), through the chat's
HTTP API with the stand-in as the model."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from src.assistant import providers
from src.audit.models import AuditLog
from src.settings.models import AppSetting
from tests.assistant.conftest import call, new_conversation, say
from tests.conftest import auth_header


def _setting(db, key: str, value: str) -> None:
    db.add(AppSetting(key=key, value=value, value_type="string", category="test"))
    db.flush()


def _conversation(client, user, cid):
    r = client.get(f"/api/v1/assistant/conversations/{cid}", headers=auth_header(user))
    assert r.status_code == 200
    return r.json()


# --- usage ------------------------------------------------------------------


def test_reported_usage_is_stored_and_not_marked_estimated(client, admin_user, standin):
    standin.replies = [[{"text": "Hi"}, {"usage": 40}]]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Hello")

    assert events[-1] == (
        "done",
        {
            "message_id": events[-1][1]["message_id"],
            "tokens_used": 40,
            "tokens_estimated": False,
            "stopped": False,
        },
    )
    body = _conversation(client, admin_user, cid)
    assert (body["tokens_used"], body["tokens_estimated"]) == (40, False)


def test_without_reported_usage_the_tokens_are_estimated_and_marked(client, admin_user, standin):
    standin.replies = [[{"text": "x" * 4000}]]  # no usage part
    cid = new_conversation(client, admin_user)

    say(client, admin_user, cid, "Hello")

    body = _conversation(client, admin_user, cid)
    assert body["tokens_estimated"] is True
    assert body["tokens_used"] >= 1000  # at least the answer, ~4 characters per token


def test_a_step_that_fails_after_reporting_usage_is_still_counted(
    client, admin_user, standin, monkeypatch
):
    def broken(provider, system, messages, tools):
        yield {"usage": 7}
        yield {"text": "partial"}
        raise RuntimeError("LLM provider unreachable")

    monkeypatch.setitem(providers.STREAMS, "standin", broken)
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Hi")

    assert events[-1][0] == "error"
    assert _conversation(client, admin_user, cid)["tokens_used"] == 7


# --- budgets ----------------------------------------------------------------


def test_the_conversation_budget_ends_the_turn_before_the_next_model_call(
    client, db_session, admin_user, standin, echo_tool
):
    _setting(db_session, "assistant_tokens_per_conversation", "10")
    standin.replies = [[call("c1", "one"), {"usage": 10}], [{"text": "never asked"}]]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Look")

    assert [e for e, _ in events] == ["tool_call", "tool_result", "error"]
    assert events[-1][1]["budget"] == "conversation"
    assert events[-1][1]["limit"] == 10
    assert "budget" in events[-1][1]["detail"]
    assert len(standin.calls) == 1  # no further model call
    # The completed step stays stored, with its result.
    assert [m["role"] for m in _conversation(client, admin_user, cid)["messages"]] == [
        "user",
        "assistant",
        "tool",
    ]


def test_the_day_budget_spans_conversations_and_survives_deleting_them(
    client, db_session, viewer_user, standin
):
    _setting(db_session, "assistant_tokens_per_user_day", "10")
    standin.replies = [[{"text": "ok"}, {"usage": 10}]]
    first = new_conversation(client, viewer_user)
    say(client, viewer_user, first, "Hi")
    h = auth_header(viewer_user)
    assert client.delete(f"/api/v1/assistant/conversations/{first}", headers=h).status_code == 204

    second = new_conversation(client, viewer_user)
    events = say(client, viewer_user, second, "Again")

    assert events == [("error", events[0][1])]
    assert events[0][1]["budget"] == "day"
    assert len(standin.calls) == 1
    # Refused before it was stored: no unanswered question piles up.
    assert _conversation(client, viewer_user, second)["messages"] == []


def test_the_day_budget_is_per_user(client, db_session, admin_user, viewer_user, standin):
    _setting(db_session, "assistant_tokens_per_user_day", "10")
    standin.replies = [[{"text": "ok"}, {"usage": 10}], [{"text": "mine"}, {"usage": 1}]]
    say(client, viewer_user, new_conversation(client, viewer_user), "Hi")

    events = say(client, admin_user, new_conversation(client, admin_user), "Hi")

    assert events[-1][0] == "done"


def test_a_budget_of_zero_means_no_limit(client, db_session, admin_user, standin):
    _setting(db_session, "assistant_tokens_per_conversation", "0")
    _setting(db_session, "assistant_tokens_per_user_day", "0")
    standin.replies = [[{"text": "a"}, {"usage": 10**9}], [{"text": "b"}, {"usage": 1}]]
    cid = new_conversation(client, admin_user)
    say(client, admin_user, cid, "one")

    assert say(client, admin_user, cid, "two")[-1][0] == "done"


# --- role floor -------------------------------------------------------------


def test_below_the_role_floor_the_chat_refuses_and_a_refused_change_is_audited(
    client, db_session, admin_user, viewer_user, standin
):
    _setting(db_session, "features.assistant.role", "editor")
    h = auth_header(viewer_user)

    assert client.get("/api/v1/assistant/conversations", headers=h).status_code == 403
    r = client.post("/api/v1/assistant/conversations", headers=h)

    assert r.status_code == 403
    assert r.json()["detail"] == "insufficient_role"
    blocked = db_session.query(AuditLog).filter_by(action="blocked", user_id=viewer_user.id).all()
    assert [b.detail for b in blocked] == ["insufficient_role:assistant:viewer"]
    # At or above the floor the chat works.
    assert (
        client.post("/api/v1/assistant/conversations", headers=auth_header(admin_user)).status_code
        == 201
    )


def test_by_default_every_role_may_use_the_chat(client, viewer_user, standin):
    standin.replies = [[{"text": "ok"}]]
    assert say(client, viewer_user, new_conversation(client, viewer_user), "Hi")[-1][0] == "done"


def test_a_mistyped_role_floor_closes_the_chat_to_all_but_administrators(
    client, db_session, admin_user, viewer_user, standin
):
    _setting(db_session, "features.assistant.role", "editr")

    url = "/api/v1/assistant/conversations"
    assert client.get(url, headers=auth_header(viewer_user)).status_code == 403
    assert client.get(url, headers=auth_header(admin_user)).status_code == 200


# --- administrators see usage, not content -----------------------------------


def test_administrators_see_usage_per_user_but_no_content(client, admin_user, viewer_user, standin):
    standin.replies = [[{"text": "the secret plan"}, {"usage": 25}]]
    cid = new_conversation(client, viewer_user)
    say(client, viewer_user, cid, "my private question")
    h = auth_header(viewer_user)
    client.patch(f"/api/v1/assistant/conversations/{cid}", json={"title": "private"}, headers=h)

    r = client.get("/api/v1/assistant/usage", headers=auth_header(admin_user))

    assert r.status_code == 200
    assert r.json() == [
        {
            "user_id": viewer_user.id,
            "username": "viewer",
            "tokens_today": 25,
            "tokens_total": 25,
            "estimated": False,
            "conversations": 1,
        }
    ]
    for text in ("secret plan", "private question", "private"):
        assert text not in r.text


def test_only_administrators_see_usage(client, viewer_user, standin):
    r = client.get("/api/v1/assistant/usage", headers=auth_header(viewer_user))
    assert r.status_code == 403


# --- retention --------------------------------------------------------------


def test_the_retention_job_removes_conversations_older_than_the_setting(
    client, db_session, admin_user, standin
):
    from src.assistant.models import Conversation, Message, PendingAction
    from src.audit.retention import enforce_retention

    _setting(db_session, "report_retention_days", "30")
    standin.replies = [[{"text": "old"}], [{"text": "new"}]]
    old = new_conversation(client, admin_user)
    say(client, admin_user, old, "old question")
    recent = new_conversation(client, admin_user)
    say(client, admin_user, recent, "new question")
    db_session.get(Conversation, old).updated_at = datetime.now(UTC).replace(
        tzinfo=None
    ) - timedelta(days=31)
    db_session.add(
        PendingAction(
            conversation_id=old,
            tool_call_id="c",
            action="POST /runs",
            values={},
            classification="change",
        )
    )
    db_session.flush()

    with patch("src.audit.retention.get_sync_session") as session:
        session.return_value.__enter__ = lambda s: db_session
        session.return_value.__exit__ = lambda s, *a: None
        result = enforce_retention()

    assert result["deleted_conversations"] == 1
    h = auth_header(admin_user)
    assert [c["id"] for c in client.get("/api/v1/assistant/conversations", headers=h).json()] == [
        recent
    ]
    assert db_session.query(Message).filter_by(conversation_id=old).count() == 0
    assert db_session.query(PendingAction).filter_by(conversation_id=old).count() == 0
