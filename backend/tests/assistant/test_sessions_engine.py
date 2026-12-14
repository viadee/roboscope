"""A server session through the real harness engine (rf-mcp), not the stand-in.

Driven through the chat's HTTP API like `test_sessions`; the environment's Python is
the interpreter running the tests (the backend depends on the harness and rf-mcp).
Skipped where rf-mcp is not installed. A browser session is not part of this test: it
needs robotframework-browser and its browsers; the real-path trial covers it
(roboscope-artifacts/real-trial/trial_sessions.py, see its notes).
"""

import importlib.util
import socket
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest

from src.assistant import sessions
from src.assistant.models import AssistantSession
from src.config import settings
from src.encryption import encrypt_value
from src.environments.models import Environment, EnvironmentVariable
from src.repos.models import Repository
from tests.assistant.test_approval import act
from tests.assistant.test_sessions import MAP, SECRET, results, start, step, turn

pytestmark = [
    pytest.mark.slow,  # a real engine process
    pytest.mark.skipif(importlib.util.find_spec("robotmcp") is None, reason="rf-mcp missing"),
    # The engine and its log relay outlive their Popen objects by design (detached).
    pytest.mark.filterwarnings("ignore::ResourceWarning"),
]


@pytest.fixture(autouse=True)
def no_executor(held):
    """Dispatched tasks wait: nothing runs in the background."""


@pytest.fixture
def real(db_session, tmp_path, monkeypatch, standin):
    monkeypatch.delenv("ROBOSCOPE_ENGINE", raising=False)  # the harness's default: rf-mcp
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT_TEST_BUILDING", "true")
    monkeypatch.setattr(settings, "WORKSPACE_DIR", str(tmp_path / "ws"))
    monkeypatch.setattr("src.assistant.sessions.SessionLocal", lambda: nullcontext(db_session))


@pytest.fixture
def repo(db_session, admin_user, tmp_path) -> Repository:
    env = Environment(
        name="real-env", venv_path=str(Path(sys.executable).parent.parent), created_by=admin_user.id
    )
    db_session.add(env)
    db_session.flush()
    db_session.add(
        EnvironmentVariable(
            environment_id=env.id, key="API_PASSWORD", value=encrypt_value(SECRET), is_secret=True
        )
    )
    folder = tmp_path / "shared"
    folder.mkdir()
    (folder / "targets.toml").write_text(MAP)
    r = Repository(
        name="shop",
        repo_type="local",
        local_path=str(folder),
        created_by=admin_user.id,
        environment_id=env.id,
    )
    db_session.add(r)
    db_session.flush()
    return r


def listening(port: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
        return True
    except OSError:
        return False


def test_a_session_through_rf_mcp_steps_masks_refuses_and_ends(
    client, standin, admin_user, real, repo, db_session
):
    cid = start(client, standin, admin_user, repo)
    row = db_session.query(AssistantSession).filter_by(conversation_id=cid).one()
    assert row.engine == "roboscope.engine" and listening(row.handle["port"])
    try:
        out = results(
            turn(
                client,
                standin,
                admin_user,
                cid,
                step("v", "Set Variable", "hello"),
                step("f", "Should Be Equal", "1", "2"),
                # The environment's secret reaches the engine, and its value never the model.
                step("s", "Set Variable", "%{API_PASSWORD}"),
                step("x", "Go To", "https://evil.example/"),
                step("h", "New Browser", "chromium", "headless=False"),
            )
        )
        assert out["v"] == "PASS  hello"
        assert out["f"] == "FAIL  1 != 2"
        assert out["s"] == "PASS  ***"
        assert out["x"].startswith("Error: https://evil.example/ is not an allowed address")
        assert out["h"].startswith("Error: New Browser would open a browser window")

        out = results(turn(client, standin, admin_user, cid, act("e", "stop_session")))
        assert out["e"] == "The session was ended."
        assert not listening(row.handle["port"])
    finally:
        sessions.stop(db_session, cid)  # no engine outlives a failed test
