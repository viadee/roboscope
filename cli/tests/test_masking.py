"""Secret masking through the command line, against the engine stand-in."""

import ast
import json
import os
import subprocess
from pathlib import Path

import pytest

import roboscope as roboscope_package

TESTS_DIR = Path(__file__).resolve().parent
SECRET = "s3cr3t-Pa55word"
TOKEN = "tok-" + "0123456789abcdef" * 8  # longer than any line budget of a digest
SECRETS = {"SHOP_PASSWORD": SECRET, "API_TOKEN": TOKEN}
# The target map declares which environment variables hold secrets.
TARGET_MAP = '[shop]\nsecrets = ["SHOP_PASSWORD"]\n\n[api]\nsecrets = ["API_TOKEN"]\n'


@pytest.fixture
def env():
    return {
        **os.environ,
        "ROBOSCOPE_ENGINE": "standin_engine",
        "PYTHONPATH": str(TESTS_DIR),
        **SECRETS,
    }


@pytest.fixture
def roboscope(tmp_path, env):
    (tmp_path / "targets.toml").write_text(TARGET_MAP)

    def run(*args):
        result = subprocess.run(
            ["roboscope", *args],
            check=False,
            capture_output=True,
            encoding="utf-8",
            env=env,
            cwd=tmp_path,
        )
        for value in (SECRET, TOKEN[:12], TOKEN[-12:]):
            assert value not in result.stdout + result.stderr
        return result

    return run


def test_returned_secret_is_masked_in_text_and_json(roboscope):
    roboscope("session", "start")

    assert roboscope("step", "Set Variable", SECRET).stdout == "PASS  ***\n"
    out = roboscope("step", "--json", "Set Variable", f"user:{SECRET}").stdout
    assert json.loads(out) == {"status": "PASS", "output": "user:***"}


def test_secret_in_a_failure_message_is_masked(roboscope):
    roboscope("session", "start")

    result = roboscope("step", "Should Be Equal", SECRET, "guess")
    assert (result.returncode, result.stdout) == (1, "FAIL  *** != guess\n")


def test_secret_in_an_error_on_stderr_is_masked(roboscope):
    result = roboscope("failures", f"{SECRET}.xml")

    assert result.returncode == 2
    assert "cannot read ***.xml" in result.stderr


def test_secret_cut_off_by_a_budget_leaks_neither_part(roboscope):
    roboscope("session", "start")

    out = roboscope("step", "Set Variable", "x" * 290 + SECRET).stdout
    assert out == "PASS  " + "x" * 290 + "*** ... [305 chars]\n"
    out = roboscope("step", "Set Variable", "x" * 299 + SECRET).stdout
    assert out == "PASS  " + "x" * 299 + "*** ... [314 chars]\n"
    # A cut without a marker ends the line.
    assert roboscope("step", "Cut Without Marker", "abc" + SECRET).stdout == "PASS  abc***\n"


def test_step_refuses_when_a_secret_of_the_session_is_missing_here(roboscope, env, tmp_path):
    roboscope("session", "start")
    del env["SHOP_PASSWORD"]

    result = roboscope("step", "Set Variable", "%{SHOP_PASSWORD}")
    assert result.returncode == 2
    assert "SHOP_PASSWORD" in result.stderr and "cannot be masked" in result.stderr

    env["SHOP_PASSWORD"] = SECRET
    (tmp_path / "targets.toml").write_text("")  # no longer declared as a secret
    assert roboscope("step", "Set Variable", "x").returncode == 2


def test_secret_with_json_escaped_characters_is_masked_in_json(roboscope, env):
    secret = 'qu"ote\\slash-ü'
    env["SHOP_PASSWORD"] = secret
    roboscope("session", "start")

    out = roboscope("step", "--json", "Set Variable", secret).stdout
    assert json.loads(out) == {"status": "PASS", "output": "***"}
    assert "ote\\\\slash" not in out and "\\u00fc" not in out


LOGS_SECRET = """\
*** Test Cases ***
Login
    Log    using %{API_TOKEN}
    Should Be Equal    %{API_TOKEN}    wrong
"""


