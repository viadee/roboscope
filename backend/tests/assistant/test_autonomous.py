"""Autonomous building (ADR-0010): in a conversation whose user switched it on, the
actions of building a test in the conversation's own workspace and session run
without an approval click, inside a fixed allow-list; everything else asks as before.

Driven through the chat's HTTP API with the scripted stand-in model and the
harness's stand-in engine. Runs are real: the worker is held (`held`), then runs
the real `execute_test_run` (Robot Framework in a subprocess).
"""

import json
from contextlib import nullcontext
from pathlib import Path

import pytest
from sqlalchemy import select

from src.assistant import autonomous, sessions, workspace_runs
from src.assistant.models import AssistantSession, Conversation
from src.audit.models import AuditLog
from src.auth.constants import Role
from src.auth.models import User
from src.auth.service import hash_password
from src.config import settings
from src.execution.models import ExecutionRun
from src.settings.models import AppSetting
from tests.assistant.conftest import new_conversation, say
from tests.assistant.test_approval import URL, act, actions_of, approve
from tests.assistant.test_repair import make_repo
from tests.assistant.test_sessions import harness_engine  # noqa: F401 (a fixture)
from tests.conftest import auth_header

pytestmark = pytest.mark.slow  # real robot subprocesses

PASSING = "*** Test Cases ***\nOrder Is Placed\n    Should Be Equal    shipped    shipped\n"
PROCESS = "*** Test Cases ***\nOrder Is Placed\n    Run Process    id\n"


@pytest.fixture
def building(
    client,
    continuations,
    held,
    standin,
    harness_engine,
    db_session,
    tmp_path,
    monkeypatch,  # noqa: F811
):
    """Test building and autonomous building on; runs on the test's session and folders."""
    for flag in ("ASSISTANT_TEST_BUILDING", "ASSISTANT_AUTONOMOUS_BUILDING"):
        monkeypatch.setenv(f"ROBOSCOPE_FEATURE_{flag}", "true")
    monkeypatch.setattr(settings, "WORKSPACE_DIR", str(tmp_path / "ws"))
    monkeypatch.setattr(settings, "REPORTS_DIR", str(tmp_path / "reports"))
    for module in ("execution", "reports"):
        monkeypatch.setattr(f"src.{module}.tasks.get_sync_session", lambda: nullcontext(db_session))
    monkeypatch.setattr("src.assistant.sessions.SessionLocal", lambda: nullcontext(db_session))
    monkeypatch.setattr(
        "src.audit.middleware.threading",
        type("T", (), {"Thread": lambda target, daemon: type("S", (), {"start": target})}),
    )
    monkeypatch.setattr("src.database.SessionLocal", lambda: nullcontext(db_session))


