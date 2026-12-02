"""Publishing a change (#118): the workspace's branch pushed, a pull request opened.

Driven through the chat's HTTP API with the stand-in model. The remote is a
local bare repository; the hosting API answers from recorded responses through
an injected HTTP transport. Nothing reaches the network.
"""

import json

import httpx
import pytest
from git import Actor, Repo
from sqlalchemy import select

from src.assistant import publish
from src.audit.models import AuditLog
from src.config import settings
from src.execution.masking import secret_values as run_secret_values
from src.repos.models import Repository
from tests.assistant.conftest import new_conversation, say
from tests.assistant.test_approval import act, approve, audited  # noqa: F401
from tests.conftest import auth_header

PUBLISH = "POST /workspaces/{conversation_id}/{repo_id}/publish"
LOGIN = "*** Test Cases ***\nLogin\n    Log    hello\n"
STORED = "ghp_storedHostingToken1234"
GITHUB = "https://github.com/acme/orders.git"


@pytest.fixture(autouse=True)
def no_executor(held):
    """Dispatched tasks wait: nothing runs in the background."""


@pytest.fixture(autouse=True)
def workspace_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "WORKSPACE_DIR", str(tmp_path / "ws"))


class Host:
    """The hosting API, as recorded: answers by method and path, keeps every request."""

    def __init__(self):
        self.answers: dict[tuple[str, str], list[httpx.Response]] = {}
        self.requests: list[httpx.Request] = []
        self.clients: list[dict] = []

    def answer(self, method: str, path: str, status: int, data) -> None:
        self.answers.setdefault((method, path), []).append(httpx.Response(status, json=data))

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.raw_path.decode().split("?")[0]  # as sent: %2F stays
        queue = self.answers.get((request.method, path))
        assert queue, f"unrecorded request {request.method} {request.url}"
        return queue.pop(0)


@pytest.fixture
def hosting(monkeypatch) -> Host:
    host = Host()
    real = httpx.Client

    def client(**kw):
        host.clients.append(kw)
        return real(transport=httpx.MockTransport(host))

    monkeypatch.setattr("src.assistant.publish.httpx.Client", client)
    return host


def make_repo(db_session, admin_user, tmp_path, git_url: str | None = GITHUB, remote=True):
    """A working copy cloned from a local bare remote; `git_url` is the clone
    address as the repository's settings hold it (the host is told from it)."""
    seed = tmp_path / "seed"
    (seed / "tests").mkdir(parents=True)
    (seed / "tests" / "login.robot").write_text(LOGIN)
    git = Repo.init(seed, initial_branch="main")
    git.index.add(["tests/login.robot"])
    me = Actor("t", "t@example.com")
    git.index.commit("initial", author=me, committer=me)
    bare = tmp_path / "remote.git"
    if remote:
        Repo.clone_from(str(seed), str(bare), bare=True)
        Repo.clone_from(str(bare), str(tmp_path / "shared"))
    else:
        Repo.clone_from(str(seed), str(tmp_path / "shared")).delete_remote("origin")
    repo = Repository(
        name="orders",
        repo_type="git",
        git_url=git_url,
        local_path=str(tmp_path / "shared"),
        created_by=admin_user.id,
    )
    db_session.add(repo)
    db_session.flush()
    return repo


def set_token(client, user, repo, token: str | None, **more):
    return client.patch(
        f"/api/v1/repos/{repo.id}",
        json={"hosting_token": token, **more},
        headers=auth_header(user),
    )


def results(events) -> dict[str, str]:
    return {d["id"]: d["content"] for e, d in events if e == "tool_result"}


def turn(client, standin, user, cid, *parts) -> list:
    standin.replies = [list(parts), [{"text": "done"}]]
    return say(client, user, cid, "fix the test")


def write(id, repo, path, content) -> dict:
    return act(id, "write_workspace_file", repo_id=repo.id, path=path, content=content)


def propose(client, standin, user, cid, repo, title="Fix login", body="Waits longer.") -> dict:
    args = {"repo_id": repo.id, "title": title, "body": body, "message": "Fix the login test"}
    events = turn(client, standin, user, cid, act("p", "propose_workspace_publish", **args))
    pending = [d for e, d in events if e == "action"]
    assert len(pending) == 1, events
    return pending[0]


def approved(client, standin, user, cid, pending) -> dict:
    standin.replies = [[{"text": "published"}]]
    status, events = approve(client, user, cid, pending["id"])
    assert status == 200, events
    return next(d for e, d in events if e == "action")


def remote_branches(tmp_path) -> dict[str, Repo]:
    bare = Repo(tmp_path / "remote.git")
    return {h.name: h.commit for h in bare.heads}


