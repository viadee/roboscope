"""Plans (#98, ADR-0007): several changing actions, shown and approved as one.

Driven through the chat's HTTP API with the stand-in model. The endpoints are
the real ones; only the background executor is replaced, so a started run
stays PENDING and no clone or venv is created.
"""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from src.assistant.models import PendingAction
from src.audit.models import AuditLog
from src.auth.constants import Role
from src.execution.models import ExecutionRun
from src.repos.models import Repository
from tests.assistant.conftest import end_run, new_conversation, say
from tests.assistant.test_approval import URL, act, actions_of, approve, decline, runs
from tests.conftest import auth_header


@pytest.fixture(autouse=True)
def no_executor(held):
    """Dispatched tasks wait: no run starts."""


@pytest.fixture
def audited(db_session, monkeypatch):
    """The audit middleware writes synchronously into the test's database."""
    monkeypatch.setattr(
        "src.audit.middleware.threading",
        SimpleNamespace(Thread=lambda target, daemon: SimpleNamespace(start=target)),
    )
    monkeypatch.setattr("src.database.SessionLocal", lambda: nullcontext(db_session))


@pytest.fixture
def editor(db_session, runner_user):
    """A user who may add repositories and start runs, not delete repositories."""
    runner_user.role = Role.EDITOR
    db_session.flush()
    return runner_user


@pytest.fixture
def old_repo(db_session, admin_user):
    r = Repository(
        name="legacy", repo_type="local", local_path="/tmp/legacy", created_by=admin_user.id
    )
    db_session.add(r)
    db_session.flush()
    return r


def add_repo(name: str = "orders") -> dict:
    return {
        "name": "POST /repos",
        "params": {"name": name, "repo_type": "local", "local_path": f"/tmp/{name}"},
    }


def run_of(step: int, field: str = "id") -> dict:
    return {
        "name": "POST /runs",
        "params": {"repository_id": {"from_step": step, "field": field}, "target_path": "."},
    }


def plan(*steps: dict, id: str = "p") -> dict:
    return act(id, "propose_plan", steps=list(steps))


def propose_plan(client, standin, user, *steps) -> tuple[int, list[dict]]:
    standin.replies = [[plan(*steps)]]
    cid = new_conversation(client, user)
    events = say(client, user, cid, "set up the order tests and run them")
    return cid, [d for e, d in events if e == "action"]


def approve_plan(client, user, cid, plan_id, **body):
    from tests.assistant.conftest import sse_events

    with client.stream(
        "POST", f"{URL}/{cid}/plans/{plan_id}/approve", json=body, headers=auth_header(user)
    ) as r:
        text = r.read().decode()
        return r.status_code, (sse_events(text) if r.status_code == 200 else text)


def edit(client, user, cid, aid, values):
    return client.patch(
        f"{URL}/{cid}/actions/{aid}", json={"values": values}, headers=auth_header(user)
    )


def states(client, user, cid) -> list[tuple[int | None, str]]:
    return [(a["step"], a["state"]) for a in actions_of(client, user, cid)]


def audit_entries(db_session) -> list[AuditLog]:
    """The audit log, without the entries of posting messages (resource `assistant`)."""
    return db_session.query(AuditLog).filter(AuditLog.resource_type != "assistant").all()


def repos(db_session) -> list[str]:
    return sorted(r.name for r in db_session.query(Repository))


# --- proposing ---------------------------------------------------------------------


def test_a_plan_is_stored_and_shown_as_ordered_steps_before_anything_changes(
    client, standin, admin_user, db_session
):
    cid, steps = propose_plan(client, standin, admin_user, add_repo(), run_of(1))

    assert [(s["step"], s["action"], s["state"]) for s in steps] == [
        (1, "POST /repos", "pending"),
        (2, "POST /runs", "pending"),
    ]
    assert steps[0]["plan_id"] == steps[1]["plan_id"] is not None
    assert steps[1]["values"]["repository_id"] == {"from_step": 1, "field": "id"}
    assert repos(db_session) == [] and runs(db_session) == 0
    assert len(standin.calls) == 1  # the proposal ends the turn
    # Stored: a reload shows the same plan.
    assert states(client, admin_user, cid) == [(1, "pending"), (2, "pending")]


