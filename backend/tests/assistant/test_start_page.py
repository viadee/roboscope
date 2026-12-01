"""What the start page needs from the chat: rename, delete, and the language of the answer."""

from tests.assistant.conftest import new_conversation, say
from tests.conftest import auth_header


def _url(cid: int) -> str:
    return f"/api/v1/assistant/conversations/{cid}"


def test_the_owner_renames_a_conversation(client, admin_user, standin):
    cid = new_conversation(client, admin_user)
    h = auth_header(admin_user)

    r = client.patch(_url(cid), json={"title": "Order process"}, headers=h)

    assert r.status_code == 200
    assert r.json()["title"] == "Order process"
    assert client.get(_url(cid), headers=h).json()["title"] == "Order process"
    assert [
        c["title"] for c in client.get("/api/v1/assistant/conversations", headers=h).json()
    ] == ["Order process"]


def test_a_rename_to_blank_is_refused(client, admin_user, standin):
    cid = new_conversation(client, admin_user)

    r = client.patch(_url(cid), json={"title": "   "}, headers=auth_header(admin_user))

    assert r.status_code == 422


def test_the_owner_deletes_a_conversation_with_its_messages(client, admin_user, standin):
    standin.replies = [[{"text": "ok"}]]
    cid = new_conversation(client, admin_user)
    say(client, admin_user, cid, "Hi")
    h = auth_header(admin_user)

    r = client.delete(_url(cid), headers=h)

    assert r.status_code == 204
    assert client.get(_url(cid), headers=h).status_code == 404
    assert client.get("/api/v1/assistant/conversations", headers=h).json() == []


def test_another_user_can_neither_rename_nor_delete(client, admin_user, viewer_user, standin):
    cid = new_conversation(client, viewer_user)
    h = auth_header(admin_user)  # not even an administrator

    assert client.patch(_url(cid), json={"title": "x"}, headers=h).status_code == 404
    assert client.delete(_url(cid), headers=h).status_code == 404
    assert client.get(_url(cid), headers=auth_header(viewer_user)).json()["title"] == ""


def test_the_assistant_is_told_the_interface_language(client, admin_user, standin):
    standin.replies = [[{"text": "Hallo"}]]
    cid = new_conversation(client, admin_user)

    with client.stream(
        "POST",
        f"{_url(cid)}/messages",
        json={"content": "Hi", "locale": "de"},
        headers=auth_header(admin_user),
    ) as r:
        assert r.status_code == 200
        r.read()

    assert "German" in standin.calls[0]["system"]


def test_without_a_known_locale_the_system_prompt_names_no_language(client, admin_user, standin):
    standin.replies = [[{"text": "ok"}], [{"text": "ok"}]]
    cid = new_conversation(client, admin_user)
    h = auth_header(admin_user)

    say(client, admin_user, cid, "Hi")
    with client.stream(
        "POST", f"{_url(cid)}/messages", json={"content": "Hi", "locale": "xx"}, headers=h
    ) as r:
        r.read()

    assert all("Answer in" not in c["system"] for c in standin.calls)
