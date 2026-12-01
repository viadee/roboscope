"""Both wire formats through the chat's API, against recorded provider streams (no network)."""

import json

import httpx
import pytest

from src.ai.encryption import encrypt_api_key
from src.ai.models import AiProvider
from src.config import settings
from tests.assistant.conftest import new_conversation, say
from tests.conftest import auth_header

ANTHROPIC_STREAM = """event: message_start
data: {"type":"message_start","message":{"id":"msg_1","type":"message","role":"assistant","content":[],"model":"claude-x","usage":{"input_tokens":25,"output_tokens":1}}}

event: content_block_start
data: {"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}

event: ping
data: {"type": "ping"}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Three runs"}}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":" failed."}}

event: content_block_stop
data: {"type":"content_block_stop","index":0}

event: message_delta
data: {"type":"message_delta","delta":{"stop_reason":"end_turn","stop_sequence":null},"usage":{"output_tokens":7}}

event: message_stop
data: {"type":"message_stop"}

"""

ANTHROPIC_TOOL_STREAM = """event: message_start
data: {"type":"message_start","message":{"id":"msg_1","type":"message","role":"assistant","content":[],"model":"claude-x","usage":{"input_tokens":40,"output_tokens":1}}}

event: content_block_start
data: {"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Let me look."}}

event: content_block_stop
data: {"type":"content_block_stop","index":0}

event: content_block_start
data: {"type":"content_block_start","index":1,"content_block":{"type":"tool_use","id":"call_1","name":"echo","input":{}}}

event: content_block_delta
data: {"type":"content_block_delta","index":1,"delta":{"type":"input_json_delta","partial_json":""}}

event: content_block_delta
data: {"type":"content_block_delta","index":1,"delta":{"type":"input_json_delta","partial_json":"{\\"text\\": \\"o"}}

event: content_block_delta
data: {"type":"content_block_delta","index":1,"delta":{"type":"input_json_delta","partial_json":"ne\\"}"}}

event: content_block_stop
data: {"type":"content_block_stop","index":1}

event: content_block_start
data: {"type":"content_block_start","index":2,"content_block":{"type":"tool_use","id":"call_2","name":"echo","input":{}}}

event: content_block_delta
data: {"type":"content_block_delta","index":2,"delta":{"type":"input_json_delta","partial_json":"{\\"text\\": \\"two\\"}"}}

event: content_block_stop
data: {"type":"content_block_stop","index":2}

event: message_delta
data: {"type":"message_delta","delta":{"stop_reason":"tool_use","stop_sequence":null},"usage":{"output_tokens":20}}

event: message_stop
data: {"type":"message_stop"}

"""

OPENAI_STREAM = """data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":"Three runs"},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":" failed."},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[],"usage":{"prompt_tokens":25,"completion_tokens":7,"total_tokens":32}}

data: [DONE]

"""

OPENAI_TOOL_STREAM = """data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"role":"assistant","content":"Let me look."},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"echo","arguments":""}}]},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"function":{"arguments":"{\\"text\\": \\"o"}}]},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"function":{"arguments":"ne\\"}"}}]},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"tool_calls":[{"index":1,"id":"call_2","type":"function","function":{"name":"echo","arguments":"{\\"text\\": \\"two\\"}"}}]},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[],"usage":{"prompt_tokens":40,"completion_tokens":20,"total_tokens":60}}

data: [DONE]

"""

FORMATS = {
    "anthropic": (ANTHROPIC_TOOL_STREAM, ANTHROPIC_STREAM),
    "ollama": (OPENAI_TOOL_STREAM, OPENAI_STREAM),
}


