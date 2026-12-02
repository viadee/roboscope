# robotframework-roboscope

`roboscope` is a command line harness for building, running and repairing
[Robot Framework](https://robotframework.org) tests with a coding agent such as
Claude Code, GitHub Copilot, Cursor or Codex. The agent does the reasoning; `roboscope`
gives it sessions against the system under test, short digests of pages and failures,
and guard rails. It makes no model calls; it contacts only the targets you allow and,
in server mode, your RoboScope server, so it also works in closed networks.

It is the harness of [RoboScope](https://github.com/viadee/roboscope), a web
application for Robot Framework test management, but it installs into a test
project's own environment without the RoboScope server.

## Install

```bash
pip install robotframework-roboscope
```

Python 3.11 or later, Robot Framework 7.1 or later. Sessions run on
[rf-mcp](https://pypi.org/project/rf-mcp/), which is installed as a dependency. The
libraries your tests use (for example `robotframework-browser` or
`robotframework-databaselibrary`) are installed into the same environment as usual.

## Get started

Run every command from the root of your test project. Each one explains itself with
`--help`, and most accept `--json` for structured output.

```bash
roboscope skill     # write the agent instructions into this project
```

`roboscope skill` writes the instructions for coding agents, matching the installed
version, as a Claude Code skill (`.claude/skills/roboscope/SKILL.md`) and as a marked
section of `AGENTS.md`. Run it again after an upgrade; the rest of `AGENTS.md` is kept.
From then on, ask your agent to build or repair a test.

## Commands

| Command | What it does |
| --- | --- |
| `roboscope targets` | Read the target map `targets.toml`: technology, library, access, allowed addresses, secret names. `roboscope targets add` records a target. |
| `roboscope facts` | OS, Python, Robot Framework, installed libraries, reachability of the map's addresses. |
| `roboscope session start` / `list` / `close` | Manage a session in which single keywords run. |
| `roboscope step KEYWORD ARG ...` | Run one Robot Framework keyword in the session: `PASS output` or `FAIL message`. |
| `roboscope observe` | Digest of the current web page: one line per interactive element with a locator verified unique on the live page, open shadow roots included. With `--target`, the tables and columns of a database target. |
| `roboscope keywords TERM` | Find keywords, project keywords first; `--doc NAME` shows the full documentation. |
| `roboscope run PATH` | Run the tests in a file or directory (`--dryrun` first). Green prints one line; red prints the failure digest. |
| `roboscope failures OUTPUT_XML` | Failure digest of any `output.xml`, grouped by cause, with self-healing suggestions for tests that use RoboScopeHeal's `Heal *` keywords. |

## Guard rails

- Steps reach only the targets and addresses in `targets.toml`. Without a map, only
  BuiltIn steps that touch no target run. A statement that writes to a database runs
  only on a target marked `writes = true`.
- Secrets stay names: steps and test files use `%{NAME}`, the target map declares
  `NAME` as a secret, and `roboscope` prints `***` for its value.
- `roboscope` leaves test files to the agent; only `roboscope failures --apply-heals`
  writes them, and only confirmed suggestions.

## Server mode

With `ROBOSCOPE_URL` and `ROBOSCOPE_TOKEN` (a RoboScope API token) set, the team's
RoboScope server answers: `roboscope keywords TERM --env ID` searches a team
environment, `roboscope failures --run ID` digests a team run, and
`roboscope run PATH --branch B` runs branch `B` as pushed to Git.

## License

Apache-2.0. Built by [viadee Unternehmensberatung AG](https://www.viadee.de).
