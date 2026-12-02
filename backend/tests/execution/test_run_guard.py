"""Whole-run guard on the server (#106): a run whose directory holds a target map
(`targets.toml`) passes every library keyword through the harness's step guard; a run
in a directory without one behaves exactly as before.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from roboscope.run_resolver import AdvancedArgError, resolve_run_spec

from src.execution.runners.docker_runner import DockerRunner
from src.execution.runners.subprocess_runner import SubprocessRunner

SHOP = """\
def go_to(url):
    with open("ran.txt", "a") as f:
        f.write(url + "\\n")
"""
SUITE = """\
*** Settings ***
Library    Shop.py

*** Test Cases ***
Touch
    Go To    {url}

Later
    Go To    https://shop.test.local/later
"""
MAP = '[shop]\naddresses = ["https://shop.test.local"]\n'


def _run(repo: Path, url: str, with_map: bool):
    (repo / "Shop.py").write_text(SHOP)
    (repo / "suite.robot").write_text(SUITE.format(url=url))
    if with_map:
        (repo / "targets.toml").write_text(MAP)
    result = SubprocessRunner(venv_path=None).execute(
        repo_path=str(repo), target_path="suite.robot", output_dir=str(repo / "out"), timeout=60
    )
    ran = (repo / "ran.txt").read_text() if (repo / "ran.txt").exists() else ""
    return result, ran


@pytest.mark.slow  # real robot subprocess
def test_a_keyword_outside_the_map_ends_the_run_refused(tmp_path):
    result, ran = _run(tmp_path, "https://shop.prod.example/login", with_map=True)

    assert result.exit_code == 2  # both tests failed
    output = (tmp_path / "out" / "output.xml").read_text()
    assert "Shop.Go To refused by the harness guard:" in output
    assert "https://shop.prod.example/login is not an allowed address" in output
    assert "Test execution stopped due to a fatal error." in output
    assert ran == ""


@pytest.mark.slow  # real robot subprocess
def test_the_same_suite_inside_the_map_runs_and_passes(tmp_path):
    result, ran = _run(tmp_path, "https://shop.test.local/login", with_map=True)

    assert result.success, result.stdout
    assert ran == "https://shop.test.local/login\nhttps://shop.test.local/later\n"


@pytest.mark.slow  # real robot subprocess
def test_a_run_in_a_directory_without_a_map_behaves_as_before(tmp_path):
    result, ran = _run(tmp_path, "https://shop.prod.example/login", with_map=False)

    assert result.success, result.stdout
    assert ran == "https://shop.prod.example/login\nhttps://shop.test.local/later\n"
    assert "--listener" not in SubprocessRunner()._build_command(
        repo_path=str(tmp_path), target_path="suite.robot", output_dir="out"
    )


def test_the_guard_is_added_by_the_harness_only(tmp_path):
    (tmp_path / "targets.toml").write_text(MAP)
    argv = SubprocessRunner()._build_command(
        repo_path=str(tmp_path), target_path="suite.robot", output_dir="out", listeners=["a.B"]
    )
    # The guard is the first listener; a user listener comes after it and cannot replace it.
    assert argv[argv.index("--listener") + 1].endswith("run_guard.py")
    assert argv.count("--listener") == 2
    # User arguments cannot add, name or abbreviate a listener (deny-list unchanged).
    for args in (["--listener", "x.py"], ["--Listener=x.py"], ["--listen", "x.py"]):
        with pytest.raises(AdvancedArgError):
            resolve_run_spec(target_path="suite.robot", advanced_args=args)


def test_docker_runner_refuses_a_guarded_run(tmp_path):
    """The guard cannot load inside the test container: a run whose directory holds a
    target map is refused there instead of running unguarded."""
    (tmp_path / "targets.toml").write_text(MAP)
    runner = DockerRunner(image="example:latest")

    with patch.object(runner, "_get_client") as get_client:
        result = runner.execute(
            repo_path=str(tmp_path), target_path="suite.robot", output_dir=str(tmp_path / "out")
        )

    get_client.assert_not_called()
    assert result.success is False
    assert "targets.toml" in result.error_message and "subprocess" in result.error_message
