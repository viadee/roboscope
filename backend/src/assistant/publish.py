"""Publishing a change (spec #102, ticket #118): the workspace's branch pushed to
the repository's remote, and a pull request (GitHub) or merge request (GitLab)
opened against the working copy's current branch.

`publish` is a plain function: the endpoint calls it once the user approved the
action (`PUBLISH`, irreversible: the branch leaves the instance), and an
unattended repair (#119) calls it in its envelope, with no pending action.

The end is the first that is possible: with a token and a known host, the pull
request's link; else the pushed branch with a compare link when the host is
known, else the branch name alone. A repository with no remote is refused.

The token: the repository's stored hosting token (encrypted, never returned),
else the password in the clone address. It is sent to the host's API, which is
derived from the remote's own host (never a URL anyone types in), and, for a
push over HTTPS, in a header given to git through the environment, never on its
command line. Every error text is masked before it goes anywhere.

Remote branch: `roboscope/assistant-c<conversation>-<base>` (the commit the
workspace was made from, 8 characters): a name no team branch takes, the same
for every publish of one workspace, so a second publish pushes onto it and
returns the open pull request; a new workspace of the same conversation (after
an accept or a discard) gets a branch of its own.
"""

import base64
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

import httpx
from git import GitCommandError, Repo
from roboscope.masking import MASK
from sqlalchemy.orm import Session

from src.assistant import workspace
from src.assistant.masking import masker
from src.assistant.tools import TOOLS, Tool, ToolContext
from src.auth.constants import Role
from src.auth.models import User
from src.encryption import decrypt_value
from src.insecure_tls import tls_verify
from src.repos.models import Repository

PUBLISH = "POST /workspaces/{conversation_id}/{repo_id}/publish"
KINDS = ("github", "gitlab")
KNOWN = {"github.com": "github", "gitlab.com": "gitlab"}
PUSH_USER = {"github": "x-access-token", "gitlab": "oauth2"}  # the basic-auth name of a token


@dataclass
class Host:
    kind: str  # github, gitlab
    web: str  # https://host[:port]
    api: str
    path: str  # owner/name, group/sub/name
    name: str  # the host name, e.g. github.com


def remote_branch(conversation_id: int, base: str) -> str:
    return f"roboscope/assistant-c{conversation_id}-{base[:8]}"


def _where(url: str) -> tuple[str, str, str, str] | None:
    """(web scheme, host name, host[:port], path) of a remote address in https,
    ssh:// or scp form (`git@host:owner/name.git`); None for a local path."""
    if "://" in url:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https", "ssh", "git") or not parts.hostname:
            return None
        web = parts.scheme if parts.scheme in ("http", "https") else "https"
        name = parts.hostname.lower()
        netloc = f"{name}:{parts.port}" if parts.port and web == parts.scheme else name
        return web, name, netloc, parts.path
    if ":" in url and "/" not in url.split(":", 1)[0]:  # scp form; a local path has none
        name = url.split(":", 1)[0].rsplit("@", 1)[-1].lower()
        if len(name) == 1:  # a Windows drive (C:\\repos\\x.git), so a local path
            return None
        return "https", name, name, url.split(":", 1)[1]
    return None


def host(repo: Repository, remote_url: str | None = None) -> Host | None:
    """The host of the remote pushed to (else of the clone address), when it is
    GitHub or GitLab: by name (github.com, gitlab.com) or by the repository's
    `hosting_kind` (self-hosted, its API on the same host)."""
    where = _where(remote_url or "") or _where(repo.git_url or "")
    if where is None:
        return None
    web, name, netloc, path = where
    path = path.strip("/").removesuffix(".git")
    kind = repo.hosting_kind or KNOWN.get(name)
    if kind not in KINDS or "/" not in path:
        return None
    base = f"{web}://{netloc}"
    if name == "github.com":
        api = "https://api.github.com"
    else:  # GitHub Enterprise and GitLab (gitlab.com too) serve the API on the host
        api = f"{base}/api/v3" if kind == "github" else f"{base}/api/v4"
    return Host(kind, base, api, path, name)


def token(repo: Repository) -> str | None:
    """The stored hosting token, else the one in the clone address (its
    password, or its user name when it has no password: `https://<token>@host`)."""
    if repo.hosting_token:
        try:
            return decrypt_value(repo.hosting_token)
        except Exception:
            pass  # SECRET_KEY changed: as if none were stored
    parts = urlsplit(repo.git_url or "")
    if parts.scheme not in ("http", "https"):
        return None
    return parts.password or parts.username or None


