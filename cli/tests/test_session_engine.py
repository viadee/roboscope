"""One real session through rf-mcp. Slow tier: run with `pytest -m engine`."""

import json
import os
import signal
import socket
import subprocess
import time

import pytest

pytestmark = pytest.mark.engine


def roboscope(cwd, *args):
    env = {k: v for k, v in os.environ.items() if k != "ROBOSCOPE_ENGINE"}
    return subprocess.run(
        ["roboscope", *args], check=False, capture_output=True, encoding="utf-8", cwd=cwd, env=env
    )


def port_open(port):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
        return True
    except OSError:
        return False


def wait_closed(port):
    deadline = time.monotonic() + 10
    while port_open(port) and time.monotonic() < deadline:
        time.sleep(0.1)
    return not port_open(port)


def test_session_lifecycle_through_rf_mcp(tmp_path):
    record = tmp_path / ".roboscope" / "sessions" / "s1.json"
    try:
        assert roboscope(tmp_path, "session", "start", "s1").stdout == "s1 started\n"

        # State survives between separate CLI calls.
        set_var = roboscope(tmp_path, "step", "--session", "s1", "Set Suite Variable", "${X}", "42")
        assert set_var.returncode == 0, set_var.stdout + set_var.stderr
        got = roboscope(tmp_path, "step", "--session", "s1", "Get Variable Value", "${X}")
        assert got.stdout == "PASS  42\n"

        fail = roboscope(tmp_path, "step", "--session", "s1", "Should Be Equal", "1", "2")
        assert (fail.returncode, fail.stdout) == (1, "FAIL  1 != 2\n")

        long = roboscope(tmp_path, "step", "--session", "s1", "Set Variable", "x" * 5000)
        assert long.stdout == "PASS  " + "x" * 300 + " ... [5000 chars]\n"

        assert roboscope(tmp_path, "session", "list").stdout == "s1  running\n"

        # A dead engine is detected and replaced.
        old = json.loads(record.read_text())
        os.kill(old["pid"], signal.SIGKILL)
        assert wait_closed(old["port"])
        assert roboscope(tmp_path, "session", "list").stdout == "s1  stale\n"
        assert roboscope(tmp_path, "step", "--session", "s1", "Log", "x").returncode == 2
        restarted = roboscope(tmp_path, "session", "start", "s1")
        assert restarted.stdout == "s1 restarted (stale engine replaced)\n"
        ok = roboscope(tmp_path, "step", "--session", "s1", "Set Variable", "back")
        assert ok.stdout == "PASS  back\n"

        # Closing stops the engine and with it every connection it held.
        port = json.loads(record.read_text())["port"]
        assert roboscope(tmp_path, "session", "close", "s1").stdout == "s1 closed\n"
        assert wait_closed(port)
        assert roboscope(tmp_path, "session", "list").stdout == "no sessions\n"
    finally:
        if record.exists():
            roboscope(tmp_path, "session", "close", "s1")