def write_and_publish(client, standin, user, repo, content=LOGIN + "    Log    more\n", cid=None):
    cid = cid or new_conversation(client, user)
    turn(client, standin, user, cid, write("w", repo, "tests/login.robot", content))
    pending = propose(client, standin, user, cid, repo)
    return cid, pending, approved(client, standin, user, cid, pending)


# --- the pull request ----------------------------------------------------------------


def test_with_a_stored_token_the_branch_is_pushed_and_the_pull_request_shown(
    client, standin, admin_user, db_session, tmp_path, hosting
):
    repo = make_repo(db_session, admin_user, tmp_path)
    assert set_token(client, admin_user, repo, STORED).status_code == 200
    hosting.answer("GET", "/repos/acme/orders/pulls", 200, [])
    hosting.answer("POST", "/repos/acme/orders/pulls", 201, {"number": 7, "html_url": "x"})
    cid = new_conversation(client, admin_user)
    turn(client, standin, admin_user, cid, write("w", repo, "tests/login.robot", LOGIN + "  x\n"))
    pending = propose(client, standin, admin_user, cid, repo)
    # Irreversible: it leaves the instance. The user sees and can edit the words.
    assert pending["action"] == PUBLISH and pending["classification"] == "irreversible"
    assert pending["state"] == "pending"
    assert {k: pending["values"][k] for k in ("title", "body", "message")} == {
        "title": "Fix login",
        "body": "Waits longer.",
        "message": "Fix the login test",
    }
    assert not remote_branches(tmp_path).keys() - {"main"}  # proposed is not pushed

    done = approved(client, standin, admin_user, cid, pending)
    assert done["state"] == "executed", done
    assert done["link"] == "https://github.com/acme/orders/pull/7"

    branch = f"roboscope/assistant-c{cid}-{Repo(repo.local_path).head.commit.hexsha[:8]}"
    pushed = remote_branches(tmp_path)[branch]
    assert pushed.message.strip() == "Fix the login test"
    assert pushed.author.email == admin_user.email
    assert "  x" in (pushed.tree / "tests" / "login.robot").data_stream.read().decode()

    get, post = hosting.requests
    assert get.url.params["head"] == f"acme:{branch}"
    assert post.headers["authorization"] == f"Bearer {STORED}"
    assert json.loads(post.content) == {
        "title": "Fix login",
        "body": "Waits longer.",
        "head": branch,
        "base": "main",
    }
    assert hosting.clients[0]["verify"] is True  # the insecure-TLS seam, off

    # The workspace stays, and the shared working copy is untouched.
    r = client.get(f"/api/v1/workspaces/{cid}/{repo.id}", headers=auth_header(admin_user))
    assert r.status_code == 200 and "  x" in r.json()["diff"]
    assert (
        Repo(repo.local_path).head.commit.hexsha
        == Repo(tmp_path / "remote.git").heads.main.commit.hexsha
    )


def test_a_second_publish_updates_the_branch_and_returns_the_open_pull_request(
    client, standin, admin_user, db_session, tmp_path, hosting
):
    repo = make_repo(db_session, admin_user, tmp_path)
    set_token(client, admin_user, repo, STORED)
    hosting.answer("GET", "/repos/acme/orders/pulls", 200, [])
    hosting.answer("POST", "/repos/acme/orders/pulls", 201, {"number": 7})
    cid, _, first = write_and_publish(client, standin, admin_user, repo)
    hosting.answer("GET", "/repos/acme/orders/pulls", 200, [{"number": 7}])
    _, _, second = write_and_publish(
        client, standin, admin_user, repo, LOGIN + "    Log    second\n", cid=cid
    )
    assert second["state"] == "executed", second
    assert second["link"] == first["link"] == "https://github.com/acme/orders/pull/7"
    assert [r.method for r in hosting.requests] == ["GET", "POST", "GET"]  # no second PR
    (branch,) = remote_branches(tmp_path).keys() - {"main"}
    head = remote_branches(tmp_path)[branch]
    assert "second" in (head.tree / "tests" / "login.robot").data_stream.read().decode()
    assert head.parents[0].message.strip() == "Fix the login test"  # pushed on top

    # A later accept brings the same change into the working copy; the workspace goes.
    turn(
        client,
        standin,
        admin_user,
        cid,
        act("a", "propose_workspace_accept", repo_id=repo.id),
    )
    pending = next(
        a
        for a in client.get(
            f"/api/v1/assistant/conversations/{cid}", headers=auth_header(admin_user)
        ).json()["actions"]
        if a["state"] == "pending"
    )
    done = approved(client, standin, admin_user, cid, pending)
    assert done["state"] == "executed", done
    assert Repo(repo.local_path).head.commit.hexsha == head.hexsha  # the published commits


