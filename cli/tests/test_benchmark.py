"""The benchmark driver records its four measures for a cell, here with a stand-in agent.

The stand-in writes a Robot Framework test that reaches the shop over plain HTTP, so no
browser and no model are involved. The benchmark itself runs on demand only.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    os.name == "nt", reason="the benchmark driver ends agents by process group (POSIX only)"
)

BENCH = Path(__file__).resolve().parents[1] / "benchmark" / "bench.py"

# Wrong password must be rejected; the `login` defect makes the shop accept any password.
CHECKING = """*** Settings ***
Library    OperatingSystem

*** Test Cases ***
Wrong password is rejected
    ${page}=    Evaluate    urllib.request.urlopen('http://127.0.0.1:8701/login', data=b'user=clerk&password=wrong').read().decode()    modules=urllib.request
    Should Contain    ${page}    Invalid credentials
"""
# Green whatever the shop does: it checks nothing.
HOLLOW = """*** Test Cases ***
Always green
    Log    nothing checked
"""
# Red whatever the shop does: its failure under the defect proves nothing.
BROKEN = """*** Test Cases ***
Always red
    Fail    wrong expectation
"""


def stub_agent(tmp_path, robot_text):
    usage = {"m": {"inputTokens": 10, "outputTokens": 20, "cacheReadInputTokens": 300}}
    result = {"is_error": False, "num_turns": 4, "total_cost_usd": 0.5, "modelUsage": usage}
    script = tmp_path / "agent"
    script.write_text(
        f"#!{sys.executable}\n"
        "import pathlib, sys\n"
        "assert '-p' in sys.argv and 'A wrong password is rejected' in sys.stdin.read()\n"
        "pathlib.Path('tests').mkdir()\n"
        f"pathlib.Path('tests/login.robot').write_text({robot_text!r})\n"
        f"print({json.dumps(result)!r})\n"
    )
    script.chmod(0o755)
    return script


@pytest.mark.parametrize(
    ("robot_text", "green_runs", "caught", "row"),
    [
        (CHECKING, 3, True, "| 1/1 | 1/1 | 0 |"),
        (HOLLOW, 3, False, "| 1/1 | 0/1 | 0 |"),
        (BROKEN, 0, None, "| 0/1 | 0/1 | 0 |"),
    ],
)
def test_a_cell_records_tokens_duration_green_runs_and_the_injected_defect(
    tmp_path, robot_text, green_runs, caught, row
):
    agent = stub_agent(tmp_path, robot_text)
    out = tmp_path / "out"
    result = subprocess.run(
        [sys.executable, str(BENCH), "--out", str(out), "--agent", str(agent)]
        + ["--processes", "login", "--variants", "harness", "--runs", "1"],
        capture_output=True,
        encoding="utf-8",
        check=False,
        env={
            **os.environ,
            "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}",
        },
    )
    assert result.returncode == 0, result.stdout + result.stderr

    [cell] = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    assert cell["process"] == "login" and cell["variant"] == "harness" and cell["run"] == 1
    assert cell["tokens"] == 330 and cell["cost_usd"] == 0.5 and cell["turns"] == 4
    assert isinstance(cell["duration_s"], float)
    assert cell["green_runs"] == green_runs
    assert cell["defect_caught"] is caught
    table = (out / "results.md").read_text()
    assert "| login | harness | 1 | 330 |" in table
    assert row in table
