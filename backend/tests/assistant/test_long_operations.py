"""Long operations (#99, ADR-0006): a turn ends when an action starts a run or a
build, and the conversation continues by itself when it ends.

Driven through the chat's HTTP API with the stand-in model. The end of a task
is `operations.ended`, which the task functions call when they finish (shown
with the real environment and repository tasks below); a continuation runs in
the event loop's thread pool, so the tests wait for it.
"""

import threading
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.assistant import operations
from src.assistant.models import Message, PendingAction
from src.audit.models import AuditLog
from src.auth.constants import Role
from src.execution.models import ExecutionRun
from src.repos.models import Repository
from src.task_executor import dispatch_task
from tests.assistant.conftest import end_run, new_conversation, say, settle
from tests.assistant.test_approval import URL, act, approve, propose, start_run
from tests.assistant.test_plans import add_repo, approve_plan, propose_plan, run_of
from tests.conftest import auth_header


def failed_output(directory: Path) -> str:
    """A real output.xml of a failed test, written by Robot Framework in-process."""
    import io

    from robot import run

    (directory / "orders.robot").write_text(
        "*** Test Cases ***\nOrder Is Placed\n    Should Be Equal    shipped    lost\n"
    )
    run(
        str(directory / "orders.robot"),
        outputdir=str(directory),
        log="NONE",
        report="NONE",
        stdout=io.StringIO(),
        stderr=io.StringIO(),
    )
    return str(directory)


@pytest.fixture(autouse=True)
def _continuations(continuations):
    pass


@pytest.fixture(autouse=True)
def no_executor(_continuations, held):
    """Dispatched tasks wait: no run starts; a test ends it (`end_run`)."""


@pytest.fixture
def repo(db_session, admin_user):
    r = Repository(name="orders", repo_type="local", local_path="/tmp/o", created_by=admin_user.id)
    db_session.add(r)
    db_session.flush()
    return r


def conversation(client, user, cid) -> dict:
    r = client.get(f"{URL}/{cid}", headers=auth_header(user))
    assert r.status_code == 200, r.text
    return r.json()


def started_run(client, standin, user, repo) -> tuple[int, dict]:
    """A conversation in which `user` approved a run: returns it and the action."""
    cid, pending = propose(client, standin, user, repo)
    standin.replies = [[{"text": "Started; I will tell you when it ends."}]]
    status, events = approve(client, user, cid, pending["id"])
    assert status == 200, events
    return cid, events[0][1]


def key_of(db_session, action: dict) -> str:
    """The operation an action waits for, with the tag of its own instance."""
    return db_session.get(PendingAction, action["id"]).operation


def told(standin) -> list[str]:
    """The tool results the model was sent at its last call."""
    return [m["content"] for m in standin.calls[-1]["messages"] if m["role"] == "tool"]


# --- the turn ends, the conversation waits ------------------------------------------------------


def test_a_started_run_ends_the_turn_and_the_conversation_waits_for_it(
    client, standin, runner_user, repo, db_session
):
    cid, action = started_run(client, standin, runner_user, repo)

    run = db_session.query(ExecutionRun).one()
    assert (action["state"], action["operation"]) == ("running", f"run:{run.id}")
    # The model is told the run goes on and that the conversation continues.
    assert "continues by itself when it ends" in told(standin)[-1]
    assert len(standin.calls) == 2  # the proposal, the answer to the approval
    # Waiting holds no lease: shown after a reload, and the user may write.
    conv = conversation(client, runner_user, cid)
    assert conv["working"] is False
    assert [a["state"] for a in conv["actions"]] == ["running"]
    standin.replies = [[{"text": "It is still running."}]]
    assert say(client, runner_user, cid, "how is it going?")[-1][0] == "done"
    # Writing does not cancel the wait: the run's end still continues it.
    standin.replies = [[{"text": "Passed."}]]
    end_run(db_session, run.id)
    assert conversation(client, runner_user, cid)["messages"][-1]["content"] == "Passed."


