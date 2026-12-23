"""Desktop sessions (ADR-0011): who may start one, what a step may do, what is read.
The Windows program itself is a stand-in; the real one is driven by hand (docs/TESTING.md)."""

import json
from types import SimpleNamespace

import pytest

from src.assistant import desktop, desktop_look, sessions
from tests.assistant.conftest import new_conversation
from tests.assistant.test_approval import act, approve
from tests.assistant.test_autonomous import switch
from tests.assistant.test_sessions import (  # noqa: F401 (fixtures)
    building,
    harness_engine,
    no_executor,
    repo,
    results,
    step,
    turn,
)

APP = '/app:Application[@Name="Kundenportal"]'
MAP = """
[portal]
technology = "desktop"
programs = ['C:\\Apps\\Kundenportal.exe']

[shop]
technology = "web"
addresses = ["shop.test"]
"""


@pytest.fixture
def windows(building, harness_engine, repo, monkeypatch, tmp_path):  # noqa: F811
    """A server on Windows with the flag on, a program that starts and shows a window."""
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT_DESKTOP", "true")
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT_AUTONOMOUS_BUILDING", "true")
    monkeypatch.setattr(desktop, "recording_refusal", lambda: None)
    monkeypatch.setattr("src.assistant.router._on_this_computer", lambda request: True)
    (tmp_path / "shared" / "targets.toml").write_text(MAP)
    inner = harness_engine.step  # the stand-in knows neither PlatynUI nor its import
    monkeypatch.setattr(
        harness_engine,
        "step",
        lambda handle, keyword, args, assign=None: (
            {"status": "PASS", "error": "", "output": None, "length": 0}
            if keyword.startswith(("Import Library", "PlatynUI."))
            else inner(handle, keyword, args, assign)
        ),
    )
    did = SimpleNamespace(launched=[], closed=[], windows=1, looks=0)
    monkeypatch.setattr(desktop, "_launch", lambda cid, program: did.launched.append(program))
    monkeypatch.setattr(desktop, "_close", did.closed.append)

    def look(handle, shot, wait=0):
        did.looks += 1
        return {"windows": did.windows, "text": 'Edit "User"\n  -> x', "shot": False}

    monkeypatch.setattr(desktop, "_look", look)
    return did


def propose(repo, target="portal"):  # noqa: F811
    return act(
        "s", "propose_session_start", repo_id=repo.id, target=target, runs_in="desktop"
    )  # fmt: skip


def started(client, standin, user, repo) -> int:  # noqa: F811
    cid = new_conversation(client, user)
    events = turn(client, standin, user, cid, propose(repo))
    (pending,) = [d for e, d in events if e == "action"]
    standin.replies = [[{"text": "started"}]]
    _, events = approve(client, user, cid, pending["id"])
    assert [d["state"] for e, d in events if e == "action"] == ["executed"], [
        d.get("outcome") for e, d in events
    ]
    return cid


def test_it_starts_the_targets_program_and_ends_it_with_the_session(
    client, standin, admin_user, repo, windows, db_session  # noqa: F811
):  # fmt: skip
    cid = started(client, standin, admin_user, repo)
    assert windows.launched == ["C:\\Apps\\Kundenportal.exe"]
    assert sessions.state(db_session, cid)["runs_in"] == "desktop"
    r = results(turn(client, standin, admin_user, cid, act("o", "observe_session")))["o"]
    assert 'Edit "User"' in r and "No screenshot" in r
    sessions.stop(db_session, cid)
    assert windows.closed == [cid]


def test_it_asks_in_autonomous_building_too(client, standin, admin_user, repo, windows):  # noqa: F811
    cid = new_conversation(client, admin_user)
    assert switch(client, admin_user, cid).status_code == 200
    events = turn(client, standin, admin_user, cid, propose(repo))
    (pending,) = [d for e, d in events if e == "action"]
    assert pending["state"] == "pending" and "always asks" in pending["outcome"]
    assert windows.launched == []


def test_a_click_from_another_computer_starts_nothing(
    client, standin, admin_user, repo, windows, monkeypatch  # noqa: F811
):  # fmt: skip
    monkeypatch.setattr("src.assistant.router._on_this_computer", lambda request: False)
    cid = new_conversation(client, admin_user)
    events = turn(client, standin, admin_user, cid, propose(repo))
    (pending,) = [d for e, d in events if e == "action"]
    standin.replies = [[{"text": "no"}]]
    _, events = approve(client, admin_user, cid, pending["id"])
    (done,) = [d for e, d in events if e == "action"]
    assert done["state"] == "failed" and "browser on that computer" in done["outcome"]
    assert windows.launched == []


def test_off_by_default_and_only_for_a_target_with_programs(
    client, standin, admin_user, repo, windows, monkeypatch  # noqa: F811
):  # fmt: skip
    cid = new_conversation(client, admin_user)
    r = results(turn(client, standin, admin_user, cid, propose(repo, "shop")))
    assert "lists no programs" in r["s"]
    monkeypatch.delenv("ROBOSCOPE_FEATURE_ASSISTANT_DESKTOP")
    assert "switched off" in results(turn(client, standin, admin_user, cid, propose(repo)))["s"]


