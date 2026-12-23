"""Sessions on the server (#113): the assistant starts a headless session with
approval, steps and observes in it without, behind the harness's guards.

Driven through the chat's HTTP API with the stand-in model and the harness's
stand-in engine (`cli/tests/standin_engine.py`, chosen through
`ROBOSCOPE_ENGINE` as the CLI's tests choose it): no browser, no rf-mcp.
"""

import json
import time
import venv as venv_module
from contextlib import nullcontext
from pathlib import Path

import pytest
from roboscope import session as harness
from roboscope import targets

from src.assistant import sessions
from src.assistant.models import AssistantSession
from src.config import settings
from src.encryption import encrypt_value
from src.environments.models import Environment, EnvironmentVariable
from src.repos.models import Repository
from src.settings.models import AppSetting
from tests.assistant.conftest import new_conversation, say
from tests.assistant.test_approval import act, approve
from tests.conftest import auth_header

STANDIN = Path(__file__).resolve().parents[3] / "cli" / "tests"
SECRET = "s3cr3t-value"
MAP = '[shop]\ntechnology = "web"\naddresses = ["shop.test"]\nsecrets = ["API_PASSWORD"]\n'
PAGE = {
    "title": f"Orders for {SECRET}",
    "url": "https://shop.test/",
    "items": [
        {
            "tag": "button",
            "attributes": {"id": "save"},
            "text": "Save",
            "aria_role": "button",
            "aria_name": "Save",
            "ancestors": [{"tag": "body", "attributes": {}}],
            "in_shadow_dom": False,
            "n": 1,
        }
    ],
    "matches": {"#save": [0], 'role=button[name="Save"]': [0], 'text="Save"': [0]},
}
SESSION_TOOLS = {
    "check_session_readiness",
    "propose_session_start",
    "session_step",
    "observe_session",
    "search_keywords",
    "stop_session",
}


@pytest.fixture(autouse=True)
def no_executor(held):
    """Dispatched tasks wait: nothing runs in the background."""


@pytest.fixture
def harness_engine(monkeypatch):
    """The harness's stand-in engine, recording which handles it was told to stop."""
    monkeypatch.syspath_prepend(str(STANDIN))
    monkeypatch.setenv("ROBOSCOPE_ENGINE", "standin_engine")
    import standin_engine

    stopped = []
    monkeypatch.setattr(standin_engine, "stop", stopped.append)
    standin_engine.stopped = stopped
    return standin_engine


@pytest.fixture
def building(harness_engine, db_session, tmp_path, monkeypatch, standin):
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT_TEST_BUILDING", "true")
    monkeypatch.setattr(settings, "WORKSPACE_DIR", str(tmp_path / "ws"))
    monkeypatch.setattr("src.assistant.sessions.SessionLocal", lambda: nullcontext(db_session))
    monkeypatch.setenv("API_PASSWORD", SECRET)  # what the engine's process environment holds
    (tmp_path / "page.json").write_text(json.dumps(PAGE))
    monkeypatch.setenv("STANDIN_PAGE", str(tmp_path / "page.json"))


@pytest.fixture
def repo(db_session, admin_user, tmp_path) -> Repository:
    venv = tmp_path / "venv"
    # An empty virtual environment, isolated from whatever the interpreter running the
    # tests has installed (CI installs the backend, harness included, into the system's).
    venv_module.create(venv, symlinks=True)
    env = Environment(name="shop-env", venv_path=str(venv), created_by=admin_user.id)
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
    (folder / "login.resource").write_text("*** Keywords ***\nLog In\n    Log    in\n")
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


def results(events) -> dict[str, str]:
    return {d["id"]: d["content"] for e, d in events if e == "tool_result"}


def turn(client, standin, user, cid, *parts):
    standin.replies = [list(parts), [{"text": "done"}]]
    return say(client, user, cid, "build a test")


