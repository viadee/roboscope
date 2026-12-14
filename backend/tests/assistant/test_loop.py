"""The tool-calling loop through the chat's HTTP API, with the stand-in as the model."""

from src.assistant import budget, loop
from src.settings.models import AppSetting
from tests.assistant.conftest import call, new_conversation, say
from tests.conftest import auth_header


def _stored(client, user, cid):
    r = client.get(f"/api/v1/assistant/conversations/{cid}", headers=auth_header(user))
    assert r.status_code == 200
    return [
        (m["role"], m["content"], m["tool_calls"], m["tool_call_id"]) for m in r.json()["messages"]
    ]


def test_several_tool_calls_in_a_row_end_in_one_answer(client, admin_user, standin, echo_tool):
    standin.replies = [
        [{"text": "Let me look."}, call("c1", "one"), {"usage": 5}],
        [call("c2", "two"), {"usage": 5}],
        [{"text": "Found one and two."}, {"usage": 5}],
    ]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Look twice")

    assert [e for e, _ in events] == [
        "delta",
        "tool_call",
        "tool_result",
        "tool_call",
        "tool_result",
        "delta",
        "done",
    ]
    assert events[1][1] == {"id": "c1", "name": "echo", "arguments": {"text": "one"}}
    assert events[2][1] == {"id": "c1", "name": "echo", "content": "echo: one"}
    assert events[-1][1]["tokens_used"] == 15
    assert standin.calls[0]["tools"] == [
        {
            "name": "echo",
            "description": "Repeat a text.",
            "parameters": {"type": "object", "properties": {"text": {"type": "string"}}},
        }
    ]
    # Each result is fed back before the model is asked again.
    assert standin.calls[2]["messages"] == [
        {"role": "user", "content": "Look twice"},
        {
            "role": "assistant",
            "content": "Let me look.",
            "tool_calls": [{"id": "c1", "name": "echo", "arguments": {"text": "one"}}],
        },
        {"role": "tool", "tool_call_id": "c1", "content": "echo: one"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "c2", "name": "echo", "arguments": {"text": "two"}}],
        },
        {"role": "tool", "tool_call_id": "c2", "content": "echo: two"},
    ]
    assert _stored(client, admin_user, cid) == [
        ("user", "Look twice", None, None),
        (
            "assistant",
            "Let me look.",
            [{"id": "c1", "name": "echo", "arguments": {"text": "one"}}],
            None,
        ),
        ("tool", "echo: one", None, "c1"),
        ("assistant", "", [{"id": "c2", "name": "echo", "arguments": {"text": "two"}}], None),
        ("tool", "echo: two", None, "c2"),
        ("assistant", "Found one and two.", None, None),
    ]


def test_every_model_call_of_a_turn_is_told_the_interface_language(
    client, admin_user, standin, echo_tool
):
    standin.replies = [[call("c1", "one")], [{"text": "eins"}]]
    cid = new_conversation(client, admin_user)
    with client.stream(
        "POST",
        f"/api/v1/assistant/conversations/{cid}/messages",
        json={"content": "Hallo", "locale": "de"},
        headers=auth_header(admin_user),
    ) as r:
        r.read()

    assert len(standin.calls) == 2
    assert all("German" in c["system"] for c in standin.calls)


def test_deleting_a_conversation_removes_its_tool_calls_and_results(
    client, db_session, admin_user, standin, echo_tool
):
    from src.assistant.models import Message

    standin.replies = [[call("c1", "one")], [{"text": "done"}]]
    cid = new_conversation(client, admin_user)
    say(client, admin_user, cid, "Look")
    h = auth_header(admin_user)

    assert client.delete(f"/api/v1/assistant/conversations/{cid}", headers=h).status_code == 204

    assert db_session.query(Message).filter_by(conversation_id=cid).count() == 0


def test_the_next_turn_sees_the_stored_tool_calls(client, admin_user, standin, echo_tool):
    standin.replies = [[call("c1", "one")], [{"text": "one"}], [{"text": "again"}]]
    cid = new_conversation(client, admin_user)

    say(client, admin_user, cid, "first")
    say(client, admin_user, cid, "second")

    assert standin.calls[2]["messages"] == [
        {"role": "user", "content": "first"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "c1", "name": "echo", "arguments": {"text": "one"}}],
        },
        {"role": "tool", "tool_call_id": "c1", "content": "echo: one"},
        {"role": "assistant", "content": "one"},
        {"role": "user", "content": "second"},
    ]


def test_a_failing_or_unknown_tool_is_reported_back_to_the_model(
    client, admin_user, standin, echo_tool
):
    standin.replies = [
        [call("c1", "x", fail=True), call("c2", "x", name="nope")],
        [{"text": "Sorry, that did not work."}],
    ]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Try")

    assert events[-1][0] == "done"
    results = standin.calls[1]["messages"][-2:]
    assert results == [
        {"role": "tool", "tool_call_id": "c1", "content": "Error: echo was told to fail"},
        {"role": "tool", "tool_call_id": "c2", "content": "Error: there is no tool named 'nope'"},
    ]


def test_a_turn_stops_after_a_fixed_number_of_model_calls(client, admin_user, standin, echo_tool):
    standin.replies = [
        [call(f"c{i}", "again")] for i in range(budget.DEFAULTS[budget.STEPS_KEY] + 1)
    ]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Loop forever")

    assert len(standin.calls) == budget.DEFAULTS[budget.STEPS_KEY]
    assert events[-1][0] == "error"
    assert "steps" in events[-1][1]["detail"]
    # Everything done so far is stored, every call with its result.
    stored = _stored(client, admin_user, cid)
    assert [r for r, *_ in stored].count("tool") == budget.DEFAULTS[budget.STEPS_KEY]


