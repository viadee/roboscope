"""The explorer never touches a repository's ``.git`` folder.

Regression (chat-first security review): ``PUT /explorer/{id}/file`` with
``path='.git/config'`` was accepted; a ``core.fsmonitor`` there runs a command
at the next ``git status``. Reading ``.git/config`` also handed every role the
remote URL, credentials included.
"""

import pytest

from src.repos.models import Repository
from tests.conftest import auth_header, symlink_or_skip

CONFIG = '[remote "origin"]\n\turl = https://ci:s3cret@git.example/x.git\n'


@pytest.fixture
def repo(db_session, admin_user, tmp_path, request):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text(CONFIG)
    (tmp_path / "a.robot").write_text("*** Test Cases ***\n")
    callspec = getattr(request.node, "callspec", None)
    if callspec and callspec.params.get("path", "").startswith("linked"):
        symlink_or_skip(tmp_path / "linked", tmp_path / ".git")
    repo = Repository(
        name="r", repo_type="local", local_path=str(tmp_path), created_by=admin_user.id
    )
    db_session.add(repo)
    db_session.flush()
    return repo


def _call(client, user, repo, op, path):
    base, h = f"/api/v1/explorer/{repo.id}", auth_header(user)
    if op == "create":
        return client.post(f"{base}/file", json={"path": path, "content": "x"}, headers=h)
    if op == "save":
        return client.put(f"{base}/file", json={"path": path, "content": "x"}, headers=h)
    if op == "rename-from":
        body = {"old_path": path, "new_path": "stolen.txt"}
        return client.post(f"{base}/file/rename", json=body, headers=h)
    if op == "rename-into":
        return client.post(
            f"{base}/file/rename", json={"old_path": "a.robot", "new_path": path}, headers=h
        )
    if op == "delete":
        return client.delete(f"{base}/file", params={"path": path}, headers=h)
    return client.get(f"{base}/file", params={"path": path}, headers=h)


@pytest.mark.parametrize(
    "path",
    [".git/config", ".GIT/config", "x/../.git/config", "linked/config", ".git/hooks/pre-commit"],
)
@pytest.mark.parametrize("op", ["create", "save", "rename-from", "rename-into", "delete", "read"])
def test_no_operation_reaches_into_dot_git(client, admin_user, repo, tmp_path, op, path):
    r = _call(client, admin_user, repo, op, path)

    assert r.status_code == 403, r.text
    assert (tmp_path / ".git" / "config").read_text() == CONFIG
    assert sorted(p.name for p in (tmp_path / ".git").iterdir()) == ["config"]
    assert (tmp_path / "a.robot").exists()
    assert "s3cret" not in r.text


def test_a_file_merely_named_like_git_stays_writable(client, admin_user, repo):
    r = _call(client, admin_user, repo, "create", "docs/.gitignore")
    assert r.status_code == 201, r.text