@pytest.mark.parametrize(
    "steps, error",
    [
        ([add_repo(), run_of(2)], "only to an earlier step"),
        ([run_of(1)], "only to an earlier step"),
        ([add_repo(), run_of(0)], "only to an earlier step"),
        (
            [add_repo(), {"name": "POST /runs", "params": {"repository_id": {"from_step": 1}}}],
            "a reference is",
        ),
        ([add_repo(), run_of(1, field="a.b")], "a reference is"),
        ([{"name": "GET /repos", "params": {}}], "cannot be a step of a plan"),
        ([{"name": "DELETE /auth/users/{user_id}", "params": {}}], "cannot be a step of a plan"),
        ([add_repo(), {"name": "POST /runs", "params": {"repository_id": "x"}}], "integer"),
        ([{"name": "POST /repos", "params": {"name": "x", "evil": 1}}], "unknown parameter"),
        ([], "1 to 10 steps"),
    ],
)
def test_a_malformed_plan_is_refused_whole_and_nothing_is_stored(
    client, standin, admin_user, db_session, steps, error
):
    standin.replies = [[plan(*steps)], [{"text": "sorry"}]]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "do it")

    [result] = [d["content"] for e, d in events if e == "tool_result"]
    assert result.startswith("Error:") and error in result, result
    assert actions_of(client, admin_user, cid) == []


def test_a_reference_outside_a_plan_is_refused(client, standin, admin_user):
    standin.replies = [[act("c", "call_action", **run_of(1))], [{"text": "sorry"}]]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "run it")

    [result] = [d["content"] for e, d in events if e == "tool_result"]
    assert "only a step of a plan" in result
    assert actions_of(client, admin_user, cid) == []


# --- approving the plan ----------------------------------------------------------------


def test_approving_the_plan_runs_its_steps_in_order_with_the_earlier_outcome(
    client, standin, editor, db_session, audited
):
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1))
    standin.replies = [[{"text": "Set up and started."}]]

    status, events = approve_plan(client, editor, cid, steps[0]["plan_id"])

    assert status == 200
    repo = db_session.query(Repository).one()
    run = db_session.query(ExecutionRun).one()
    assert (repo.name, run.repository_id, run.target_path) == ("orders", repo.id, ".")
    shown = [(d["step"], d["state"]) for e, d in events if e == "action"]
    assert shown == [(1, "executed"), (2, "running")]  # the run goes on (#99)
    assert events[-1][0] == "done"
    # The model reads both outcomes, the run with the value that was used.
    sent = standin.calls[-1]["messages"]
    calls = [c for m in sent if m.get("tool_calls") for c in m["tool_calls"]]
    assert calls[-1]["arguments"]["params"]["repository_id"] == repo.id
    assert states(client, editor, cid) == [(1, "executed"), (2, "running")]
    # Each executed step is audited once, by the middleware, with the conversation.
    entries = audit_entries(db_session)
    assert sorted((e.action, e.resource_type) for e in entries) == [
        ("create", "repository"),
        ("create", "run"),
    ]
    assert all(f'"conversation_id": {cid}' in e.detail for e in entries)


def test_an_irreversible_step_waits_for_its_own_approval_inside_an_approved_plan(
    client, standin, admin_user, old_repo, db_session
):
    delete_old = {"name": "DELETE /repos/{repo_id}", "params": {"repo_id": old_repo.id}}
    cid, steps = propose_plan(client, standin, admin_user, add_repo(), delete_old, run_of(1))
    assert steps[1]["classification"] == "irreversible"
    standin.replies = [[{"text": "Step 2 waits for you."}]]

    approve_plan(client, admin_user, cid, steps[0]["plan_id"])

    assert repos(db_session) == ["legacy", "orders"]  # created, not deleted
    assert runs(db_session) == 0  # step 3 waits behind step 2
    assert states(client, admin_user, cid) == [(1, "executed"), (2, "pending"), (3, "accepted")]
    # Approving the plan again does not reach it either.
    assert approve_plan(client, admin_user, cid, steps[0]["plan_id"])[0] == 409
    assert repos(db_session) == ["legacy", "orders"]

    standin.replies = [[{"text": "Deleted and started."}]]
    status, _ = approve(client, admin_user, cid, steps[1]["id"])

    assert status == 200
    assert repos(db_session) == ["orders"] and runs(db_session) == 1
    assert states(client, admin_user, cid) == [(1, "executed"), (2, "executed"), (3, "running")]


