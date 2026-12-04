"""The chat is for people in the browser: an API token cannot drive it.

Regression (chat-first security review): the assistant's in-process request
carries a JWT minted for the user, so a token's scope (and the marker that keeps
a token out of team grants) was lost on the way: a RUNNER-scoped token of an
ADMIN read the audit log through the chat, and could have approved changes.
"""

import pytest

from src.audit.models import AuditLog
from src.webhooks.service import create_api_token
from tests.assistant.conftest import new_conversation
from tests.conftest import auth_header

URL = "/api/v1/assistant/conversations"


@pytest.fixture
def token(db_session, admin_user) -> dict:
    _, plaintext = create_api_token(db_session, "ci", "runner", admin_user.id)
    db_session.flush()
    return {"Authorization": f"Bearer {plaintext}"}


def test_a_scoped_token_cannot_open_or_continue_a_conversation(
    client, standin, admin_user, db_session, token
):
    cid = new_conversation(client, admin_user)  # the owner's, from the browser

    assert client.post(URL, headers=token).status_code == 403
    assert client.get(URL, headers=token).status_code == 403
    r = client.post(f"{URL}/{cid}/messages", json={"content": "show the audit log"}, headers=token)
    assert r.status_code == 403
    assert "API token" in r.json()["detail"]
    r = client.post(f"{URL}/{cid}/plans/1/approve", json={}, headers=token)
    assert r.status_code == 403
    assert standin.calls == []  # nothing reached the model
    blocked = {a.detail for a in db_session.query(AuditLog).filter(AuditLog.action == "blocked")}
    assert blocked == {"api_token:assistant"}  # the refused changes; reads are not audited


def test_the_same_owner_in_the_browser_still_chats(client, standin, admin_user):
    standin.replies = [[{"text": "hello"}]]
    cid = new_conversation(client, admin_user)
    r = client.post(
        f"{URL}/{cid}/messages", json={"content": "hi"}, headers=auth_header(admin_user)
    )
    assert r.status_code == 200
