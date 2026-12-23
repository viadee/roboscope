"""The Workspace (GLOSSARY): the assistant's own copy of a repository for one
conversation, apart from the shared working copy, whose changes reach the
project only as an accepted diff (spec #102, ticket #112).

One per conversation and repository, at
`WORKSPACE_DIR/.assistant-workspaces/c<conversation>/r<repo>/` (a leading dot:
no repository can be named so, `repos.schemas.check_repo_name`):

- `work/` is what the assistant reads and writes (`directory`). For a git
  repository it is a worktree on the branch `assistant/c<conversation>`
  (`branch`), made from the working copy's HEAD; nothing is committed there
  before an accept. For a folder that is not a git repository it is a copy of
  its test, resource and data files, beside an untouched copy `base/`.
- `recorded/` holds each test recorded in the conversation as it was saved
  (`recordings`), which no tool can write: what a change of it is checked against.
- `meta.json`: `{"kind": "git", "base": <commit>}` or `{"kind": "copy"}`.

Operations: read, write, list, diff against the base, accept, discard. The file
tools below act only inside `work/` and need no approval; accepting is the
changing action `ACCEPT` (an endpoint in `router`), so it waits for the user's
approval like any other, and its stored values carry the digest of the diff it
was proposed for: a workspace changed since cannot be accepted under that approval.
"""

import difflib
import hashlib
import json
import os
import shutil
from contextlib import suppress
from pathlib import Path, PurePosixPath

from git import GitCommandError, InvalidGitRepositoryError, NoSuchPathError, Repo
from sqlalchemy.orm import Session

from src.assistant.tools import TOOLS, Tool, ToolContext
from src.auth.constants import ROLE_HIERARCHY, Role
from src.auth.models import User
from src.auth.permissions import effective_role
from src.config import settings
from src.fs import remove_tree
from src.repos.models import Repository

ROOT = ".assistant-workspaces"
# Test, resource and data files: the assistant never writes program code
# (no .py, no executables) and no dotfile (.git, .gitattributes, hooks).
ALLOWED = (".robot", ".resource", ".toml", ".yaml", ".yml", ".json", ".csv", ".tsv", ".txt", ".md")
MAX_CHARS = 200_000  # one file; far above what a pending action may carry
LIST_LIMIT = 500
DIFF_CHARS = 20_000  # of the diff, fed back to the model
# Files the assistant reads but never writes: the target map guards runs and
# sessions (it changes through its own form and endpoints); Robot Framework reads
# its options from robot.toml and pyproject.toml, which can load code
# (pythonpath, listeners, modifiers) past the run resolver's deny-list.
UNWRITABLE = ("targets.toml", "robot.toml", "pyproject.toml")
RECORDED = "recorded"  # beside `work`: the recorded tests as they were saved (`recordings`)
ACCEPT = "POST /workspaces/{conversation_id}/{repo_id}/accept"


class NoWorkspaceError(LookupError):
    """The conversation has no workspace of this repository (any more)."""


def branch(conversation_id: int) -> str:
    return f"assistant/c{conversation_id}"


def _home(conversation_id: int, repo_id: int) -> Path:
    return Path(settings.WORKSPACE_DIR) / ROOT / f"c{conversation_id}" / f"r{repo_id}"


def directory(conversation_id: int, repo_id: int) -> Path:
    """Where the workspace's files are (it may not exist yet)."""
    return _home(conversation_id, repo_id) / "work"


def _meta(home: Path) -> dict:
    try:
        return json.loads((home / "meta.json").read_text())
    except FileNotFoundError:
        raise NoWorkspaceError(
            "There is no workspace of this repository in this conversation."
        ) from None


def _git(path: str | Path) -> Repo | None:
    try:
        return Repo(path)
    except (InvalidGitRepositoryError, NoSuchPathError):
        return None