@pytest.fixture
def recorded(monkeypatch):
    """Serve recorded streams, one per request, to the provider client.

    Records each request and the TLS verification the client was built with.
    """
    seen: list[httpx.Request] = []
    verify: list = []
    real_client = httpx.Client

    def install(*bodies: str, status: int = 200):
        queue = list(bodies)

        def handler(request):
            seen.append(request)
            return httpx.Response(
                status, text=queue.pop(0), headers={"content-type": "text/event-stream"}
            )

        def client(**kwargs):
            verify.append(kwargs.get("verify"))
            return real_client(transport=httpx.MockTransport(handler))

        monkeypatch.setattr(httpx, "Client", client)
        return seen, verify

    return install


def _provider(db, user, provider_type):
    db.add(
        AiProvider(
            name=provider_type,
            provider_type=provider_type,
            model_name="m",
            api_key_encrypted=encrypt_api_key("sk-test"),
            assistant_opt_in=True,
            created_by=user.id,
        )
    )
    db.flush()


def test_anthropic_stream(client, db_session, admin_user, chat_enabled, recorded, no_tools):
    _provider(db_session, admin_user, "anthropic")
    seen, _ = recorded(ANTHROPIC_STREAM)

    events = say(client, admin_user, new_conversation(client, admin_user), "Why?")

    assert "".join(d["text"] for e, d in events if e == "delta") == "Three runs failed."
    assert events[-1][0] == "done"
    assert events[-1][1]["tokens_used"] == 32
    req = seen[0]
    assert str(req.url) == "https://api.anthropic.com/v1/messages"
    assert req.headers["x-api-key"] == "sk-test"
    payload = json.loads(req.content)
    assert payload["stream"] is True
    assert payload["messages"] == [{"role": "user", "content": [{"type": "text", "text": "Why?"}]}]
    assert "tools" not in payload  # none registered


def test_openai_compatible_stream(client, db_session, admin_user, chat_enabled, recorded):
    _provider(db_session, admin_user, "ollama")
    seen, _ = recorded(OPENAI_STREAM)

    events = say(client, admin_user, new_conversation(client, admin_user), "Why?")

    assert "".join(d["text"] for e, d in events if e == "delta") == "Three runs failed."
    assert events[-1][1]["tokens_used"] == 32
    req = seen[0]
    assert str(req.url) == "http://localhost:11434/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-test"
    payload = json.loads(req.content)
    assert payload["stream"] is True
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][1:] == [{"role": "user", "content": "Why?"}]


@pytest.mark.parametrize("provider_type", ["anthropic", "ollama"])
def test_tool_calls_end_in_the_same_stored_conversation_in_both_formats(
    client, db_session, admin_user, chat_enabled, recorded, echo_tool, provider_type
):
    _provider(db_session, admin_user, provider_type)
    recorded(*FORMATS[provider_type])
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "Why?")

    assert [e for e, _ in events] == [
        "delta",
        "tool_call",
        "tool_result",
        "tool_call",
        "tool_result",
        "delta",
        "delta",
        "done",
    ]
    conv = client.get(f"/api/v1/assistant/conversations/{cid}", headers=auth_header(admin_user))
    stored = [
        (m["role"], m["content"], m["tool_calls"], m["tool_call_id"])
        for m in conv.json()["messages"]
    ]
    assert stored == [
        ("user", "Why?", None, None),
        (
            "assistant",
            "Let me look.",
            [
                {"id": "call_1", "name": "echo", "arguments": {"text": "one"}},
                {"id": "call_2", "name": "echo", "arguments": {"text": "two"}},
            ],
            None,
        ),
        ("tool", "echo: one", None, "call_1"),
        ("tool", "echo: two", None, "call_2"),
        ("assistant", "Three runs failed.", None, None),
    ]
    assert (
        conv.json()["tokens_used"]
        == {"anthropic": 25 + 7 + 40 + 20, "ollama": 32 + 60}[provider_type]
    )


