"""Runs of the workspace (spec #102, ticket #114): the assistant dry-runs what it
wrote without asking, and runs it after the user's approval.

What runs is never the workspace folder itself (a git worktree: run output there
would show in the diff) but a run directory staged from two sources (`stage`):

- from the repository's SHARED working copy: everything but the test, resource
  and data files, i.e. the team's code (libraries, variable files) and the
  files that steer a run: `targets.toml` (the guard's map), `robot.toml`,
  `pyproject.toml`. The workspace cannot bring its own: it cannot write them,
  and its copies are not taken.
- from the workspace: its test, resource and data files (the only kinds it
  can hold), as they are now.

Symbolic links and dot-folders are taken from neither (a link could point the
staged copy, or a write into it, outside).

- A dry run (`dry_run`) needs no approval: Robot Framework's `--dryrun` through
  the harness (`roboscope.run.local`) on the environment's interpreter. It
  executes no keyword, but it parses every file and imports the libraries, the
  resource and variable files the suites name, and runs `Import Library` and
  the like. So a change holding inline Python (`${{ }}`, evaluated in a
  `*** Variables ***` section even then), an import keyword, or a Library or
  Variables import its file's base does not have (a library may connect or start
  processes while imported) is not dry-run without approval: run it instead.
- A run (`start_run`) is the changing action `RUN`, approved by the user with
  the digest of the diff it shows, like an accept. It is an ordinary
  `ExecutionRun` of kind `workspace` whose directory is staged here, at
  approval, in the run's own folder (`branch_checkout`, removed when it ends),
  then executed by the background worker (`execution.tasks`): subprocess on the
  environment's interpreter, argv from the run resolver, the whole-run guard
  always on (without a map it refuses every keyword that may touch a target),
  RoboScope's own settings kept out of its environment, secrets masked at rest,
  report, failure digest and retention as for any run. The conversation goes
  on with its digest when it ends (`operations`).

`dry_run` and `start_run` are plain functions: the caller checks the flag; they
check the user's role on the repository.
"""

import os
import re
import shutil
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as Waiting
from pathlib import Path, PurePosixPath

from git import GitCommandError, Repo
from roboscope import failure_digest
from roboscope import run as harness_run
from roboscope.masking import mask_values
from sqlalchemy.orm import Session

from src.assistant import lease, sessions, workspace
from src.assistant.tools import TOOLS, Tool, ToolContext
from src.auth.models import User
from src.config import settings
from src.environments.venv_utils import get_python_path
from src.execution.models import ExecutionRun, RunnerType, RunStatus, RunType
from src.execution.service import branch_checkout