def test_a_continuation_waits_for_a_running_turn_without_holding_a_thread(
    client, standin, runner_user, repo, db_session
):
    """Regression (chat-first review): a continuation busy-polled a thread of
    the shared pool for up to the lease while a turn ran; enough of them starve
    every request. It now returns at once and runs again when the turn ends."""
    import concurrent.futures

    cid, action = started_run(client, standin, runner_user, repo)
    run = db_session.get(ExecutionRun, int(action["operation"][4:]))
    seen = {}

    def meanwhile():  # the run ends while the user's turn runs
        run.status = "passed"
        db_session.flush()
        operations.ended(key_of(db_session, action), {"status": "passed"})
        pending = list(operations.inflight)
        _, waiting = concurrent.futures.wait(pending, timeout=2)
        seen["threads held"] = len(waiting)

    standin.replies = [[meanwhile, {"text": "Still running."}], [{"text": "Passed."}]]
    say(client, runner_user, cid, "how is it going?")
    settle()

    assert seen == {"threads held": 0}
    conv = conversation(client, runner_user, cid)
    assert conv["actions"][0]["state"] == "executed"
    assert conv["messages"][-1]["content"] == "Passed."  # continued after the turn


def test_the_end_of_the_run_starts_a_turn_with_its_result(
    client, standin, runner_user, repo, db_session
):
    cid, action = started_run(client, standin, runner_user, repo)
    standin.replies = [[{"text": "Your run passed."}]]

    end_run(db_session, int(action["operation"][4:]))

    conv = conversation(client, runner_user, cid)
    assert conv["actions"][0]["state"] == "executed"
    assert conv["messages"][-1]["content"] == "Your run passed."
    assert "The run passed" in told(standin)[-1]
    # Recorded once more under its own call id: the model sees a unique call.
    ids = [c["id"] for m in conv["messages"] for c in (m["tool_calls"] or [])]
    assert len(ids) == len(set(ids))


def test_a_failed_run_reports_its_failure_digest_not_its_output(
    client, standin, runner_user, repo, db_session, tmp_path
):
    cid, action = started_run(client, standin, runner_user, repo)
    standin.replies = [[{"text": "It failed."}]]

    end_run(db_session, int(action["operation"][4:]), "failed", failed_output(tmp_path))

    result = told(standin)[-1]
    assert "The run ended failed:" in result and "Its failure digest:" in result
    assert "Order Is Placed" in result and "shipped != lost" in result
    assert "<?xml" not in result  # the digest, never the raw output
    assert conversation(client, runner_user, cid)["actions"][0]["state"] == "failed"


def test_a_cancelled_run_ends_like_any_other(client, standin, runner_user, repo, db_session):
    cid, action = started_run(client, standin, runner_user, repo)
    run_id = int(action["operation"][4:])
    # The user cancels it in the run view.
    assert client.post(f"/api/v1/runs/{run_id}/cancel", headers=auth_header(runner_user)).is_success
    standin.replies = [[{"text": "It was cancelled."}]]

    operations.ended(key_of(db_session, action), {"status": "cancelled"})
    settle()

    assert "The run ended cancelled" in told(standin)[-1]
    assert conversation(client, runner_user, cid)["actions"][0]["state"] == "failed"


# --- plans --------------------------------------------------------------------------------------


@pytest.fixture
def editor(db_session, runner_user):
    runner_user.role = Role.EDITOR
    db_session.flush()
    return runner_user