def test_there_is_one_mouse(client, standin, admin_user, repo, windows):  # noqa: F811
    started(client, standin, admin_user, repo)
    cid = new_conversation(client, admin_user)
    events = turn(client, standin, admin_user, cid, propose(repo))
    (pending,) = [d for e, d in events if e == "action"]
    standin.replies = [[{"text": "no"}]]
    _, events = approve(client, admin_user, cid, pending["id"])
    (done,) = [d for e, d in events if e == "action"]
    assert done["state"] == "failed" and "one mouse" in done["outcome"]


def test_a_program_without_a_window_leaves_no_session(
    client, standin, admin_user, repo, windows, db_session  # noqa: F811
):  # fmt: skip
    windows.windows = 0
    cid = new_conversation(client, admin_user)
    events = turn(client, standin, admin_user, cid, propose(repo))
    (pending,) = [d for e, d in events if e == "action"]
    standin.replies = [[{"text": "no"}]]
    approve(client, admin_user, cid, pending["id"])
    assert sessions.state(db_session, cid) is None
    assert windows.closed == [cid]


def test_steps_stay_inside_the_program(client, standin, admin_user, repo, windows):  # noqa: F811
    cid = started(client, standin, admin_user, repo)
    r = results(
        turn(
            client, standin, admin_user, cid,
            step("ok", "Pointer Click", f'{APP}//Button[@Name="Save"]'),
            step("other", "Pointer Click", "//Button"),
            step("cmd", "Run Process", "cmd"),
            step("start", "Start Process", "C:\\Apps\\Kundenportal.exe"),
            step("startname", "Start Process", "kundenportal.exe"),
            step("startcmd", "Start Process", "cmd.exe"),
        )
    )  # fmt: skip
    assert r["ok"].startswith("PASS")
    assert "programs: Kundenportal" in r["other"]
    assert "does not run on the desktop" in r["cmd"]
    assert "afresh" in r["start"] and "afresh" in r["startname"] and len(windows.launched) == 3
    assert "Only the target's program" in r["startcmd"]


SELECTOR = f"{APP}//Edit"


@pytest.mark.parametrize(
    ("keyword", "args"),
    [
        ("Keyboard Type", [SELECTOR, "Anna 1=2 < 3"]),
        ("Keyboard Type", [SELECTOR, "<Ctrl+A>", "x", "<Enter>"]),
        ("Pointer Click", [SELECTOR, "activate=False", "button=RIGHT"]),
        ("PlatynUI.BareMetal.Get Attribute Value", [SELECTOR, "Text", "==", "Anna"]),
        ("Wait Until Exists", [SELECTOR]),
    ],
)
def test_what_a_step_may_do(keyword, args):
    name, given = desktop.prepare(keyword, args)
    assert name.startswith("PlatynUI.BareMetal.") and given == args


@pytest.mark.parametrize(
    ("keyword", "args"),
    [
        ("Keyboard Type", [SELECTOR, "<Win+R>"]),
        ("Keyboard Type", [SELECTOR, "ok<Alt+Tab>"]),
        ("Keyboard Type", [SELECTOR, "<Ctrl+Alt+Delete>"]),
        ("Keyboard Press", [SELECTOR, "<LWin>"]),
        ("Pointer Click", []),
        ("Pointer Click", [SELECTOR, "x=5000"]),
        ("Pointer Click", [SELECTOR, "overrides={}"]),
        ("Get Attribute Value", [SELECTOR, "Text", "evaluate", "value"]),
        ("Set Root", ["/"]),
        ("Query", [SELECTOR]),
        ("Import Library", ["Process"]),
        ("Evaluate", ["1"]),
    ],
)
def test_what_a_step_may_not_do(keyword, args):
    with pytest.raises(ValueError):
        desktop.prepare(keyword, args)


class Node:
    def __init__(self, role, name="", children=(), **attributes):
        self.role, self.name, self.kids = role, name, children
        self.attributes, self.parent, self.namespace = attributes, None, "control"
        for c in children:
            c.parent = self

    def children(self):
        return iter(self.kids)

    def ancestors(self):
        node = self.parent
        out = []
        while node:
            out.append(node)
            node = node.parent
        return out

    def attribute(self, name, namespace=None):
        return self.attributes.get(name)


def test_the_look_names_each_element_with_a_selector_and_no_password():
    window = Node("Window", "Portal", [
        Node("TitleBar", "", [Node("Button", "Close")]),
        Node("Edit", "User", Id="user", Text="anna"),
        Node("Edit", "Password", Id="pw", Text="geheim77", IsPassword=True),
        Node("Button", "Go"), Node("Button", "Go"),
    ], Id="main")  # fmt: skip
    app = Node("Application", "Kundenportal", [window])
    app.namespace = "app"
    other = Node("Application", "Mail", [Node("Window", "Private")])
    runtime = SimpleNamespace(evaluate=lambda q: [app, other])
    text, windows = desktop_look.look(runtime, ["kundenportal"])
    assert windows == [window]
    assert 'Edit "User" holds "anna"' in text and '@Id="user"' in text
    assert "geheim77" not in text and "password" in text
    assert "Private" not in text and "Close" not in text
    assert ")[1]" in text and ")[2]" in text  # two buttons of one name
    json.dumps(text)