def test_the_user_can_stop_a_running_answer(client, admin_user, standin, echo_tool):
    cid = new_conversation(client, admin_user)
    h = auth_header(admin_user)

    def press_stop():
        r = client.post(f"/api/v1/assistant/conversations/{cid}/stop", headers=h)
        assert r.status_code == 204

    standin.replies = [[{"text": "Hel"}, press_stop, {"text": "lo"}, call("c1", "never")]]

    events = say(client, admin_user, cid, "Hi")

    assert [e for e, _ in events] == ["delta", "done"]
    assert events[-1][1]["stopped"] is True
    assert _stored(client, admin_user, cid) == [
        ("user", "Hi", None, None),
        ("assistant", "Hel", None, None),
    ]


def test_stop_between_tool_calls_leaves_no_call_without_a_result(
    client, admin_user, standin, echo_tool, monkeypatch
):
    cid = new_conversation(client, admin_user)
    h = auth_header(admin_user)
    run = echo_tool.run

    def echo_then_stop(args, ctx):
        client.post(f"/api/v1/assistant/conversations/{cid}/stop", headers=h)
        return run(args, ctx)

    monkeypatch.setattr(echo_tool, "run", echo_then_stop, raising=False)
    standin.replies = [[call("c1", "one"), call("c2", "two")], [{"text": "never asked"}]]

    events = say(client, admin_user, cid, "Hi")

    assert events[-1][0] == "done" and events[-1][1]["stopped"] is True
    assert len(standin.calls) == 1
    assert [(r, c, i) for r, c, _, i in _stored(client, admin_user, cid)][2:] == [
        ("tool", "echo: one", "c1"),
        ("tool", "Not run: the user stopped the answer.", "c2"),
    ]


def test_a_tool_that_rolls_back_its_own_work_keeps_the_step_stored(
    client, admin_user, standin, echo_tool, monkeypatch
):
    run = echo_tool.run

    def echo_and_roll_back(args, ctx):
        ctx.db.rollback()  # e.g. an in-process action that failed and cleaned up
        return run(args, ctx)

    monkeypatch.setattr(echo_tool, "run", echo_and_roll_back)
    standin.replies = [[{"text": "Looking."}, call("c1", "one")], [{"text": "done"}]]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Hi")

    assert events[-1][0] == "done"
    assert [(r, c) for r, c, *_ in _stored(client, admin_user, cid)] == [
        ("user", "Hi"),
        ("assistant", "Looking."),
        ("tool", "echo: one"),
        ("assistant", "done"),
    ]


def test_stop_of_someone_elses_conversation_is_not_found(client, admin_user, viewer_user, standin):
    cid = new_conversation(client, viewer_user)
    r = client.post(f"/api/v1/assistant/conversations/{cid}/stop", headers=auth_header(admin_user))
    assert r.status_code == 404


def test_old_tool_results_are_dropped_first_when_the_context_grows_too_large(
    client, admin_user, standin, echo_tool
):
    n = loop.CONTEXT_CHARS * 2 // 3  # one result fits, two do not
    big = "x" * n
    standin.replies = [[call("c1", "x", times=n)], [call("c2", "x", times=n)], [{"text": "done"}]]
    cid = new_conversation(client, admin_user)

    say(client, admin_user, cid, "Read a lot")

    second, third = standin.calls[1]["messages"], standin.calls[2]["messages"]
    assert second[-1]["content"] == f"echo: {big}"  # still fits
    assert third[2] == {"role": "tool", "tool_call_id": "c1", "content": loop.DROPPED}
    assert third[4] == {"role": "tool", "tool_call_id": "c2", "content": f"echo: {big}"}
    # The stored conversation keeps everything.
    assert _stored(client, admin_user, cid)[2][1] == f"echo: {big}"


def test_a_provider_that_cannot_call_tools_is_marked_and_refused(client, admin_user, chat_enabled):
    h = auth_header(admin_user)
    r = client.post(
        "/api/v1/ai/providers",
        json={"name": "Tiny", "provider_type": "ollama", "model_name": "tiny", "is_default": True},
        headers=h,
    )
    assert r.status_code == 201
    assert r.json()["supports_tools"] is True  # the default
    pid = r.json()["id"]
    r = client.patch(
        f"/api/v1/ai/providers/{pid}",
        json={"supports_tools": False, "assistant_opt_in": True},
        headers=h,
    )
    assert r.json()["supports_tools"] is False
    listed = client.get("/api/v1/ai/providers", headers=h).json()
    assert [p["supports_tools"] for p in listed] == [False]
    cid = new_conversation(client, admin_user)

    r = client.post(
        f"/api/v1/assistant/conversations/{cid}/messages", json={"content": "Hi"}, headers=h
    )

    assert r.status_code == 400
    assert "cannot call tools" in r.json()["detail"]
    assert _stored(client, admin_user, cid) == []


def test_the_number_of_model_calls_per_answer_is_a_setting(
    client, admin_user, standin, echo_tool, db_session
):
    db_session.add(AppSetting(key=budget.STEPS_KEY, value="2", value_type="int", category="test"))
    db_session.flush()
    standin.replies = [[call(f"c{i}", "again")] for i in range(3)]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Loop forever")

    assert len(standin.calls) == 2
    assert "more than 2 steps" in events[-1][1]["detail"]