@pytest.fixture
def editor(db_session) -> User:
    user = User(
        email="lead@test.com",
        username="lead",
        hashed_password=hash_password("lead1234"),
        role=Role.EDITOR,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def repo(db_session, editor, tmp_path):
    return make_repo(db_session, editor, tmp_path)


def switch(client, user, cid, on=True):
    return client.put(f"{URL}/{cid}/autonomous", json={"on": on}, headers=auth_header(user))


def autonomous_conversation(client, user) -> int:
    cid = new_conversation(client, user)
    r = switch(client, user, cid)
    assert r.status_code == 200, r.text
    assert r.json()["autonomous"] is True
    return cid


def turn(client, standin, user, cid, *replies) -> list:
    """One message; `replies` are the model's replies in order (each a list of parts)."""
    standin.replies = [list(r) for r in replies] + [[{"text": "done"}]]
    return say(client, user, cid, "build a test")


def results(events) -> dict[str, str]:
    return {d["id"]: d["content"] for e, d in events if e == "tool_result"}


def shown_actions(events) -> list[dict]:
    return [d for e, d in events if e == "action"]


def start(repo, id="s") -> dict:
    return act(id, "propose_session_start", repo_id=repo.id, target="shop")


def write(repo, content, id="w", path="tests/orders.robot") -> dict:
    return act(id, "write_workspace_file", repo_id=repo.id, path=path, content=content)


def audit(db_session, action) -> list[dict]:
    """The entries of this action: their details, with the user."""
    rows = db_session.scalars(select(AuditLog).where(AuditLog.action == action))
    out = []
    for a in rows:
        try:
            detail = json.loads(a.detail or "{}")
        except ValueError:
            detail = {"text": a.detail}
        out.append(
            {**(detail if isinstance(detail, dict) else {"text": a.detail}), "_user": a.user_id}
        )
    return out


# --- the switch ---------------------------------------------------------------------------


def test_the_flag_and_its_role_floor_are_registered_off_and_seeded(db_session):
    from src.governance.flags import FEATURE_FLAGS, resolve_flag
    from src.settings.service import DEFAULT_SETTINGS

    assert FEATURE_FLAGS[autonomous.FLAG] is False
    assert resolve_flag(db_session, autonomous.FLAG).value is False
    seeded = {s["key"]: s["value"] for s in DEFAULT_SETTINGS}
    assert seeded["features.assistantAutonomousBuilding"] == "false"
    assert seeded[autonomous.ROLE_KEY] == "editor"


def test_a_new_conversation_starts_with_it_off_and_its_user_switches_it(
    client, standin, editor, building, db_session
):
    cid = new_conversation(client, editor)
    conv = client.get(f"{URL}/{cid}", headers=auth_header(editor)).json()
    assert conv["autonomous"] is False and conv["autonomous_available"] is True
    assert switch(client, editor, cid).json()["autonomous"] is True
    assert client.get(f"{URL}/{cid}", headers=auth_header(editor)).json()["autonomous"] is True
    assert switch(client, editor, cid, on=False).json()["autonomous"] is False
    assert db_session.get(Conversation, cid).autonomous is False
    # The next conversation is off again.
    other = new_conversation(client, editor)
    assert client.get(f"{URL}/{other}", headers=auth_header(editor)).json()["autonomous"] is False


@pytest.mark.parametrize("off", ["ASSISTANT_AUTONOMOUS_BUILDING", "ASSISTANT_TEST_BUILDING"])
def test_switching_on_is_refused_and_audited_with_a_flag_off(
    client, standin, editor, building, db_session, monkeypatch, off
):
    monkeypatch.setenv(f"ROBOSCOPE_FEATURE_{off}", "false")
    cid = new_conversation(client, editor)
    r = switch(client, editor, cid)
    assert r.status_code == 403
    assert "switched off" in r.json()["detail"]
    assert db_session.get(Conversation, cid).autonomous is False
    assert any("assistant_autonomous_building" in str(a) for a in audit(db_session, "blocked"))
    # Switching off is never refused.
    assert switch(client, editor, cid, on=False).status_code == 200


def test_switching_on_is_refused_below_the_role_floor(
    client, standin, admin_user, runner_user, building, db_session
):
    # Test building's floor lowered to runner: the autonomous floor (editor) still holds.
    db_session.add(AppSetting(key=sessions.ROLE_KEY, value="runner", value_type="string"))
    db_session.flush()
    cid = new_conversation(client, runner_user)
    r = switch(client, runner_user, cid)
    assert r.status_code == 403 and "editor" in r.json()["detail"]
    assert audit(db_session, "blocked")
    db_session.add(AppSetting(key=autonomous.ROLE_KEY, value="admin", value_type="string"))
    db_session.flush()
    mine = new_conversation(client, admin_user)
    assert switch(client, admin_user, mine).status_code == 200


def test_nobody_switches_someone_elses_conversation(
    client, standin, editor, viewer_user, admin_user, building
):
    cid = new_conversation(client, editor)
    for other in (viewer_user, admin_user):
        assert switch(client, other, cid).status_code == 404
    assert client.get(f"{URL}/{cid}", headers=auth_header(editor)).json()["autonomous"] is False


def test_the_model_cannot_switch_it(client, standin, editor, building, repo, db_session):
    cid = new_conversation(client, editor)
    name = "PUT /assistant/conversations/{conversation_id}/autonomous"
    out = results(
        turn(
            client, standin, editor, cid,
            [
                act("c", "call_action", name=name, params={"conversation_id": cid, "on": True}),
                act("f", "find_action", query="autonomous building switch approval"),
                act("p", "propose_plan", steps=[{"name": name, "params": {"conversation_id": cid}}]),
                act("r", "call_action", name="PATCH /assistant/conversations/{conversation_id}",
                    params={"conversation_id": cid, "title": "x", "autonomous": True}),
            ],
        )
    )  # fmt: skip
    assert "not available in the chat" in out["c"]
    assert "autonomous" not in out["f"]
    assert out["p"].startswith("Error:") and out["r"].startswith("Error:")
    assert not any("autonomous" in t["name"] for t in standin.calls[-1]["tools"])
    assert db_session.get(Conversation, cid).autonomous is False


# --- mode off: as today ------------------------------------------------------------------


def test_with_it_off_a_session_start_and_a_run_wait_for_approval(
    client, standin, editor, building, repo, db_session
):
    cid = new_conversation(client, editor)
    events = turn(client, standin, editor, cid, [start(repo)])
    (pending,) = shown_actions(events)
    assert pending["state"] == "pending" and pending["automatic"] is False
    assert db_session.scalar(select(AssistantSession)) is None
    events = turn(
        client, standin, editor, cid,
        [write(repo, PASSING), act("r", "propose_workspace_run", repo_id=repo.id, path="tests")],
    )  # fmt: skip
    assert [a["state"] for a in shown_actions(events)] == ["pending"]
    assert db_session.query(ExecutionRun).count() == 0


# --- mode on: the allow-list runs, recorded as automatic -----------------------------------


def test_a_session_start_runs_at_once_and_is_recorded_as_automatic(
    client, standin, editor, building, repo, db_session
):
    cid = autonomous_conversation(client, editor)
    events = turn(
        client, standin, editor, cid,
        [start(repo)],
        [act("o", "session_step", keyword="Log", args=["hi"]), act("x", "stop_session")],
    )  # fmt: skip
    (action,) = shown_actions(events)
    assert action["state"] == "executed" and action["automatic"] is True
    out = results(events)
    assert "autonomous building" in out["s"] and "Not run yet" not in out["s"]
    assert out["o"].startswith(("PASS", "FAIL")), out["o"]  # the turn went on, in the session
    assert events[-1][0] == "done"
    stored = actions_of(client, editor, cid)
    assert [(a["state"], a["automatic"]) for a in stored] == [("executed", True)]
    (entry,) = [a for a in audit(db_session, "approved") if a.get("automatic")]
    assert entry["_user"] == editor.id
    assert (entry["conversation_id"], entry["action"]) == (cid, sessions.START)
    assert entry["values"]["target"] == "shop"
    # The endpoint's own entry, as for an approved action, carries the conversation.
    assert any(
        a.get("conversation_id") == cid and "/sessions/" in a.get("path", "")
        for a in audit(db_session, "create")
    )


def test_a_run_of_the_workspace_runs_without_a_click_until_the_accept_asks(
    client, standin, editor, building, repo, db_session, held
):
    before = (Path(repo.local_path) / "tests" / "orders.robot").read_text()
    cid = autonomous_conversation(client, editor)
    events = turn(
        client, standin, editor, cid,
        [write(repo, PASSING), act("d", "dry_run_workspace", repo_id=repo.id, path="tests")],
        [act("r", "propose_workspace_run", repo_id=repo.id, path="tests")],
    )  # fmt: skip
    (action,) = shown_actions(events)
    assert (action["state"], action["automatic"]) == ("running", True)
    assert "no syntax or keyword errors" in results(events)["d"]
    # The run ends; the conversation goes on and the model proposes the accept.
    standin.replies = [
        [act("a", "propose_workspace_accept", repo_id=repo.id)],
        [{"text": "Accept it if you agree."}],
    ]
    held.run()
    (run,) = db_session.query(ExecutionRun).all()
    db_session.refresh(run)
    assert run.status == "passed"
    stored = actions_of(client, editor, cid)
    assert [(a["action"], a["state"], a["automatic"]) for a in stored] == [
        (workspace_runs.RUN, "executed", True),
        ("POST /workspaces/{conversation_id}/{repo_id}/accept", "pending", False),
    ]
    assert (Path(repo.local_path) / "tests" / "orders.robot").read_text() == before


def test_the_change_check_sends_a_run_back_to_the_card_with_its_reason(
    client, standin, editor, building, repo, db_session, held
):
    cid = autonomous_conversation(client, editor)
    events = turn(
        client, standin, editor, cid,
        [write(repo, PROCESS), act("r", "propose_workspace_run", repo_id=repo.id, path="tests")],
    )  # fmt: skip
    (pending,) = shown_actions(events)
    assert (pending["state"], pending["automatic"]) == ("pending", False)
    assert "Run Process" in pending["outcome"] and "approve it yourself" in pending["outcome"]
    assert "Run Process" in results(events)["r"]
    assert db_session.query(ExecutionRun).count() == 0
    # The user still approves it by hand.
    standin.replies = [[{"text": "Running."}]]
    status, events = approve(client, editor, cid, pending["id"])
    assert status == 200 and [d["state"] for e, d in events if e == "action"] == ["running"]


@pytest.mark.parametrize(
    "name,params",
    [
        ("POST /runs", {"repository_id": "REPO", "target_path": "tests"}),
        ("PATCH /repos/{repo_id}", {"repo_id": "REPO", "name": "renamed"}),
        ("POST /environments/{env_id}/packages", {"env_id": "ENV", "package_name": "requests"}),
        ("POST /schedules", {"name": "n", "cron_expression": "0 3 * * *", "repository_id": "REPO",
                             "target_path": "tests"}),
        ("POST /repos/{repo_id}/sync", {"repo_id": "REPO"}),
        ("DELETE /repos/{repo_id}", {"repo_id": "REPO"}),
        ("PUT /repos/{repo_id}/targets", {"repo_id": "REPO", "targets": {}}),
        # The allow-listed actions, but for another conversation of the same user.
        ("POST /sessions/{conversation_id}/{repo_id}",
         {"conversation_id": "OTHER", "repo_id": "REPO", "target": "shop"}),
        ("POST /workspaces/{conversation_id}/{repo_id}/runs",
         {"conversation_id": "OTHER", "repo_id": "REPO", "path": "tests", "diff_sha256": "x"}),
    ],
)  # fmt: skip
def test_everything_outside_the_allow_list_still_asks(
    client, standin, editor, building, repo, db_session, name, params
):
    cid = autonomous_conversation(client, editor)
    other = new_conversation(client, editor)
    ids = {"REPO": repo.id, "ENV": repo.environment_id, "CID": cid, "OTHER": other}
    values = {k: ids.get(v, v) if isinstance(v, str) else v for k, v in params.items()}
    events = turn(client, standin, editor, cid, [act("c", "call_action", name=name, params=values)])
    (pending,) = shown_actions(events)
    assert (pending["state"], pending["automatic"]) == ("pending", False), pending
    assert "Not run yet" in results(events)["c"]
    assert db_session.scalar(select(AssistantSession)) is None
    assert db_session.query(ExecutionRun).count() == 0


def test_switched_off_or_with_the_flag_off_the_next_action_asks_again(
    client, standin, editor, building, repo, db_session, monkeypatch
):
    cid = autonomous_conversation(client, editor)
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT_AUTONOMOUS_BUILDING", "false")
    events = turn(client, standin, editor, cid, [start(repo)])
    assert [a["state"] for a in shown_actions(events)] == ["pending"]
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT_AUTONOMOUS_BUILDING", "true")
    mine = autonomous_conversation(client, editor)

    # Switched off by the user while the turn runs: the next action of that turn asks.
    def off():
        assert switch(client, editor, mine, on=False).status_code == 200

    events = turn(client, standin, editor, mine, [off, start(repo)])
    assert [a["state"] for a in shown_actions(events)] == ["pending"]
    assert db_session.scalar(select(AssistantSession)) is None


# --- plans -------------------------------------------------------------------------------


def test_a_plan_inside_the_allow_list_runs_and_one_with_a_step_outside_asks_as_a_whole(
    client, standin, editor, building, repo, db_session
):
    cid = autonomous_conversation(client, editor)
    inside = [
        {
            "name": sessions.START,
            "params": {"conversation_id": cid, "repo_id": repo.id, "target": "shop"},
        }
    ]
    events = turn(client, standin, editor, cid, [act("p", "propose_plan", steps=inside)])
    assert [(a["state"], a["automatic"]) for a in shown_actions(events)] == [("executed", True)]
    assert db_session.scalar(select(AssistantSession)) is not None
    client.delete(f"/api/v1/sessions/{cid}", headers=auth_header(editor))

    run = {"repository_id": repo.id, "target_path": "tests"}
    mixed = inside + [{"name": "POST /runs", "params": run}]
    events = turn(client, standin, editor, cid, [act("q", "propose_plan", steps=mixed)])
    assert [(a["state"], a["automatic"]) for a in shown_actions(events)] == [
        ("pending", False),
        ("pending", False),
    ]
    assert db_session.scalar(select(AssistantSession)) is None


# --- sessions: steps that would run code -----------------------------------------------------


def test_a_session_step_that_would_run_code_is_refused_in_autonomous_building(
    client, standin, editor, building, repo, tmp_path
):
    marker = tmp_path / "ran"
    code = f"open(r'{marker}', 'w')"
    cid = autonomous_conversation(client, editor)
    out = results(
        turn(
            client, standin, editor, cid,
            [start(repo)],
            [
                act("a", "session_step", keyword="Evaluate", args=[code]),
                act("b", "session_step", keyword="BuiltIn.Run Keyword", args=["Evaluate", code]),
                act("c", "session_step", keyword="Run Process", args=["id"]),
                act("d", "session_step", keyword="Import Library", args=["os"]),
                act("e", "session_step", keyword="Import Library", args=["Browser", "jsextension=x.js"]),
                act("f", "session_step", keyword="Import Library", args=["Browser"]),
                act("g", "session_step", keyword="Log", args=["hello"]),
            ],
        )
    )  # fmt: skip
    for key in "abcde":
        assert "autonomous building" in out[key] and "not run" in out[key], out[key]
    assert "autonomous building" not in out["f"] and "autonomous building" not in out["g"]
    assert not marker.exists()


# --- the limits still end the turn ---------------------------------------------------------


def test_the_step_limit_and_the_budget_still_end_the_turn(
    client, standin, editor, building, repo, db_session
):
    db_session.add(AppSetting(key="assistant_steps_per_answer", value="2", value_type="int"))
    db_session.flush()
    cid = autonomous_conversation(client, editor)
    events = turn(
        client, standin, editor, cid,
        [start(repo)],
        [act("g", "session_step", keyword="Log", args=["a"])],
        [act("h", "session_step", keyword="Log", args=["b"])],
    )  # fmt: skip
    assert events[-1][0] == "error" and "more than 2 steps" in events[-1][1]["detail"]

    db_session.add(AppSetting(key="assistant_tokens_per_conversation", value="1", value_type="int"))
    db_session.flush()
    conv = db_session.get(Conversation, cid)
    conv.tokens_used = 5
    db_session.flush()
    events = turn(
        client, standin, editor, cid, [act("i", "session_step", keyword="Log", args=["c"])]
    )
    assert events[-1][0] == "error" and events[-1][1].get("budget")


def test_the_allow_list_is_fixed_in_code():
    assert {sessions.START, workspace_runs.RUN} == autonomous.ALLOWED


def test_a_suite_the_change_check_cannot_read_goes_back_to_the_card(
    client, standin, editor, building, repo, db_session
):
    """Robot Framework runs a JSON suite named explicitly; the check reads test files only."""
    suite = '{"name": "X", "tests": [{"name": "T", "body": [{"name": "Evaluate", "args": ["1"]}]}]}'
    cid = autonomous_conversation(client, editor)
    events = turn(
        client, standin, editor, cid,
        [write(repo, suite, path="tests/x.json"),
         act("r", "propose_workspace_run", repo_id=repo.id, path="tests/x.json")],
    )  # fmt: skip
    (pending,) = shown_actions(events)
    assert pending["state"] == "pending" and "no .robot file" in pending["outcome"]
    assert db_session.query(ExecutionRun).count() == 0


@pytest.mark.parametrize(
    "path,content",
    [
        ("tests/tëst.robot", PROCESS),  # git quotes the name in the diff's headers
        ("tests/x.robot", PROCESS.replace("id\n", "id\x00\n")),  # git shows no lines of it
        ("tests/v.yaml", "X: !<tag:yaml.org,2002:python/name:os.system> ''\n"),
    ],
)
def test_a_name_or_content_the_diff_hides_is_still_checked(
    client, standin, editor, building, repo, db_session, path, content
):
    cid = autonomous_conversation(client, editor)
    events = turn(
        client, standin, editor, cid,
        [write(repo, content, path=path), act("r", "propose_workspace_run", repo_id=repo.id)],
    )  # fmt: skip
    (pending,) = shown_actions(events)
    assert (pending["state"], pending["automatic"]) == ("pending", False), pending
    assert db_session.query(ExecutionRun).count() == 0


def test_a_later_plan_step_is_decided_again_when_its_turn_comes(
    client, standin, editor, building, repo, db_session, held
):
    cid = autonomous_conversation(client, editor)
    turn(client, standin, editor, cid, [write(repo, PASSING)])
    h = auth_header(editor)
    digest = client.get(f"/api/v1/workspaces/{cid}/{repo.id}", headers=h).json()["digest"]
    run = {"conversation_id": cid, "repo_id": repo.id, "path": "tests", "diff_sha256": digest}
    steps = [{"name": workspace_runs.RUN, "params": run}] * 2
    events = turn(client, standin, editor, cid, [act("p", "propose_plan", steps=steps)])
    assert [a["state"] for a in shown_actions(events)] == ["running", "accepted"]
    # Switched off while the first run runs: the second asks when its turn comes.
    switch(client, editor, cid, on=False)
    standin.replies = [[{"text": "The second run waits for you."}]]
    held.run()
    stored = actions_of(client, editor, cid)
    assert [(a["state"], a["automatic"]) for a in stored] == [
        ("executed", True),
        ("pending", False),
    ]
    assert "no longer allows" in stored[1]["outcome"]
    assert db_session.query(ExecutionRun).count() == 1


# --- passed means passed --------------------------------------------------------------------


STEPS = "*** Test Cases ***\nOrder Is Placed\n    Log    one\n    Should Be Equal    a    a\n"


def ran(client, standin, editor, cid, repo, held, content, path="tests"):
    """The model writes `content`, runs it, and proposes the accept when the run ended."""
    turn(
        client, standin, editor, cid,
        [write(repo, content)],
        [act("r", "propose_workspace_run", repo_id=repo.id, path=path)],
    )  # fmt: skip
    standin.replies = [
        [act("a", "propose_workspace_accept", repo_id=repo.id)],
        [{"text": "done"}],
    ]
    held.run()
    return [a for a in actions_of(client, editor, cid) if a["action"].endswith("/accept")]


def answer(client, editor, cid, call_id) -> str:
    r = client.get(f"{URL}/{cid}", headers=auth_header(editor)).json()
    return next(m["content"] for m in r["messages"] if m.get("tool_call_id") == call_id)


def test_a_change_never_run_is_not_proposed(client, standin, editor, building, repo):
    cid = autonomous_conversation(client, editor)
    accept = act("a", "propose_workspace_accept", repo_id=repo.id)
    events = turn(client, standin, editor, cid, [write(repo, PASSING)], [accept])
    assert shown_actions(events) == []
    assert "never run" in results(events)["a"]


def test_a_change_whose_run_failed_is_not_proposed(client, standin, editor, building, repo, held):
    cid = autonomous_conversation(client, editor)
    assert ran(client, standin, editor, cid, repo, held, PASSING.replace("shipped\n", "x\n")) == []
    assert "the last run of the change is failed" in answer(client, editor, cid, "a")


def test_a_change_made_after_its_run_is_not_proposed(client, standin, editor, building, repo, held):
    cid = autonomous_conversation(client, editor)
    turn(
        client, standin, editor, cid,
        [write(repo, PASSING)],
        [act("r", "propose_workspace_run", repo_id=repo.id, path="tests")],
    )  # fmt: skip
    standin.replies = [
        [write(repo, STEPS, id="w2"), act("a", "propose_workspace_accept", repo_id=repo.id)],
        [{"text": "done"}],
    ]
    held.run()
    assert "not the one the last run ran" in answer(client, editor, cid, "a")


def test_a_test_that_lost_a_step_is_proposed_with_a_warning(
    client, standin, editor, building, repo, held
):
    cid = autonomous_conversation(client, editor)
    lost = "*** Test Cases ***\nOrder Is Placed\n    Log    one\n"
    (accept,) = ran(client, standin, editor, cid, repo, held, lost)
    assert accept["state"] == "pending"
    assert "shouldbeequal" in accept["outcome"] and "A pass says less" in accept["outcome"]


def test_without_autonomous_building_the_accept_is_the_users_as_before(
    client, standin, editor, building, repo
):
    cid = new_conversation(client, editor)
    accept = act("a", "propose_workspace_accept", repo_id=repo.id)
    events = turn(client, standin, editor, cid, [write(repo, PASSING)], [accept])
    assert [a["state"] for a in shown_actions(events)] == ["pending"]


def test_the_assistant_is_told_how_to_repair_and_when_it_works_alone(
    client, standin, editor, building, repo
):
    cid = new_conversation(client, editor)
    turn(client, standin, editor, cid)
    system = standin.calls[-1]["system"]
    assert ">> visible=true" in system and "RBSCOPE: dropped" in system
    assert "Autonomous building is on" not in system
    switch(client, editor, cid)
    turn(client, standin, editor, cid)
    assert "Autonomous building is on" in standin.calls[-1]["system"]


def test_the_start_page_knows_whether_the_switch_can_be_offered(client, editor, building):
    r = client.get("/api/v1/assistant/test-building", headers=auth_header(editor))
    assert r.json() == {"available": True, "autonomous": True}
