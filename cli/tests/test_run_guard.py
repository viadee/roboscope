"""`roboscope run` passes every library keyword through the step guard before it executes.

A refusal ends the run: the refused keyword does not execute, later tests do not run, and
the digest names the keyword and the address. The verdict is the one `roboscope step`
gives for the same keyword and arguments.
"""

import os
import subprocess
import textwrap
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent

# A library that touches a "target" and leaves a trace of every call that executed.
SHOP = """\
def go_to(url):
    with open("ran.txt", "a") as f:
        f.write(f"go to {url}\\n")


def connect(*args, **kwargs):
    with open("ran.txt", "a") as f:
        f.write(f"connect {args} {kwargs}\\n")
"""
MAP = '[shop]\naddresses = ["https://shop.test.local", "*.cdn.test.local", "db:5432"]\n'


@pytest.fixture
def env():
    return {**os.environ, "ROBOSCOPE_ENGINE": "standin_engine", "PYTHONPATH": str(TESTS_DIR)}


@pytest.fixture
def roboscope(tmp_path, env):
    (tmp_path / "Shop.py").write_text(SHOP)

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


def suite(tmp_path, *steps, after="Log    later"):
    body = "".join("    " + "    ".join(step) + "\n" for step in steps)
    (tmp_path / "suite.robot").write_text(
        "*** Settings ***\nLibrary    Shop.py\n\n*** Test Cases ***\n"
        f"Touch\n{body}\nLater\n    {after}\n"
    )
    return "suite.robot"


def ran(tmp_path):
    path = tmp_path / "ran.txt"
    return path.read_text() if path.exists() else ""


def test_a_keyword_outside_the_map_ends_the_run_refused_and_does_not_execute(roboscope, tmp_path):
    (tmp_path / "targets.toml").write_text(MAP)
    suite(
        tmp_path,
        ("Go To", "https://shop.test.local/login"),
        ("Go To", "https://shop.prod.example/login"),
        after="Go To    https://shop.test.local/later",
    )

    result = roboscope("run", "suite.robot")

    assert result.returncode == 1
    assert (
        "Shop.Go To refused by the harness guard:\n    https://shop.prod.example/login is not"
        in result.stdout
    )
    assert "Test execution stopped due to a fatal error." in result.stdout
    assert ran(tmp_path) == "go to https://shop.test.local/login\n"


def test_the_same_suite_inside_the_map_runs_and_passes(roboscope, tmp_path):
    (tmp_path / "targets.toml").write_text(MAP)
    suite(
        tmp_path,
        ("Go To", "https://shop.test.local/login"),
        ("Connect", "host=db:5432"),
        after="Go To    https://img.cdn.test.local/a.png",
    )

    result = roboscope("run", "suite.robot")

    assert result.returncode == 0, result.stdout
    assert result.stdout.startswith("2 tests passed")
    assert ran(tmp_path).count("\n") == 3


def test_without_a_map_only_keywords_that_touch_no_target_run(roboscope, tmp_path):
    suite(tmp_path, ("Log", "fine"), ("Go To", "https://shop.test.local"))

    result = roboscope("run", "suite.robot")

    assert result.returncode == 1
    assert "Shop.Go To refused by the harness guard:\n    no target map" in result.stdout
    assert ran(tmp_path) == ""


def test_catching_the_refusal_does_not_let_the_run_go_on(roboscope, tmp_path):
    (tmp_path / "targets.toml").write_text(MAP)
    for wrapped in [
        ("Run Keyword And Ignore Error", "Go To", "https://evil.example"),
        ("Run Keyword And Return Status", "Go To", "https://evil.example"),
        ("Wait Until Keyword Succeeds", "2x", "0s", "Go To", "https://evil.example"),
        ("Run Keyword And Expect Error", "*", "Go To", "https://evil.example"),
    ]:
        suite(tmp_path, wrapped, after="Go To    https://shop.test.local")

        result = roboscope("run", "suite.robot")

        assert result.returncode == 1, wrapped
        assert "https://evil.example is not an allowed address" in result.stdout, wrapped
        assert ran(tmp_path) == "", wrapped

    (tmp_path / "suite.robot").write_text(
        textwrap.dedent(
            """\
            *** Settings ***
            Library    Shop.py

            *** Test Cases ***
            Try
                TRY
                    Go To    https://evil.example
                EXCEPT
                    Go To    https://shop.test.local/caught
                END
            """
        )
    )
    result = roboscope("run", "suite.robot")
    assert result.returncode == 1 and "https://evil.example" in result.stdout
    assert ran(tmp_path) == ""


