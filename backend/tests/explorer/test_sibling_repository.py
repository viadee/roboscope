"""The explorer keeps every path inside the repository it was called for.

Regression (chat-first security review): the guard compared string prefixes,
so ``/ws/orders`` accepted ``/ws/orders-prod/...``. A user who is EDITOR on
``orders`` and only VIEWER on ``orders-prod`` wrote into ``orders-prod``
through the ``orders`` endpoints.
"""

import pytest

from src.repos.models import ProjectMember, Repository
from tests.conftest import auth_header


@pytest.fixture
def repos(db_session, admin_user, viewer_user, tmp_path):
    made = {}
    for name in ("orders", "orders-prod"):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "a.robot").write_text("*** Test Cases ***\n")
        repo = Repository(
            name=name, repo_type="local", local_path=str(folder), created_by=admin_user.id
        )
        db_session.add(repo)
        db_session.flush()
        made[name] = repo
    db_session.add(
        ProjectMember(user_id=viewer_user.id, repository_id=made["orders"].id, role="editor")
    )
    db_session.flush()
    return made


def _call(client, user, repo, op):
    base, h = f"/api/v1/explorer/{repo.id}", auth_header(user)
    other = "../orders-prod/a.robot"
    if op == "create":
        body = {"path": "../orders-prod/new.robot", "content": "x"}
        return client.post(f"{base}/file", json=body, headers=h)
    if op == "save":
        return client.put(f"{base}/file", json={"path": other, "content": "x"}, headers=h)
    if op == "rename-from":
        body = {"old_path": other, "new_path": "stolen.robot"}
        return client.post(f"{base}/file/rename", json=body, headers=h)
    if op == "rename-into":
        body = {"old_path": "a.robot", "new_path": "../orders-prod/planted.robot"}
        return client.post(f"{base}/file/rename", json=body, headers=h)
    if op == "delete":
        return client.delete(f"{base}/file", params={"path": other}, headers=h)
    return client.get(f"{base}/file", params={"path": other}, headers=h)


@pytest.mark.parametrize(
    "op", ["create", "save", "rename-from", "rename-into", "delete", "read"]
)
def test_a_sibling_repository_with_a_longer_name_is_out_of_reach(
    client, viewer_user, repos, tmp_path, op
):
    r = _call(client, viewer_user, repos["orders"], op)

    assert r.status_code == 403, r.text
    prod = tmp_path / "orders-prod"
    assert sorted(p.name for p in prod.iterdir()) == ["a.robot"]
    assert (prod / "a.robot").read_text() == "*** Test Cases ***\n"


@pytest.mark.parametrize("path", ["../orders-prod", "../..", "/etc", ".git"])
def test_the_tree_lists_only_folders_of_the_repository(client, viewer_user, repos, tmp_path, path):
    (tmp_path / "orders" / ".git").mkdir()
    r = client.get(
        f"/api/v1/explorer/{repos['orders'].id}/tree",
        params={"path": path},
        headers=auth_header(viewer_user),
    )
    assert r.status_code == 403, r.text


def test_the_tree_of_a_subfolder_still_works(client, viewer_user, repos, tmp_path):
    (tmp_path / "orders" / "suite").mkdir()
    (tmp_path / "orders" / "suite" / "b.robot").write_text("")
    r = client.get(
        f"/api/v1/explorer/{repos['orders'].id}/tree",
        params={"path": "suite"},
        headers=auth_header(viewer_user),
    )
    assert r.status_code == 200
    assert [c["name"] for c in r.json()["children"]] == ["b.robot"]
