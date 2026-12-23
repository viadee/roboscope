"""`roboscope run`: run or dry-run tests and answer with the failure digest.

Locally, the robot command line comes only from the shared run resolver (ADR-0004),
so its argument safety holds here exactly as on the server. The CLI exposes typed
levers only (path, tags, variables, dry run); no freeform robot options. Every local
run writes to the same directory, so the last run is always at OUTPUT_DIR.

With --branch the run happens on the RoboScope server instead (server mode): the CLI
starts it through the server's normal run endpoint, with its permission check, feature
flags and audit, waits for it and prints the same result. Local changes reach the
server only through Git: the server runs the pushed branch, nothing is uploaded.
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from robot.errors import DataError

from roboscope import failure_digest, server
from roboscope.run_resolver import AdvancedArgError, build_robot_argv, resolve_run_spec

OUTPUT_DIR = Path(".roboscope") / "run"  # the CLI's, below its directory (`local`'s default)
ERROR_LINES = 5
POLL_SECONDS = 2
FINISHED = {"passed", "failed", "error", "cancelled", "timeout"}  # server run statuses


def register(subparsers):
    p = subparsers.add_parser(
        "run",
        help="run tests locally or on the server; prints the failure digest when red",
        description=(
            "Run Robot Framework tests in this environment. A red run prints the failure "
            "digest and exits 1; a green run prints one line. Output of the last run: "
            f"{OUTPUT_DIR}/output.xml (overwritten by every run). With --branch the run "
            "happens on the RoboScope server, on the branch as pushed to Git."
        ),
    )
    p.add_argument("path", help="test file or directory")
    p.add_argument(
        "-i", "--include", action="append", metavar="TAG", help="run only tests with TAG"
    )
    p.add_argument("-e", "--exclude", action="append", metavar="TAG", help="skip tests with TAG")
    p.add_argument("-v", "--variable", action="append", metavar="NAME:VALUE", help="set a variable")
    p.add_argument(
        "--dryrun",
        action="store_true",
        help="Robot Framework's dry run: reports unknown keywords and wrong argument "
        "counts without executing keywords",
    )
    p.add_argument(
        "--branch",
        help="run on the RoboScope server in ROBOSCOPE_URL (server mode), on BRANCH as "
        "pushed to the repository's origin, authenticated with the API token in "
        "ROBOSCOPE_TOKEN. Push first: local changes are not uploaded.",
    )
    p.add_argument(
        "--repo",
        type=int,
        metavar="ID",
        help="server repository (with --branch); default: the one whose Git URL is "
        "this checkout's origin",
    )
    p.add_argument(
        "--env",
        type=int,
        metavar="ID",
        help="team environment (with --branch); default: the repository's environment",
    )
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    p.set_defaults(func=_run)


class RunError(Exception):
    """A one-line reason (or a reason and robot's first error lines) a run did not happen."""


def _run(args):
    path = Path(args.path)
    if not path.exists():
        print(f"roboscope run: no such file or directory: {args.path}", file=sys.stderr)
        return 2
    if args.branch is not None:
        return _run_on_server(args, path)
    if args.repo is not None or args.env is not None:
        print("roboscope run: --repo and --env need --branch (server mode)", file=sys.stderr)
        return 2
    try:
        digest = local(
            args.path,
            root=Path(),
            env=os.environ,
            include=args.include,
            exclude=args.exclude,
            variables=_variables(args),
            dry_run=args.dryrun,
        )
    except RunError as err:
        print(f"roboscope run: {err}", file=sys.stderr)
        return 2
    return _report(digest, args, f"output: {digest['output']}")


def local(
    path,
    *,
    root,
    env,
    python=sys.executable,
    state=None,
    include=None,
    exclude=None,
    variables=None,
    dry_run=False,
):
    """Run (or with `dry_run`, dry-run) the tests at `path`, relative to the project in
    `root`, and return the failure digest (`failure_digest.build`) with "output", the path
    of output.xml. robot runs on the interpreter `python` in `root`, with the environment
    mapping `env` (its whole environment: build it from `os.environ`, for PATH and the
    INSECURE_TLS seam's variables); a run, not a dry run, under the whole-run guard (`run_guard`) and the
    target map in `root`. The output goes to `<state>/run` (default `root/.roboscope`),
    replacing the last run's. Raises RunError when robot did not run."""
    try:
        spec = resolve_run_spec(
            target_path=str((Path(root) / path).resolve()),  # absolute: never a robot option
            tags_include=include,
            tags_exclude=exclude,
            variables=variables or {},
            dry_run=dry_run,
            guarded=not dry_run,  # a dry run executes no keyword
        )
    except AdvancedArgError as err:
        raise RunError(str(err)) from None
    out_dir = (Path(root) / ".roboscope" if state is None else Path(state)) / "run"
    output = out_dir / "output.xml"
    shutil.rmtree(out_dir, ignore_errors=True)  # nothing stale may pass for this run
    out_dir.mkdir(parents=True)
    # output.xml and log.html hold resolved secrets: all of .roboscope/ stays out of git.
    (out_dir.parent / ".gitignore").write_text("*\n")
    # Absolute, as robot runs in `root`.
    argv = build_robot_argv(spec, python=python, output_dir=os.path.abspath(out_dir))
    # Captured, never inherited: robot's console output would bypass the secret mask.
    done = subprocess.run(
        argv, capture_output=True, text=True, errors="replace", check=False, cwd=root, env=env
    )
    try:
        digest = failure_digest.build(output)
    except (DataError, OSError):
        lines = (done.stderr or done.stdout).strip().splitlines()
        errors = [line for line in lines if not line.startswith("Try --help")][:ERROR_LINES]
        raise RunError("\n    ".join(["robot did not run:", *errors])) from None
    digest["output"] = str(output)
    return digest


def _variables(args):
    return dict(v.partition(":")[::2] for v in args.variable or [])


def _report(digest, args, where):
    """Print a run's digest alike for a local and a server run; return the exit code."""
    digest["dry_run"] = args.dryrun
    red = bool(digest["failed"] or digest["errors"])
    head = "dry run: " if args.dryrun else ""
    if red or args.json:
        failure_digest.show(digest, args.json, head=head)
    else:
        passed, skipped = digest["tests"] - digest["skipped"], digest["skipped"]
        line = f"{head}{passed} test{'' if passed == 1 else 's'} passed"
        line += f", {skipped} skipped" if skipped else ""
        print(f"{line}  {where}")
    return 1 if red else 0


def _run_on_server(args, path):
    if args.dryrun:
        print("roboscope run: --dryrun runs locally; drop --branch", file=sys.stderr)
        return 2
    root = _git("rev-parse", "--show-toplevel")
    target = path
    if root:  # the server resolves the path against its own checkout's root
        try:
            target = path.resolve().relative_to(Path(root).resolve())
        except ValueError:
            print(f"roboscope run: {args.path} is outside this Git checkout", file=sys.stderr)
            return 2
    try:
        repo = server.get(f"repos/{args.repo}") if args.repo else _matching_repo()
        run = server.post(
            "runs",
            {
                "repository_id": repo["id"],
                "environment_id": args.env or repo.get("environment_id"),
                "target_path": target.as_posix(),
                "branch": args.branch,
                "tags_include": ",".join(args.include or []) or None,
                "tags_exclude": ",".join(args.exclude or []) or None,
                "variables": _variables(args) or None,
            },
        )
    except server.ServerError as err:
        print(f"roboscope run: {err}", file=sys.stderr)
        return 2
    _warn_if_unpushed(args.branch)
    try:
        # ponytail: waits as long as the server lets the run take (its timeout_seconds).
        while run["status"] not in FINISHED:
            time.sleep(POLL_SECONDS)
            run = server.get(f"runs/{run['id']}")
        if run["status"] in ("passed", "failed"):
            digest = server.get(f"runs/{run['id']}/failures")
    except server.ServerError as err:
        # The run goes on without us: name it so its digest can be fetched later.
        print(
            f"roboscope run: {err}\n    server run {run['id']} was started; "
            f"later: roboscope failures --run {run['id']}",
            file=sys.stderr,
        )
        return 2
    if run["status"] not in ("passed", "failed"):
        reason = (run.get("error_message") or "no reason given").strip().splitlines()[0]
        print(f"roboscope run: server run {run['id']} {run['status']}: {reason}", file=sys.stderr)
        return 2
    digest["run"] = run["id"]
    return _report(digest, args, f"run: {run['id']} on branch {args.branch}")


def _git(*args):
    """Output of a local git command, or None outside a Git checkout. Never contacts a remote."""
    try:
        done = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    except OSError:  # no git installed
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def _matching_repo():
    origin = _git("remote", "get-url", "origin")
    if origin is None:
        raise server.ServerError("this checkout has no Git origin; give --repo ID")
    repos = [r for r in server.get("repos") if _remote_key(r.get("git_url")) == _remote_key(origin)]
    if len(repos) != 1:
        found = ", ".join(f"{r['id']} {r['name']}" for r in repos) or "none"
        raise server.ServerError(f"server repositories with this origin: {found}; give --repo ID")
    return repos[0]


def _remote_key(url):
    """host/org/repo of a Git URL, alike for its https, ssh and scp forms; None for none."""
    if not url:
        return None
    url = url.strip().removesuffix("/").removesuffix(".git").lower()
    if "://" in url:
        url = url.split("://", 1)[1]
    elif ":" in url:  # scp form git@host:org/repo; both sides of a comparison alike
        url = url.replace(":", "/", 1)
    return url.rsplit("@", 1)[-1]  # without user and token


def _warn_if_unpushed(branch):
    """The server runs origin's branch; say so when this checkout holds something else."""
    head = _git("rev-parse", "HEAD")
    if head is None:
        return
    pushed = _git("rev-parse", f"origin/{branch}")
    if head != pushed or _git("status", "--porcelain", "--untracked-files=no"):
        print(
            f"note: the server runs origin/{branch}; changes in this checkout that are "
            "not pushed there are not part of this run",
            file=sys.stderr,
        )