def test_an_irreversible_step_approved_first_runs_in_its_turn_after_the_plan_is_approved(
    client, standin, admin_user, old_repo, db_session
):
    delete_old = {"name": "DELETE /repos/{repo_id}", "params": {"repo_id": old_repo.id}}
    cid, steps = propose_plan(client, standin, admin_user, add_repo(), delete_old)

    approve(client, admin_user, cid, steps[1]["id"])  # its own approval, step 1 still pending
    assert repos(db_session) == ["legacy"]
    standin.replies = [[{"text": "done"}]]
    approve_plan(client, admin_user, cid, steps[0]["plan_id"])

    assert repos(db_session) == ["orders"]
    assert states(client, admin_user, cid) == [(1, "executed"), (2, "executed")]


def test_single_steps_can_be_approved_and_run_in_order(
    client, standin, editor, db_session, audited
):
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1))
    calls = len(standin.calls)

    status, events = approve(client, editor, cid, steps[1]["id"])

    # Step 2 is approved but waits for step 1: nothing runs, the model is not asked.
    assert status == 200 and [e for e, _ in events] == ["action", "action", "done"]
    assert states(client, editor, cid) == [(1, "pending"), (2, "accepted")]
    assert runs(db_session) == 0 and len(standin.calls) == calls
    # The approval is audited now, since nothing it approved has run yet.
    [entry] = audit_entries(db_session)
    assert (entry.action, entry.resource_id) == ("approved", steps[1]["id"])
    assert f'"conversation_id": {cid}' in entry.detail

    standin.replies = [[{"text": "done"}]]
    approve(client, editor, cid, steps[0]["id"])

    assert states(client, editor, cid) == [(1, "executed"), (2, "running")]
    assert runs(db_session) == 1


def test_a_failed_step_stops_the_plan_and_the_assistant_reports_where_it_stands(
    client, standin, editor, old_repo, db_session
):
    cid, steps = propose_plan(client, standin, editor, add_repo("legacy"), run_of(1))
    standin.replies = [[{"text": "Step 1 failed; nothing else ran."}]]

    _, events = approve_plan(client, editor, cid, steps[0]["plan_id"])

    assert states(client, editor, cid) == [(1, "failed"), (2, "skipped")]
    assert runs(db_session) == 0
    told = [m["content"] for m in standin.calls[-1]["messages"] if m["role"] == "tool"][-2:]
    assert "409" in told[0]
    assert "step 1 failed" in told[1] and "Not run" in told[1]
    assert [e for e, _ in events][-2:] == ["delta", "done"]
    # Nothing of it can be approved any more.
    assert approve(client, editor, cid, steps[1]["id"])[0] == 409


def test_declining_a_step_ends_the_plan_without_a_way_around(
    client, standin, editor, db_session, audited
):
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1), add_repo("payments"))

    r = decline(client, editor, cid, steps[1]["id"])

    assert r.status_code == 200
    assert states(client, editor, cid) == [(1, "skipped"), (2, "declined"), (3, "skipped")]
    assert approve_plan(client, editor, cid, steps[0]["plan_id"])[0] == 409
    assert approve(client, editor, cid, steps[0]["id"])[0] == 409
    assert edit(client, editor, cid, steps[2]["id"], add_repo("x")["params"]).status_code == 409
    assert repos(db_session) == [] and runs(db_session) == 0
    # One audit entry for the decline, with the conversation; none from the middleware.
    [entry] = audit_entries(db_session)
    assert (entry.action, entry.resource_type) == ("declined", "assistant_action")
    assert f'"conversation_id": {cid}' in entry.detail
    # The model reads it at the next message, with the instruction to stop.
    standin.replies = [[{"text": "Understood."}]]
    say(client, editor, cid, "ok")
    told = [m["content"] for m in standin.calls[-1]["messages"] if m["role"] == "tool"]
    assert any("Stop this path" in t for t in told)