def test_anthropic_gets_the_tools_and_their_results_in_its_format(
    client, db_session, admin_user, chat_enabled, recorded, echo_tool
):
    _provider(db_session, admin_user, "anthropic")
    seen, _ = recorded(ANTHROPIC_TOOL_STREAM, ANTHROPIC_STREAM)

    say(client, admin_user, new_conversation(client, admin_user), "Why?")

    first, second = (json.loads(r.content) for r in seen)
    assert first["tools"] == [
        {
            "name": "echo",
            "description": "Repeat a text.",
            "input_schema": {"type": "object", "properties": {"text": {"type": "string"}}},
        }
    ]
    assert second["messages"] == [
        {"role": "user", "content": [{"type": "text", "text": "Why?"}]},
        {
            "role": "assistant",
            "content": [
                {"type": "text", "text": "Let me look."},
                {"type": "tool_use", "id": "call_1", "name": "echo", "input": {"text": "one"}},
                {"type": "tool_use", "id": "call_2", "name": "echo", "input": {"text": "two"}},
            ],
        },
        {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": "call_1", "content": "echo: one"},
                {"type": "tool_result", "tool_use_id": "call_2", "content": "echo: two"},
            ],
        },
    ]


def test_openai_compatible_gets_the_tools_and_their_results_in_its_format(
    client, db_session, admin_user, chat_enabled, recorded, echo_tool
):
    _provider(db_session, admin_user, "ollama")
    seen, _ = recorded(OPENAI_TOOL_STREAM, OPENAI_STREAM)

    say(client, admin_user, new_conversation(client, admin_user), "Why?")

    first, second = (json.loads(r.content) for r in seen)
    assert first["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "echo",
                "description": "Repeat a text.",
                "parameters": {"type": "object", "properties": {"text": {"type": "string"}}},
            },
        }
    ]
    assert second["messages"][1:] == [
        {"role": "user", "content": "Why?"},
        {
            "role": "assistant",
            "content": "Let me look.",
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "echo", "arguments": '{"text": "one"}'},
                },
                {
                    "id": "call_2",
                    "type": "function",
                    "function": {"name": "echo", "arguments": '{"text": "two"}'},
                },
            ],
        },
        {"role": "tool", "tool_call_id": "call_1", "content": "echo: one"},
        {"role": "tool", "tool_call_id": "call_2", "content": "echo: two"},
    ]


@pytest.mark.parametrize("insecure", [False, True])
def test_outbound_calls_honour_the_insecure_tls_switch(
    client, db_session, admin_user, chat_enabled, recorded, monkeypatch, insecure
):
    monkeypatch.setattr(settings, "INSECURE_TLS", insecure)
    _provider(db_session, admin_user, "openai")
    _, verify = recorded(OPENAI_STREAM)

    say(client, admin_user, new_conversation(client, admin_user), "Why?")

    assert verify == [not insecure]


def test_a_provider_error_status_reaches_the_user(
    client, db_session, admin_user, chat_enabled, recorded
):
    _provider(db_session, admin_user, "openai")
    recorded('{"error":{"message":"invalid api key"}}', status=401)

    events = say(client, admin_user, new_conversation(client, admin_user), "Why?")

    assert events[-1][0] == "error"
    assert "401" in events[-1][1]["detail"]
    assert "invalid api key" not in events[-1][1]["detail"]  # the body goes to the log


def test_an_unreachable_provider_is_named_without_its_url_credentials(
    client, db_session, admin_user, viewer_user, chat_enabled, monkeypatch, caplog
):
    """Regression (chat-first review): the provider's URL, `user:token@`
    included, reached every chat user, a VIEWER too, in the `error` event."""
    _provider(db_session, admin_user, "openai")
    db_session.query(AiProvider).one().api_base_url = "https://svc:hunter2-token@llm.corp/v1"
    db_session.flush()

    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    real_client = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(refuse))
    )

    events = say(client, viewer_user, new_conversation(client, viewer_user), "Why?")

    assert events[-1] == ("error", {"detail": "The model provider is unreachable."})
    assert "llm.corp" in caplog.text and "hunter2-token" not in caplog.text
