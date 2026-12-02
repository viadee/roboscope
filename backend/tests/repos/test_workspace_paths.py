"""A repository's name never becomes a path outside the workspace.

Regression (chat-first security review): a Git repository named
``/srv/roboscope/data`` or ``../x`` placed ``local_path`` outside
``WORKSPACE_DIR``; the clone then ``rmtree``-d that directory before cloning,
and deleting the repository removed it too.
"""

from unittest.mock import patch

import pytest

from src.config import settings
from src.repos.models import Repository
from src.repos.service import clone_repository
from tests.conftest import auth_header

URL = "/api/v1/repos"


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    ws = tmp_path / "workspace"
    ws.mkdir()
    monkeypatch.setattr(settings, "WORKSPACE_DIR", str(ws))
    return ws


@pytest.mark.parametrize(
    "name",
    [
        "/srv/roboscope/data",
        "../x",
        "..",
        ".",
        "a/b",
        "a\\b",
        ".branch-runs",
        "x\x00y",
        " ",
        "a*b",
        "a?b",
        "a<b",
        "a|b",
        'a"b',
    ],
)
@patch("src.repos.router.dispatch_task")
def test_a_git_repository_name_must_be_one_plain_path_segment(
    dispatch, client, admin_user, workspace, name
):
    r = client.post(
        URL,
        json={"name": name, "git_url": "https://h/x.git"},
        headers=auth_header(admin_user),
    )
    assert r.status_code == 422, r.text
    dispatch.assert_not_called()


@patch("src.repos.router.dispatch_task")
def test_a_plain_name_lands_inside_the_workspace(dispatch, client, admin_user, workspace):
    r = client.post(
        URL,
        json={"name": "Robot Framework Examples", "git_url": "https://h/x.git"},
        headers=auth_header(admin_user),
    )
    assert r.status_code == 201, r.text
    assert r.json()["local_path"] == str(workspace / "Robot Framework Examples")


def test_renaming_to_a_path_is_refused(client, admin_user, db_session, workspace):
    repo = Repository(
        name="orders",
        git_url="https://h/x.git",
        local_path=str(workspace / "orders"),
        created_by=admin_user.id,
    )
    db_session.add(repo)
    db_session.flush()
    r = client.patch(f"{URL}/{repo.id}", json={"name": "../x"}, headers=auth_header(admin_user))
    assert r.status_code == 422


def test_deleting_a_git_repository_never_removes_a_folder_outside_the_workspace(
    client, admin_user, db_session, workspace, tmp_path
):
    """A row from before the name check (or edited by hand) still must not
    take a directory outside the workspace with it."""
    victim = tmp_path / "data"
    victim.mkdir()
    (victim / "keep.txt").write_text("x")
    repo = Repository(
        name="legacy",
        git_url="https://h/x.git",
        local_path=str(victim),
        created_by=admin_user.id,
    )
    db_session.add(repo)
    db_session.flush()
    r = client.delete(f"{URL}/{repo.id}", headers=auth_header(admin_user))
    assert r.status_code == 204
    assert (victim / "keep.txt").exists()


def test_deleting_a_git_repository_removes_its_clone_in_the_workspace(
    client, admin_user, db_session, workspace
):
    clone = workspace / "orders"
    clone.mkdir()
    repo = Repository(
        name="orders", git_url="https://h/x.git", local_path=str(clone), created_by=admin_user.id
    )
    db_session.add(repo)
    db_session.flush()
    assert client.delete(f"{URL}/{repo.id}", headers=auth_header(admin_user)).status_code == 204
    assert not clone.exists()


def test_deleting_a_local_folder_repository_leaves_the_folder(
    client, admin_user, db_session, tmp_path, workspace
):
    folder = tmp_path / "mine"
    folder.mkdir()
    repo = Repository(
        name="mine", repo_type="local", local_path=str(folder), created_by=admin_user.id
    )
    db_session.add(repo)
    db_session.flush()
    assert client.delete(f"{URL}/{repo.id}", headers=auth_header(admin_user)).status_code == 204
    assert folder.exists()


@pytest.mark.parametrize("name", ["foo", "FOO"])
@patch("src.repos.router.dispatch_task")
def test_a_new_repository_never_takes_the_folder_of_another(
    dispatch, client, admin_user, db_session, workspace, name
):
    """A renamed repository keeps its folder: a new one named like its old name
    (or differing in case only, one folder on macOS and Windows) would have
    cloned over it."""
    clone = workspace / "foo"
    clone.mkdir()
    (clone / "keep.txt").write_text("x")
    repo = Repository(
        name="foo", git_url="https://h/x.git", local_path=str(clone), created_by=admin_user.id
    )
    db_session.add(repo)
    db_session.flush()
    h = auth_header(admin_user)
    assert client.patch(f"{URL}/{repo.id}", json={"name": "bar"}, headers=h).status_code == 200

    r = client.post(URL, json={"name": name, "git_url": "https://h/y.git"}, headers=h)

    assert r.status_code == 409, r.text
    dispatch.assert_not_called()
    assert (clone / "keep.txt").exists()


@pytest.mark.parametrize("where", ["outside", "workspace"])
def test_cloning_refuses_to_replace_a_folder_that_is_not_a_workspace_child(
    workspace, tmp_path, where
):
    target = tmp_path / "data" if where == "outside" else workspace
    target.mkdir(exist_ok=True)
    (target / "keep.txt").write_text("x")
    with pytest.raises(ValueError):
        clone_repository("https://h/x.git", str(target))
    assert (target / "keep.txt").exists()