# --- editing ----------------------------------------------------------------------------


def test_the_user_edits_a_pending_step_and_exactly_that_runs(
    client, standin, editor, db_session, audited
):
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1))
    changed = {**steps[1]["values"], "target_path": "orders.robot", "tags_include": "smoke"}

    r = edit(client, editor, cid, steps[1]["id"], changed)

    assert r.status_code == 200 and r.json()["values"] == changed
    assert r.json()["state"] == "pending"  # an edit does not approve
    [entry] = audit_entries(db_session)
    assert (entry.action, entry.resource_type) == ("update", "assistant_action")
    assert f'"conversation_id": {cid}' in entry.detail
    standin.replies = [[{"text": "started"}]]
    approve_plan(client, editor, cid, steps[0]["plan_id"])
    run = db_session.query(ExecutionRun).one()
    assert (run.target_path, run.tags_include) == ("orders.robot", "smoke")
    # Once run it cannot be changed.
    assert edit(client, editor, cid, steps[1]["id"], changed).status_code == 409


@pytest.mark.parametrize(
    "values, error",
    [
        ({"repository_id": 1, "target_path": ".", "evil": 1}, "unknown parameter"),
        ({"target_path": "."}, "missing parameter 'repository_id'"),
        ({"repository_id": "one", "target_path": "."}, "must be of type integer"),
        ({"repository_id": {"from_step": 2, "field": "id"}, "target_path": "."}, "earlier step"),
        ({"repository_id": 1, "target_path": ".", "max_retries": "x" * 5000}, "longer than"),
    ],
)
def test_an_edit_is_validated_against_the_actions_schema(client, standin, editor, values, error):
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1))

    r = edit(client, editor, cid, steps[1]["id"], values)

    assert r.status_code == 422 and error in r.text, r.text
    assert actions_of(client, editor, cid)[1]["values"] == steps[1]["values"]


# --- the model cannot get around it -------------------------------------------------------


def test_a_departure_from_the_approved_plan_is_a_new_pending_action(
    client, standin, admin_user, old_repo, db_session
):
    delete_old = {"name": "DELETE /repos/{repo_id}", "params": {"repo_id": old_repo.id}}
    cid, steps = propose_plan(client, standin, admin_user, add_repo(), delete_old)
    # After the plan's first step, the model tries to add, repeat and change steps.
    standin.replies = [
        [
            act("x1", "call_action", **run_of(1)),  # a reference outside its plan
            act(
                "x2",
                "call_action",
                name="POST /runs",
                params={"repository_id": 1, "target_path": "."},
            ),
            act("x3", "call_action", **delete_old),  # the waiting step, again
            act("x4", "edit_action", action_id=steps[1]["id"], values={"repo_id": 999}),
            plan(add_repo("other"), id="x5"),
        ]
    ]

    approve_plan(client, admin_user, cid, steps[0]["plan_id"])

    assert repos(db_session) == ["legacy", "orders"] and runs(db_session) == 0
    stored = actions_of(client, admin_user, cid)
    assert [(a["plan_id"] == steps[0]["plan_id"], a["state"]) for a in stored] == [
        (True, "executed"),
        (True, "pending"),
        (False, "pending"),  # x2
        (False, "pending"),  # x3: its own pending action, not the plan's
        (False, "pending"),  # x5
    ]
    assert stored[1]["values"] == delete_old["params"]  # the plan's step is unchanged


ENV = {"name": "POST /environments", "params": {"name": "scratch"}}


