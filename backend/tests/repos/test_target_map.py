"""The target map of a repository through the API (#111): read, replace."""

import os

import pytest
from sqlalchemy.orm import Session

from src.auth.constants import Role
from src.auth.models import User
from src.auth.service import hash_password
from src.repos.models import Repository
from tests.conftest import auth_header

MAP = """\
# hand-written
[shop]
technology = "web"
library = "Browser"
addresses = ["https://shop.test.local"]
secrets = ["SHOP_PASSWORD"]
"""


@pytest.fixture
def repo(db_session: Session, admin_user, tmp_path):
    repo = Repository(
        name="mapped",
        git_url="https://github.com/example/mapped.git",
        default_branch="main",
        local_path=str(tmp_path),
        created_by=admin_user.id,
    )
    db_session.add(repo)
    db_session.flush()
    return repo


@pytest.fixture
def editor_user(db_session: Session):
    user = User(
        email="editor@test.com",
        username="editor",
        hashed_password=hash_password("editor123"),
        role=Role.EDITOR,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


def url(repo):
    return f"/api/v1/repos/{repo.id}/targets"


def test_reading_without_a_map_says_there_is_none(client, viewer_user, repo):
    r = client.get(url(repo), headers=auth_header(viewer_user))
    assert r.status_code == 200
    assert r.json() == {"exists": False, "targets": {}, "has_comments": False}


def test_reading_returns_the_map(client, viewer_user, repo, tmp_path):
    (tmp_path / "targets.toml").write_text(MAP)
    r = client.get(url(repo), headers=auth_header(viewer_user))
    assert r.json() == {
        "exists": True,
        "has_comments": True,  # "# hand-written": saving the form would drop it
        "targets": {
            "shop": {
                "technology": "web",
                "library": "Browser",
                "addresses": ["https://shop.test.local"],
                "secrets": ["SHOP_PASSWORD"],
            }
        },
    }


@pytest.mark.parametrize(
    ("text", "has"),
    [
        ('[shop]\naddresses = ["https://shop.test.local/#top"]  # inline\n', True),
        ("[shop]\naddresses = [\"https://shop.test.local/#top\", 'a#b']\n", False),
        ("  # indented\n[shop]\n", True),
    ],
)
def test_reading_says_whether_the_file_has_comments(client, viewer_user, repo, tmp_path, text, has):
    (tmp_path / "targets.toml").write_text(text)
    assert client.get(url(repo), headers=auth_header(viewer_user)).json()["has_comments"] is has


def test_the_generated_header_is_not_a_users_comment(client, editor_user, repo):
    new = {"shop": {"addresses": ["shop.test.local"]}}
    put = client.put(url(repo), json={"targets": new}, headers=auth_header(editor_user))
    assert put.status_code == 200
    assert put.json()["has_comments"] is False
    assert client.get(url(repo), headers=auth_header(editor_user)).json()["has_comments"] is False


def test_reading_a_broken_map_names_the_loaders_reason(client, viewer_user, repo, tmp_path):
    (tmp_path / "targets.toml").write_text('[shop]\naddresses = "a"\n')
    r = client.get(url(repo), headers=auth_header(viewer_user))
    assert r.status_code == 422
    assert "shop.addresses must be a list of strings" in r.json()["detail"]


def test_an_editor_replaces_the_map_and_the_harness_reads_it(client, editor_user, repo, tmp_path):
    from roboscope import targets

    (tmp_path / "targets.toml").write_text(MAP)
    (tmp_path / "targets.toml").chmod(0o640)
    new = {
        "db": {
            "technology": "database",
            "access": "SQL",
            "library": "DatabaseLibrary",
            "addresses": ["file:data/app.db", "db.test.local:5432"],
            "secrets": ["DB_PASSWORD"],
            "writes": True,
        },
        "api": {"technology": "api", "addresses": ["https://api.test.local/v1"]},
    }
    r = client.put(url(repo), json={"targets": new}, headers=auth_header(editor_user))
    assert r.status_code == 200, r.text
    assert r.json()["exists"] is True
    assert targets.load(tmp_path) == new
    assert targets.secret_names(tmp_path) == ("DB_PASSWORD",)
    assert client.get(url(repo), headers=auth_header(editor_user)).json()["targets"] == new
    assert [p.name for p in tmp_path.iterdir()] == ["targets.toml"]  # no temporary file left
    if os.name == "posix":  # Windows has no such mode
        assert (tmp_path / "targets.toml").stat().st_mode & 0o777 == 0o640


@pytest.mark.parametrize(
    ("targets", "reason"),
    [
        ({"shop": {"addresses": ["https://"]}}, "'https://' is not an address"),
        ({"bad name": {}}, "bad name"),
        ({"shop": {"secrets": ["not a name"]}}, "not a name"),
        ({"shop": {"password": "hunter2"}}, "password"),
        ({}, "at least one target"),  # would refuse every step; removing is deleting
    ],
)
def test_an_invalid_map_is_refused_with_the_reason_and_nothing_changes(
    client, editor_user, repo, tmp_path, targets, reason
):
    (tmp_path / "targets.toml").write_text(MAP)
    r = client.put(url(repo), json={"targets": targets}, headers=auth_header(editor_user))
    assert r.status_code == 422
    assert reason in str(r.json()["detail"])
    assert (tmp_path / "targets.toml").read_text() == MAP
    assert [p.name for p in tmp_path.iterdir()] == ["targets.toml"]


def test_replacing_needs_the_editor_role(client, viewer_user, repo, tmp_path):
    r = client.put(url(repo), json={"targets": {}}, headers=auth_header(viewer_user))
    assert r.status_code == 403
    assert not (tmp_path / "targets.toml").exists()


def test_both_endpoints_are_in_the_assistants_catalog():
    from src.assistant.actions import CLASSIFICATION, IRREVERSIBLE, READ

    assert CLASSIFICATION["GET /repos/{repo_id}/targets"] == READ
    assert CLASSIFICATION["PUT /repos/{repo_id}/targets"] == IRREVERSIBLE