def _files(top: Path) -> list[str]:
    """The test, resource and data files below `top`, relative, sorted: no
    dot-folders or dotfiles, no symbolic links (a link could copy what lies
    outside the repository into the workspace)."""
    out = []
    for folder, dirs, names in os.walk(top):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in names:
            p = Path(folder) / name
            if name.startswith(".") or p.is_symlink() or not name.lower().endswith(ALLOWED):
                continue
            out.append(p.relative_to(top).as_posix())
    return sorted(out)


def _path(top: Path, rel: str) -> Path:
    """`rel` inside `top`, refused unless it is a test, resource or data file
    there: checked as written and again after resolving symbolic links."""
    pure = PurePosixPath(str(rel).replace("\\", "/"))
    base = top.resolve()
    target = (base / pure).resolve()
    if not rel or pure.is_absolute() or not target.is_relative_to(base):
        raise ValueError(f"'{rel}' is outside the workspace")
    for parts, name in ((pure.parts, pure.name), (target.relative_to(base).parts, target.name)):
        if any(p.startswith(".") for p in parts):  # .., .git, every dotfile
            raise ValueError(f"'{rel}': the git folder, dotfiles and '..' are not accessible")
        if not name.lower().endswith(ALLOWED):
            raise ValueError(
                f"'{rel}': only test, resource and data files ({', '.join(ALLOWED)}); "
                "no program code"
            )
    return target