def test_without_a_stored_token_the_token_of_the_clone_address_is_used_on_gitlab(
    client, standin, admin_user, db_session, tmp_path, hosting
):
    repo = make_repo(
        db_session,
        admin_user,
        tmp_path,
        "https://oauth2:glpat-cloneToken99@gitlab.com/grp/orders.git",
    )
    path = "/api/v4/projects/grp%2Forders/merge_requests"
    hosting.answer("GET", path, 200, [])
    hosting.answer("POST", path, 201, {"iid": 3, "web_url": "https://evil.example/x"})
    _, _, done = write_and_publish(client, standin, admin_user, repo)
    assert done["state"] == "executed", done
    assert done["link"] == "https://gitlab.com/grp/orders/-/merge_requests/3"  # never web_url
    get, post = hosting.requests
    assert str(get.url).startswith("https://gitlab.com/api/v4/projects/grp%2Forders/")
    assert post.headers["authorization"] == "Bearer glpat-cloneToken99"
    assert json.loads(post.content)["target_branch"] == "main"
    assert "glpat-cloneToken99" not in done["outcome"]


def test_without_any_token_the_branch_is_pushed_with_a_compare_link(
    client, standin, admin_user, db_session, tmp_path, hosting
):
    repo = make_repo(db_session, admin_user, tmp_path)
    cid, _, done = write_and_publish(client, standin, admin_user, repo)
    assert done["state"] == "executed", done
    (branch,) = remote_branches(tmp_path).keys() - {"main"}
    assert done["link"] == f"https://github.com/acme/orders/compare/main...{branch}?expand=1"
    assert not hosting.requests  # no API without a token
    assert branch == f"roboscope/assistant-c{cid}-{branch[-8:]}"


def test_an_unknown_host_gets_the_branch_name_and_no_link(
    client, standin, admin_user, db_session, tmp_path, hosting
):
    repo = make_repo(db_session, admin_user, tmp_path, git_url=None)
    _, _, done = write_and_publish(client, standin, admin_user, repo)
    assert done["state"] == "executed", done
    assert done["link"] is None
    (branch,) = remote_branches(tmp_path).keys() - {"main"}
    assert branch in done["outcome"]


def test_a_self_hosted_host_is_named_by_its_kind(db_session, admin_user):
    repo = Repository(name="x", git_url="git@git.corp.example:team/sub/orders.git")
    assert publish.host(repo) is None  # unknown by name
    repo.hosting_kind = "gitlab"
    h = publish.host(repo)
    assert (h.kind, h.web, h.api, h.path) == (
        "gitlab",
        "https://git.corp.example",
        "https://git.corp.example/api/v4",
        "team/sub/orders",
    )
    repo.git_url, repo.hosting_kind = "https://ghe.corp:8443/acme/orders", "github"
    h = publish.host(repo)
    assert (h.web, h.api) == ("https://ghe.corp:8443", "https://ghe.corp:8443/api/v3")
    repo.git_url, repo.hosting_kind = "ssh://git@github.com/acme/orders.git", None
    assert publish.host(repo).api == "https://api.github.com"
    assert publish.host(Repository(name="y", git_url="/srv/git/orders.git")) is None
    # The remote pushed to wins over the clone address.
    h = publish.host(Repository(name="z", git_url=GITHUB), "git@gitlab.com:grp/orders.git")
    assert (h.kind, h.path) == ("gitlab", "grp/orders")


def test_the_token_goes_only_over_https_to_the_host_itself():
    h = publish.host(Repository(name="x", git_url=GITHUB))
    sent = publish._push_env(h, STORED, GITHUB)
    assert sent["GIT_CONFIG_KEY_0"] == "http.extraHeader"
    assert STORED not in json.dumps(sent)  # base64, and never on the command line
    for elsewhere in ("https://mirror.example/acme/orders.git", "http://github.com/acme/orders"):
        assert "GIT_CONFIG_KEY_0" not in publish._push_env(h, STORED, elsewhere)
    # The token alone in the clone address (no password) counts.
    assert publish.token(Repository(name="t", git_url=f"https://{STORED}@github.com/a/b")) == STORED
    assert publish.token(Repository(name="s", git_url="git@github.com:a/b.git")) is None


