"""Writing a repository's files needs the EDITOR role on that repository, like
every other write of a repository (commit, checkout, heal-apply); reading stays
open to every role."""

import pytest

from src.auth.constants import Role
from src.auth.models import User
from src.auth.service import hash_password
from src.repos.models import Repository
from tests.conftest import auth_header


@pytest.fixture
def users(db_session, admin_user, runner_user, viewer_user) -> dict[str, User]:
    editor = User(
        email="editor@test.com",
        username="editor",
        hashed_password=hash_password("editor123"),
        role=Role.EDITOR,
    )
    db_session.add(editor)
    db_session.flush()
    return {"viewer": viewer_user, "runner": runner_user, "editor": editor, "admin": admin_user}


@pytest.fixture
def repo(db_session, admin_user, tmp_path) -> Repository:
    (tmp_path / "a.robot").write_text("*** Test Cases ***\nA\n    Log    a\n")
    repo = Repository(
        name="roles", repo_type="local", local_path=str(tmp_path), created_by=admin_user.id
    )
    db_session.add(repo)
    db_session.flush()
    return repo


def _write(client, user, repo, op: str):
    base, h = f"/api/v1/explorer/{repo.id}", auth_header(user)
    if op == "create":
        return client.post(f"{base}/file", json={"path": "new.robot", "content": ""}, headers=h)
    if op == "save":
        return client.put(f"{base}/file", json={"path": "a.robot", "content": "x"}, headers=h)
    if op == "rename":
        body = {"old_path": "a.robot", "new_path": "b.robot"}
        return client.post(f"{base}/file/rename", json=body, headers=h)
    return client.delete(f"{base}/file", params={"path": "a.robot"}, headers=h)


@pytest.mark.parametrize("op", ["create", "save", "rename", "delete"])
@pytest.mark.parametrize("role", ["viewer", "runner"])
def test_below_editor_may_not_write(client, users, repo, tmp_path, role, op):
    r = _write(client, users[role], repo, op)

    assert r.status_code == 403, r.text
    assert (tmp_path / "a.robot").read_text().startswith("*** Test Cases ***")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.robot"]


@pytest.mark.parametrize("op", ["create", "save", "rename", "delete"])
@pytest.mark.parametrize("role", ["editor", "admin"])
def test_editor_and_admin_may_write(client, users, repo, role, op):
    assert _write(client, users[role], repo, op).status_code < 300


@pytest.mark.parametrize("role", ["viewer", "runner", "editor", "admin"])
def test_every_role_may_read(client, users, repo, role):
    h = auth_header(users[role])
    assert client.get(f"/api/v1/explorer/{repo.id}/tree", headers=h).status_code == 200
    r = client.get(f"/api/v1/explorer/{repo.id}/file", params={"path": "a.robot"}, headers=h)
    assert r.status_code == 200