RUN = "POST /workspaces/{conversation_id}/{repo_id}/runs"
DRY_RUN_SECONDS = 300
CHANGED = (
    "The workspace changed since the run was proposed: propose the run again, so the user "
    "sees what runs. Nothing was run."
)
# In an added line: inline Python, or a keyword that imports at dry-run time.
_UNCHECKED = re.compile(r"\$\{\{|import[ _]?(?:library|variables)", re.IGNORECASE)
_PARSED = (".robot", ".resource", ".txt", ".tsv")  # what Robot Framework may read as tests
UNCHECKED = (
    "The change holds inline Python (${{ }}), an import keyword, or a Library or Variables "
    "import its base does not have: a dry run would execute or import it without approval "
    "(a library may connect while imported). Propose a run instead."
)
# What repairing recorded web tests has taught; for the chat and the unattended repair.
KNOWLEDGE = (
    "What usually breaks a recorded web test, and what to do: "
    "(1) 'strict mode violation ... resolved to N elements': the selector is ambiguous, not "
    "missing. Hidden elements count too (a menu that exists for desktop and for mobile). If one "
    "match is visible, append ' >> visible=true' to the same selector; that keeps its meaning. "
    "Use ' >> nth=' only when several visible matches are really the same thing. "
    "(2) Alternatives were recorded: 'GET /runs/{run_id}/selector-health' lists them for the "
    "failed selector, and the file <test>.rbs.json beside a recorded test holds them for every "
    "step (its id is the '# rbs:<id>' comment on the step's line). "
    "(3) A comment '# RBSCOPE: dropped Click' marks a step the recorder lost, mostly the click "
    "on a cookie or consent banner that vanished with it. Such a banner appears seconds after "
    "the page and then covers it: later clicks time out with '<element> intercepts pointer "
    "events', which names the banner's element: its buttons are '#<id> button', and the text "
    "tells which one. "
    "Replace that comment with the missing step, a Click on the banner's button that waits for "
    "it by itself. When the banner offers a choice and the recording does not show which, take "
    "the one that refuses what is optional, and say so. CSS and text selectors reach into an "
    "open shadow root, XPath does not. "
    "(4) One broken step hides the next: in the session, walk the whole test in its order and "
    "check every selector on the page it belongs to, before you run. "
    "(5) A repaired test does what the test did: never remove a step, make it optional, wrap it "
    "so that its failure is ignored, skip the test or change what it expects just to pass. "
    "(6) A pass is a full run of the changed test. A dry run or a session is not. "
    "A recorded test of a Windows program uses PlatynUI and its XPath selectors: "
    '(7) Each selector starts with /app:Application[@Name="<program>"] and prefers @Id. When '
    "several elements match, use another @Id or @Name, or (<selector>)[n]. An @Id that is a "
    "long number changes at every start: use @Name. "
    "(8) A step in an open menu or list needs activate=False: raising the window closes the "
    "menu. (9) What appears later is waited for with Wait Until Exists, not with Sleep. "
    "(10) %{NAME} stands for a password that was typed: it must be a variable of the "
    "environment ('GET /environments/{env_id}/variables'); when it is missing, ask the user to "
    "add it in the environment's view (/environments), never for the value itself. "
    "(11) The test closes the program in its teardown (Terminate All Processes  kill=True). "
)
INSTRUCTIONS = (
    "Building and repairing tests: work in your workspace of the repository (its file "
    "tools), never in the working copy. Check what a session needs (check_session_readiness), "
    "and look at the application in an approved session before you write: locators come "
    "from what you observe, not from guessing. After writing, dry-run (dry_run_workspace) "
    "and fix what it reports; then propose a run (propose_workspace_run); when it passed, "
    "propose accepting the diff. To repair a failed run, start from its failure digest "
    "('GET /runs/{run_id}/failures'), read the failing test in the workspace, reproduce in "
    "a session if you need to, then edit, dry-run and run the same way. Say first whether "
    "the failure is a defect of the test or of the application; for the application, change "
    "nothing and report what you found. A repair is only ever a diff the user accepts: do "
    "not change test files in any other way. A session and a run that touches an application "
    "need a target map. When check_session_readiness names a missing map or package, propose "
    "all of it in one plan before anything else, so that the user is asked once: the map "
    "('PUT /repos/{repo_id}/targets') with the addresses the test opens and those the "
    "repository's other tests open, since it then guards every run of the repository. A Windows "
    "program is a target with technology 'desktop' and the program in 'programs'. "
    "Recording: when the user wants to record a test or show you a flow, call offer_recording; "
    "do not send them to another page. When they have saved it, the test lies in your "
    "workspace: look at it, run it there, and repair it until it passes. "
    "Windows programs: a session with runs_in 'desktop' drives the target's program on the "
    "user's own desktop with the real mouse, so say so before you propose it, and end it with "
    "stop_session when you are done. Observe before each step that depends on what the program "
    "shows, and take the selectors from there. " + KNOWLEDGE
)
AUTONOMOUS = (
    "Autonomous building is on in this conversation: session starts and workspace runs start "
    "without a click. Do not ask between steps and do not stop at a plan: look, change, dry-run, "
    "run, and when the run fails read its failures, correct the change and run again. Propose "
    "accepting the change only when its last run passed; the server refuses it otherwise. When "
    "you cannot get there, or the application itself is wrong, say what you found and propose "
    "nothing. A session on the desktop asks the user each time it starts."
)
ACCEPTING = (
    "The user also lets a change into the project without a click: propose_workspace_accept takes "
    "effect at once when the change's last run passed and its tests check no less than before. "
    "Call it as soon as the run passed, then say in one or two sentences what you changed."
)


def _config(rel: str) -> bool:
    """A file that steers a run: always the shared working copy's."""
    return PurePosixPath(rel).name.lower() in workspace.UNWRITABLE


def stage(shared: Path, work: Path, dest: Path) -> None:
    """Fill the run directory `dest`: see the module's docstring."""

    def skipped(folder: str, names: list[str]) -> set[str]:
        return {n for n in names if n.startswith(".") or os.path.islink(os.path.join(folder, n))}

    shutil.copytree(shared, dest, ignore=skipped)
    for rel in workspace._files(dest):
        if not _config(rel):
            (dest / rel).unlink()
    for rel in workspace._files(work):
        if not _config(rel):
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(work / rel, dest / rel)


