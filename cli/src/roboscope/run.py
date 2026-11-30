"""`roboscope run`: run or dry-run tests locally and answer with the failure digest.

The robot command line comes only from the shared run resolver (ADR-0004), so its
argument safety holds here exactly as on the server. The CLI exposes typed levers
only (path, tags, variables, dry run); no freeform robot options. Every run writes
to the same directory, so the last run is always at OUTPUT_DIR.
"""

import shutil
import subprocess
import sys
from pathlib import Path

from robot.errors import DataError

from roboscope import failure_digest
from roboscope.run_resolver import AdvancedArgError, build_robot_argv, resolve_run_spec

OUTPUT_DIR = Path(".roboscope") / "run"
ERROR_LINES = 5


def register(subparsers):
    p = subparsers.add_parser(
        "run",
        help="run tests locally; prints the failure digest when red",
        description=(
            "Run Robot Framework tests in this environment. A red run prints the failure "
            "digest and exits 1; a green run prints one line. Output of the last run: "
            f"{OUTPUT_DIR}/output.xml (overwritten by every run)."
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
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    p.set_defaults(func=_run)


def _run(args):
    path = Path(args.path)
    if not path.exists():
        print(f"roboscope run: no such file or directory: {args.path}", file=sys.stderr)
        return 2
    try:
        spec = resolve_run_spec(
            target_path=str(path.resolve()),  # absolute: never read as a robot option
            tags_include=args.include,
            tags_exclude=args.exclude,
            variables=dict(v.partition(":")[::2] for v in args.variable or []),
            dry_run=args.dryrun,
        )
    except AdvancedArgError as err:
        print(f"roboscope run: {err}", file=sys.stderr)
        return 2
    output = OUTPUT_DIR / "output.xml"
    shutil.rmtree(OUTPUT_DIR, ignore_errors=True)  # nothing stale may pass for this run
    argv = build_robot_argv(spec, python=sys.executable, output_dir=str(OUTPUT_DIR))
    # Captured, never inherited: robot's console output would bypass the secret mask.
    done = subprocess.run(argv, capture_output=True, text=True, check=False)
    try:
        digest = failure_digest.build(output)
    except (DataError, OSError):
        lines = (done.stderr or done.stdout).strip().splitlines()
        errors = [line for line in lines if not line.startswith("Try --help")][:ERROR_LINES]
        print("roboscope run: robot did not run:", *errors, sep="\n    ", file=sys.stderr)
        return 2
    digest["output"] = str(output)
    digest["dry_run"] = args.dryrun
    red = bool(digest["failed"] or digest["errors"])
    head = "dry run: " if args.dryrun else ""
    if red or args.json:
        failure_digest.show(digest, args.json, head=head)
    else:
        passed, skipped = digest["tests"] - digest["skipped"], digest["skipped"]
        line = f"{head}{passed} test{'' if passed == 1 else 's'} passed"
        line += f", {skipped} skipped" if skipped else ""
        print(f"{line}  output: {output}")
    return 1 if red else 0
