"""ADR-0011: recording a test in the chat, accepting everything with one click, and
taking a proven change over at once. (Desktop sessions: `test_desktop.py`.)"""

from pathlib import Path

import pytest

from src.assistant import autonomous, repair, workspace, workspace_runs
from tests.assistant.conftest import new_conversation, say, sse_events
from tests.assistant.test_approval import URL, act, shown
from tests.assistant.test_autonomous import (  # noqa: F401 (fixtures)
    PASSING,
    answer,
    building,
    editor,
    ran,
    repo,
    results,
    shown_actions,
    switch,
    turn,
    write,
)
from tests.assistant.test_plans import (  # noqa: F401 (fixtures)
    add_repo,
    old_repo,
    propose_plan,
    repos,
    states,
)
from tests.assistant.test_sessions import harness_engine  # noqa: F401 (a fixture)
from tests.conftest import auth_header

FLOW = {
    "schema_version": 1,
    "transport": "desktop_windows",
    "session_id": "4",
    "name": None,
    "commands": [
        {
            "index": 0,
            "timestamp_ms": 0,
            "keyword": "Start Process",
            "args": {"program": "C:\\Apps\\Kundenportal.exe"},
            "selector_candidates": [],
        }
    ],
}


def approve_all(client, user, cid, digests=None):
    body = {"digests": shown(client, user, cid) if digests is None else digests}
    with client.stream(
        "POST", f"{URL}/{cid}/approve-all", json=body, headers=auth_header(user)
    ) as r:
        text = r.read().decode()
        return r.status_code, (sse_events(text) if r.status_code == 200 else text)


# --- everything at once -------------------------------------------------------------------


def test_one_click_approves_every_waiting_action_the_irreversible_ones_too(
    client, standin, admin_user, old_repo, held, db_session  # noqa: F811
):  # fmt: skip
    delete = {"name": "DELETE /repos/{repo_id}", "params": {"repo_id": old_repo.id}}
    cid, _ = propose_plan(client, standin, admin_user, add_repo("a"), delete, add_repo("b"))
    standin.replies = [[{"text": "Done."}]]
    status, _ = approve_all(client, admin_user, cid)
    assert status == 200
    assert states(client, admin_user, cid) == [(i, "executed") for i in (1, 2, 3)]
    assert repos(db_session) == ["a", "b"]
    assert approve_all(client, admin_user, cid)[0] == 409  # nothing waits any more


def test_single_actions_are_approved_together_and_answered_once(
    client, standin, admin_user, held, db_session
):
    calls = [act(n, "call_action", **add_repo(n)) for n in ("a", "b")]
    standin.replies = [calls, [{"text": "Both are done."}]]
    cid = new_conversation(client, admin_user)
    say(client, admin_user, cid, "add two")
    status, events = approve_all(client, admin_user, cid)
    assert status == 200 and repos(db_session) == ["a", "b"]
    assert "Both are done." in "".join(d.get("text", "") for e, d in events if e == "delta"), events


def test_an_irreversible_step_with_an_unknown_target_keeps_waiting(
    client, standin, admin_user, held, db_session
):
    delete = {
        "name": "DELETE /repos/{repo_id}",
        "params": {"repo_id": {"from_step": 1, "field": "id"}},
    }
    cid, _ = propose_plan(client, standin, admin_user, add_repo("fresh"), delete)
    standin.replies = [[{"text": "Added."}]]
    assert approve_all(client, admin_user, cid)[0] == 200
    assert states(client, admin_user, cid) == [(1, "executed"), (2, "pending")]
    assert repos(db_session) == ["fresh"]


def test_what_the_user_did_not_see_as_it_is_refuses_the_whole_click(
    client, standin, admin_user, held, db_session
):
    cid, steps = propose_plan(client, standin, admin_user, add_repo("a"), add_repo("b"))
    seen = {str(steps[0]["id"]): steps[0]["digest"], str(steps[1]["id"]): "old"}
    assert approve_all(client, admin_user, cid, seen)[0] == 409
    assert approve_all(client, admin_user, cid, {})[0] == 409
    assert repos(db_session) == []


def test_nobody_approves_everything_in_someone_elses_conversation(
    client,
    standin,
    admin_user,
    editor,  # noqa: F811
    held,
    db_session,
):
    cid, steps = propose_plan(client, standin, admin_user, add_repo("a"), add_repo("b"))
    seen = {str(s["id"]): s["digest"] for s in steps}
    assert approve_all(client, editor, cid, seen)[0] == 404
    assert repos(db_session) == []


# --- a proven change at once --------------------------------------------------------------


def accepting(client, user) -> int:
    cid = new_conversation(client, user)
    r = client.put(
        f"{URL}/{cid}/autonomous", json={"on": True, "accept": True}, headers=auth_header(user)
    )
    assert r.json()["auto_accept"] is True, r.text
    return cid


def test_it_belongs_to_autonomous_building_and_goes_off_with_it(client, editor, building):  # noqa: F811
    cid = accepting(client, editor)
    assert switch(client, editor, cid).json()["auto_accept"] is False
    accepting(client, editor)
    r = client.put(
        f"{URL}/{cid}/autonomous", json={"on": False, "accept": True}, headers=auth_header(editor)
    )
    assert (r.json()["autonomous"], r.json()["auto_accept"]) == (False, False)