def test_a_plan_waits_for_the_run_and_resumes_with_its_next_step(
    client, standin, editor, db_session
):
    rename = {
        "name": "PATCH /repos/{repo_id}",
        "params": {"repo_id": {"from_step": 1, "field": "id"}, "default_branch": "after"},
    }
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1), rename)
    standin.replies = [[{"text": "The run is going."}]]

    approve_plan(client, editor, cid, steps[0]["plan_id"])

    states = [a["state"] for a in conversation(client, editor, cid)["actions"]]
    assert states == ["executed", "running", "accepted"]
    standin.replies = [[{"text": "All done."}]]

    end_run(db_session, db_session.query(ExecutionRun).one().id)

    states = [a["state"] for a in conversation(client, editor, cid)["actions"]]
    assert states == ["executed", "executed", "executed"]
    # Step 3 ran only after the run ended, on step 1's repository.
    assert db_session.query(Repository).filter_by(name="orders").one().default_branch == "after"
    assert conversation(client, editor, cid)["messages"][-1]["content"] == "All done."


def test_a_failed_run_stops_the_plan(client, standin, editor, db_session):
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1), add_repo("next"))
    standin.replies = [[{"text": "Going."}]]
    approve_plan(client, editor, cid, steps[0]["plan_id"])
    standin.replies = [[{"text": "The run failed, so I stopped."}]]

    end_run(db_session, db_session.query(ExecutionRun).one().id, "error")

    states = [a["state"] for a in conversation(client, editor, cid)["actions"]]
    assert states == ["executed", "failed", "skipped"]
    assert db_session.query(Repository).filter_by(name="next").count() == 0
    assert any("step 2 failed" in t for t in told(standin))


def test_the_next_step_runs_with_the_rights_the_owner_has_when_the_run_ends(
    client, standin, editor, db_session, monkeypatch
):
    monkeypatch.setattr(
        "src.audit.middleware.threading",
        SimpleNamespace(Thread=lambda target, daemon: SimpleNamespace(start=target)),
    )
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1), add_repo("next"))
    standin.replies = [[{"text": "Going."}]]
    approve_plan(client, editor, cid, steps[0]["plan_id"])
    editor.role = Role.RUNNER  # demoted meanwhile: may run, may not add repositories
    db_session.flush()
    standin.replies = [[{"text": "Adding was refused."}]]

    end_run(db_session, db_session.query(ExecutionRun).one().id)

    stored = conversation(client, editor, cid)["actions"]
    assert [a["state"] for a in stored] == ["executed", "executed", "failed"]
    assert stored[2]["status_code"] == 403
    assert db_session.query(Repository).filter_by(name="next").count() == 0
    blocked = db_session.query(AuditLog).filter_by(action="blocked").one()
    assert (blocked.user_id, blocked.resource_id) == (editor.id, stored[2]["id"])


@pytest.mark.parametrize(
    "lose, why",
    [
        ("flag", "switched off"),
        ("floor", "role no longer allows"),
        ("budget", "budget"),
        ("provider", "No AI provider"),
    ],
)
def test_an_owner_who_lost_the_chat_gets_no_continued_turn_and_is_told_why(
    client, standin, editor, db_session, monkeypatch, lose, why
):
    from src.ai.models import AiProvider
    from src.settings.models import AppSetting

    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1), add_repo("next"))
    standin.replies = [[{"text": "Going."}]]
    approve_plan(client, editor, cid, steps[0]["plan_id"])
    calls = len(standin.calls)
    if lose == "flag":
        monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT", "false")
    elif lose == "floor":
        db_session.add(
            AppSetting(key="features.assistant.role", value="admin", category="features")
        )
    elif lose == "budget":
        db_session.add(
            AppSetting(key="assistant_tokens_per_conversation", value="1", category="assistant")
        )
    else:
        db_session.query(AiProvider).update({"assistant_opt_in": False})
    db_session.flush()

    end_run(db_session, db_session.query(ExecutionRun).one().id)

    assert len(standin.calls) == calls  # no model call
    stored = db_session.query(PendingAction).filter_by(conversation_id=cid).all()
    assert [a.state for a in sorted(stored, key=lambda a: a.id)] == [
        "executed",
        "executed",
        "skipped",
    ]
    last = db_session.query(Message).filter_by(conversation_id=cid).order_by(Message.id.desc())
    assert why in last.first().content