def test_no_token_is_sent_to_a_plain_http_host(
    client, standin, admin_user, db_session, tmp_path, hosting
):
    repo = make_repo(db_session, admin_user, tmp_path, "http://git.corp/acme/orders.git")
    set_token(client, admin_user, repo, STORED, hosting_kind="gitlab")
    _, _, done = write_and_publish(client, standin, admin_user, repo)
    assert done["state"] == "executed", done
    assert not hosting.requests  # no API call with the token over http
    assert done["link"].startswith("http://git.corp/acme/orders/-/merge_requests/new?")


def test_a_repository_without_a_remote_is_refused_with_the_reason(
    client, standin, admin_user, db_session, tmp_path, hosting
):
    repo = make_repo(db_session, admin_user, tmp_path, remote=False)
    cid = new_conversation(client, admin_user)
    turn(client, standin, admin_user, cid, write("w", repo, "tests/login.robot", LOGIN + "x\n"))
    args = {"repo_id": repo.id, "title": "t", "body": "b", "message": "m"}
    out = results(
        turn(client, standin, admin_user, cid, act("p", "propose_workspace_publish", **args))
    )
    assert out["p"].startswith("Error:") and "no remote to push to" in out["p"], out
    digest = client.get(f"/api/v1/workspaces/{cid}/{repo.id}", headers=auth_header(admin_user))
    r = client.post(
        f"/api/v1/workspaces/{cid}/{repo.id}/publish",
        json={"diff_sha256": digest.json()["digest"], "title": "t", "message": "m"},
        headers=auth_header(admin_user),
    )
    assert r.status_code == 409 and "no remote to push to" in r.json()["detail"]


def test_publishing_needs_the_editor_role(
    client, standin, runner_user, admin_user, db_session, tmp_path
):
    repo = make_repo(db_session, admin_user, tmp_path)
    cid = new_conversation(client, runner_user)
    turn(client, standin, runner_user, cid, write("w", repo, "tests/login.robot", LOGIN + "x\n"))
    args = {"repo_id": repo.id, "title": "t", "body": "b", "message": "m"}
    out = results(
        turn(client, standin, runner_user, cid, act("p", "propose_workspace_publish", **args))
    )
    assert out["p"].startswith("Error:") and "editor" in out["p"]
    digest = client.get(f"/api/v1/workspaces/{cid}/{repo.id}", headers=auth_header(runner_user))
    r = client.post(
        f"/api/v1/workspaces/{cid}/{repo.id}/publish",
        json={"diff_sha256": digest.json()["digest"], "title": "t", "message": "m"},
        headers=auth_header(runner_user),
    )
    assert r.status_code == 403
    assert set_token(client, runner_user, repo, STORED).status_code == 403
    assert not remote_branches(tmp_path).keys() - {"main"}


def test_a_workspace_changed_after_the_proposal_is_not_published(
    client, standin, admin_user, db_session, tmp_path, hosting
):
    repo = make_repo(db_session, admin_user, tmp_path)
    cid = new_conversation(client, admin_user)
    turn(client, standin, admin_user, cid, write("w", repo, "tests/login.robot", LOGIN + "x\n"))
    pending = propose(client, standin, admin_user, cid, repo)
    turn(client, standin, admin_user, cid, write("w2", repo, "tests/login.robot", "later\n"))
    done = approved(client, standin, admin_user, cid, pending)
    assert done["state"] == "failed" and "changed since its diff was shown" in done["outcome"]
    assert not remote_branches(tmp_path).keys() - {"main"}


def test_outbound_calls_honour_the_insecure_tls_switch(
    client, standin, admin_user, db_session, tmp_path, hosting, monkeypatch
):
    monkeypatch.setattr(settings, "INSECURE_TLS", True)
    repo = make_repo(db_session, admin_user, tmp_path)
    set_token(client, admin_user, repo, STORED)
    hosting.answer("GET", "/repos/acme/orders/pulls", 200, [{"number": 1}])
    _, _, done = write_and_publish(client, standin, admin_user, repo)
    assert done["state"] == "executed", done
    assert hosting.clients[0]["verify"] is False


# --- getting the token out -------------------------------------------------------------


