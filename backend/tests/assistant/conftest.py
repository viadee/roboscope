"""The scripted stand-in model and helpers for driving the chat's HTTP API.

The stand-in is a provider type that exists only here: the production provider
schema rejects it and `src.assistant.providers.STREAMS` knows it only while a
test has registered it.
"""

import json
import threading
from contextlib import nullcontext

import pytest

from src.ai.models import AiProvider
from src.assistant import operations, providers, tools
from src.execution.models import ExecutionRun
from src.task_executor import dispatch_task
from tests.conftest import auth_header


class StandinModel:
    """Replays a fixed script, one reply per model call.

    A reply is the list of parts the provider streams, in order: `{"text": ...}`
    for a piece of answer text, `{"tool_call": {"id", "name", "arguments"}}`
    for a call of a tool, `{"usage": n}` for the tokens it reports. A callable
    part is run when the stream reaches it (e.g. the user pressing stop).
    Every call is recorded, so a test can check what the model was sent.
    """

    def __init__(self):
        self.replies: list[list] = []
        self.calls: list[dict] = []

    def __call__(self, provider, system, messages, tools):
        self.calls.append({"system": system, "messages": messages, "tools": tools})
        for part in self.replies.pop(0):
            if callable(part):
                part()
            else:
                yield part


@pytest.fixture
def chat_enabled(monkeypatch):
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT", "true")


@pytest.fixture
def standin(db_session, admin_user, chat_enabled, monkeypatch):
    model = StandinModel()
    monkeypatch.setitem(providers.STREAMS, "standin", model)
    db_session.add(
        AiProvider(
            name="Stand-in",
            provider_type="standin",
            model_name="script",
            assistant_opt_in=True,
            created_by=admin_user.id,
        )
    )
    db_session.flush()
    return model


@pytest.fixture
def no_tools(monkeypatch):
    """None of the registered tools (the action catalog) for this test."""
    for name in list(tools.TOOLS):
        monkeypatch.delitem(tools.TOOLS, name)


@pytest.fixture
def echo_tool(no_tools, monkeypatch):
    """The only tool: answers with its text, `times` times. `fail` makes it raise."""

    def run(args, ctx):
        if args.get("fail"):
            raise ValueError("echo was told to fail")
        return f"echo: {args['text'] * args.get('times', 1)}"

    tool = tools.Tool(
        name="echo",
        description="Repeat a text.",
        parameters={"type": "object", "properties": {"text": {"type": "string"}}},
        run=run,
    )
    monkeypatch.setitem(tools.TOOLS, tool.name, tool)
    return tool


def call(id: str, text: str, name: str = "echo", **extra) -> dict:
    """A stand-in part calling a tool."""
    return {"tool_call": {"id": id, "name": name, "arguments": {"text": text, **extra}}}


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


@pytest.fixture
def continuations(client, db_session, monkeypatch):
    """A continuation opens its own session: the test's here. Set once the
    application has started and the task worker is idle, so nothing else
    (the start's own tasks) shares the test's session across threads."""
    idle = threading.Event()
    dispatch_task(idle.set)
    assert idle.wait(120)
    monkeypatch.setattr("src.assistant.operations.SessionLocal", lambda: nullcontext(db_session))


def settle():
    """Wait for every continuation scheduled so far."""
    for future in list(operations.inflight):
        future.result(timeout=20)


def end_run(db_session, run_id: int, status: str = "passed", output_dir: str | None = None):
    """What the end of `execute_test_run` does: the final status, then the hook."""
    run = db_session.get(ExecutionRun, run_id)
    run.status, run.output_dir = status, output_dir
    db_session.flush()
    operations.ended(f"run:{run_id}", {"status": status})
    settle()
