"""The whole application opened to the assistant (#100), through the chat's HTTP API
with the stand-in model: the same result and the same refusal as the endpoint, for
each role and each governed endpoint; what stays left out; the long operations,
each bound to the task its own action started; and a project set up end to end.
"""

import itertools
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest

from src.assistant import actions, operations
from src.assistant.models import PendingAction
from src.auth.constants import Role
from src.auth.models import User
from src.environments.models import Environment
from src.execution.models import ExecutionRun
from src.reports.models import Report
from src.repos.models import Repository
from src.task_executor import dispatch_task
from tests.assistant.conftest import new_conversation, say, settle
from tests.assistant.test_actions import refused
from tests.assistant.test_approval import URL, act, actions_of, approve
from tests.assistant.test_plans import approve_plan, plan
from tests.conftest import auth_header

_n = itertools.count()


@pytest.fixture(autouse=True)
def no_executor(held):
    """Dispatched tasks wait in `held` until a test runs them."""


@pytest.fixture
def editor_user(db_session):
    user = User(email="editor@test.com", username="editor", hashed_password="x", role=Role.EDITOR)
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def users(viewer_user, runner_user, editor_user, admin_user) -> dict[str, User]:
    return {
        "viewer": viewer_user,
        "runner": runner_user,
        "editor": editor_user,
        "admin": admin_user,
    }


def proposed(client, standin, user, name: str, params: dict) -> tuple[int, dict]:
    """A conversation in which the model proposed one action; it and the pending action."""
    standin.replies = [[act("c", "call_action", name=name, params=params)]]
    cid = new_conversation(client, user)
    events = say(client, user, cid, "please do it")
    pending = [d for e, d in events if e == "action"]
    assert len(pending) == 1, events
    return cid, pending[0]


def through_chat(client, standin, user, name: str, params: dict) -> dict:
    """Propose, approve, and return the stored action."""
    cid, pending = proposed(client, standin, user, name, params)
    standin.replies = [[{"text": "Done."}]]
    status, events = approve(client, user, cid, pending["id"])
    assert status == 200, events
    return actions_of(client, user, cid)[0]


def directly(client, user, name: str, params: dict):
    url, query, body = actions._prepare(actions._action(name), params)
    method = name.split(" ", 1)[0]
    return client.request(method, url, params=query, json=body, headers=auth_header(user))


# --- the same result and the same refusal, per area and role -----------------------------------


def _repo(db, admin, path="/tmp/parity", repo_type="local", **kw) -> Repository:
    repo = Repository(
        name=f"repo-{next(_n)}",
        repo_type=repo_type,
        local_path=str(path),
        created_by=admin.id,
        **kw,
    )
    db.add(repo)
    db.flush()
    return repo


def _env(db, admin) -> Environment:
    env = Environment(name=f"env-{next(_n)}", python_version="3.12", created_by=admin.id)
    db.add(env)
    db.flush()
    return env


def patch_repo(db, admin, tmp):
    return {"repo_id": _repo(db, admin).id, "auto_sync": False}


def overwrite_file(db, admin, tmp):
    root = tmp / f"files-{next(_n)}"
    root.mkdir()
    (root / "orders.robot").write_text("old")
    return {"repo_id": _repo(db, admin, root).id, "path": "orders.robot", "content": "new"}


def clone_environment(db, admin, tmp):
    return {"env_id": _env(db, admin).id, "new_name": f"copy-{next(_n)}"}


def install_package(db, admin, tmp):
    return {"env_id": _env(db, admin).id, "package_name": "robotframework-requests"}


def add_schedule(db, admin, tmp):
    return {
        "name": f"nightly-{next(_n)}",
        "cron_expression": "0 3 * * *",
        "repository_id": _repo(db, admin).id,
        "target_path": "tests",
    }


def cancel_run(db, admin, tmp):
    run = ExecutionRun(
        repository_id=_repo(db, admin).id,
        target_path="tests",
        status="pending",
        triggered_by=admin.id,
    )
    db.add(run)
    db.flush()
    return {"run_id": run.id}


def advanced_run(db, admin, tmp):
    return {
        "repository_id": _repo(db, admin).id,
        "target_path": "tests",
        "advanced_config": {"args": ["--dryrun"]},
    }


def denied_run(db, admin, tmp):
    """Past the flag: the role floor, then the deny-list (an output flag the runner owns)."""
    return {**advanced_run(db, admin, tmp), "advanced_config": {"args": ["--outputdir", "x"]}}


