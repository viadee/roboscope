"""`roboscope skill` writes the agent instructions into the test project."""

import re
import subprocess
import tomllib
from pathlib import Path

import pytest

CLI_DIR = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((CLI_DIR / "pyproject.toml").read_text())["project"]["version"]
SKILL = Path(".claude/skills/roboscope/SKILL.md")
BEGIN, END = "<!-- roboscope:begin -->", "<!-- roboscope:end -->"


def roboscope(cwd, *args):
    return subprocess.run(
        ["roboscope", *args], check=False, capture_output=True, encoding="utf-8", cwd=cwd
    )


def test_writes_a_claude_code_skill_and_an_agents_md_section(tmp_path):
    result = roboscope(tmp_path, "skill")

    assert result.returncode == 0, result.stderr
    assert result.stdout == f"wrote {SKILL.as_posix()}\nwrote AGENTS.md\n"
    skill = (tmp_path / SKILL).read_text()
    assert skill.startswith('---\nname: roboscope\ndescription: "')
    agents = (tmp_path / "AGENTS.md").read_text()
    assert agents.startswith(BEGIN) and agents.rstrip().endswith(END)
    body = skill.split("---\n", 2)[2]
    assert body.strip() in agents  # the same instructions in both forms
    assert f"roboscope {VERSION}" in body  # matches the installed version


def test_running_again_updates_both_in_place(tmp_path):
    roboscope(tmp_path, "skill")
    agents = tmp_path / "AGENTS.md"
    own = agents.read_text()
    stale = own.replace(f"roboscope {VERSION}", "roboscope 0.0.0")
    agents.write_text(f"# My project\n\nBuild with make.\n\n{stale}\n## Later notes\nKeep me.\n")
    (tmp_path / SKILL).write_text("old text")

    result = roboscope(tmp_path, "skill")

    assert result.returncode == 0, result.stderr
    assert result.stdout == f"wrote {SKILL.as_posix()}\nupdated AGENTS.md\n"
    text = agents.read_text()
    assert text.startswith("# My project\n\nBuild with make.\n\n" + BEGIN)
    assert text.endswith(END + "\n\n## Later notes\nKeep me.\n")
    assert text.count(BEGIN) == 1 and "roboscope 0.0.0" not in text
    assert own.strip() in text
    assert (tmp_path / SKILL).read_text() != "old text"


def test_appends_the_section_to_an_existing_agents_md(tmp_path):
    (tmp_path / "AGENTS.md").write_text("# My project\nRules.\n")

    roboscope(tmp_path, "skill")

    text = (tmp_path / "AGENTS.md").read_text()
    assert text.startswith("# My project\nRules.\n\n" + BEGIN)
    assert text.count(BEGIN) == text.count(END) == 1


def test_keeps_the_line_endings_of_an_existing_agents_md(tmp_path):
    (tmp_path / "AGENTS.md").write_bytes(b"# Mine\r\nRules.\r\n")

    roboscope(tmp_path, "skill")
    roboscope(tmp_path, "skill")

    data = (tmp_path / "AGENTS.md").read_bytes()
    assert data.startswith(b"# Mine\r\nRules.\r\n\r\n" + BEGIN.encode() + b"\r\n")
    assert data.count(b"\n") == data.count(b"\r\n")


def test_refuses_an_agents_md_that_is_not_utf8(tmp_path):
    (tmp_path / "AGENTS.md").write_bytes(b"caf\xe9\n")

    result = roboscope(tmp_path, "skill")

    assert result.returncode == 2
    assert (
        result.stderr == "error: AGENTS.md is not UTF-8 text; repair it by hand, then run again\n"
    )
    assert (tmp_path / "AGENTS.md").read_bytes() == b"caf\xe9\n"


@pytest.mark.parametrize(
    "broken",
    [f"# Mine\n{BEGIN}\nhalf\n", f"{END}\nx\n{BEGIN}\n", f"{BEGIN}\n{END}\n{BEGIN}\n{END}\n"],
)
def test_refuses_an_agents_md_with_a_broken_section(tmp_path, broken):
    (tmp_path / "AGENTS.md").write_text(broken)

    result = roboscope(tmp_path, "skill")

    assert result.returncode == 2
    assert "AGENTS.md" in result.stderr
    assert (tmp_path / "AGENTS.md").read_text() == broken
    assert not (tmp_path / SKILL).exists()


def test_the_text_covers_the_working_method_and_fits_on_one_screen(tmp_path):
    roboscope(tmp_path, "skill")
    body = (tmp_path / SKILL).read_text().split("---\n", 2)[2]

    assert len(body.splitlines()) <= 60 and len(body) <= 5500  # about 1,400 tokens
    for must in [
        "targets.toml",  # read the target map
        "roboscope observe",
        "roboscope step",
        "roboscope run",
        "--dryrun",  # dry run
        "roboscope failures",  # read the digest
        "--apply-heals",  # repair
        "stop and ask the user",  # the refusal wording the guard rails print
        "%{",  # secrets by name
        "Import Library",  # observe needs Browser loaded
        "Origin:",  # origin note per test case
        "unique",  # self-created or uniquely generated test data
    ]:
        assert must in body, must


def test_every_command_the_text_names_exists(tmp_path):
    roboscope(tmp_path, "skill")
    body = (tmp_path / SKILL).read_text()
    commands = set(re.findall(r"`roboscope ([a-z]+)", body))
    assert commands

    for command in sorted(commands):
        result = roboscope(tmp_path, command, "--help")
        assert result.returncode == 0, f"roboscope {command}: {result.stderr}"