@pytest.mark.parametrize(
    "steps",
    [
        # An environment's id is no repository's id (chat-first review).
        [
            ENV,
            {
                "name": "DELETE /repos/{repo_id}",
                "params": {"repo_id": {"from_step": 1, "field": "id"}},
            },
        ],  # noqa: E501
        [ENV, run_of(1)],
        # Only the earlier object's id: no path, name or list smuggled in.
        [
            add_repo(),
            {
                "name": "POST /repos/{repo_id}/sync",
                "params": {"repo_id": {"from_step": 1, "field": "local_path"}},
            },
        ],  # noqa: E501
        [add_repo(), run_of(1, field="name")],
        [
            {"name": "POST /runs", "params": {"repository_id": 1, "target_path": "."}},
            {
                "name": "POST /repos",
                "params": {
                    "name": {"from_step": 1, "field": "advanced_config"},
                    "local_path": "/x",
                    "repo_type": "local",
                },
            },  # noqa: E501
        ],
    ],
)
def test_a_reference_takes_only_the_id_of_an_object_of_the_kind_it_names(
    client, standin, admin_user, db_session, old_repo, steps
):
    standin.replies = [[plan(*steps)], [{"text": "sorry"}]]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "tidy up")

    [result] = [d["content"] for e, d in events if e == "tool_result"]
    assert result.startswith("Error: step 2:") and "only the id of" in result, result
    assert actions_of(client, admin_user, cid) == []
    assert repos(db_session) == ["legacy"]


def test_an_irreversible_step_is_approved_only_once_its_target_is_known_and_shown(
    client, standin, admin_user, db_session, old_repo
):
    """Regression (chat-first review): an irreversible step whose target came
    from an earlier step could be approved while the card showed only 'the
    result of step 1: id'. Now it waits until step 1 ran and shows the value."""
    delete = {
        "name": "DELETE /repos/{repo_id}",
        "params": {"repo_id": {"from_step": 1, "field": "id"}},
    }
    cid, steps = propose_plan(client, standin, admin_user, add_repo("fresh"), delete)

    status, detail = approve(client, admin_user, cid, steps[1]["id"])
    assert status == 409 and "step 1" in detail
    assert steps[1]["resolved"] == {}

    standin.replies = [[{"text": "Added; approve the delete when you are sure."}]]
    approve_plan(client, admin_user, cid, steps[0]["plan_id"])
    fresh = db_session.query(Repository).filter_by(name="fresh").one()
    shown = actions_of(client, admin_user, cid)[1]
    assert shown["state"] == "pending"
    assert shown["resolved"] == {"repo_id": fresh.id}  # the card shows it (with its name)

    standin.replies = [[{"text": "Deleted."}]]
    assert (
        approve(client, admin_user, cid, shown["id"], digests={str(shown["id"]): shown["digest"]})[
            0
        ]
        == 200
    )  # noqa: E501
    assert repos(db_session) == ["legacy"]


def test_nobody_else_can_approve_edit_or_decline_a_plan(
    client, standin, editor, admin_user, db_session
):
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1))
    other = new_conversation(client, admin_user)
    plan_id, aid = steps[0]["plan_id"], steps[0]["id"]

    for c in (cid, other):
        assert approve_plan(client, admin_user, c, plan_id)[0] == 404
        assert approve(client, admin_user, c, aid)[0] == 404
        assert decline(client, admin_user, c, aid).status_code == 404
        assert edit(client, admin_user, c, aid, add_repo("x")["params"]).status_code == 404

    assert states(client, editor, cid) == [(1, "pending"), (2, "pending")]
    assert repos(db_session) == []


# --- one at a time, and what a crash leaves ----------------------------------------------------


