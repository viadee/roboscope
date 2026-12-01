"""The scripted stand-in model and helpers for driving the chat's HTTP API.

The stand-in is a provider type that exists only here: the production provider
schema rejects it and `src.assistant.providers.STREAMS` knows it only while a
test has registered it.
"""

import json

import pytest

from src.ai.models import AiProvider
from src.assistant import providers
from tests.conftest import auth_header


class StandinModel:
    """Replays a fixed script, one reply per model call.

    A reply is the list of parts the provider streams, in order: `{"text": ...}`
    for a piece of answer text, `{"usage": n}` for the tokens it reports.
    Every call is recorded, so a test can check what the model was sent.
    """

    def __init__(self):
        self.replies: list[list[dict]] = []
        self.calls: list[dict] = []

    def __call__(self, provider, system, messages):
        self.calls.append({"system": system, "messages": messages})
        yield from self.replies.pop(0)


@pytest.fixture
def chat_enabled(monkeypatch):
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT", "true")


@pytest.fixture
def standin(db_session, admin_user, chat_enabled, monkeypatch):
    model = StandinModel()
    monkeypatch.setitem(providers.STREAMS, "standin", model)
    db_session.add(
        AiProvider(
            name="Stand-in", provider_type="standin", model_name="script", created_by=admin_user.id
        )
    )
    db_session.flush()
    return model


def sse_events(body: str) -> list[tuple[str, dict]]:
    """Parse a server-sent-events body into (event, data) pairs."""
    events = []
    for block in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events


def say(client, user, conversation_id: int, content: str):
    """Post a message and return the streamed events."""
    with client.stream(
        "POST",
        f"/api/v1/assistant/conversations/{conversation_id}/messages",
        json={"content": content},
        headers=auth_header(user),
    ) as r:
        assert r.status_code == 200, r.read()
        assert r.headers["content-type"].startswith("text/event-stream")
        return sse_events(r.read().decode())


def new_conversation(client, user) -> int:
    r = client.post("/api/v1/assistant/conversations", headers=auth_header(user))
    assert r.status_code == 201, r.text
    return r.json()["id"]
