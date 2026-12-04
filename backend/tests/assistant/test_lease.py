"""The conversation lease and the stop request (#105): stored in the
conversation's row, with a clock. Driven through the chat's HTTP API with the
stand-in model; the clock is injected."""

import pytest
from sqlalchemy import update

from src.assistant import lease
from src.assistant.models import Conversation
from tests.assistant.conftest import new_conversation, say
from tests.assistant.test_approval import URL, approve, propose
from tests.conftest import auth_header


@pytest.fixture
def clock(monkeypatch) -> list[float]:
    """The lease's clock, set by the test: `clock[0]` is now."""
    now = [1_000_000.0]
    monkeypatch.setattr(lease, "clock", lambda: now[0])
    return now


def post(client, user, cid, content="hi") -> int:
    return client.post(
        f"{URL}/{cid}/messages", json={"content": content}, headers=auth_header(user)
    ).status_code


def test_a_second_request_waits_while_a_turn_runs(client, standin, admin_user, clock):
    cid = new_conversation(client, admin_user)
    seen = {}

    def meanwhile():
        seen["say"] = post(client, admin_user, cid)
        seen["working"] = client.get(f"{URL}/{cid}", headers=auth_header(admin_user)).json()[
            "working"
        ]

    standin.replies = [[meanwhile, {"text": "answer"}], [{"text": "next"}]]
    assert say(client, admin_user, cid, "one")[-1][0] == "done"

    assert seen == {"say": 409, "working": True}
    assert say(client, admin_user, cid, "two")[-1][1]["stopped"] is False  # freed at its end


def test_a_lease_whose_holder_died_frees_itself_after_the_fixed_time(
    client, standin, admin_user, db_session, clock
):
    cid = new_conversation(client, admin_user)
    # A holder that took the lease and died without freeing it.
    db_session.execute(
        update(Conversation)
        .where(Conversation.id == cid)
        .values(lease_holder="dead", lease_renewed_at=clock[0])
    )
    db_session.flush()

    clock[0] += lease.LEASE_SECONDS - 1
    assert post(client, admin_user, cid) == 409
    assert client.get(f"{URL}/{cid}", headers=auth_header(admin_user)).json()["working"] is True

    clock[0] += 2  # not renewed for the fixed time: free, without a restart
    assert client.get(f"{URL}/{cid}", headers=auth_header(admin_user)).json()["working"] is False
    standin.replies = [[{"text": "back"}]]
    assert say(client, admin_user, cid, "anyone?")[-1][0] == "done"


def test_a_holder_whose_lease_ran_out_stops_and_never_runs_beside_the_next(
    client, standin, admin_user, clock
):
    cid = new_conversation(client, admin_user)
    seen = {}

    def stalls_then_another_takes_it():
        clock[0] += lease.LEASE_SECONDS + 1  # no renewal for the fixed time
        seen["other"] = [e for e, _ in say(client, admin_user, cid, "are you there?")]

    standin.replies = [
        [{"text": "Thinking"}, stalls_then_another_takes_it, {"text": " never shown"}],
        [{"text": "Yes."}],
    ]

    events = say(client, admin_user, cid, "one")

    assert seen["other"] == ["delta", "done"]
    # The first holder stops at its next step instead of going on beside it.
    assert [e for e, _ in events] == ["delta", "done"] and events[-1][1]["stopped"] is True
    assert "never shown" not in str(events)


def test_a_turn_renews_its_lease_while_it_runs(client, standin, admin_user, clock):
    cid = new_conversation(client, admin_user)
    seen = {}

    def later():  # each piece within the fixed time of the last, all of them beyond it
        clock[0] += lease.LEASE_SECONDS / 2

    def meanwhile():
        seen["say"] = post(client, admin_user, cid)

    standin.replies = [[{"text": "a"}, later, {"text": "b"}, later, {"text": "c"}, later] * 2]
    standin.replies[0] += [{"text": "d"}, meanwhile, {"text": "e"}]

    events = say(client, admin_user, cid, "a long answer")

    assert seen == {"say": 409}
    assert events[-1][1]["stopped"] is False


def test_stop_reaches_the_turn_through_the_stored_request(
    client, standin, admin_user, db_session, clock
):
    cid = new_conversation(client, admin_user)

    def stop_stored_elsewhere():  # as any process serving the stop request stores it
        db_session.execute(
            update(Conversation).where(Conversation.id == cid).values(stop_requested=True)
        )
        db_session.flush()

    standin.replies = [[{"text": "Hel"}, stop_stored_elsewhere, {"text": "lo"}]]

    events = say(client, admin_user, cid, "Hi")

    assert events[-1][1]["stopped"] is True
    assert "lo" not in [d.get("text") for _, d in events]
    # A stop belongs to the turn it stopped: the next one runs.
    standin.replies = [[{"text": "again"}]]
    assert say(client, admin_user, cid, "Hi")[-1][1]["stopped"] is False


@pytest.fixture
def repo(db_session, admin_user):
    from src.repos.models import Repository

    r = Repository(name="orders", repo_type="local", local_path="/tmp/o", created_by=admin_user.id)
    db_session.add(r)
    db_session.flush()
    return r


def test_an_approval_without_the_digests_shown_is_refused(client, standin, runner_user, repo, held):
    cid, pending = propose(client, standin, runner_user, repo)
    h = auth_header(runner_user)

    for body in (None, {}, {"locale": "en"}):
        r = client.post(f"{URL}/{cid}/actions/{pending['id']}/approve", json=body, headers=h)
        assert r.status_code == 422, r.text
    r = client.post(f"{URL}/{cid}/plans/{pending['id']}/approve", json={}, headers=h)
    assert r.status_code == 422, r.text

    standin.replies = [[{"text": "Started."}]]
    digests = {str(pending["id"]): pending["digest"]}
    assert approve(client, runner_user, cid, pending["id"], digests=digests)[0] == 200