def start(client, standin, user, repo, target="shop") -> int:
    """A conversation whose session the user approved."""
    cid = new_conversation(client, user)
    events = turn(
        client,
        standin,
        user,
        cid,
        act("s", "propose_session_start", repo_id=repo.id, target=target),
    )
    pending = [d for e, d in events if e == "action"]
    assert len(pending) == 1, events
    assert pending[0]["values"] == {"conversation_id": cid, "repo_id": repo.id, "target": target}
    assert pending[0]["classification"] == "change"
    standin.replies = [[{"text": "started"}]]
    status, events = approve(client, user, cid, pending[0]["id"])
    assert status == 200, events
    assert [d["state"] for e, d in events if e == "action"] == ["executed"], events
    return cid


def step(id, keyword, *args):
    return act(id, "session_step", keyword=keyword, args=list(args))


# --- the flag and the role ---------------------------------------------------------------


def test_off_by_default_the_session_tools_do_not_exist(client, standin, admin_user, harness_engine):
    cid = new_conversation(client, admin_user)
    out = results(turn(client, standin, admin_user, cid, step("x", "Go To", "https://shop.test/")))
    offered = {t["name"] for t in standin.calls[0]["tools"]}
    assert not offered & SESSION_TOOLS and "list_workspace_files" in offered
    assert out["x"] == "Error: there is no tool named 'session_step'"
    r = client.get(f"/api/v1/sessions/{cid}", headers=auth_header(admin_user))
    assert r.status_code == 403


def test_below_the_role_floor_the_tools_do_not_exist(client, standin, runner_user, building):
    cid = new_conversation(client, runner_user)
    turn(client, standin, runner_user, cid)
    assert not {t["name"] for t in standin.calls[0]["tools"]} & SESSION_TOOLS
    r = client.post(
        f"/api/v1/sessions/{cid}/1", json={"target": "shop"}, headers=auth_header(runner_user)
    )
    assert r.status_code == 403


def test_flag_and_role_floor_are_registered_off_and_editor(db_session):
    from src.governance.flags import resolve_flag
    from src.settings.service import DEFAULT_SETTINGS

    assert resolve_flag(db_session, sessions.FLAG).value is False
    seeded = {s["key"]: s["value"] for s in DEFAULT_SETTINGS}
    assert seeded[sessions.ROLE_KEY] == "editor"
    assert seeded[sessions.MAX_KEY] == "3" and seeded[sessions.IDLE_KEY] == "15"


# --- start, step, observe --------------------------------------------------------------------


def test_start_with_approval_then_step_and_observe_without(
    client, standin, admin_user, viewer_user, building, repo, db_session
):
    cid = start(client, standin, admin_user, repo)
    state = client.get(f"/api/v1/sessions/{cid}", headers=auth_header(admin_user)).json()
    assert state["target"] == "shop" and state["repo_id"] == repo.id

    out = results(
        turn(
            client,
            standin,
            admin_user,
            cid,
            step("go", "Go To", "https://shop.test/orders"),
            act("o", "observe_session"),
            act("k", "search_keywords", term="log in"),
        )
    )
    assert out["go"] == "PASS"
    assert out["o"].startswith('page "Orders for ***"') and 'role=button[name="Save"]' in out["o"]
    assert out["o"].endswith("A screenshot of the page is shown to the user (not to you).")
    # The harness's last line names the full page file: a server path the model cannot read.
    assert "full page:" not in out["o"] and settings.WORKSPACE_DIR not in out["o"]
    assert "Error:" in out["k"] and "keyword list" in out["k"]  # none built yet
    # Nothing waited for an approval but the start.
    actions = client.get(
        f"/api/v1/assistant/conversations/{cid}", headers=auth_header(admin_user)
    ).json()["actions"]
    assert len(actions) == 1

    # The screenshot reaches the owner only, and the model never: it got text.
    shot = f"/api/v1/sessions/{cid}/screenshots/o"
    r = client.get(shot, headers=auth_header(admin_user))
    assert r.status_code == 200 and r.content.startswith(b"\x89PNG")
    assert client.get(shot, headers=auth_header(viewer_user)).status_code in (403, 404)
    sent = json.dumps(standin.calls[-1]["messages"])
    assert "PNG" not in sent and "image" not in sent


