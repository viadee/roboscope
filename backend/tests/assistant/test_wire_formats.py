"""Both wire formats through the chat's API, against recorded provider streams (no network)."""

import json

import httpx
import pytest

from src.ai.encryption import encrypt_api_key
from src.ai.models import AiProvider
from src.assistant import providers
from tests.assistant.conftest import new_conversation, say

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

OPENAI_STREAM = """data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":"Three runs"},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":" failed."},"finish_reason":null}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: {"id":"c1","object":"chat.completion.chunk","choices":[],"usage":{"prompt_tokens":25,"completion_tokens":7,"total_tokens":32}}

data: [DONE]

"""


@pytest.fixture
def recorded(monkeypatch):
    """Serve one recorded stream to whatever the provider client posts."""
    seen: list[httpx.Request] = []

    def install(body: str, status: int = 200):
        def handler(request):
            seen.append(request)
            return httpx.Response(status, text=body, headers={"content-type": "text/event-stream"})

        monkeypatch.setattr(
            providers, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handler))
        )
        return seen

    return install


def _provider(db, user, provider_type):
    db.add(
        AiProvider(
            name=provider_type,
            provider_type=provider_type,
            model_name="m",
            api_key_encrypted=encrypt_api_key("sk-test"),
            created_by=user.id,
        )
    )
    db.flush()


def test_anthropic_stream(client, db_session, admin_user, chat_enabled, recorded):
    _provider(db_session, admin_user, "anthropic")
    seen = recorded(ANTHROPIC_STREAM)

    events = say(client, admin_user, new_conversation(client, admin_user), "Why?")

    assert "".join(d["text"] for e, d in events if e == "delta") == "Three runs failed."
    assert events[-1] == ("done", {"message_id": events[-1][1]["message_id"], "tokens_used": 32})
    req = seen[0]
    assert str(req.url) == "https://api.anthropic.com/v1/messages"
    assert req.headers["x-api-key"] == "sk-test"
    payload = json.loads(req.content)
    assert payload["stream"] is True
    assert payload["messages"] == [{"role": "user", "content": "Why?"}]


def test_openai_compatible_stream(client, db_session, admin_user, chat_enabled, recorded):
    _provider(db_session, admin_user, "ollama")
    seen = recorded(OPENAI_STREAM)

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


def test_a_provider_error_status_reaches_the_user(
    client, db_session, admin_user, chat_enabled, recorded
):
    _provider(db_session, admin_user, "openai")
    recorded('{"error":{"message":"invalid api key"}}', status=401)

    events = say(client, admin_user, new_conversation(client, admin_user), "Why?")

    assert events[-1][0] == "error"
    assert "401" in events[-1][1]["detail"]
