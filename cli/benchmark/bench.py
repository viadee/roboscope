"""Benchmark: does the harness earn its place? On demand only, never in CI.

Each cell gives a headless coding agent (`claude -p`) one process from processes/ and one
variant of tooling, then measures what it left in tests/:
  tokens, cost, duration  from the agent's JSON result, duration on the wall clock
  green_runs              consecutive passing `robot tests` runs against the healthy target (of 3)
  defect_caught           whether `robot tests` fails once the process's defect is injected

Variants: harness (the roboscope CLI and its skill), rf-mcp (rf-mcp as MCP server),
browser (Playwright MCP, then plain `robot`). Run from the environment that has
robotframework-roboscope, Browser (with `rfbrowser init chromium`) and DatabaseLibrary:

    python cli/benchmark/bench.py --out DIR [--processes order,login] [--variants harness]
           [--runs 3] [--model M] [--budget-usd 5]

Appends one JSON line per cell to DIR/results.jsonl and rewrites DIR/results.md.
Uses fixed ports 8701 (shop) and 8702 (calc); the produced tests name them literally.
"""

import argparse
import json
import os
import shutil
import socket
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROCESSES = ["order", "cancel", "login", "loan", "cart"]
VARIANTS = ["harness", "rf-mcp", "browser"]
SHOP, CALC = 8701, 8702
PASSWORD = "bench-Secret-1"  # the shop's password; agents see only the variable name
FILES = ["Read", "Write", "Edit", "Glob", "Grep"]
TOOLS = {
    "harness": ["Bash(roboscope *)", *FILES],
    "rf-mcp": ["mcp__rf-mcp", "Bash(robot *)", "Bash(sqlite3 *)", *FILES],
    "browser": ["mcp__browser", "Bash(robot *)", "Bash(sqlite3 *)", *FILES],
}
# ponytail: Playwright MCP is fetched by npx and its flags were not verified here; edit
# this line if its browser must run headless or from a local install.
MCP = {
    "rf-mcp": {"rf-mcp": {"command": "robotmcp"}},
    "browser": {"browser": {"command": "npx", "args": ["-y", "@playwright/mcp@latest"]}},
}
HOW = {
    "harness": "Use the `roboscope` command; its skill tells you how.",
    "rf-mcp": "Explore and try steps with the rf-mcp tools. Run the finished suite with `robot tests`.",
    "browser": "Explore with the browser tools. Run the finished suite with `robot tests`.",
}
TARGET_MAP = f"""[shop]
technology = "web"
library = "Browser"
addresses = ["127.0.0.1:{SHOP}"]
secrets = ["SHOP_PASSWORD"]

[shop-db]
technology = "database"
library = "DatabaseLibrary"
addresses = ["file:shop.db"]

[calc]
technology = "web"
library = "Browser"
addresses = ["127.0.0.1:{CALC}"]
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
    cmd = [a.agent, "-p", "--output-format", "json", "--no-session-persistence"]
    cmd += ["--setting-sources", "project", "--strict-mcp-config", "--permission-mode", "dontAsk"]
    cmd += ["--allowedTools", ",".join(TOOLS[variant]), "--max-budget-usd", a.budget_usd]
    cmd += ["--model", a.model] if a.model else []
    if variant == "harness":
        (work / "targets.toml").write_text(TARGET_MAP)
        subprocess.run(["roboscope", "skill"], cwd=work, env=env, check=True, capture_output=True)
    if variant in MCP:
        (work / "mcp.json").write_text(json.dumps({"mcpServers": MCP[variant]}))
        cmd += ["--mcp-config", str(work / "mcp.json")]
    prompt = PROMPT.format(
        shop=SHOP,
        calc=CALC,
        how=HOW[variant],
        process=(HERE / "processes" / f"{process}.md").read_text(),
    )
    cell = {"process": process, "variant": variant, "run": n}
    with targets(work, env):
        start = time.monotonic()
        try:
            agent = subprocess.run(
                cmd,
                input=prompt,
                cwd=work,
                env=env,
                capture_output=True,
                text=True,
                timeout=a.timeout,
                check=False,
            )
            (work / "agent.json").write_text(agent.stdout)
            result = json.loads(agent.stdout)
        except (subprocess.TimeoutExpired, json.JSONDecodeError) as e:
            result = {"is_error": True, "error": str(e)[:300]}
        cell["duration_s"] = round(time.monotonic() - start, 2)
        usage = result.get("modelUsage", {}).values()
        cell["tokens"] = sum(
            u.get(k, 0)
            for u in usage
            for k in (
                "inputTokens",
                "outputTokens",
                "cacheReadInputTokens",
                "cacheCreationInputTokens",
            )
        )
        cell["cost_usd"] = result.get("total_cost_usd")
        cell["turns"] = result.get("num_turns")
        cell["agent_error"] = bool(result.get("is_error"))
        cell["green_runs"] = 0
        has_tests = any((work / "tests").glob("**/*.robot"))
        while (
            has_tests and cell["green_runs"] < 3 and robot(work, env, f"green{cell['green_runs']}")
        ):
            cell["green_runs"] += 1
    cell["defect_caught"] = None
    if has_tests:
        with targets(work, env, defect=process):
            cell["defect_caught"] = not robot(work, env, "defect")
    return cell


def robot(work, env, name):
    out = work / ".bench" / name
    run = [sys.executable, "-m", "robot", "--outputdir", str(out), "--console", "none", "tests"]
    return subprocess.run(run, cwd=work, env=env, capture_output=True, check=False).returncode == 0


class targets:
    """Both fixture targets for the duration of a `with` block."""

    def __init__(self, work, env, defect=None):
        self.args = [(t, port, defect) for t, port in (("shop", SHOP), ("calc", CALC))]
        self.work, self.env = work, env

    def __enter__(self):
        self.procs = []
        for target, port, defect in self.args:
            cmd = [sys.executable, str(HERE / "targets.py"), target, "--port", str(port)]
            cmd += ["--db", str(self.work / "shop.db")] + (["--defect", defect] if defect else [])
            self.procs.append(subprocess.Popen(cmd, env=self.env))
            deadline = time.monotonic() + 10
            while not listening(port):
                if time.monotonic() > deadline:
                    self.__exit__()
                    raise SystemExit(f"target {target} did not listen on {port}")
                time.sleep(0.05)
        return self

    def __exit__(self, *exc):
        for proc in self.procs:
            proc.terminate()
            proc.wait()
        for _, port, _ in self.args:
            while listening(port):
                time.sleep(0.05)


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
        "| process | variant | runs | median tokens | median s | median USD | 3x green | defect caught |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for (process, variant), cs in groups.items():
        cost = [c["cost_usd"] for c in cs if c["cost_usd"] is not None]
        median = statistics.median
        lines.append(
            f"| {process} | {variant} | {len(cs)} | {median(c['tokens'] for c in cs):.0f} "
            f"| {median(c['duration_s'] for c in cs):.0f} "
            f"| {median(cost) if cost else 0:.2f} "
            f"| {sum(c['green_runs'] == 3 for c in cs)}/{len(cs)} "
            f"| {sum(c['defect_caught'] is True for c in cs)}/{len(cs)} |"
        )
    (out / "results.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