# --- the worker, concurrency, budgets, masking ------------------------------------------------


def test_the_task_worker_is_free_while_a_continued_turn_is_generated(
    client, standin, runner_user, repo, db_session, held, monkeypatch
):
    cid, action = started_run(client, standin, runner_user, repo)
    monkeypatch.setattr("src.task_executor._executor", held.real)  # the real worker again
    in_reply, release = threading.Event(), threading.Event()
    other_task_ran = threading.Event()

    def slow_reply():
        in_reply.set()
        assert release.wait(10)

    standin.replies = [[slow_reply, {"text": "Done."}]]
    run = db_session.get(ExecutionRun, int(action["operation"][4:]))
    run.status = "passed"
    db_session.flush()

    # The run's end arrives on the real task worker, as the task's last act.
    dispatch_task(operations.ended, key_of(db_session, action), {"status": "passed"})
    assert in_reply.wait(10)
    dispatch_task(other_task_ran.set)  # another user's run or build
    assert other_task_ran.wait(5), "the task worker is held by a conversation"
    release.set()
    settle()

    assert conversation(client, runner_user, cid)["messages"][-1]["content"] == "Done."


def test_two_operations_ending_together_run_one_turn_at_a_time(
    client, standin, runner_user, repo, db_session
):
    cid, _ = started_run(client, standin, runner_user, repo)
    standin.replies = [[start_run("c2", repository_id=repo.id, target_path="more.robot")]]
    [second] = [d for e, d in say(client, runner_user, cid, "and more") if e == "action"]
    standin.replies = [[{"text": "started"}]]
    approve(client, runner_user, cid, second["id"])
    keys = [key_of(db_session, a) for a in conversation(client, runner_user, cid)["actions"]]
    active, overlap = [0], []

    def turn():
        active[0] += 1
        overlap.append(active[0])
        threading.Event().wait(0.3)
        active[0] -= 1

    standin.replies = [[turn, {"text": "first"}], [turn, {"text": "second"}]]
    for key in keys:
        db_session.get(ExecutionRun, int(operations.parse(key)[1])).status = "passed"
    db_session.flush()

    for key in keys:
        operations.ended(key, {"status": "passed"})
    settle()

    assert max(overlap) == 1
    assert [a["state"] for a in conversation(client, runner_user, cid)["actions"]] == [
        "executed",
        "executed",
    ]


def test_the_conversation_notification_reaches_only_its_owners_sockets(
    client, standin, runner_user, admin_user, repo, db_session
):
    from src.auth.service import create_access_token

    cid, action = started_run(client, standin, runner_user, repo)
    db_session.commit()  # the socket's authentication ends its transaction
    socket = "/ws/notifications?token={}"
    with (
        client.websocket_connect(
            socket.format(create_access_token(admin_user.id, "admin"))
        ) as other,
        client.websocket_connect(
            socket.format(create_access_token(runner_user.id, "runner"))
        ) as own,
    ):
        for ws in (other, own):  # connected and listening
            ws.send_text("ping")
            assert ws.receive_text() == "pong"
        standin.replies = [[{"text": "Passed."}]]

        end_run(db_session, int(action["operation"][4:]))

        note = {"type": "assistant_conversation", "conversation_id": cid}
        assert own.receive_json() == {**note, "state": "working"}
        assert own.receive_json() == {**note, "state": "idle"}
        # Sent to the other user's socket first, had it been sent there at all.
        other.send_text("ping")
        assert other.receive_text() == "pong"


