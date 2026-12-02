"""The assistant reads the target map at once and proposes a new one (#111)."""

from roboscope import targets

from src.repos.models import Repository
from tests.assistant.conftest import new_conversation, say
from tests.assistant.test_approval import act, approve


def test_the_assistant_reads_the_map_and_its_replacement_waits_for_approval(
    client, standin, admin_user, db_session, tmp_path
):
    (tmp_path / "targets.toml").write_text('[shop]\naddresses = ["shop.test.local"]\n')
    repo = Repository(
        name="mapped", repo_type="local", local_path=str(tmp_path), created_by=admin_user.id
    )
    db_session.add(repo)
    db_session.flush()
    new = {"shop": {"addresses": ["shop.test.local", "api.test.local:8443"]}}
    standin.replies = [
        [
            act(
                "r", "call_action", name="GET /repos/{repo_id}/targets", params={"repo_id": repo.id}
            ),
            act(
                "c",
                "call_action",
                name="PUT /repos/{repo_id}/targets",
                params={"repo_id": repo.id, "targets": new},
            ),
        ],
        [{"text": "Approve the new map to allow the API."}],
    ]
    cid = new_conversation(client, admin_user)

    events = say(client, admin_user, cid, "allow the shop's API")

    read = {d["id"]: d["content"] for e, d in events if e == "tool_result"}["r"]
    assert "shop.test.local" in read
    [pending] = [d for e, d in events if e == "action"]
    assert pending["state"] == "pending" and pending["classification"] == "irreversible"
    assert targets.load(tmp_path) == {"shop": {"addresses": ["shop.test.local"]}}

    standin.replies = [[{"text": "Done."}]]
    status, _ = approve(client, admin_user, cid, pending["id"])

    assert status == 200
    assert targets.load(tmp_path) == new