def test_the_token_is_stored_encrypted_and_never_returned(client, admin_user, db_session, tmp_path):
    repo = make_repo(db_session, admin_user, tmp_path)
    r = set_token(client, admin_user, repo, STORED, hosting_kind="github")
    assert r.status_code == 200, r.text
    db_session.refresh(repo)
    assert repo.hosting_token and STORED not in repo.hosting_token  # encrypted at rest
    answers = [
        r,
        client.get("/api/v1/repos", headers=auth_header(admin_user)),
        client.get(f"/api/v1/repos/{repo.id}", headers=auth_header(admin_user)),
        client.patch(
            f"/api/v1/repos/{repo.id}", json={"auto_sync": False}, headers=auth_header(admin_user)
        ),
    ]
    for answer in answers:
        assert answer.status_code == 200 and STORED not in answer.text
        assert 'hosting_token"' not in answer.text
    body = answers[2].json()
    assert body["hosting_token_set"] is True and body["hosting_kind"] == "github"
    # Absent keeps it; empty clears it.
    db_session.refresh(repo)
    assert repo.hosting_token
    r = set_token(client, admin_user, repo, "", hosting_kind="")
    assert r.json()["hosting_token_set"] is False and r.json()["hosting_kind"] is None
    # The run-artifact masker hides it too.
    set_token(client, admin_user, repo, STORED)
    assert STORED in run_secret_values(db_session, None)


def test_the_assistant_can_neither_read_nor_set_the_token(
    client, standin, admin_user, db_session, tmp_path
):
    repo = make_repo(db_session, admin_user, tmp_path)
    set_token(client, admin_user, repo, STORED)
    # Its name made to hold the token: whatever reaches the model is masked.
    repo.name = f"orders-{STORED}"
    db_session.flush()
    cid = new_conversation(client, admin_user)
    events = turn(
        client,
        standin,
        admin_user,
        cid,
        act("d", "describe_action", name="PATCH /repos/{repo_id}"),
        act("g", "call_action", name="GET /repos/{repo_id}", params={"repo_id": repo.id}),
        act("l", "call_action", name="GET /repos"),
        act(
            "s",
            "call_action",
            name="PATCH /repos/{repo_id}",
            params={"repo_id": repo.id, "hosting_token": "ghp_theModelsOwnToken"},
        ),
        act(
            "k",
            "call_action",
            name="PATCH /repos/{repo_id}",
            params={"repo_id": repo.id, "hosting_kind": "gitlab"},
        ),
    )
    out = results(events)
    assert "hosting_token" not in out["d"] and "hosting_kind" not in out["d"]
    assert out["s"].startswith("Error:") and "unknown parameter" in out["s"]
    assert out["k"].startswith("Error:") and "unknown parameter" in out["k"]
    assert not [d for e, d in events if e == "action"]  # nothing proposed
    stored = client.get(f"/api/v1/assistant/conversations/{cid}", headers=auth_header(admin_user))
    for text in (json.dumps(events), json.dumps(standin.calls, default=str), stored.text):
        assert STORED not in text
    assert '"hosting_token_set":true' in out["g"]


def test_a_failing_push_reports_gits_reason_masked(
    client,
    standin,
    admin_user,
    db_session,
    tmp_path,
    hosting,
    audited,  # noqa: F811
):
    repo = make_repo(db_session, admin_user, tmp_path)
    set_token(client, admin_user, repo, STORED)
    # A remote whose address holds the token: git names it in its error.
    Repo(repo.local_path).remotes.origin.set_url(f"file:///nonexistent/{STORED}/orders.git")
    cid, _, done = write_and_publish(client, standin, admin_user, repo)
    assert done["state"] == "failed" and done["status_code"] == 409, done
    assert "Pushing the branch" in done["outcome"] and "nonexistent" in done["outcome"]
    assert STORED not in done["outcome"]
    entries = db_session.scalars(select(AuditLog)).all()
    blocked = [e for e in entries if e.action == "blocked" and PUBLISH in json.dumps(e.detail)]
    assert blocked and "Pushing the branch" in json.dumps(blocked[0].detail)
    assert STORED not in json.dumps([e.detail for e in entries])
    stored = client.get(f"/api/v1/assistant/conversations/{cid}", headers=auth_header(admin_user))
    assert STORED not in stored.text and STORED not in json.dumps(standin.calls, default=str)


def test_the_audit_entry_of_a_publish_holds_no_token(
    client,
    standin,
    admin_user,
    db_session,
    tmp_path,
    hosting,
    audited,  # noqa: F811
):
    repo = make_repo(
        db_session, admin_user, tmp_path, f"https://bot:{STORED}@github.com/acme/orders.git"
    )
    hosting.answer("GET", "/repos/acme/orders/pulls", 200, [])
    hosting.answer("POST", "/repos/acme/orders/pulls", 201, {"number": 9})
    _, _, done = write_and_publish(client, standin, admin_user, repo)
    assert done["state"] == "executed", done
    entries = db_session.scalars(select(AuditLog)).all()
    assert any(PUBLISH.split(" ")[1].split("{")[0] in json.dumps(e.detail) for e in entries)
    assert STORED not in json.dumps([e.detail for e in entries])
    assert STORED not in done["outcome"]
