"""`roboscope skill`: write the agent instructions into the test project.

The text ships in this package (`skill.md`), so it always matches the installed CLI.
Two forms, both rewritten in place on every run: a Claude Code skill, and a marked
section in AGENTS.md for other agents, around which the user's own text survives.
"""

import json
import sys
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path

SKILL = Path(".claude") / "skills" / "roboscope" / "SKILL.md"
AGENTS = Path("AGENTS.md")
BEGIN, END = "<!-- roboscope:begin -->", "<!-- roboscope:end -->"
DESCRIPTION = (
    "Build, run and repair Robot Framework tests with the roboscope harness. Use when "
    "exploring a target, writing a test, running tests or fixing a failed test."
)


def register(commands):
    p = commands.add_parser(
        "skill",
        help="write the agent instructions into this project",
        description=(
            f"Write the instructions for coding agents, matching this roboscope version, as "
            f"a Claude Code skill ({SKILL.as_posix()}) and as a section of {AGENTS} between "
            f"{BEGIN} and {END}. Run again after an upgrade: both are replaced in place, "
            f"the rest of {AGENTS} is kept."
        ),
    )
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    p.set_defaults(func=run)


def run(args):
    text = files("roboscope").joinpath("skill.md").read_text(encoding="utf-8")
    text = text.replace("ROBOSCOPE_VERSION", version("robotframework-roboscope")).strip()
    try:
        with open(AGENTS, encoding="utf-8", newline="") as f:  # read_text has no newline= on 3.11
            old = f.read()
    except FileNotFoundError:
        old = ""
    except UnicodeDecodeError:
        return _refuse(f"{AGENTS} is not UTF-8 text")
    begins, ends = old.count(BEGIN), old.count(END)
    if (begins, ends) not in ((0, 0), (1, 1)) or old.find(END) < old.find(BEGIN):
        return _refuse(f"{AGENTS} must hold exactly one {BEGIN} ... {END} section or none")
    eol = "\r\n" if "\r\n" in old else "\n"  # keep the user's line endings
    section = f"{BEGIN}\n{text}\n{END}".replace("\n", eol)
    if begins:
        head, rest = old.split(BEGIN)
        new = head + section + rest.split(END, 1)[1]
        agents = "updated"
    else:
        new = (old.rstrip() + eol * 2 if old.strip() else "") + section + eol
        agents = "wrote"
    AGENTS.write_text(new, encoding="utf-8", newline="")
    SKILL.parent.mkdir(parents=True, exist_ok=True)
    # The description as a JSON string, which YAML reads as a quoted string.
    frontmatter = f"---\nname: roboscope\ndescription: {json.dumps(DESCRIPTION)}\n---\n"
    SKILL.write_text(f"{frontmatter}\n{text}\n", encoding="utf-8")
    written = {SKILL.as_posix(): "wrote", AGENTS.as_posix(): agents}
    print(json.dumps(written) if args.json else "\n".join(f"{v} {k}" for k, v in written.items()))
    return 0


def _refuse(reason):
    print(f"error: {reason}; repair it by hand, then run again", file=sys.stderr)
    return 2