def test_steps_outside_the_map_are_refused_as_the_cli_refuses_them(
    client, standin, admin_user, building, repo, harness_engine, tmp_path
):
    cid = start(client, standin, admin_user, repo)
    tries = [
        ("Go To", "https://evil.example/"),
        ("New Page", "http://127.0.0.1:8000/admin"),
        ("Evaluate JavaScript", "${None}", "fetch('https://evil.example/x')"),
        ("Set Variable", "${x.__class__}"),
    ]
    out = results(
        turn(client, standin, admin_user, cid, *(step(str(i), *t) for i, t in enumerate(tries)))
    )
    # The CLI's own library, on the same map: the same refusal, word for word.
    (tmp_path / "cli").mkdir()
    (tmp_path / "cli" / "targets.toml").write_text(MAP)
    where = {"root": tmp_path / "cli", "state": tmp_path / "cli-state"}
    harness.start("default", harness_engine, env={}, **where)
    handle = harness.live_handle("default", harness_engine, env={}, **where)
    for i, (keyword, *args) in enumerate(tries):
        with pytest.raises(targets.Refused) as refused:
            harness.step(harness_engine, handle, keyword, args)
        assert out[str(i)] == f"Error: {refused.value}", out[str(i)]


def test_a_headed_browser_is_refused(client, standin, admin_user, building, repo):
    cid = start(client, standin, admin_user, repo)
    out = results(
        turn(
            client,
            standin,
            admin_user,
            cid,
            step("a", "New Browser", "chromium", "headless=False"),
            step("b", "New Browser", "chromium", "False"),
            step("c", "Open Browser", "https://shop.test/"),
        )
    )
    assert all(v.startswith("Error:") and "headless" in v for v in out.values()), out
    # Found in the real-path trial (macOS): with Playwright's default headless shell every
    # Click and the observation's screenshot time out; the full Chromium works headless.
    form = "New Browser chromium headless=True channel=chromium"
    assert all(form in v for v in out.values()), out
    assert "channel=chromium" in sessions.TOOLS["session_step"].description


def test_without_a_live_session_steps_are_refused(client, standin, admin_user, building, repo):
    cid = new_conversation(client, admin_user)
    out = results(turn(client, standin, admin_user, cid, step("x", "Go To", "https://shop.test/")))
    assert out["x"].startswith("Error: There is no session in this conversation.")


def test_another_users_session_is_out_of_reach(
    client, standin, admin_user, building, repo, db_session
):
    from src.auth.constants import Role
    from src.auth.models import User
    from src.auth.service import hash_password

    other = User(email="e@x.com", username="e", hashed_password=hash_password("x"), role=Role.ADMIN)
    db_session.add(other)
    db_session.flush()
    cid = start(client, standin, admin_user, repo)
    turn(client, standin, admin_user, cid, act("o", "observe_session"))
    shot = f"/api/v1/sessions/{cid}/screenshots/o"
    assert client.get(shot, headers=auth_header(admin_user)).status_code == 200  # it exists
    h = auth_header(other)
    assert client.get(f"/api/v1/sessions/{cid}", headers=h).status_code == 404
    assert client.delete(f"/api/v1/sessions/{cid}", headers=h).status_code == 404
    assert client.get(shot, headers=h).status_code == 404
    r = client.post(f"/api/v1/sessions/{cid}/{repo.id}", json={"target": "shop"}, headers=h)
    assert r.status_code == 404
    # Its own conversation has no session: its steps reach nobody's.
    mine = new_conversation(client, other)
    out = results(turn(client, standin, other, mine, step("x", "Go To", "https://shop.test/")))
    assert out["x"].startswith("Error: There is no session")
    assert sessions.state(db_session, cid) is not None


# --- refusals of a start ----------------------------------------------------------------------