def test_a_refused_keyword_never_resolves_its_arguments(roboscope, tmp_path):
    # Robot Framework would run the inline Python while resolving the arguments.
    (tmp_path / "targets.toml").write_text(MAP)
    suite(tmp_path, ("Go To", "${{ open('python-ran.txt', 'w') and 'https://shop.test.local' }}"))

    result = roboscope("run", "suite.robot")

    assert result.returncode == 1 and "inline Python" in result.stdout
    assert not (tmp_path / "python-ran.txt").exists()
    assert ran(tmp_path) == ""


def test_keywords_inside_user_keywords_and_run_keyword_are_checked(roboscope, tmp_path):
    (tmp_path / "targets.toml").write_text(MAP)
    (tmp_path / "suite.robot").write_text(
        textwrap.dedent(
            """\
            *** Settings ***
            Library    Shop.py

            *** Variables ***
            ${HOST}    evil.example

            *** Test Cases ***
            Nested
                Open Shop    https://${HOST}/x

            *** Keywords ***
            Open Shop
                [Arguments]    ${url}
                Run Keyword    Go To    ${url}
            """
        )
    )

    result = roboscope("run", "suite.robot")

    assert result.returncode == 1
    assert "https://evil.example/x is not an allowed address" in result.stdout
    assert ran(tmp_path) == ""


# Parity: `roboscope step` (a session step) and `roboscope run` give the same verdict.
PARITY = [
    (("Go To", "https://shop.test.local/login?next=/"), True),
    (("Go To", "https://IMG.cdn.test.local:8443/a.png"), True),
    (("Go To", "%{SHOP_URL}/login"), True),
    (("Connect", "db_host=db:5432"), True),
    (("Connect", "postgresql://user@db:5432/orders"), True),
    (("Connect", "db:5433"), True),  # not recognisable as an address on its own
    (("Go To", "https://shop.prod.example"), False),
    (("Go To", "%{PROD_URL}/login"), False),
    (("Go To", "http://shop.test.local.evil.example"), False),
    (("Connect", "host=db.prod"), False),
    (("Connect", "10.0.0.7"), False),
    # Robot Framework removes the backslash: the host is evil.example.
    (("Go To", "https://shop.test.local\\@evil.example/a"), False),
    (("Connect", "url=https://db:5432\\@evil.example"), False),
    (("Go To", "${{ 'https://' + 'evil.example' }}"), False),
    (("Log", "${TEMPDIR.__class__(1)}"), False),
    (("Evaluate", "__import__('urllib.request').urlopen('http://evil.example')"), False),
]


@pytest.mark.parametrize(("step", "allowed"), PARITY, ids=lambda p: str(p))
def test_a_step_and_a_run_give_the_same_verdict(roboscope, tmp_path, env, step, allowed):
    env |= {"SHOP_URL": "https://shop.test.local", "PROD_URL": "https://shop.prod.example"}
    (tmp_path / "targets.toml").write_text(MAP)
    roboscope("session", "start")

    stepped = roboscope("step", *step)
    suite(tmp_path, step)
    run = roboscope("run", "suite.robot")

    step_refused = stepped.returncode == 2
    run_refused = "refused by the harness guard" in run.stdout
    assert (step_refused, run_refused) == (not allowed, not allowed), (stepped.stderr, run.stdout)
    if allowed:
        assert ran(tmp_path)
    else:
        assert ran(tmp_path) == ""
