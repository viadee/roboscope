"""The chat through its HTTP API, with the scripted stand-in playing the model."""

from src.ai.models import AiProvider
from src.assistant import providers
from src.governance.flags import FEATURE_FLAGS
from tests.assistant.conftest import new_conversation, say
from tests.conftest import auth_header


def test_a_message_streams_the_answer_and_both_are_stored(client, admin_user, standin):
    standin.replies = [[{"text": "Hello"}, {"text": ", tester."}, {"usage": 12}]]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Hi there")

    assert [e for e, _ in events] == ["delta", "delta", "done"]
    assert "".join(d["text"] for e, d in events if e == "delta") == "Hello, tester."
    assert events[-1][1]["tokens_used"] == 12
    assert standin.calls[0]["messages"] == [{"role": "user", "content": "Hi there"}]

    conv = client.get(f"/api/v1/assistant/conversations/{cid}", headers=auth_header(admin_user))
    assert conv.status_code == 200
    body = conv.json()
    assert [(m["role"], m["content"]) for m in body["messages"]] == [
        ("user", "Hi there"),
        ("assistant", "Hello, tester."),
    ]
    assert body["title"] == "Hi there"
    assert body["provider_name"] == "Stand-in"
    assert body["tokens_used"] == 12


def test_the_next_turn_sends_the_stored_history(client, admin_user, standin):
    standin.replies = [[{"text": "First answer"}], [{"text": "Second answer"}]]
    cid = new_conversation(client, admin_user)

    say(client, admin_user, cid, "one")
    say(client, admin_user, cid, "two")

    assert standin.calls[1]["messages"] == [
        {"role": "user", "content": "one"},
        {"role": "assistant", "content": "First answer"},
        {"role": "user", "content": "two"},
    ]


def test_a_provider_failure_ends_the_stream_with_an_error_and_keeps_the_question(
    client, admin_user, standin, monkeypatch
):
    def broken(provider, system, messages, tools):
        yield {"text": "partial"}
        raise RuntimeError("LLM provider unreachable")

    monkeypatch.setitem(providers.STREAMS, "standin", broken)
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Hi")

    assert events[-1] == ("error", {"detail": "LLM provider unreachable"})
    conv = client.get(f"/api/v1/assistant/conversations/{cid}", headers=auth_header(admin_user))
    assert [m["role"] for m in conv.json()["messages"]] == ["user"]


def test_an_error_text_is_masked_before_the_browser(client, admin_user, standin, monkeypatch):
    """Whatever an error says, a URL's credentials never reach the stream."""

    def boom(provider, system, messages, tools):
        raise RuntimeError("unreachable at https://svc:hunter2-token@llm.corp/v1")
        yield  # pragma: no cover

    monkeypatch.setitem(providers.STREAMS, "standin", boom)
    events = say(client, admin_user, new_conversation(client, admin_user), "Hi")

    assert events[-1] == ("error", {"detail": "unreachable at https://***@llm.corp/v1"})


# --- privacy -----------------------------------------------------------------


def test_conversations_are_listed_for_their_owner_only(client, admin_user, viewer_user, standin):
    standin.replies = [[{"text": "ok"}]]
    mine = new_conversation(client, viewer_user)
    say(client, viewer_user, mine, "Which tests are flaky?")
    new_conversation(client, admin_user)

    r = client.get("/api/v1/assistant/conversations", headers=auth_header(viewer_user))

    assert r.status_code == 200
    assert [(c["id"], c["title"]) for c in r.json()] == [(mine, "Which tests are flaky?")]


def test_another_users_conversation_is_not_found(client, admin_user, viewer_user, standin):
    cid = new_conversation(client, viewer_user)
    h = auth_header(admin_user)  # even an administrator does not read content

    assert client.get(f"/api/v1/assistant/conversations/{cid}", headers=h).status_code == 404
    r = client.post(
        f"/api/v1/assistant/conversations/{cid}/messages", json={"content": "x"}, headers=h
    )
    assert r.status_code == 404
    assert standin.calls == []


# --- flag and provider ---------------------------------------------------------


def test_the_chat_flag_is_registered_off_by_default(client, admin_user, monkeypatch):
    monkeypatch.delenv("ROBOSCOPE_FEATURE_ASSISTANT", raising=False)
    assert FEATURE_FLAGS["assistant"] is False

    r = client.get("/api/v1/assistant/conversations", headers=auth_header(admin_user))

    assert r.status_code == 403
    features = client.get("/api/v1/config/features", headers=auth_header(admin_user)).json()
    assert features["flags"]["assistant"] is False


def test_without_a_provider_a_message_is_refused_before_anything_is_stored(
    client, admin_user, chat_enabled
):
    cid = new_conversation(client, admin_user)
    h = auth_header(admin_user)

    r = client.post(
        f"/api/v1/assistant/conversations/{cid}/messages", json={"content": "Hi"}, headers=h
    )

    assert r.status_code == 400
    assert client.get(f"/api/v1/assistant/conversations/{cid}", headers=h).json()["messages"] == []


def test_the_stand_in_is_not_selectable_outside_tests(client, db_session, admin_user, chat_enabled):
    h = auth_header(admin_user)
    r = client.post(
        "/api/v1/ai/providers",
        json={"name": "s", "provider_type": "standin", "model_name": "script"},
        headers=h,
    )
    assert r.status_code == 422

    # A stand-in row smuggled into the database finds no implementation.
    db_session.add(
        AiProvider(
            name="S",
            provider_type="standin",
            model_name="x",
            assistant_opt_in=True,
            created_by=admin_user.id,
        )
    )
    db_session.flush()
    cid = new_conversation(client, admin_user)
    events = say(client, admin_user, cid, "Hi")
    assert events[-1][0] == "error"