def test_a_start_without_a_map_or_for_an_unmapped_target_is_refused(
    client, standin, admin_user, building, repo
):
    cid = new_conversation(client, admin_user)
    out = results(
        turn(
            client,
            standin,
            admin_user,
            cid,
            act("u", "propose_session_start", repo_id=repo.id, target="bank"),
        )
    )
    assert out["u"] == "Error: There is no target 'bank' in the target map; it lists: shop."
    h = auth_header(admin_user)
    r = client.post(f"/api/v1/sessions/{cid}/{repo.id}", json={"target": "bank"}, headers=h)
    assert r.status_code == 409 and "no target 'bank'" in r.json()["detail"]

    (Path(repo.local_path) / "targets.toml").unlink()
    out = results(
        turn(
            client,
            standin,
            admin_user,
            cid,
            act("m", "propose_session_start", repo_id=repo.id, target="shop"),
        )
    )
    assert out["m"].startswith("Error: The repository has no target map")
    r = client.post(f"/api/v1/sessions/{cid}/{repo.id}", json={"target": "shop"}, headers=h)
    assert r.status_code == 409 and "no target map" in r.json()["detail"]
    assert client.get(f"/api/v1/sessions/{cid}", headers=h).json() is None


def test_one_session_per_conversation_and_a_limit_per_instance(
    client, standin, admin_user, building, repo, db_session
):
    db_session.add(AppSetting(key=sessions.MAX_KEY, value="1", value_type="int", category="ai"))
    db_session.flush()
    first = start(client, standin, admin_user, repo)
    h = auth_header(admin_user)
    again = client.post(f"/api/v1/sessions/{first}/{repo.id}", json={"target": "shop"}, headers=h)
    assert again.status_code == 409 and "has a session already" in again.json()["detail"]
    second = new_conversation(client, admin_user)
    r = client.post(f"/api/v1/sessions/{second}/{repo.id}", json={"target": "shop"}, headers=h)
    assert r.status_code == 409 and "limit of 1 sessions" in r.json()["detail"]


# --- ending -------------------------------------------------------------------------------------


def test_sessions_end_on_stop_idle_and_conversation_delete(
    client, standin, admin_user, building, repo, db_session, harness_engine
):
    h = auth_header(admin_user)
    stopped = start(client, standin, admin_user, repo)
    out = results(turn(client, standin, admin_user, stopped, act("x", "stop_session")))
    assert out["x"] == "The session was ended."
    assert client.get(f"/api/v1/sessions/{stopped}", headers=h).json() is None

    idle = start(client, standin, admin_user, repo)
    fresh = start(client, standin, admin_user, repo)
    db_session.get(AssistantSession, sessions._row(db_session, idle).id).used_at = (
        time.time() - 16 * 60
    )
    db_session.flush()
    sessions.reap_idle()
    assert sessions.state(db_session, idle) is None
    assert sessions.state(db_session, fresh) is not None

    assert client.delete(f"/api/v1/assistant/conversations/{fresh}", headers=h).status_code == 204
    assert db_session.query(AssistantSession).count() == 0
    assert len(harness_engine.stopped) == 3  # each engine ended, each after it answered as ours
    assert not (Path(settings.WORKSPACE_DIR) / sessions.ROOT / f"c{fresh}").exists()


def test_after_a_restart_the_old_processes_sessions_are_ended(
    client, standin, admin_user, building, repo, db_session, harness_engine
):
    live = start(client, standin, admin_user, repo)
    gone = new_conversation(client, admin_user)
    # A session whose engine no longer answers as ours: its pid is never signalled.
    db_session.add(
        AssistantSession(
            conversation_id=gone,
            repo_id=repo.id,
            environment_id=repo.environment_id,
            target="shop",
            engine="standin_engine",
            handle={"alive": False, "pid": 1},
            used_at=time.time(),
        )
    )
    db_session.flush()
    harness_engine.stopped.clear()

    sessions.clean_leftovers()  # what the next start of the application runs

    assert db_session.query(AssistantSession).count() == 0
    # Only the one that answered as ours.
    assert [h["alive"] for h in harness_engine.stopped] == [True]
    assert not (Path(settings.WORKSPACE_DIR) / sessions.ROOT / f"c{live}" / "state").exists()