def test_the_continued_turn_counts_against_the_budget_and_is_masked(
    client, standin, runner_user, repo, db_session
):
    from src.encryption import encrypt_value
    from src.environments.models import Environment, EnvironmentVariable

    secret = "Zq9-hunter2-Pa55w0rd-Xy7"
    env = Environment(name="stage", created_by=runner_user.id)
    db_session.add(env)
    db_session.flush()
    db_session.add(
        EnvironmentVariable(
            environment_id=env.id, key="PASSWORD", value=encrypt_value(secret), is_secret=True
        )
    )
    cid, action = started_run(client, standin, runner_user, repo)
    run = db_session.get(ExecutionRun, int(action["operation"][4:]))
    run.error_message = f"login with {secret} refused"
    before = conversation(client, runner_user, cid)["tokens_used"]
    standin.replies = [[{"text": "It errored."}, {"usage": 77}]]

    end_run(db_session, run.id, "error")

    assert secret not in str(standin.calls[-1]["messages"])
    assert "login with *** refused" in told(standin)[-1]
    conv = conversation(client, runner_user, cid)
    assert conv["tokens_used"] == before + 77
    assert secret not in str(conv["actions"])


# --- after a restart ----------------------------------------------------------------------------


def test_after_a_restart_a_waiting_conversation_learns_the_runs_outcome(
    client, standin, runner_user, repo, db_session
):
    cid, action = started_run(client, standin, runner_user, repo)
    # The server stopped; at the start the run reaper ended the orphaned run.
    run = db_session.get(ExecutionRun, int(action["operation"][4:]))
    run.status, run.error_message = "error", "Run interrupted by a backend restart"
    db_session.flush()
    standin.replies = [[{"text": "The run was interrupted."}]]

    operations.reconcile()
    settle()

    assert "interrupted by a backend restart" in told(standin)[-1]
    conv = conversation(client, runner_user, cid)
    assert conv["actions"][0]["state"] == "failed"
    assert conv["messages"][-1]["content"] == "The run was interrupted."


def test_after_a_restart_an_operation_whose_outcome_is_lost_is_reported_unknown(
    client, standin, editor, db_session, monkeypatch
):
    git = {
        "name": "POST /repos",
        "params": {"name": "remote", "repo_type": "git", "git_url": "https://example.invalid/r"},
    }
    cid, steps = propose_plan(client, standin, editor, git, add_repo("next"))
    standin.replies = [[{"text": "Cloning."}]]
    approve_plan(client, editor, cid, steps[0]["plan_id"])
    approve(client, editor, cid, steps[0]["id"])  # a Git URL: irreversible, approved on its own
    assert [a["state"] for a in conversation(client, editor, cid)["actions"]] == [
        "running",
        "accepted",
    ]
    standin.replies = [[{"text": "I cannot tell whether the clone worked."}]]

    operations.reconcile()  # the clone's task died with the previous process
    settle()

    assert any("outcome is unknown" in t for t in told(standin))
    states = [a["state"] for a in conversation(client, editor, cid)["actions"]]
    assert states == ["failed", "skipped"]


# --- the real task paths ------------------------------------------------------------------------


def test_a_failing_environment_build_continues_the_conversation(
    client, standin, editor, db_session, monkeypatch, held
):
    """The real `create_venv`, its uv failing at once, ending before the
    approval has even recorded that it waits (dispatch runs it inline)."""
    from src.environments import tasks

    monkeypatch.setattr(tasks, "get_sync_session", lambda: nullcontext(db_session))
    monkeypatch.setattr(
        tasks.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=1, stderr="uv: disk full", stdout=""),
    )
    monkeypatch.setattr(held, "submit", lambda f, *a: f(*a))  # the worker runs it at once
    standin.replies = [
        [
            {
                "tool_call": {
                    "id": "e",
                    "name": "call_action",
                    "arguments": {"name": "POST /environments", "params": {"name": "stage"}},
                }
            }
        ]
    ]
    cid = new_conversation(client, editor)
    [pending] = [d for e, d in say(client, editor, cid, "make an environment") if e == "action"]
    standin.replies = [[{"text": "Building."}], [{"text": "The build failed: disk full."}]]

    approve(client, editor, cid, pending["id"])
    settle()

    assert "It failed: uv: disk full" in told(standin)[-1]
    conv = conversation(client, editor, cid)
    assert conv["actions"][0]["state"] == "failed"
    assert conv["messages"][-1]["content"] == "The build failed: disk full."