def remote(repo: Repository):
    """The working copy's remote to push to; ValueError, with the reason, when none."""
    git = workspace._git(repo.local_path)
    remotes = git.remotes if git is not None else []
    if not remotes:
        raise ValueError(
            f"Repository {repo.id} has no remote to push to (it is a local folder or was not "
            "cloned from one): accept the change into the working copy instead. Nothing was pushed."
        )
    return next((r for r in remotes if r.name == "origin"), remotes[0])


def _client() -> httpx.Client:
    """The HTTP client for the host's API (recorded responses replace it in tests)."""
    return httpx.Client(timeout=httpx.Timeout(30.0, connect=5.0), verify=tls_verify())


def compare_link(h: Host, branch: str, base: str) -> str:
    if h.kind == "github":
        return f"{h.web}/{h.path}/compare/{quote(base)}...{quote(branch)}?expand=1"
    q = urlencode({"merge_request[source_branch]": branch, "merge_request[target_branch]": base})
    return f"{h.web}/{h.path}/-/merge_requests/new?{q}"


def pull_request(h: Host, tok: str, branch: str, base: str, title: str, body: str) -> str:
    """The link of the branch's open pull request: the one open already, else a
    new one. Made from the host and the number, never taken from a response."""
    with _client() as c:
        headers = {"Authorization": f"Bearer {tok}"}
        if h.kind == "github":
            headers["Accept"] = "application/vnd.github+json"
            api = f"{h.api}/repos/{h.path}/pulls"
            owner = h.path.split("/", 1)[0]
            r = c.get(api, params={"head": f"{owner}:{branch}", "state": "open"}, headers=headers)
            r.raise_for_status()
            found = r.json()
            if not found:
                new = {"title": title, "body": body, "head": branch, "base": base}
                r = c.post(api, json=new, headers=headers)
                r.raise_for_status()
                found = [r.json()]
            return f"{h.web}/{h.path}/pull/{int(found[0]['number'])}"
        api = f"{h.api}/projects/{quote(h.path, safe='')}/merge_requests"
        r = c.get(api, params={"source_branch": branch, "state": "opened"}, headers=headers)
        r.raise_for_status()
        found = r.json()
        if not found:
            new = {"source_branch": branch, "target_branch": base, "title": title}
            r = c.post(api, json={**new, "description": body}, headers=headers)
            r.raise_for_status()
            found = [r.json()]
        return f"{h.web}/{h.path}/-/merge_requests/{int(found[0]['iid'])}"


def _basic(h: Host, tok: str) -> str:
    return base64.b64encode(f"{PUSH_USER[h.kind]}:{tok}".encode()).decode()


def _push_env(h: Host | None, tok: str | None, url: str) -> dict:
    """git's environment for the push: never a prompt; the token as a header only
    for an HTTPS remote on the host itself (in the environment, not the command line)."""
    env = {"GIT_TERMINAL_PROMPT": "0"}
    if tok and h and url.startswith("https://") and urlsplit(url).hostname == h.name:
        env |= {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "http.extraHeader",
            "GIT_CONFIG_VALUE_0": f"Authorization: Basic {_basic(h, tok)}",
        }
    return env