@pytest.mark.slow
def test_a_change_whose_run_passed_goes_into_the_project_without_a_click(
    client,
    standin,
    editor,  # noqa: F811
    building,  # noqa: F811
    repo,  # noqa: F811
    held,
):
    cid = accepting(client, editor)
    (accept,) = ran(client, standin, editor, cid, repo, held, PASSING)
    assert (accept["state"], accept["automatic"]) == ("executed", True), accept
    assert "shipped    shipped" in (Path(repo.local_path) / "tests/orders.robot").read_text()
    assert workspace_runs.ACCEPTING in standin.calls[-1]["system"]


@pytest.mark.slow
def test_a_change_that_checks_less_still_asks(
    client,
    standin,
    editor,  # noqa: F811
    building,  # noqa: F811
    repo,  # noqa: F811
    held,
):
    cid = accepting(client, editor)
    before = (Path(repo.local_path) / "tests/orders.robot").read_text()
    lost = "*** Test Cases ***\nOrder Is Placed\n    Log    one\n"
    (accept,) = ran(client, standin, editor, cid, repo, held, lost)
    assert accept["state"] == "pending" and "A pass says less" in accept["outcome"]
    assert (Path(repo.local_path) / "tests/orders.robot").read_text() == before


@pytest.mark.slow
def test_a_failed_change_never_gets_there(client, standin, editor, building, repo, held):  # noqa: F811
    cid = accepting(client, editor)
    assert ran(client, standin, editor, cid, repo, held, PASSING.replace("shipped\n", "x\n")) == []
    assert "the last run of the change is failed" in answer(client, editor, cid, "a")


def test_a_publish_is_outside_and_the_allow_list_did_not_grow():
    assert workspace.ACCEPT not in autonomous.ALLOWED
    assert len(autonomous.ALLOWED) == 2


# --- recording ----------------------------------------------------------------------------


def offer(repo, **args):  # noqa: F811
    return act("o", "offer_recording", repo_id=repo.id, **args)


def save(client, user, cid, repo, path="flows/kunde", flow=FLOW):  # noqa: F811
    return client.post(
        f"{URL}/{cid}/recordings",
        json={"repo_id": repo.id, "path": path, "flow": flow},
        headers=auth_header(user),
    )


def test_an_offer_starts_nothing_and_ends_the_answer(client, standin, editor, building, repo):  # noqa: F811
    cid = new_conversation(client, editor)
    events = turn(client, standin, editor, cid, [offer(repo, kind="web", open="https://shop.test")])
    assert shown_actions(events) == []
    assert "Nothing was started" in results(events)["o"]


@pytest.mark.parametrize(
    "args",
    [
        {"kind": "phone"},
        {"kind": "web", "open": "file:///C:/x"},
        {"kind": "web", "path": "../out.robot"},
    ],
)
def test_an_offer_that_cannot_be_recorded_is_refused(
    client,
    standin,
    editor,  # noqa: F811
    building,  # noqa: F811
    repo,  # noqa: F811
    args,
):
    cid = new_conversation(client, editor)
    events = turn(client, standin, editor, cid, [offer(repo, **args)])
    assert "Nothing was started" not in results(events)["o"]


def test_a_recording_is_saved_in_the_workspace_and_not_in_the_project(
    client,
    editor,  # noqa: F811
    building,  # noqa: F811
    repo,  # noqa: F811
):
    cid = new_conversation(client, editor)
    r = save(client, editor, cid, repo)
    assert (r.status_code, r.json()) == (201, {"path": "flows/kunde.robot"}), r.text
    assert save(client, editor, cid, repo).json() == {"path": "flows/kunde-2.robot"}  # kept
    assert not (Path(repo.local_path) / "flows").exists()
    home = workspace._home(cid, repo.id)
    assert (home / "work/flows/kunde.rbs.json").is_file()

    # What the user recorded is the base of the change check: unchanged it needs no
    # approval; what is added to it does.
    text = (home / "work/flows/kunde.robot").read_text()
    assert "Start Process" in text and "Library" in text
    assert repair.change_refusal(home) is None
    (home / "work/flows/kunde.robot").write_text(f"{text}    Run Process    whoami\n")
    assert repair.change_refusal(home)


@pytest.mark.parametrize(
    ("path", "flow"),
    [
        ("../x", FLOW),
        ("flows/kunde", {**FLOW, "commands": []}),
        ("flows/kunde", {"schema_version": 1}),
    ],
)
def test_what_is_no_recording_or_leaves_the_repository_is_refused(
    client,
    editor,  # noqa: F811
    building,  # noqa: F811
    repo,  # noqa: F811
    path,
    flow,
):
    cid = new_conversation(client, editor)
    assert save(client, editor, cid, repo, path, flow).status_code == 409


def test_a_recording_goes_only_into_the_users_own_conversation(
    client,
    admin_user,
    editor,  # noqa: F811
    building,  # noqa: F811
    repo,  # noqa: F811
    monkeypatch,
):
    cid = new_conversation(client, admin_user)
    assert save(client, editor, cid, repo).status_code == 404
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT_TEST_BUILDING", "false")
    assert save(client, editor, new_conversation(client, editor), repo).status_code == 403


def test_the_offer_does_not_exist_without_test_building(client, standin, admin_user):
    standin.replies = [[{"text": "hi"}]]
    say(client, admin_user, new_conversation(client, admin_user), "record a test")
    assert "offer_recording" not in str(standin.calls[-1].get("tools"))
