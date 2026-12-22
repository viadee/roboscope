"""`roboscope run`: a local run, or dry run, that answers with the failure digest."""

import json
import os
import subprocess
import textwrap
from pathlib import Path

RUN = Path(".roboscope") / "run"

SUITE = """\
*** Test Cases ***
Passes
    Log    ok

Fails
    Should Be Equal    actual    expected
"""


def roboscope(cwd, *args):
    return subprocess.run(
        ["roboscope", *args], check=False, capture_output=True, encoding="utf-8", cwd=cwd
    )


def write(tmp_path, text, name="suite.robot"):
    (tmp_path / name).write_text(textwrap.dedent(text))
    return name


def test_failing_run_prints_the_failure_digest_and_exits_non_zero(tmp_path):
    write(tmp_path, SUITE)

    result = roboscope(tmp_path, "run", "suite.robot")

    assert result.returncode == 1
    lines = result.stdout.splitlines()
    assert lines[0] == "1 of 2 tests failed, 1 cause"
    assert f"log: {RUN / 'log.html'}" in lines
    assert "suite.robot:5  Suite.Fails" in result.stdout
    assert "BuiltIn.Should Be Equal  actual  expected" in result.stdout
    assert "actual != expected" in result.stdout
    assert (tmp_path / ".roboscope/run/output.xml").exists()


def test_passing_run_prints_one_short_line(tmp_path):
    write(tmp_path, SUITE.split("\nFails")[0])

    result = roboscope(tmp_path, "run", "suite.robot")

    assert result.returncode == 0
    assert result.stdout == f"1 test passed  output: {RUN / 'output.xml'}\n"
    # output.xml and log.html hold resolved secrets: never in version control.
    assert (tmp_path / ".roboscope" / ".gitignore").read_text() == "*\n"


def test_json_carries_the_digest(tmp_path):
    write(tmp_path, SUITE)

    result = roboscope(tmp_path, "run", "suite.robot", "--json")

    assert result.returncode == 1
    digest = json.loads(result.stdout)
    assert (digest["tests"], digest["failed"]) == (2, 1)
    assert digest["output"] == str(RUN / "output.xml")


def test_dry_run_reports_unknown_keywords_and_wrong_argument_counts_without_running(tmp_path):
    write(
        tmp_path,
        """\
        *** Test Cases ***
        Typo
            Evaluate    open(r'${CURDIR}/ran.txt', 'w')
            Clik    id=buy

        Wrong Count
            Should Be Equal    only one
        """,
    )

    result = roboscope(tmp_path, "run", "suite.robot", "--dryrun")

    assert result.returncode == 1
    assert result.stdout.startswith("dry run: 2 of 2 tests failed, 2 causes")
    assert "No keyword with name 'Clik' found." in result.stdout
    assert "arguments, got 1" in result.stdout  # upper bound differs across RF versions
    assert not (tmp_path / "ran.txt").exists()


def test_clean_dry_run_prints_one_short_line(tmp_path):
    write(tmp_path, SUITE)

    result = roboscope(tmp_path, "run", "suite.robot", "--dryrun")

    assert result.returncode == 0
    assert result.stdout == f"dry run: 2 tests passed  output: {RUN / 'output.xml'}\n"


def test_errors_robot_reports_outside_tests_make_the_run_red(tmp_path):
    write(
        tmp_path,
        """\
        *** Settings ***
        Library    NoSuchLib

        *** Test Cases ***
        Passes
            Log    ok
        """,
    )

    for extra in [(), ("--dryrun",)]:
        result = roboscope(tmp_path, "run", "suite.robot", *extra)

        assert result.returncode == 1, result.stdout
        assert "0 of 1 tests failed, 1 error" in result.stdout
        assert "No module named 'NoSuchLib'" in result.stdout


def test_skipped_tests_are_not_counted_as_passed(tmp_path):
    write(tmp_path, SUITE.split("\nFails")[0] + "\nSkipped\n    Skip    later\n")

    result = roboscope(tmp_path, "run", "suite.robot")

    assert result.returncode == 0
    assert result.stdout.startswith("1 test passed, 1 skipped  output:")


def test_tags_and_variables_select_and_feed_the_run(tmp_path):
    write(
        tmp_path,
        """\
        *** Test Cases ***
        Smoke
            [Tags]    smoke
            Should Be Equal    ${WHO}    agent

        Slow
            [Tags]    smoke    slow
            Fail    must not run

        Other
            Fail    must not run
        """,
    )

    result = roboscope(
        tmp_path, "run", "suite.robot", "-i", "smoke", "-e", "slow", "-v", "WHO:agent"
    )

    assert result.returncode == 0, result.stdout
    assert result.stdout.startswith("1 test passed")


def test_a_path_cannot_smuggle_in_a_robot_option(tmp_path):
    (tmp_path / "evil.py").write_text("raise SystemExit('listener loaded')\n")

    result = roboscope(tmp_path, "run", "--", "--listener=evil.py")

    assert result.returncode == 2
    assert "no such file or directory: --listener=evil.py" in result.stderr
    assert not (tmp_path / ".roboscope").exists()


def test_a_run_robot_cannot_start_reports_robots_error(tmp_path):
    write(tmp_path, SUITE)

    result = roboscope(tmp_path, "run", "suite.robot", "-i", "nosuchtag")

    assert result.returncode == 2
    assert result.stdout == ""
    assert "nosuchtag" in result.stderr


def test_the_digest_holds_characters_outside_the_system_code_page(tmp_path):
    """On Windows the command crashed with a UnicodeEncodeError."""
    suite = "*** Test Cases ***\nPr\u00fcfung \u2192 \u4e2d\n    Fail    kaputt \u2192\n"
    (tmp_path / "suite.robot").write_text(suite, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONIOENCODING"}

    result = subprocess.run(
        ["roboscope", "run", "suite.robot"], check=False, capture_output=True, cwd=tmp_path, env=env
    )

    assert result.returncode == 1, result.stderr
    assert "Pr\u00fcfung \u2192 \u4e2d" in result.stdout.decode("utf-8")
