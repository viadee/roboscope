"""The `roboscope` command."""

import argparse
import sys
from importlib.metadata import version

from roboscope import failure_digest, keywords, masking, observe, session


def main(argv=None):
    masking.install()  # first: every output below passes through the secret mask
    parser = argparse.ArgumentParser(
        prog="roboscope",
        description=(
            "RoboScope harness: tools, guard rails and digests that a coding agent uses "
            "to explore targets and to build, run and repair Robot Framework tests. "
            "Makes no model calls and no network calls of its own."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"roboscope {version('robotframework-roboscope')}"
    )
    commands = parser.add_subparsers(title="commands")
    keywords.register(commands)
    failure_digest.register(commands)
    session.register(commands)
    observe.register(commands)
    args = sys.argv[1:] if argv is None else argv
    if not args:
        parser.print_help()
        return 0
    parsed = parser.parse_args(args)
    return parsed.func(parsed) if hasattr(parsed, "func") else 0