# --- readiness and secrets -------------------------------------------------------------------------


def test_readiness_names_what_the_environment_lacks_and_the_actions(
    client, standin, admin_user, building, repo
):
    cid = new_conversation(client, admin_user)
    out = results(
        turn(client, standin, admin_user, cid, act("r", "check_session_readiness", repo_id=repo.id))
    )["r"]
    env = repo.environment_id
    assert "Target map: shop (shop.test)" in out
    assert (
        "Harness (robotframework-roboscope with rf-mcp): missing; propose the action "
        f"'POST /environments/{{env_id}}/packages' with env_id {env} and package_name "
        "'robotframework-roboscope'" in out
    )
    assert "Browser library (web targets): missing" in out and out.endswith("Not ready.")
    # The installation the assistant proposes is the existing package action.
    events = turn(
        client,
        standin,
        admin_user,
        cid,
        act(
            "i",
            "call_action",
            name="POST /environments/{env_id}/packages",
            params={"env_id": env, "package_name": "robotframework-roboscope"},
        ),
    )
    assert [d["action"] for e, d in events if e == "action"] == [
        "POST /environments/{env_id}/packages"
    ]


def test_the_harness_installs_from_what_roboscope_ships():
    from src.environments.tasks import _shipped_vendor_path

    source = _shipped_vendor_path("robotframework-roboscope")  # development: ../cli
    assert source == Path(__file__).resolve().parents[3] / "cli"


def test_secret_values_never_reach_a_result_or_the_conversation(
    client, standin, admin_user, building, repo
):
    cid = start(client, standin, admin_user, repo)
    events = turn(
        client,
        standin,
        admin_user,
        cid,
        step("v", "Replace Variables", "%{API_PASSWORD}"),
        act("o", "observe_session"),
        step("f", "Should Be Equal", "%{API_PASSWORD}", "x"),
    )
    out = results(events)
    assert out["v"] == "PASS  ***" and "Orders for ***" in out["o"]
    stored = client.get(f"/api/v1/assistant/conversations/{cid}", headers=auth_header(admin_user))
    assert SECRET not in json.dumps([d for _, d in events]) and SECRET not in stored.text
    assert SECRET not in json.dumps(standin.calls)
    artifact = Path(settings.WORKSPACE_DIR) / sessions.ROOT / f"c{cid}" / "state" / "observe"
    assert SECRET not in (artifact / "chat.json").read_text()


def test_the_engine_gets_the_environment_not_roboscopes_own_settings(
    client, standin, admin_user, building, repo, harness_engine, monkeypatch
):
    started = []
    real = harness_engine.start
    monkeypatch.setattr(
        harness_engine, "start", lambda name, log, **o: started.append(o) or real(name, log, **o)
    )
    start(client, standin, admin_user, repo)
    (options,) = started
    assert options["env"]["API_PASSWORD"] == SECRET and "PATH" in options["env"]
    assert "SECRET_KEY" not in options["env"] and "DATABASE_URL" not in options["env"]
    assert Path(options["python"]).parent.parent.name == "venv"
    assert options["cwd"] == Path(repo.local_path)  # the shared working copy: its targets.toml
    assert SECRET in options["secret_values"]


def test_switched_off_a_session_can_still_be_stopped_and_ends(
    client, standin, admin_user, building, repo, db_session, monkeypatch
):
    h = auth_header(admin_user)
    first = start(client, standin, admin_user, repo)
    second = start(client, standin, admin_user, repo)
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT_TEST_BUILDING", "false")
    assert client.get(f"/api/v1/sessions/{first}", headers=h).status_code == 403
    assert client.delete(f"/api/v1/sessions/{first}", headers=h).status_code == 204
    assert sessions.state(db_session, first) is None
    sessions.reap_idle()  # the next minute ends the rest
    assert sessions.state(db_session, second) is None