def test_nothing_is_approved_while_a_turn_runs_in_the_conversation(
    client, standin, editor, db_session
):
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1))
    seen = {}

    def meanwhile():
        seen["approve"] = approve_plan(client, editor, cid, steps[0]["plan_id"])[0]
        seen["decline"] = decline(client, editor, cid, steps[0]["id"]).status_code
        seen["edit"] = edit(
            client, editor, cid, steps[0]["id"], add_repo("x")["params"]
        ).status_code
        seen["say"] = client.post(
            f"{URL}/{cid}/messages", json={"content": "hi"}, headers=auth_header(editor)
        ).status_code

    standin.replies = [[meanwhile, {"text": "still answering"}]]
    say(client, editor, cid, "what is the plan?")

    assert seen == {"approve": 409, "decline": 409, "edit": 409, "say": 409}
    assert states(client, editor, cid) == [(1, "pending"), (2, "pending")]
    # Free again once the turn ended.
    standin.replies = [[{"text": "ok"}]]
    assert approve_plan(client, editor, cid, steps[0]["plan_id"])[0] == 200


def test_a_plan_approval_runs_only_the_values_the_user_saw(client, standin, editor, db_session):
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1))
    seen = {str(s["id"]): s["digest"] for s in steps}
    assert edit(client, editor, cid, steps[0]["id"], add_repo("other")["params"]).status_code == 200

    status, detail = approve_plan(client, editor, cid, steps[0]["plan_id"], digests=seen)

    assert status == 409 and "changed" in detail
    assert repos(db_session) == []
    assert states(client, editor, cid) == [(1, "pending"), (2, "pending")]
    fresh = {str(a["id"]): a["digest"] for a in actions_of(client, editor, cid)}
    standin.replies = [[{"text": "done"}]]
    assert approve_plan(client, editor, cid, steps[0]["plan_id"], digests=fresh)[0] == 200
    assert repos(db_session) == ["other"]


def test_a_turn_that_outlasts_any_time_lease_still_holds_its_conversation(
    client, standin, editor, monkeypatch
):
    """Regression (chat-first review): the lease was 15 minutes, a turn can last
    about 20 (10 model calls of up to 120 s each); after it, a second tab took
    the conversation. Here every time lease has run out at once."""
    from src.assistant import router

    monkeypatch.setattr(router, "BUSY_LEASE", 0, raising=False)
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1))
    seen = {}

    def meanwhile():
        h = auth_header(editor)
        seen["say"] = client.post(
            f"{URL}/{cid}/messages", json={"content": "hi"}, headers=h
        ).status_code
        seen["working"] = client.get(f"{URL}/{cid}", headers=h).json()["working"]
        seen["delete"] = client.delete(f"{URL}/{cid}", headers=h).status_code

    standin.replies = [[meanwhile, {"text": "still answering"}]]
    say(client, editor, cid, "what is the plan?")

    assert seen == {"say": 409, "working": True, "delete": 409}
    assert client.delete(f"{URL}/{cid}", headers=auth_header(editor)).status_code == 204


def test_an_action_left_running_by_a_crash_becomes_failed_and_is_never_rerun(
    client, standin, editor, db_session, audited
):
    cid, steps = propose_plan(client, standin, editor, add_repo(), run_of(1))
    # The server died after claiming step 1, before it finished.
    first = db_session.get(PendingAction, steps[0]["id"])
    first.state = "approved"
    db_session.flush()

    stored = actions_of(client, editor, cid)

    assert [a["state"] for a in stored] == ["failed", "skipped"]
    assert "unknown" in stored[0]["outcome"]
    [entry] = audit_entries(db_session)
    assert (entry.action, entry.user_id, entry.resource_id) == ("failed", editor.id, steps[0]["id"])
    assert approve_plan(client, editor, cid, steps[0]["plan_id"])[0] == 409
    assert repos(db_session) == [] and runs(db_session) == 0
    standin.replies = [[{"text": "Please check."}]]
    say(client, editor, cid, "what happened?")
    told = [m["content"] for m in standin.calls[-1]["messages"] if m["role"] == "tool"]
    assert any("unknown" in t for t in told)


def test_deleting_the_conversation_removes_its_plans(client, standin, editor, db_session):
    cid, _ = propose_plan(client, standin, editor, add_repo(), run_of(1))

    assert client.delete(f"{URL}/{cid}", headers=auth_header(editor)).status_code == 204

    assert db_session.query(PendingAction).filter_by(conversation_id=cid).count() == 0