def _target(work: Path, path: str | None) -> str:
    """The file or folder to run, relative to the workspace ('.' for all of it)."""
    rel = PurePosixPath(str(path or ".").replace("\\", "/"))
    if rel.is_absolute() or any(p.startswith((".", "-")) for p in rel.parts):
        raise ValueError(f"'{path}': give a file or folder of the workspace, relative to it")
    if not (work / rel).exists():
        raise ValueError(f"There is no file or folder '{path}' in the workspace.")
    return rel.as_posix()


def _imports(text: str) -> set[tuple[str, ...]]:
    """The Library and Variables imports of a test or resource file, as written
    (continuation lines joined)."""
    from robot.api.parsing import get_model

    out = set()
    for section in get_model(text, data_only=True).sections:
        for statement in getattr(section, "body", []):
            if getattr(statement, "type", None) in ("LIBRARY", "VARIABLES"):
                out.add(tuple(t.value for t in statement.data_tokens))
    return out


def _unchecked(home: Path) -> bool:
    """Whether the workspace's change holds what a dry run would execute or import
    without approval: an allow-list, the base's own imports, not a deny-list."""
    text = workspace.diff(home)
    added = [line[1:] for line in text.splitlines() if line.startswith("+")]
    if any(_UNCHECKED.search(line) for line in added):
        return True
    return any(not _imports(new) <= _imports(old + "\n") for _, old, new in texts(home, text))


def texts(home: Path, diff_text: str):
    """(path, text at the base, text now) of each changed file Robot Framework
    parses, from the workspace's diff `diff_text`."""
    meta = workspace._meta(home)
    # From git's own list, not the diff's headers: those quote unusual names
    # ("b/t\303\251st.robot") and a binary file has none.
    for rel in workspace.changed(home) if diff_text else ():
        if not rel.lower().endswith(_PARSED) or not (home / "work" / rel).is_file():
            continue
        if meta["kind"] == "git":
            try:
                old = Repo(home / "work").git.show(f"{meta['base']}:{rel}")
            except GitCommandError:
                old = ""  # added
        else:
            base = home / "base" / rel
            old = base.read_text(errors="replace") if base.is_file() else ""
        recorded = home / workspace.RECORDED / rel
        if not old and recorded.is_file():  # new here: the user recorded it
            old = recorded.read_text(encoding="utf-8")
        yield rel, old, (home / "work" / rel).read_text(errors="replace")


def _open(db: Session, user: User, conversation_id: int, repo_id):
    """The repository (runner role), its environment, and the workspace's home."""
    repo = sessions._repo(db, user, repo_id)
    home = workspace._open(repo, conversation_id)
    return repo, sessions.environment_of(db, repo), home


def dry_run(
    db: Session, user: User, conversation_id: int, repo_id: int, path: str = "", wait=None
) -> str:
    """Dry-run the workspace's tests at `path`: the failure digest as text, masked.
    `wait(work)` runs the blocking dry run (`work()`); default: on this thread."""
    repo, env_row, home = _open(db, user, conversation_id, repo_id)
    target = _target(home / "work", path)
    if _unchecked(home):
        raise ValueError(UNCHECKED)
    env = sessions._child_env(db, env_row.id)
    root = Path(settings.WORKSPACE_DIR)
    root.mkdir(parents=True, exist_ok=True)
    # A leading dot: no repository can be named so.
    with tempfile.TemporaryDirectory(prefix=".assistant-dryrun-", dir=root) as tmp:
        run_dir = Path(tmp) / "run"
        stage(Path(repo.local_path), home / "work", run_dir)
        values = sessions._secrets(db, env_row.id, run_dir, env)
        python = get_python_path(env_row.venv_path)
        state = Path(tmp) / "state"

        def work() -> dict:
            return harness_run.local(
                target, root=run_dir, env=env, python=python, state=state, dry_run=True
            )

        try:
            digest = (wait or (lambda w: w()))(work)
        except harness_run.RunError as e:
            raise ValueError(mask_values(str(e), values)) from None
        # Paths as in the workspace, not in a temporary folder.
        digest["log"], top = None, run_dir.resolve()
        for cause in digest["causes"]:
            if cause["source"] and Path(cause["source"]).is_relative_to(top):
                cause["source"] = Path(cause["source"]).relative_to(top).as_posix()
        text = failure_digest.render(digest).replace(f"{top}{os.sep}", "")
    if not (digest["failed"] or digest["errors"]):
        text = f"Dry run: {text}; no syntax or keyword errors."
    return mask_values(f"Dry run of {target}: {text}", values)