def _open(repo: Repository, conversation_id: int) -> Path:
    """The workspace's folder, made on first use."""
    home = _home(conversation_id, repo.id)
    if (home / "meta.json").exists():
        return home
    shared = Path(repo.local_path)
    if not shared.is_dir():
        raise ValueError(f"The folder of repository {repo.id} does not exist (sync it first).")
    remove_tree(home, ignore_errors=True)  # what a failed start left
    home.mkdir(parents=True)
    try:
        if (git := _git(shared)) is not None:
            try:
                base = git.head.commit.hexsha
            except ValueError:
                raise ValueError(f"Repository {repo.id} has no commit yet.") from None
            git.git.worktree("prune")  # a leftover whose folder is gone
            git.git.worktree("add", "-B", branch(conversation_id), str(home / "work"), base)
            meta = {"kind": "git", "base": base}
        else:
            for copy in ("base", "work"):
                for rel in _files(shared):
                    (home / copy / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(shared / rel, home / copy / rel)
            (home / "work").mkdir(exist_ok=True)
            meta = {"kind": "copy"}
        (home / "meta.json").write_text(json.dumps(meta))
    except BaseException:
        remove_tree(home, ignore_errors=True)
        raise
    return home


def digest(diff_text: str) -> str:
    return hashlib.sha256(diff_text.encode()).hexdigest()


def _changed(home: Path) -> list[str]:
    """A copy's files that differ from its base (written, added or removed)."""
    both = set(_files(home / "base")) | set(_files(home / "work"))
    return sorted(r for r in both if _bytes(home / "base" / r) != _bytes(home / "work" / r))


def _bytes(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


def diff(home: Path) -> str:
    """The workspace against its base, as a unified diff ('' when unchanged)."""
    meta = _meta(home)
    if meta["kind"] == "git":
        work = Repo(home / "work")
        work.git.add("-A")
        return work.git.diff("--cached", "--no-color", "--no-ext-diff", meta["base"])
    out = []
    for rel in _changed(home):
        a, b = (_bytes(home / side / rel) for side in ("base", "work"))
        out += difflib.unified_diff(
            (a or b"").decode(errors="replace").splitlines(),
            (b or b"").decode(errors="replace").splitlines(),
            f"a/{rel}" if a is not None else "/dev/null",
            f"b/{rel}" if b is not None else "/dev/null",
            lineterm="",
        )
    return "\n".join(out)


def changed(home: Path) -> list[str]:
    """The paths the workspace changes against its base, as git names them (the
    diff's headers quote unusual names and leave out binary files' lines)."""
    if _meta(home)["kind"] != "git":
        return _changed(home)
    work = Repo(home / "work")
    work.git.add("-A")
    out = work.git.diff("--cached", "--name-only", "-z", "--no-renames", _meta(home)["base"])
    return sorted(p for p in out.split("\0") if p)


def state(conversation_id: int, repo_id: int) -> dict:
    """What the diff block shows: kind, branch, diff and its digest."""
    home = _home(conversation_id, repo_id)
    meta, text = _meta(home), diff(home)
    return {
        "repo_id": repo_id,
        "kind": meta["kind"],
        "branch": branch(conversation_id) if meta["kind"] == "git" else None,
        "diff": text,
        "digest": digest(text),
    }


def accept(db: Session, repo: Repository, conversation_id: int, user: User, expected: str) -> str:
    """Bring the workspace's change into the shared working copy, then remove
    the workspace. Refused (ValueError), changing nothing, when the diff is
    not the one approved, or the working copy moved or changed under it."""
    home = _home(conversation_id, repo.id)
    meta, text = _meta(home), diff(home)
    if digest(text) != expected:
        raise ValueError(
            "The workspace changed since its diff was shown: look at the diff again before "
            "accepting. Nothing was changed."
        )
    if not text:
        raise ValueError("The workspace has no change to accept.")
    shared = Path(repo.local_path)
    if meta["kind"] == "git":
        done = _accept_git(home, meta["base"], shared, conversation_id, user, expected)
    else:
        done = _accept_copy(home, shared)
    discard(db, conversation_id, repo.id)
    return done


def _accept_git(
    home: Path, base: str, shared: Path, conversation_id: int, user: User, expected: str
) -> str:
    git = _git(shared)
    if git is None or git.head.commit.hexsha != base:
        raise ValueError(
            "The working copy has moved since the workspace was made from its commit "
            f"{base[:10]}. Nothing was changed."
        )
    if git.head.is_detached:  # the merged commit would hang on no branch
        raise ValueError("The working copy has no branch checked out. Nothing was changed.")
    work = Repo(home / "work")
    name = branch(conversation_id)
    who = {"GIT_AUTHOR_NAME": user.username, "GIT_AUTHOR_EMAIL": user.email}
    who |= {"GIT_COMMITTER_NAME": user.username, "GIT_COMMITTER_EMAIL": user.email}
    message = f"Accept the assistant's workspace of conversation {conversation_id}"
    # A published workspace (`publish`) holds its commits already: only what
    # came after them is committed here, and a refusal goes back to them.
    before = work.head.commit.hexsha
    try:
        with work.git.custom_environment(**who):
            work.git.add("-A")
            if work.index.diff("HEAD"):
                work.git.commit("-m", message)
    except GitCommandError as e:  # a commit hook of the repository refused, say
        raise ValueError(
            f"Committing in the workspace failed: {(e.stderr or '').strip()[:500]} "
            "Nothing was changed."
        ) from None
    # What was committed is what was approved: nothing wrote in between.
    committed = work.git.diff("--no-color", "--no-ext-diff", base, "HEAD")
    if digest(committed) != expected:
        work.git.reset("--soft", before)
        raise ValueError("The workspace changed while it was accepted. Nothing was changed.")
    try:
        # A fast-forward of an unmoved HEAD: git refuses, changing nothing, when
        # local changes or untracked files of the working copy would be overwritten.
        git.git.merge("--ff-only", name)
    except GitCommandError as e:
        work.git.reset("--soft", before)  # the workspace as it was
        raise ValueError(
            f"The working copy has local changes the workspace's change would overwrite: "
            f"{(e.stderr or '').strip()[:500]} Nothing was changed."
        ) from None
    return (
        f"Merged the branch {name} into {git.active_branch.name} of the working copy. "
        "Nothing was pushed."
    )


def _accept_copy(home: Path, shared: Path) -> str:
    changed = _changed(home)
    targets = {rel: _path(shared, rel) for rel in changed}
    moved = [r for r in changed if _bytes(targets[r]) != _bytes(home / "base" / r)]
    if moved or any(t.exists() and not t.is_file() for t in targets.values()):
        raise ValueError(
            f"These files changed in the working copy since the workspace was made: "
            f"{', '.join(moved) or 'a folder is in the way'}. Nothing was changed."
        )
    # ponytail: written file by file after the check; an I/O error midway leaves
    # some written. A staging folder and renames if that ever matters.
    for rel, target in targets.items():
        new = _bytes(home / "work" / rel)
        if new is None:
            target.unlink()
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(new)
    return f"Wrote {len(changed)} file(s) into the working copy: {', '.join(changed)}."


def discard(db: Session, conversation_id: int, repo_id: int) -> None:
    """Remove the workspace and its branch; the shared working copy is untouched."""
    home = _home(conversation_id, repo_id)
    remove_tree(home, ignore_errors=True)
    repo = db.get(Repository, repo_id)
    if repo is not None and (git := _git(repo.local_path)) is not None:
        try:
            git.git.worktree("prune")  # forgets the worktree whose folder is gone
            git.git.branch("-D", branch(conversation_id))
        except GitCommandError:
            pass  # no branch was made
    with suppress(OSError):
        home.parent.rmdir()  # the conversation's folder, once empty


def remove_conversation(db: Session, conversation_id: int) -> None:
    """Remove every workspace of a conversation: when it is deleted."""
    folder = Path(settings.WORKSPACE_DIR) / ROOT / f"c{conversation_id}"
    for home in folder.glob("r*") if folder.is_dir() else ():
        if home.name[1:].isdigit():
            discard(db, conversation_id, int(home.name[1:]))
    remove_tree(folder, ignore_errors=True)


def clean_leftovers(db: Session) -> None:
    """At startup: the workspaces of conversations deleted meanwhile."""
    from src.assistant.models import Conversation

    root = Path(settings.WORKSPACE_DIR) / ROOT
    for folder in root.glob("c*") if root.is_dir() else ():
        cid = folder.name[1:]
        if cid.isdigit() and db.get(Conversation, int(cid)) is None:
            remove_conversation(db, int(cid))


# --- the assistant's file tools: no approval, only inside the workspace -----------


def _repo(ctx: ToolContext, args: dict, role: Role = Role.VIEWER) -> Repository:
    rid = args.get("repo_id")
    repo = ctx.db.get(Repository, rid) if type(rid) is int else None
    if repo is None:
        raise ValueError(f"There is no repository with the id {rid!r}.")
    if ROLE_HIERARCHY[effective_role(ctx.db, ctx.user, repo)] < ROLE_HIERARCHY[role]:
        raise ValueError(f"The user's role on repository {repo.id} is below {role.value}.")
    return repo


def _work(ctx: ToolContext, args: dict) -> Path:
    return _open(_repo(ctx, args), ctx.conversation.id) / "work"


def list_files(args: dict, ctx: ToolContext) -> str:
    files = _files(_work(ctx, args))
    shown = "\n".join(files[:LIST_LIMIT]) or "(none)"
    more = f"\n[{len(files) - LIST_LIMIT} more not listed]" if len(files) > LIST_LIMIT else ""
    return f"{len(files)} file(s) in the workspace:\n{shown}{more}"


def read_file(args: dict, ctx: ToolContext) -> str:
    target = _path(_work(ctx, args), str(args.get("path", "")))
    if not target.is_file():
        raise ValueError(f"There is no file '{args.get('path')}' in the workspace.")
    text = target.read_text(encoding="utf-8", errors="replace")
    if len(text) > MAX_CHARS:
        raise ValueError(f"The file is longer than {MAX_CHARS} characters.")
    return text


# What of a written text, and of the change it makes, the conversation keeps.
KEPT_CHARS = 4000


def write_file(args: dict, ctx: ToolContext) -> str:
    rel, content = str(args.get("path", "")), args.get("content")
    if not isinstance(content, str):
        raise ValueError("content must be the whole text of the file")
    if len(content) > MAX_CHARS:
        raise ValueError(f"A file may hold at most {MAX_CHARS} characters.")
    work = _work(ctx, args)
    target = _path(work, rel)
    if target.name.lower() in UNWRITABLE:  # lower: one file on macOS and Windows
        raise ValueError(f"{', '.join(UNWRITABLE)} are not written by the assistant.")
    meta = _meta(work.parent)
    if meta["kind"] == "git" and Repo(work).ignored(target.relative_to(work.resolve()).as_posix()):
        raise ValueError(f"'{rel}' is ignored by git: it would never reach the working copy.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8", newline="")
    # The stored call of a long text keeps a note instead (the file holds it): the
    # conversation sent to the model with every later step stays small. A short one
    # stays, and the result shows the change: a model that reads back a note where
    # its text was believes it wrote the note, and writes the file again and again.
    if len(content) > KEPT_CHARS:
        args["content"] = (
            f"(shortened here by RoboScope; all {len(content)} characters are in the file)"
        )
    change = diff(work.parent)
    if len(change) > KEPT_CHARS:
        change = f"{change[:KEPT_CHARS]}\n[Cut; show_workspace_diff shows more.]"
    return (
        f"Wrote {rel} ({len(content)} characters) in the workspace of repository {args['repo_id']}. "
        "The shared working copy is unchanged until the user accepts the diff "
        f"(propose_workspace_accept). The workspace's change is now:\n{change or '(none)'}"
    )


def show_diff(args: dict, ctx: ToolContext) -> str:
    text = diff(_open(_repo(ctx, args), ctx.conversation.id))
    if not text:
        return "The workspace has no changes."
    if len(text) > DIFF_CHARS:
        return f"{text[:DIFF_CHARS]}\n[Cut: {DIFF_CHARS} of {len(text)} characters shown.]"
    return text


def propose_accept(args: dict, ctx: ToolContext) -> str:
    from src.assistant.approval import propose

    repo = _repo(ctx, args, Role.EDITOR)
    text = diff(_home(ctx.conversation.id, repo.id))  # NoWorkspaceError when there is none
    if not text:
        raise ValueError("The workspace has no change to accept.")
    values = {"conversation_id": ctx.conversation.id, "repo_id": repo.id}
    return propose(ctx, ACCEPT, {**values, "diff_sha256": digest(text)})


def discard_tool(args: dict, ctx: ToolContext) -> str:
    repo = _repo(ctx, args)
    discard(ctx.db, ctx.conversation.id, repo.id)
    return f"Discarded the workspace of repository {repo.id}; the shared working copy is untouched."


_REPO = {"repo_id": {"type": "integer", "description": "The repository's id"}}
_PATH = {
    "path": {"type": "string", "description": "Relative to the repository, e.g. tests/a.robot"}
}


def _params(**props) -> dict:
    return {"type": "object", "properties": props, "required": list(props)}


for _tool in (
    Tool(
        "list_workspace_files",
        "List the test, resource and data files of your workspace of a repository: your own "
        "copy for this conversation, made on first use. The team's working copy is never "
        "changed by the workspace tools.",
        _params(**_REPO),
        list_files,
    ),
    Tool(
        "read_workspace_file",
        "Read a file of your workspace of a repository.",
        _params(**_REPO, **_PATH),
        read_file,
    ),
    Tool(
        "write_workspace_file",
        "Write a whole file in your workspace of a repository; runs at once, without "
        f"approval. Only {', '.join(ALLOWED)} files, at most {MAX_CHARS} characters.",
        _params(**_REPO, **_PATH, content={"type": "string", "description": "The whole new text"}),
        write_file,
    ),
    Tool(
        "show_workspace_diff",
        "Show the diff of your workspace of a repository against the working copy it was "
        "made from; the user sees it too.",
        _params(**_REPO),
        show_diff,
    ),
    Tool(
        "propose_workspace_accept",
        "Propose to the user to accept the workspace's diff into the working copy. It does not "
        "run at once: the user approves or declines it.",
        _params(**_REPO),
        propose_accept,
    ),
    Tool(
        "discard_workspace",
        "Throw your workspace of a repository away; the working copy stays as it is.",
        _params(**_REPO),
        discard_tool,
    ),
):
    TOOLS[_tool.name] = _tool
