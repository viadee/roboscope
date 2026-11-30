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
    section = f"{BEGIN}\n{text}\n{END}"
    old = AGENTS.read_text(encoding="utf-8") if AGENTS.exists() else ""
    marked = old.count(BEGIN), old.count(END)
    if marked not in ((0, 0), (1, 1)) or (marked == (1, 1) and old.find(END) < old.find(BEGIN)):
        print(
            f"error: {AGENTS} must hold exactly one {BEGIN} ... {END} section or none; "
            "repair it by hand, then run again",
            file=sys.stderr,
        )
        return 2
    if BEGIN in old:
        head, rest = old.split(BEGIN)
        new, agents = head + section + rest.split(END, 1)[1], "updated"
    else:
        new, agents = (old.rstrip() + "\n\n" if old.strip() else "") + section + "\n", "wrote"
    SKILL.parent.mkdir(parents=True, exist_ok=True)
    SKILL.write_text(
        f"---\nname: roboscope\ndescription: {DESCRIPTION}\n---\n\n{text}\n", encoding="utf-8"
    )
    AGENTS.write_text(new, encoding="utf-8")
    written = {SKILL.as_posix(): "wrote", AGENTS.as_posix(): agents}
    print(json.dumps(written) if args.json else "\n".join(f"{v} {k}" for k, v in written.items()))
    return 0