def publish(
    db: Session,
    repo: Repository,
    conversation_id: int,
    user: User,
    title: str,
    body: str,
    message: str,
    expected: str | None = None,
) -> dict:
    """Commit the workspace's change as `user` with `message`, push its branch,
    open the pull request with `title` and `body`. `expected`: the digest of the
    diff the user approved; a workspace changed since is refused (ValueError,
    as is every refusal, its text masked). The workspace stays: the
    conversation goes on, and publishing again pushes what came since.

    Returns {detail, branch, base, commit, url, pull_request}: `url` the pull
    request's link, or the compare link, or None (host unknown)."""
    home = workspace._home(conversation_id, repo.id)
    meta = workspace._meta(home)  # NoWorkspaceError when there is none
    if meta["kind"] != "git":
        raise ValueError(
            f"Repository {repo.id} is a folder, not a git repository: there is nowhere to push "
            "to. Accept the change into the working copy instead. Nothing was pushed."
        )
    target = remote(repo)
    text = workspace.diff(home)
    if expected is not None and workspace.digest(text) != expected:
        raise ValueError(
            "The workspace changed since its diff was shown: look at the diff again before "
            "publishing. Nothing was pushed."
        )
    if not text:
        raise ValueError("The workspace has no change to publish.")
    tok, h = token(repo), host(repo, target.url)
    hide = masker(db)
    forms = [f for f in (tok, h and tok and _basic(h, tok)) if f]

    def mask(s: str) -> str:
        for f in forms:
            s = s.replace(f, MASK)
        return hide(s)

    if h and not h.web.startswith("https://"):
        tok = None  # never a token over plain http

    work = Repo(Path(home) / "work")
    before = work.head.commit.hexsha
    who = {"GIT_AUTHOR_NAME": user.username, "GIT_AUTHOR_EMAIL": user.email}
    who |= {"GIT_COMMITTER_NAME": user.username, "GIT_COMMITTER_EMAIL": user.email}
    try:
        with work.git.custom_environment(**who):
            if work.index.diff("HEAD"):  # a second publish: only what came since
                work.git.commit("-m", message)
    except GitCommandError as e:
        raise ValueError(
            f"Committing in the workspace failed: {mask((e.stderr or '').strip()[:500])} "
            "Nothing was pushed."
        ) from None
    if workspace.digest(work.git.diff("--no-color", "--no-ext-diff", meta["base"], "HEAD")) != (
        workspace.digest(text)
    ):
        work.git.reset("--soft", before)
        raise ValueError("The workspace changed while it was published. Nothing was pushed.")

    branch = remote_branch(conversation_id, meta["base"])
    env = _push_env(h, tok, target.url)
    try:
        with work.git.custom_environment(**env):
            work.git.push(target.name, f"HEAD:refs/heads/{branch}")
    except GitCommandError as e:
        why = (e.stderr or str(e)).strip()
        # A refused token reads, in git's words, as if none were sent (git asks for a
        # user name after the 401, and may not prompt): say what happened.
        refused = "GIT_CONFIG_KEY_0" in env and any(
            s in why for s in ("could not read Username", "Authentication failed", "error: 403")
        )
        raise ValueError(
            f"Pushing the branch {branch} failed: "
            + (
                "The host refused the hosting token: it is wrong, expired, or may not push "
                "to this repository; set it again in the repository's settings. "
                if refused
                else ""
            )
            + f"{mask(why[:1000])} Nothing was pushed; the commit stays in the workspace with "
            "its message, and publishing again retries the push."
        ) from None

    shared = workspace._git(repo.local_path)
    base = repo.default_branch if shared.head.is_detached else shared.active_branch.name
    out = {"branch": branch, "base": base, "commit": work.head.commit.hexsha}
    if h is None:
        return out | {
            "url": None,
            "pull_request": False,
            "detail": f"Pushed the branch {branch}. The host is neither GitHub nor GitLab (a "
            "self-hosted one is named in the repository's settings), so no pull request was "
            "opened: open one for it on the host.",
        }
    link, why = compare_link(h, branch, base), ""
    if tok:
        try:
            link = pull_request(h, tok, branch, base, title, body)
            detail = f"Pushed the branch {branch}; its pull request against {base} is open."
            return out | {"url": link, "pull_request": True, "detail": detail}
        except httpx.HTTPStatusError as e:
            why = f" Opening the pull request failed: the host answered HTTP {e.response.status_code}."
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError) as e:
            why = f" Opening the pull request failed: {mask(str(e))[:300]}."
    else:
        why = " No pull request was opened: there is no hosting token (or the host is not HTTPS)."
    return out | {
        "url": link,
        "pull_request": False,
        "detail": f"Pushed the branch {branch}.{why} The link opens one against {base}.",
    }


# --- the tool: proposes the action, the user approves it on its own ---------------


def propose_publish(args: dict, ctx: ToolContext) -> str:
    from src.assistant.approval import propose

    repo = workspace._repo(ctx, args, Role.EDITOR)
    home = workspace._home(ctx.conversation.id, repo.id)
    if workspace._meta(home)["kind"] != "git":  # NoWorkspaceError when there is none
        raise ValueError(f"Repository {repo.id} is not a git repository: nothing to publish.")
    remote(repo)
    text = workspace.diff(home)
    if not text:
        raise ValueError("The workspace has no change to publish.")
    values = {"conversation_id": ctx.conversation.id, "repo_id": repo.id}
    words = {k: str(args.get(k) or "").strip() for k in ("title", "body", "message")}
    if not words["title"] or not words["message"]:
        raise ValueError("A pull request needs a title and a commit message.")
    return propose(ctx, PUBLISH, {**values, "diff_sha256": workspace.digest(text), **words})


TOOLS["propose_workspace_publish"] = Tool(
    "propose_workspace_publish",
    "Propose to the user to publish the workspace's change for review: commit it with your "
    "message, push its branch to the repository's remote and open a pull request (GitHub) or "
    "merge request (GitLab) with your title and body. It does not run at once: the user reads, "
    "edits and approves it on its own. Publishing again pushes later changes to the same pull "
    "request.",
    {
        "type": "object",
        "properties": {
            "repo_id": {"type": "integer", "description": "The repository's id"},
            "title": {"type": "string", "description": "The pull request's title"},
            "body": {"type": "string", "description": "The pull request's description"},
            "message": {"type": "string", "description": "The commit message"},
        },
        "required": ["repo_id", "title", "body", "message"],
    },
    propose_publish,
)