def add_webhook(db, admin, tmp):
    return {"name": f"ci-{next(_n)}", "url": "https://hooks.example.com/roboscope"}


def delete_report(db, admin, tmp):
    report = Report(execution_run_id=None, archive_name="upload", output_xml_path="/nope/o.xml")
    db.add(report)
    db.flush()
    return {"report_id": report.id}


def retention_dry_run(db, admin, tmp):
    return {"dry_run": True}


AREAS = {
    "repositories": ("PATCH /repos/{repo_id}", patch_repo, None),
    "explorer": ("PUT /explorer/{repo_id}/file", overwrite_file, None),
    "environments": ("POST /environments/{env_id}/clone", clone_environment, None),
    "packages": ("POST /environments/{env_id}/packages", install_package, None),
    "packages, flag off": (
        "POST /environments/{env_id}/packages",
        install_package,
        ("ROBOSCOPE_FEATURE_PACKAGE_MANAGEMENT", "false"),
    ),
    "schedules": ("POST /schedules", add_schedule, None),
    "runs": ("POST /runs/{run_id}/cancel", cancel_run, None),
    "advanced-run gate": (
        "POST /runs",
        advanced_run,
        ("ROBOSCOPE_FEATURE_EXECUTION_ADVANCED_ARGS", "false"),
    ),
    "advanced-run gate, flag on": (
        "POST /runs",
        denied_run,
        ("ROBOSCOPE_FEATURE_EXECUTION_ADVANCED_ARGS", "true"),
    ),
    # Switched on for the chat, its own floor (#108) at viewer: the endpoint's shows.
    "webhooks": (
        "POST /webhooks/hooks",
        add_webhook,
        ("ROBOSCOPE_FEATURE_ASSISTANT_WEBHOOKS", "true"),
    ),
    "reports": ("DELETE /reports/{report_id}", delete_report, None),
    "settings": ("POST /audit/retention/run", retention_dry_run, None),
}


@pytest.mark.parametrize("area", AREAS)
def test_the_chat_and_the_endpoint_give_the_same_result_and_refusal_for_each_role(
    client, standin, users, admin_user, db_session, tmp_path, monkeypatch, area
):
    name, values, flag = AREAS[area]
    if flag:
        monkeypatch.setenv(*flag)
    if area == "webhooks":
        from src.settings.models import AppSetting

        db_session.add(
            AppSetting(key="features.assistantWebhooks.role", value="viewer", category="features")
        )
        db_session.flush()
    seen = {}
    for role, user in users.items():
        direct = directly(client, user, name, values(db_session, admin_user, tmp_path))
        chat = through_chat(client, standin, user, name, values(db_session, admin_user, tmp_path))

        assert chat["status_code"] == direct.status_code, (role, chat["outcome"], direct.text)
        if direct.status_code >= 400:
            assert chat["state"] == "failed"
            assert str(direct.json()["detail"]) in chat["outcome"], role
        else:
            assert chat["state"] in ("executed", "running")
            if direct.content:  # the same kind of answer
                assert set(direct.json()) <= set(actions_answer(chat)), role
        seen[role] = direct.status_code
    # Each case shows a refusal or the floor it has; the matrix is not all one answer.
    assert len(set(seen.values())) > 1 or flag[1] == "false", seen


def actions_answer(chat: dict) -> dict:
    import json

    return json.loads(chat["outcome"].split("\n\n", 1)[0])


def test_the_floor_of_a_governed_endpoint_binds_the_chat(
    client, standin, users, admin_user, db_session, tmp_path
):
    from src.settings.models import AppSetting

    db_session.add(
        AppSetting(
            key="features.packageManagement.role.install", value="admin", category="features"
        )
    )
    db_session.flush()
    editor = users["editor"]

    direct = directly(client, editor, *_install(db_session, admin_user, tmp_path))
    chat = through_chat(client, standin, editor, *_install(db_session, admin_user, tmp_path))
    allowed = through_chat(client, standin, admin_user, *_install(db_session, admin_user, tmp_path))

    assert direct.status_code == chat["status_code"] == 403
    assert str(direct.json()["detail"]) in chat["outcome"]
    assert allowed["status_code"] == 201


def _install(db, admin, tmp) -> tuple[str, dict]:
    return "POST /environments/{env_id}/packages", install_package(db, admin, tmp)


