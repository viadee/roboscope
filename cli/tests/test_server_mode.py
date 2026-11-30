"""`roboscope failures --run`: server mode without a configured server.

The round trip against a real server is tested in the backend
(`backend/tests/execution/test_failure_digest_endpoint.py`).
"""

import os

from test_cli import roboscope


def test_server_mode_without_configuration_says_what_is_missing():
    env = {k: v for k, v in os.environ.items() if not k.startswith("ROBOSCOPE_")}

    result = roboscope("failures", "--run", "7", env=env)

    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr == (
        "roboscope failures: server mode needs ROBOSCOPE_URL and ROBOSCOPE_TOKEN in the environment\n"
    )


def test_output_xml_and_run_are_exclusive(tmp_path):
    result = roboscope("failures", str(tmp_path / "output.xml"), "--run", "7")

    assert result.returncode == 2
    assert "give an output.xml or --run ID" in result.stderr


def test_heals_are_not_applied_from_a_server_run():
    env = {**os.environ, "ROBOSCOPE_URL": "http://127.0.0.1:9", "ROBOSCOPE_TOKEN": "rbs_secret"}

    result = roboscope("failures", "--run", "7", "--apply-heals", env=env)

    assert result.returncode == 2
    assert "--apply-heals works on a local output.xml only" in result.stderr


def test_branch_run_and_team_keywords_need_the_server_configuration():
    env = {k: v for k, v in os.environ.items() if not k.startswith("ROBOSCOPE_")}

    for args in [("run", "tests", "--branch", "fix"), ("keywords", "click", "--env", "3")]:
        result = roboscope(*args, env=env)

        assert result.returncode == 2, args
        assert result.stdout == ""
        assert result.stderr == (
            f"roboscope {args[0]}: server mode needs ROBOSCOPE_URL and ROBOSCOPE_TOKEN "
            "in the environment\n"
        )


def test_server_only_run_options_need_a_branch():
    result = roboscope("run", "tests", "--repo", "1")

    assert result.returncode == 2
    assert "--repo and --env need --branch" in result.stderr


def test_unreachable_server_is_one_line(tmp_path):
    env = {**os.environ, "ROBOSCOPE_URL": "http://127.0.0.1:9", "ROBOSCOPE_TOKEN": "rbs_secret"}

    result = roboscope("failures", "--run", "7", env=env)

    assert result.returncode == 2
    assert result.stderr.startswith("roboscope failures: cannot reach http://127.0.0.1:9")
    assert result.stderr.count("\n") == 1
    assert "rbs_secret" not in result.stderr


def test_credentials_in_the_server_url_are_never_printed():
    env = {
        **os.environ,
        "ROBOSCOPE_URL": "http://alice:pw-in-url@127.0.0.1:9",
        "ROBOSCOPE_TOKEN": "rbs_secret",
    }

    result = roboscope("failures", "--run", "7", env=env)

    assert result.returncode == 2
    assert result.stderr.startswith("roboscope failures: cannot reach http://127.0.0.1:9")
    assert "pw-in-url" not in result.stderr and "alice" not in result.stderr