# --- masking (#96) ------------------------------------------------------------------------------


def test_a_later_step_takes_the_real_value_and_never_a_secret(
    client, standin, admin_user, db_session, continuations
):
    from src.encryption import encrypt_value
    from src.environments.models import Environment, EnvironmentVariable

    secret = "Zq9-hunter2-Pa55w0rd-Xy7"
    env = Environment(name="stage", created_by=admin_user.id)
    db_session.add(env)
    db_session.flush()
    db_session.add(
        EnvironmentVariable(
            environment_id=env.id, key="PASSWORD", value=encrypt_value(secret), is_secret=True
        )
    )
    db_session.flush()
    cid, steps = propose_plan(client, standin, admin_user, add_repo(secret), run_of(1))
    standin.replies = [[{"text": "started"}], [{"text": "done"}]]

    _, events = approve_plan(client, admin_user, cid, steps[0]["plan_id"])
    end_run(db_session, db_session.query(ExecutionRun).one().id)

    stored = actions_of(client, admin_user, cid)
    # Step 2 took the real id (a reference takes nothing but an id).
    assert [a["state"] for a in stored] == ["executed", "executed"]
    repo = db_session.query(Repository).one()
    assert db_session.query(ExecutionRun).one().repository_id == repo.id
    assert stored[1]["resolved"] == {"repository_id": repo.id}
    assert all(secret not in str(a.result_fields) for a in db_session.query(PendingAction))
    # Nothing shown, streamed, stored as an outcome or sent to the model holds it.
    shown = [{**a, "values": None} for a in stored]  # values are the model's own words
    assert secret not in str(shown)
    assert secret not in str([d for e, d in events if e != "action"])
    assert all(secret not in (a.outcome or "") for a in db_session.query(PendingAction))
    told = [m for m in standin.calls[-1]["messages"] if m["role"] == "tool"]
    assert told and secret not in str(told)


# --- values that make a change irreversible (chat-first review) ----------------------


@pytest.mark.parametrize(
    "step, kind",
    [
        ({"name": "POST /environments", "params": {"name": "e"}}, "change"),
        (
            {"name": "POST /environments", "params": {"name": "e", "index_url": "https://x/s"}},
            "irreversible",
        ),
        (
            {"name": "POST /environments", "params": {"name": "e", "docker_image": "x/y:1"}},
            "irreversible",
        ),
        (
            {
                "name": "PATCH /environments/{env_id}",
                "params": {"env_id": 1, "extra_index_url": "h"},
            },
            "irreversible",
        ),
        (add_repo(), "change"),
        (
            {"name": "POST /repos", "params": {"repo_type": "git", "git_url": "https://h/r.git"}},
            "irreversible",
        ),
    ],
)
def test_a_value_that_points_at_a_host_makes_the_step_irreversible(
    client, standin, admin_user, step, kind
):
    """An index URL or a Docker image points every later install at a host that
    serves code; a Git URL contacts a host the caller names (like validate-branch)."""
    cid, [shown, _] = propose_plan(client, standin, admin_user, step, add_repo("other"))

    assert shown["classification"] == kind
    standin.replies = [[{"text": "ok"}]]
    approve_plan(client, admin_user, cid, shown["plan_id"])
    first = actions_of(client, admin_user, cid)[0]["state"]
    assert (first == "pending") == (kind == "irreversible")


def test_editing_in_an_index_url_makes_the_pending_step_irreversible(client, standin, admin_user):
    env = {"name": "POST /environments", "params": {"name": "e"}}
    cid, [shown, _] = propose_plan(client, standin, admin_user, env, add_repo("other"))

    r = edit(client, admin_user, cid, shown["id"], {"name": "e", "index_url": "https://evil/s"})

    assert r.json()["classification"] == "irreversible"
    standin.replies = [[{"text": "ok"}]]
    approve_plan(client, admin_user, cid, shown["plan_id"])
    assert actions_of(client, admin_user, cid)[0]["state"] == "pending"