# --- left out ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    [
        "PATCH /settings",
        "patch /settings",
        "PATCH /api/v1/settings",
        "PATCH /settings/",
        "POST /environments/{env_id}/variables",
        "POST /auth/users",
        "PATCH /auth/users/{user_id}",
        "POST /webhooks/tokens",
        "POST /settings/sso-emergency-bypass",
        "PUT /repos/{repo_id}/team",
        "POST /repos/{repo_id}/members",
        "POST /ai/analyze",
        "POST /ai/providers",
        "POST /assistant/conversations/{conversation_id}/actions/{action_id}/approve",
        "POST /reports/upload",
        "GET /runs/{run_id}/output",
    ],
)
def test_an_excluded_action_is_not_proposable_singly_or_in_a_plan(
    client, standin, admin_user, db_session, name
):
    add = {"name": "POST /repos", "params": {"name": "x", "repo_type": "local", "local_path": "/x"}}
    standin.replies = [
        [act("c", "call_action", name=name, params={}), plan(add, {"name": name, "params": {}})],
        [{"text": "I cannot."}],
    ]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "do it")

    out = {d["id"]: d["content"] for e, d in events if e == "tool_result"}
    assert refused(out["c"])
    assert out["p"].startswith(f"Error: step 2: '{name.strip()}' cannot be a step of a plan")
    assert actions_of(client, admin_user, cid) == []
    assert db_session.query(Repository).filter_by(name="x").count() == 0


# --- long operations, bound to their instance ----------------------------------------------------


def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def origin(tmp_path) -> Path:
    """A Git repository on disk, the remote of the tests below: no network."""
    path = tmp_path / "origin"
    (path / "tests").mkdir(parents=True)
    (path / "tests" / "orders.robot").write_text(
        "*** Test Cases ***\nOrder Is Placed\n    Should Be Equal    shipped    shipped\n"
    )
    git("init", "-q", "-b", "main", cwd=path)
    git("-c", "user.name=t", "-c", "user.email=t@t", "add", ".", cwd=path)
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "tests", cwd=path)
    return path


@pytest.fixture
def tasks_on_test_db(db_session, monkeypatch, tmp_path):
    """The real task functions, on the test's session and directories."""
    from src.config import settings

    for module in ("repos", "environments", "execution"):
        monkeypatch.setattr(f"src.{module}.tasks.get_sync_session", lambda: nullcontext(db_session))
    monkeypatch.setattr(settings, "WORKSPACE_DIR", str(tmp_path / "workspace"))
    monkeypatch.setattr(settings, "REPORTS_DIR", str(tmp_path / "reports"))


def test_another_sync_of_the_same_repository_does_not_continue_the_conversation(
    client, standin, editor_user, admin_user, db_session, origin, tmp_path, held,
    continuations, tasks_on_test_db,
):  # fmt: skip
    from src.repos.tasks import sync_repo

    repo = _repo(
        db_session, admin_user, tmp_path / "workspace" / "clone", "git", git_url=f"file://{origin}"
    )
    dispatch_task(sync_repo, repo.id)  # the auto-sync, queued first: nobody's action
    cid, pending = proposed(client, standin, editor_user, "POST /repos/{repo_id}/sync",
                            {"repo_id": repo.id})  # fmt: skip
    standin.replies = [[{"text": "Syncing."}]]
    approve(client, editor_user, cid, pending["id"])
    calls = len(standin.calls)

    held.queue.pop(0)()  # the auto-sync ends first
    settle()

    assert [a["state"] for a in actions_of(client, editor_user, cid)] == ["running"]
    assert len(standin.calls) == calls  # no turn on another sync's result
    standin.replies = [[{"text": "Synced."}]]

    held.run()  # the chat's own sync

    action = actions_of(client, editor_user, cid)[0]
    assert (action["state"], action["operation"]) == ("executed", f"repo:{repo.id}")
    assert "It succeeded" in standin.calls[-1]["messages"][-1]["content"]


def test_a_package_install_continues_the_conversation_when_it_ends(
    client, standin, editor_user, admin_user, db_session, held, continuations, monkeypatch
):
    monkeypatch.setattr(
        "src.environments.tasks._install_package_inner",
        lambda env_id, name, version=None: {"status": "success", "package": name, "version": "9"},
    )
    env = _env(db_session, admin_user)
    params = {"env_id": env.id, "package_name": "robotframework-requests"}
    cid, pending = proposed(
        client, standin, editor_user, "POST /environments/{env_id}/packages", params
    )
    standin.replies = [[{"text": "Installing."}]]
    approve(client, editor_user, cid, pending["id"])
    assert actions_of(client, editor_user, cid)[0]["state"] == "running"
    standin.replies = [[{"text": "Installed."}]]

    held.run()

    action = actions_of(client, editor_user, cid)[0]
    assert (action["state"], action["operation"]) == ("executed", f"package:{env.id}")
    assert '"package": "robotframework-requests"' in standin.calls[-1]["messages"][-1]["content"]


