"""Benchmark: does the harness earn its place? On demand only, never in CI.

Each cell gives a headless coding agent (`claude -p`) one process from processes/ and one
variant of tooling, then measures what it left in tests/:
  tokens, cost, duration  from the agent's JSON result, duration on the wall clock
  green_runs              consecutive passing `robot tests` runs against the healthy target (of 3)
  defect_caught           whether `robot tests` fails once the process's defect is injected;
                          only measured for a suite that was green three times

Variants: harness (the roboscope CLI and its skill), rf-mcp (rf-mcp as MCP server),
browser (Playwright MCP, then plain `robot`). Run from the environment that has
robotframework-roboscope, Browser (with `rfbrowser init chromium`) and DatabaseLibrary:

    python cli/benchmark/bench.py --out DIR [--processes order,login] [--variants harness]
           [--runs 3] [--model M] [--budget-usd 5]

Defaults run the full matrix: 5 processes x 3 variants x 3 runs = 45 agent runs.
Put DIR outside any repository: the agent loads project settings and CLAUDE.md from it.
Appends one JSON line per cell to DIR/results.jsonl and rewrites DIR/results.md; copy the
table into results.md here with the stage it belongs to.
Uses fixed ports 8701 (shop) and 8702 (calc); the produced tests name them literally.
"""

import argparse
import contextlib
import json
import os
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROCESSES = ["order", "cancel", "login", "loan", "cart"]
SHOP_PORT, CALC_PORT = 8701, 8702
PASSWORD = "bench-Secret-1"  # the shop's password; agents see only the variable name
ROBOT_TIMEOUT = 300  # seconds per `robot tests` run of a produced suite
FILES = ["Read", "Write", "Edit", "Glob", "Grep"]
# Per variant: allowed tools, MCP servers, the line of the prompt that names the tooling.
# The harness variant also gets targets.toml and `roboscope skill` (see run_cell).
VARIANTS = {
    "harness": (
        ["Bash(roboscope *)", *FILES],
        None,
        "Use the `roboscope` command; its skill tells you how.",
    ),
    "rf-mcp": (
        ["mcp__rf-mcp", "Bash(robot *)", "Bash(sqlite3 *)", *FILES],
        {"rf-mcp": {"command": "robotmcp"}},
        "Explore and try steps with the rf-mcp tools. Run the finished suite with `robot tests`.",
    ),
    # ponytail: Playwright MCP is fetched by npx, unpinned, and its flags were not verified
    # here; pin a version or a local install for repeatable numbers.
    "browser": (
        ["mcp__browser", "Bash(robot *)", "Bash(sqlite3 *)", *FILES],
        {"browser": {"command": "npx", "args": ["-y", "@playwright/mcp@latest"]}},
        "Explore with the browser tools. Run the finished suite with `robot tests`.",
    ),
}
TARGET_MAP = f"""[shop]
technology = "web"
library = "Browser"
addresses = ["127.0.0.1:{SHOP_PORT}"]
secrets = ["SHOP_PASSWORD"]

[shop-db]
technology = "database"
library = "DatabaseLibrary"
addresses = ["file:shop.db"]

[calc]
technology = "web"
library = "Browser"
addresses = ["127.0.0.1:{CALC_PORT}"]
"""
PROMPT = """Build an automated Robot Framework test for the business process below and leave it \
in tests/ in the current directory. It must pass now and fail once the behaviour it checks \
breaks. Nobody answers questions: decide yourself and finish.

Targets:
- shop (web): http://127.0.0.1:{shop}/ , user "clerk", password in the environment variable \
SHOP_PASSWORD; write %{{SHOP_PASSWORD}}, never the value.
- shop database: the SQLite file shop.db in the current directory (DatabaseLibrary, \
`Connect To Database    sqlite3    shop.db`).
- calc (web): http://127.0.0.1:{calc}/
Installed libraries: Browser, DatabaseLibrary. Open the browser with \
`New Browser    chromium    headless=True    channel=chromium`; Playwright's default headless \
shell hangs every Click on this machine.
{how}

{process}"""


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--processes", default=",".join(PROCESSES))
    p.add_argument("--variants", default=",".join(VARIANTS))
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--agent", default="claude", help="the headless agent command")
    p.add_argument("--model", help="passed to the agent as --model")
    p.add_argument("--budget-usd", default="5", help="the agent's --max-budget-usd per cell")
    p.add_argument("--timeout", type=int, default=1800, help="seconds per agent run")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for process in a.processes.split(","):
        for variant in a.variants.split(","):
            for n in range(1, a.runs + 1):
                cell = run_cell(a, process, variant, n)
                with (a.out / "results.jsonl").open("a") as f:
                    f.write(json.dumps(cell) + "\n")
                print(json.dumps(cell), flush=True)
                render(a.out)
    return 0


