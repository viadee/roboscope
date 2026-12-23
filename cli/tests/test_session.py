"""Session commands through the command line, against the engine stand-in."""

import json
import os
import subprocess
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent


@pytest.fixture
def roboscope(tmp_path):
    env = {
        **os.environ,
        "ROBOSCOPE_ENGINE": "standin_engine",
        "PYTHONPATH": str(TESTS_DIR),
    }

    def run(*args):
        return subprocess.run(
            ["roboscope", *args],
            check=False,
            capture_output=True,
            encoding="utf-8",
            env=env,
            cwd=tmp_path,
        )

    return run


def test_start_step_in_a_second_call_and_close(roboscope):
    assert roboscope("session", "start").stdout == "default started\n"

    result = roboscope("step", "Set Variable", "hello")
    assert (result.returncode, result.stdout) == (0, "PASS  hello\n")

    assert roboscope("session", "close").stdout == "default closed\n"
    result = roboscope("step", "Set Variable", "hello")
    assert result.returncode == 2
    assert "no session 'default'" in result.stderr


def test_failed_step_prints_the_error_and_exits_1(roboscope):
    roboscope("session", "start")

    result = roboscope("step", "Should Be Equal", "1", "2")

    assert (result.returncode, result.stdout) == (1, "FAIL  1 != 2\n")


def test_step_without_return_value_prints_only_the_status(roboscope):
    roboscope("session", "start")

    assert roboscope("step", "Should Be Equal", "1", "1").stdout == "PASS\n"


def test_long_return_value_is_shortened_to_the_budget(roboscope):
    roboscope("session", "start")

    out = roboscope("step", "Set Variable", "x" * 1000).stdout

    assert out == "PASS  " + "x" * 300 + " ... [1000 chars]\n"


def test_engine_side_truncation_still_reports_the_full_length(roboscope, tmp_path):
    (tmp_path / "targets.toml").write_text("[app]\n")  # a library keyword needs a target map
    roboscope("session", "start")

    out = roboscope("step", "Truncated By Engine").stdout

    assert out == "PASS  " + "y" * 100 + " ... [5000 chars]\n"


def test_sessions_are_named_and_listed(roboscope):
    assert roboscope("session", "list").stdout == "no sessions\n"
    roboscope("session", "start", "web")
    roboscope("session", "start")

    assert roboscope("session", "list").stdout == "default  running\nweb  running\n"
    result = roboscope("step", "--session", "web", "Set Variable", "w")
    assert result.stdout == "PASS  w\n"

    roboscope("session", "close", "web")
    assert roboscope("session", "list").stdout == "default  running\n"


def test_starting_a_running_session_keeps_it(roboscope):
    roboscope("session", "start")

    assert roboscope("session", "start").stdout == "default running\n"


def test_stale_engine_is_detected_and_replaced(roboscope, tmp_path):
    roboscope("session", "start")
    record = tmp_path / ".roboscope" / "sessions" / "default.json"
    record.write_text(json.dumps({"alive": False}))

    assert roboscope("session", "list").stdout == "default  stale\n"
    result = roboscope("step", "Set Variable", "x")
    assert result.returncode == 2
    assert "stale" in result.stderr and "roboscope session start" in result.stderr

    assert roboscope("session", "start").stdout == "default restarted (stale engine replaced)\n"
    assert roboscope("step", "Set Variable", "x").stdout == "PASS  x\n"


def test_engine_start_failure_is_reported(roboscope):
    result = roboscope("session", "start", "broken")

    assert result.returncode == 2
    assert result.stderr.startswith("error: engine exited with code 1")
    assert roboscope("session", "list").stdout == "no sessions\n"


def test_closing_an_unknown_session_fails(roboscope):
    result = roboscope("session", "close", "nope")

    assert result.returncode == 2
    assert "no session 'nope'" in result.stderr


def test_session_names_cannot_escape_the_state_directory(roboscope):
    result = roboscope("session", "start", "../evil")

    assert result.returncode == 2
    assert "invalid" in result.stderr


def test_json_output(roboscope):
    start = roboscope("session", "start", "--json")
    assert json.loads(start.stdout) == {"session": "default", "status": "started"}

    ok = roboscope("step", "--json", "Set Variable", "hi")
    assert json.loads(ok.stdout) == {"status": "PASS", "output": "hi"}

    fail = roboscope("step", "--json", "Should Be Equal", "1", "2")
    assert fail.returncode == 1
    assert json.loads(fail.stdout) == {"status": "FAIL", "error": "1 != 2"}

    listing = roboscope("session", "list", "--json")
    assert json.loads(listing.stdout) == [{"session": "default", "status": "running"}]

    close = roboscope("session", "close", "--json")
    assert json.loads(close.stdout) == {"session": "default", "status": "closed"}


def test_session_state_is_kept_out_of_version_control(roboscope, tmp_path):
    roboscope("session", "start")

    assert (tmp_path / ".roboscope" / ".gitignore").read_text() == "*\n"