def test_a_continuation_that_breaks_ends_its_action_failed_not_running(
    client, standin, runner_user, admin_user, db_session, held, continuations, monkeypatch
):
    repo = _repo(db_session, admin_user)
    params = {"repository_id": repo.id, "target_path": "tests"}
    cid, pending = proposed(client, standin, runner_user, "POST /runs", params)
    standin.replies = [[{"text": "Started."}]]
    approve(client, runner_user, cid, pending["id"])

    def broken(*a):
        raise RuntimeError("the outcome could not be read")

    monkeypatch.setattr(operations, "_outcome", broken)
    key = db_session.get(PendingAction, pending["id"]).operation
    operations.ended(key, {"status": "passed"})
    settle()

    action = actions_of(client, runner_user, cid)[0]
    assert action["state"] == "failed"
    assert operations.CRASHED in action["outcome"]


# --- end to end ------------------------------------------------------------------------------------


def test_set_up_a_project_for_a_git_repository_and_run_its_tests(
    client, standin, editor_user, db_session, origin, held, continuations, tasks_on_test_db,
    monkeypatch,
):  # fmt: skip
    """Plan, approval, clone, environment, run, result; each long operation
    continues the conversation by itself.

    STAND-IN, one step: building a managed environment installs packages from the
    package index, which needs the network. Its task is replaced by one that
    points the environment at this test's own interpreter (which has Robot
    Framework) and reports success; dispatching, the wait and the continuation
    are the real ones. Clone and run are real: Git from a repository on disk,
    Robot Framework in a subprocess.
    """
    from src.environments import tasks

    def build(env_id: int) -> dict:  # STAND-IN for the venv build (network)
        env = db_session.get(Environment, env_id)
        env.venv_path = sys.prefix
        db_session.commit()
        return {"status": "success", "message": f"Created venv at {sys.prefix}"}

    monkeypatch.setattr(tasks, "create_venv", operations.finishes("environment")(build))

    standin.replies = [
        [
            plan(
                {
                    "name": "POST /repos",
                    "params": {"repo_type": "git", "git_url": f"file://{origin}"},
                },
                {"name": "POST /environments", "params": {"name": "origin-env"}},
                {
                    "name": "POST /runs",
                    "params": {
                        "repository_id": {"from_step": 1, "field": "id"},
                        "environment_id": {"from_step": 2, "field": "id"},
                        "target_path": "tests",
                    },
                },
            )
        ]
    ]
    cid = new_conversation(client, editor_user)
    events = say(client, editor_user, cid, "Set up a project for this Git repository and run it")
    steps = [d for e, d in events if e == "action"]
    assert [s["action"] for s in steps] == ["POST /repos", "POST /environments", "POST /runs"]
    assert db_session.query(Repository).count() == 0  # nothing before the approval

    assert steps[0]["classification"] == "irreversible"  # contacts the host it names
    status, _ = approve_plan(client, editor_user, cid, steps[0]["plan_id"])
    assert status == 200
    assert states(client, editor_user, cid) == ["pending", "accepted", "accepted"]
    standin.replies = [[{"text": "Cloning."}]]
    status, _ = approve(client, editor_user, cid, steps[0]["id"])
    assert status == 200
    assert states(client, editor_user, cid) == ["running", "accepted", "accepted"]

    standin.replies = [[{"text": "Building the environment."}]]
    held.run()  # the clone
    assert states(client, editor_user, cid) == ["executed", "running", "accepted"]
    repo = db_session.query(Repository).one()
    assert (Path(repo.local_path) / "tests" / "orders.robot").is_file()

    standin.replies = [[{"text": "Running the tests."}]]
    held.run()  # the environment
    assert states(client, editor_user, cid) == ["executed", "executed", "running"]

    standin.replies = [[{"text": "All tests passed."}]]
    held.run()  # the run, real

    assert states(client, editor_user, cid) == ["executed", "executed", "executed"]
    run = db_session.query(ExecutionRun).one()
    assert (run.status, run.repository_id) == ("passed", repo.id)
    assert "The run passed" in standin.calls[-1]["messages"][-1]["content"]
    conv = client.get(f"{URL}/{cid}", headers=auth_header(editor_user)).json()
    assert conv["messages"][-1]["content"] == "All tests passed."


def states(client, user, cid) -> list[str]:
    return [a["state"] for a in sorted(actions_of(client, user, cid), key=lambda a: a["step"])]
