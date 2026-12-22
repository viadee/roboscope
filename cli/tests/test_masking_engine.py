"""A secret used through a real rf-mcp session. Slow tier: run with `pytest -m engine`."""

import os
import subprocess

import pytest

pytestmark = pytest.mark.engine

SECRET = "s3cr3t-Pa55word"


def test_step_uses_a_secret_by_name_without_any_output_showing_it(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "ROBOSCOPE_ENGINE"}
    env["SHOP_PASSWORD"] = SECRET
    (tmp_path / "targets.toml").write_text('[shop]\nsecrets = ["SHOP_PASSWORD"]\n')

    def roboscope(*args):
        result = subprocess.run(
            ["roboscope", *args],
            check=False,
            capture_output=True,
            encoding="utf-8",
            cwd=tmp_path,
            env=env,
        )
        assert SECRET not in result.stdout + result.stderr
        return result

    try:
        assert roboscope("session", "start", "sec").returncode == 0

        # The value reaches the keyword: the agent's command line holds only the name.
        assert roboscope("step", "--session", "sec", "Get Length", "%{SHOP_PASSWORD}").stdout == (
            f"PASS  {len(SECRET)}\n"
        )
        # A keyword that returns or reports the value has it masked.
        got = roboscope("step", "--session", "sec", "Set Variable", "%{SHOP_PASSWORD}")
        assert got.stdout == "PASS  ***\n"
        fail = roboscope("step", "--session", "sec", "Should Be Equal", "%{SHOP_PASSWORD}", "x")
        assert (fail.returncode, fail.stdout) == (1, "FAIL  *** != x\n")

        # The engine log the CLI points to on errors is masked too.
        log = (tmp_path / ".roboscope" / "sessions" / "sec.log").read_text()
        assert "*** != x" in log and SECRET not in log
    finally:
        roboscope("session", "close", "sec")


def test_the_engine_never_holds_the_server_api_token(tmp_path):
    token = "rbs_engine_must_not_see_this"
    env = {k: v for k, v in os.environ.items() if k != "ROBOSCOPE_ENGINE"}
    env["ROBOSCOPE_TOKEN"] = token

    def roboscope(*args):
        return subprocess.run(
            ["roboscope", *args],
            check=False,
            capture_output=True,
            encoding="utf-8",
            cwd=tmp_path,
            env=env,
        )

    try:
        assert roboscope("session", "start", "tok").returncode == 0
        got = roboscope("step", "--session", "tok", "Set Variable", "%{ROBOSCOPE_TOKEN=absent}")
        assert got.stdout == "PASS  absent\n", got.stdout + got.stderr
    finally:
        roboscope("session", "close", "tok")
