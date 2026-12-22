"""Tests drive the installed `roboscope` command and assert on output and exit code."""

import os
import subprocess
import sys
import tomllib
from pathlib import Path

CLI_DIR = Path(__file__).resolve().parents[1]


def roboscope(*args, env=None):
    return subprocess.run(
        ["roboscope", *args], check=False, capture_output=True, encoding="utf-8", env=env
    )


def test_version_prints_the_package_version():
    expected = tomllib.loads((CLI_DIR / "pyproject.toml").read_text())["project"]["version"]

    result = roboscope("--version")

    assert result.returncode == 0
    assert result.stdout.strip() == f"roboscope {expected}"


def test_help_describes_the_harness_and_its_options():
    result = roboscope("--help")

    assert result.returncode == 0
    assert result.stdout.startswith("usage: roboscope")
    assert "Robot Framework" in result.stdout
    assert "--version" in result.stdout


def test_makes_no_network_calls(tmp_path):
    # Any attempt to open a socket in the roboscope process aborts it.
    (tmp_path / "sitecustomize.py").write_text(
        "import socket\n"
        "def _refuse(*a, **k):\n"
        "    raise SystemExit('network access attempted')\n"
        "socket.socket.connect = _refuse\n"
        "socket.create_connection = _refuse\n"
        "socket.getaddrinfo = _refuse\n"
    )
    env = {**os.environ, "PYTHONPATH": str(tmp_path)}
    guard = subprocess.run(
        [sys.executable, "-c", "import socket; socket.socket().connect(('127.0.0.1', 9))"],
        check=False,
        capture_output=True,
        encoding="utf-8",
        env=env,
    )
    assert "network access attempted" in guard.stderr, "socket guard is not active"

    for args in [(), ("--help",), ("--version",)]:
        result = roboscope(*args, env=env)
        assert result.returncode == 0, result.stderr


def test_without_arguments_prints_help():
    result = roboscope()

    assert result.returncode == 0
    assert result.stdout.startswith("usage: roboscope")
