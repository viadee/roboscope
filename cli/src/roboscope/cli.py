"""The `roboscope` command."""

import argparse
import sys
from importlib.metadata import version


def main(argv=None):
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
    if not (sys.argv[1:] if argv is None else argv):
        parser.print_help()
        return 0
    parser.parse_args(argv)
    return 0