def start_run(
    db: Session, user: User, conversation_id: int, repo_id: int, path: str, expected: str
) -> ExecutionRun:
    """Run the workspace's tests at `path` as an ordinary run, on the background
    worker. `expected`: the digest of the workspace's diff the user approved;
    ValueError, running nothing, when the workspace holds another one."""
    from src.execution.tasks import execute_test_run
    from src.task_executor import TaskDispatchError, dispatch_task

    repo, env_row, home = _open(db, user, conversation_id, repo_id)
    if workspace.digest(workspace.diff(home)) != expected:
        raise ValueError(CHANGED)
    run = ExecutionRun(
        repository_id=repo.id,
        environment_id=env_row.id,
        run_type=RunType.WORKSPACE,
        runner_type=RunnerType.SUBPROCESS,
        target_path=_target(home / "work", path),
        branch=workspace.branch(conversation_id),
        max_retries=0,
        triggered_by=user.id,
    )
    db.add(run)
    db.flush()
    dest = branch_checkout(run)
    try:
        stage(Path(repo.local_path), home / "work", dest)
        # What was staged is what was approved: nothing wrote in between.
        if workspace.digest(workspace.diff(home)) != expected:
            raise ValueError(CHANGED)
        db.commit()  # before the dispatch: the worker reads it in its own session
    except BaseException:
        db.rollback()
        shutil.rmtree(dest, ignore_errors=True)
        raise
    try:
        run.task_id = dispatch_task(execute_test_run, run.id).id
    except TaskDispatchError as e:
        run.status, run.error_message = RunStatus.ERROR, f"Task dispatch failed: {e}"
        shutil.rmtree(dest, ignore_errors=True)
    db.commit()
    db.refresh(run)
    return run


# --- the assistant's tools ---------------------------------------------------------------


def _blocking(ctx: ToolContext, work):
    """`work()` off the turn's thread while the turn's lease is renewed."""
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(work)
    pool.shutdown(wait=False)
    # ponytail: a dry run that hangs (a library import that never returns) is left
    # running when the turn gives up on it; a timeout in `run.local` if that happens.
    until = time.monotonic() + DRY_RUN_SECONDS
    while True:
        try:
            return future.result(timeout=lease.RENEW_SECONDS)
        except Waiting:
            if time.monotonic() > until:
                raise ValueError(f"The dry run took longer than {DRY_RUN_SECONDS} s.") from None
            sessions._stopped(ctx)  # renews


def _dry_run_tool(args: dict, ctx: ToolContext) -> str:
    return dry_run(
        ctx.db,
        ctx.user,
        ctx.conversation.id,
        args.get("repo_id"),
        str(args.get("path") or ""),
        lambda work: _blocking(ctx, work),
    )


def _propose_run(args: dict, ctx: ToolContext) -> str:
    from src.assistant.approval import propose

    repo, _, home = _open(ctx.db, ctx.user, ctx.conversation.id, args.get("repo_id"))
    values = {
        "conversation_id": ctx.conversation.id,
        "repo_id": repo.id,
        "path": _target(home / "work", args.get("path")),
        "diff_sha256": workspace.digest(workspace.diff(home)),
    }
    return propose(ctx, RUN, values)


_PARAMS = {
    "type": "object",
    "properties": {
        "repo_id": {"type": "integer", "description": "The repository's id"},
        "path": {
            "type": "string",
            "description": "A test file or folder of the workspace, e.g. tests/order.robot; "
            "empty for all of it",
        },
    },
    "required": ["repo_id"],
}
for _tool in (
    Tool(
        "dry_run_workspace",
        "Dry-run test files of your workspace (Robot Framework --dryrun on the environment's "
        "interpreter): reports syntax errors, unknown keywords and wrong argument counts, "
        "executes no keyword. Runs at once, without approval.",
        _PARAMS,
        _dry_run_tool,
        sessions.offered,
    ),
    Tool(
        "propose_workspace_run",
        "Propose to the user to run test files of your workspace on the server, with the "
        "environment's interpreter and variables and the target map's guard. It does not run "
        "at once: the user approves it seeing the workspace's diff. The conversation goes on "
        "with the result when the run ends.",
        _PARAMS,
        _propose_run,
        sessions.offered,
    ),
):
    TOOLS[_tool.name] = _tool