def test_an_action_that_dispatches_several_tasks_ends_with_all_of_them_and_fails_with_any(
    client, standin, editor, db_session, monkeypatch, held
):
    """Regression (chat-first review): setup-default dispatches a venv build and
    four installs; the action was bound to the last task only, so an earlier
    failed install was reported as success, and the first install's end (the
    same key as the last's) already continued the conversation."""
    from src.environments import router as env_router
    from src.environments import tasks

    monkeypatch.setattr(env_router, "_is_docker_available", lambda: False)
    monkeypatch.setattr(
        tasks,
        "create_venv",
        operations.finishes("environment")(lambda env_id: {"status": "success"}),
    )

    def install(env_id, package_name, version=None):
        if package_name == "robotframework-seleniumlibrary":
            return {"status": "error", "message": "No matching distribution"}
        return {"status": "success", "message": f"Installed {package_name}"}

    monkeypatch.setattr(tasks, "install_package", operations.finishes("package")(install))
    standin.replies = [
        [act("s", "call_action", name="POST /environments/setup-default", params={})]
    ]
    cid = new_conversation(client, editor)
    [pending] = [d for e, d in say(client, editor, cid, "set up the default") if e == "action"]
    standin.replies = [[{"text": "Setting it up."}], [{"text": "One install failed."}]]
    approve(client, editor, cid, pending["id"])
    assert len(held.queue) == 5
    calls = len(standin.calls)

    for _ in range(4):  # the venv, then three installs: the action still waits
        held.queue.pop(0)()
        settle()
    assert conversation(client, editor, cid)["actions"][0]["state"] == "running"
    assert len(standin.calls) == calls

    held.run()  # the last install

    assert len(standin.calls) == calls + 1  # continued once, after all ended
    assert conversation(client, editor, cid)["actions"][0]["state"] == "failed"
    assert "the package change in environment" in told(standin)[-1]
    assert "No matching distribution" in told(standin)[-1]


def test_the_task_functions_report_their_end_only_to_the_action_that_started_them(
    db_session, monkeypatch
):
    from src.environments.tasks import create_venv
    from src.execution.tasks import execute_test_run
    from src.repos.tasks import clone_repo, sync_repo

    heard = []
    monkeypatch.setattr(operations, "ended", lambda key, result: heard.append((key, result)))
    for module in ("execution", "environments", "repos"):
        monkeypatch.setattr(f"src.{module}.tasks.get_sync_session", lambda: nullcontext(db_session))
    tasks = (execute_test_run, create_venv, clone_repo, sync_repo)

    for task in tasks:
        task(99999)  # started elsewhere (the auto-sync, setup-default): nobody waits
    assert heard == []

    sent = operations.Sent()
    token = operations.origin.set(sent)  # as when an approved action dispatched them
    try:
        for task in tasks:
            task(99999)  # nothing to work on: the task ends at once
    finally:
        operations.origin.reset(token)

    tag = f"@{sent.tag}"
    assert [key for key, _ in heard] == [
        f"{kind}:99999{tag}" for kind in ("run", "environment", "repo", "repo")
    ]
    assert all(result["status"] == "error" for _, result in heard)


def test_the_continuation_module_resolves_its_foreign_keys_on_its_own():
    """CLAUDE.md: a module whose sessions run on the task worker imports the
    models its tables point to; on its own, without the application."""
    import subprocess
    import sys

    code = (
        "import src.assistant.operations\n"
        "from src.assistant.models import Conversation, Message, PendingAction\n"
        "for m in (Conversation, Message, PendingAction):\n"
        "    [fk.column for fk in m.__table__.foreign_keys]\n"
    )
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-500:]