def run_cell(a, process, variant, n):
    work = (a.out / "cells" / f"{process}-{variant}-{n}").resolve()
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    env = {
        **os.environ,
        "SHOP_PASSWORD": PASSWORD,
        "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}",
    }
    tools, mcp, how = VARIANTS[variant]
    cmd = [a.agent, "-p", "--output-format", "json", "--no-session-persistence"]
    cmd += ["--setting-sources", "project", "--strict-mcp-config", "--permission-mode", "dontAsk"]
    cmd += ["--allowedTools", ",".join(tools), "--max-budget-usd", a.budget_usd]
    cmd += ["--model", a.model] if a.model else []
    if variant == "harness":
        (work / "targets.toml").write_text(TARGET_MAP)
        subprocess.run(["roboscope", "skill"], cwd=work, env=env, check=True, capture_output=True)
    if mcp:
        (work / "mcp.json").write_text(json.dumps({"mcpServers": mcp}))
        cmd += ["--mcp-config", str(work / "mcp.json")]
    prompt = PROMPT.format(
        shop=SHOP_PORT,
        calc=CALC_PORT,
        how=how,
        process=(HERE / "processes" / f"{process}.md").read_text(),
    )
    git = ["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"]
    cell = {"process": process, "variant": variant, "run": n, "date": time.strftime("%F %T")}
    cell["commit"] = subprocess.run(git, capture_output=True, text=True, check=False).stdout.strip()
    with targets(work, env):
        start = time.monotonic()
        result = run_agent(cmd, prompt, work, env, a.timeout)
        cell["duration_s"] = round(time.monotonic() - start, 2)
        usage = result.get("modelUsage", {})
        cell["models"] = sorted(usage)
        cell["usage"] = {k: sum(u.get(k, 0) for u in usage.values()) for k in TOKEN_KINDS}
        cell["tokens"] = sum(cell["usage"].values())
        cell["cost_usd"] = result.get("total_cost_usd")
        cell["turns"] = result.get("num_turns")
        cell["agent_error"] = bool(result.get("is_error"))
        cell["green_runs"] = 0
        has_tests = any((work / "tests").glob("**/*.robot"))
        while has_tests and cell["green_runs"] < 3 and robot(work, env, cell["green_runs"]):
            cell["green_runs"] += 1
    cell["defect_caught"] = None  # a test that is not reliably green proves nothing by failing
    if cell["green_runs"] == 3:
        with targets(work, env, defect=process):
            cell["defect_caught"] = not robot(work, env, "defect")
    return cell


TOKEN_KINDS = ["inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens"]


def run_agent(cmd, prompt, work, env, timeout):
    """The agent's JSON result; on a timeout its whole process group (MCP servers, browsers) ends."""
    agent = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        cwd=work,
        env=env,
        text=True,
        start_new_session=True,
    )
    try:
        out, _ = agent.communicate(prompt, timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(agent.pid, signal.SIGKILL)
        agent.communicate()
        return {"is_error": True, "error": f"agent timed out after {timeout}s"}
    (work / "agent.json").write_text(out)
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"is_error": True, "error": "agent printed no JSON result"}


def robot(work, env, name):
    out = work / ".bench" / f"run-{name}"
    run = [sys.executable, "-m", "robot", "--outputdir", str(out), "--console", "none", "tests"]
    try:
        r = subprocess.run(
            run, cwd=work, env=env, capture_output=True, timeout=ROBOT_TIMEOUT, check=False
        )
    except subprocess.TimeoutExpired:  # ponytail: Browser's node and Chromium may outlive it
        return False
    return r.returncode == 0


@contextlib.contextmanager
def targets(work, env, defect=None):
    """Both fixture targets on their fixed ports for the duration of a `with` block."""
    procs = []
    try:
        for target, port in (("shop", SHOP_PORT), ("calc", CALC_PORT)):
            if listening(port):  # else the tests would run against whatever holds the port
                raise SystemExit(f"port {port} for target {target} is taken by another process")
            cmd = [sys.executable, str(HERE / "targets.py"), target, "--port", str(port)]
            cmd += ["--db", str(work / "shop.db")] + (["--defect", defect] if defect else [])
            procs.append(subprocess.Popen(cmd, env=env))
            deadline = time.monotonic() + 10
            while not listening(port):
                if procs[-1].poll() is not None or time.monotonic() > deadline:
                    raise SystemExit(f"target {target} did not start on port {port}")
                time.sleep(0.05)
        yield
    finally:
        for proc in procs:
            proc.terminate()
            proc.wait()  # the server closes its socket on exit: the port is free again


def listening(port):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
        return True
    except OSError:
        return False


def render(out):
    cells = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    groups = {}
    for c in cells:
        groups.setdefault((c["process"], c["variant"]), []).append(c)
    lines = [
        (
            "| process | variant | runs | median tokens | median s | median USD | 3x green "
            "| defect caught | agent errors |"
        ),
        "|---|---|---|---|---|---|---|---|---|",
    ]

    def median(values, fmt):  # over the cells whose agent finished; an error says nothing
        values = [v for v in values if v is not None]
        return format(statistics.median(values), fmt) if values else "-"

    for (process, variant), cs in groups.items():
        ok = [c for c in cs if not c["agent_error"]]
        lines.append(
            f"| {process} | {variant} | {len(cs)} | {median([c['tokens'] for c in ok], '.0f')} "
            f"| {median([c['duration_s'] for c in ok], '.0f')} "
            f"| {median([c['cost_usd'] for c in ok], '.2f')} "
            f"| {sum(c['green_runs'] == 3 for c in cs)}/{len(cs)} "
            f"| {sum(c['defect_caught'] is True for c in cs)}/{len(cs)} "
            f"| {len(cs) - len(ok)} |"
        )
    (out / "results.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
