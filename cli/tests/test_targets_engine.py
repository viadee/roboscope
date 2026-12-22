"""The address guard through a real rf-mcp session. Slow tier: run with `pytest -m engine`.

No browser: the guard decides before the keyword runs, so `Go To` needs no library to be
refused. What this adds over the stand-in: the engine really resolves variables for it.
"""

import os
import subprocess

import pytest

pytestmark = pytest.mark.engine


def test_guard_checks_the_address_the_engine_resolves(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "ROBOSCOPE_ENGINE"}
    env |= {"SHOP_URL": "https://shop.test.local", "PROD_URL": "https://shop.prod.example"}
    (tmp_path / "targets.toml").write_text('[shop]\naddresses = ["shop.test.local"]\n')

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
        assert roboscope("session", "start", "guard").returncode == 0

        refused = roboscope("step", "--session", "guard", "Go To", "%{PROD_URL}/login")
        assert refused.returncode == 2
        assert refused.stderr.startswith("error: https://shop.prod.example/login is not")
        # An allowed address passes the guard; the engine then has no `Go To` (no browser).
        passed = roboscope("step", "--session", "guard", "Go To", "%{SHOP_URL}/login")
        assert passed.returncode == 1 and "Go To" in passed.stdout
    finally:
        roboscope("session", "close", "guard")