def test_secret_logged_by_a_run_is_masked_in_the_failure_digest(roboscope, env, tmp_path):
    (tmp_path / "login.robot").write_text(LOGS_SECRET)
    robot = ["robot", "--outputdir", "results", "--consolecolors", "off", "login.robot"]
    subprocess.run(robot, capture_output=True, env=env, cwd=tmp_path, check=False)
    assert TOKEN in (tmp_path / "results" / "output.xml").read_text()  # the file is not masked

    # The message line is clipped inside the token: the kept part is masked as well.
    assert "    ***…\n" in roboscope("failures", "results/output.xml").stdout
    digest = json.loads(roboscope("failures", "results/output.xml", "--json").stdout)
    assert digest["causes"][0]["message"] == ["***…"]


def test_every_command_masks_a_secret_it_echoes_back(roboscope):
    usage = roboscope("--help").stdout
    commands = usage[usage.index("{") + 1 : usage.index("}")].split(",")
    assert len(commands) >= 4

    for command in commands:
        for extra in [(), ("--json",)]:
            roboscope(command, *extra, SECRET)  # the fixture fails on any leak


# Ways to reach the terminal past the masked streams of `roboscope.masking`.
_RAW_WRITES = {"os.write", "os.system", "os.popen", "os.dup2", "sys.__stdout__", "sys.__stderr__"}
_CHILDREN = {f"subprocess.{f}" for f in ("run", "Popen", "call", "check_call", "check_output")}


def _bypasses(path):
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        name = ast.unparse(node) if isinstance(node, ast.Attribute) else ""
        if name in _RAW_WRITES or name.endswith((".buffer", ".fileno")):
            found.append(f"{path.name}:{node.lineno} {name}")
        if isinstance(node, ast.Assign) and any(
            ast.unparse(t) in {"sys.stdout", "sys.stderr"} for t in node.targets
        ):
            found.append(f"{path.name}:{node.lineno} replaces a standard stream")
        if isinstance(node, ast.ImportFrom) and node.module in {"os", "subprocess"}:
            found.append(f"{path.name}:{node.lineno} hides os/subprocess calls from this check")
        if isinstance(node, ast.Constant) and node.value in {"/dev/tty", "CON", "CONOUT$"}:
            found.append(f"{path.name}:{node.lineno} opens the terminal")
        if isinstance(node, ast.Call) and ast.unparse(node.func) in _CHILDREN:
            given = {k.arg: ast.unparse(k.value) for k in node.keywords}
            if given.get("capture_output") != "True" and not {"stdout", "stderr"} <= given.keys():
                found.append(f"{path.name}:{node.lineno} child process inherits the terminal")
    return found


def test_no_module_writes_past_the_secret_mask():
    package = Path(roboscope_package.__file__).parent
    modules = [p for p in package.rglob("*.py") if p.name != "masking.py"]
    assert len(modules) >= 5

    assert [b for path in modules for b in _bypasses(path)] == []


def test_the_bypass_check_recognises_each_bypass(tmp_path):
    bypass = tmp_path / "bypass.py"
    bypass.write_text(
        "import os, subprocess, sys\n"
        "os.write(1, b'x')\n"
        "sys.__stdout__.write('x')\n"
        "sys.stdout.buffer.write(b'x')\n"
        "sys.stdout = open('x')\n"
        "subprocess.run(['robot'])\n"
        "subprocess.Popen(['robot'], stdout=subprocess.DEVNULL)\n"
        "from subprocess import run\n"
        "open('/dev/tty', 'w')\n"
        "subprocess.run(['robot'], capture_output=True)\n"
        "subprocess.Popen(['robot'], stdout=log, stderr=log)\n"
    )

    assert sorted({b.split()[0] for b in _bypasses(bypass)}) == [
        f"bypass.py:{n}" for n in range(2, 10)
    ]


def test_the_server_api_token_is_masked_like_a_declared_secret(roboscope, env):
    env["ROBOSCOPE_TOKEN"] = "rbs_" + "f00d" * 10
    roboscope("session", "start")

    result = roboscope("step", "Set Variable", "rbs_" + "f00d" * 10)

    assert result.stdout == "PASS  ***\n"
