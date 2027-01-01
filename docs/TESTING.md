# Testing strategy

Three tiers, ordered by cost. Every test belongs to exactly one tier, and the
backend tier is **derived** from what a test touches (`backend/tests/conftest.py::pytest_collection_modifyitems`)
so nobody has to remember a decorator.

| Tier | Backend (pytest) | Frontend (Vitest) | Where it runs |
|------|------------------|-------------------|---------------|
| **Unit** — no DB, no app, no real subprocess, no network | auto-mark `unit` (≈1200 tests) | pure-TS specs in `src/tests/{utils,types,i18n}` + the `robotTextIO` / `flowConverter` specs | `make test-unit`, mutation-tested |
| **Integration** — real DB/app, real subprocess, real git | auto-mark `db` (TestClient + in-memory SQLite, ≈1200 tests); explicit `slow` (real subprocess / venv / git in `tmp_path`, ≈90 tests); explicit `integration` (real Playwright Chromium, ≈40 tests, opt-in) | component specs mounting Vue (`@vue/test-utils`, 28 files) + pinia store specs | `make test-backend-db`, `make test-backend-slow`, `make test-backend-integration`, `make test-frontend` |
| **E2E** — real backend + Vite dev server + Chromium | — | — | `e2e/` (Playwright, 71 specs, 1 worker), `make test-e2e`, `.github/workflows/e2e.yml` |

The `roboscope` CLI (`cli/`, its own distribution) is integration tier: most of its tests run
the installed `roboscope` command as a subprocess and assert on output and exit code. The
exceptions import the package: the tests of the modules moved from the backend
(`test_run_resolver.py`, `test_selector_*.py`) call those modules directly, and
`test_masking.py` scans the package source for writes that bypass the mask.
Locally: `uv venv <dir> && uv pip install --python <dir> -e cli pytest`, then run
`<dir>/bin/python -m pytest cli/tests` with `<dir>/bin` on `PATH`. CI: Gate 9.
Three opt-in CLI markers: `engine` (a real rf-mcp process; Gate 9 runs it), `database`
(rf-mcp with DatabaseLibrary on an SQLite file; needs
`uv pip install robotframework-databaselibrary`, not run by Gate 9) and `browser`
(rf-mcp plus a real Chromium through robotframework-browser; needs
`uv pip install robotframework-browser` and `rfbrowser init chromium`, plus DatabaseLibrary for
the web-and-database session test; opt-in like the backend's `integration` tier and not run by
Gate 9).

The assistant's e2e specs use the scripted stand-in model (`e2e/fixtures/scripted-model.ts`). The
session part of `assistant-building.spec.ts` also needs the harness's stand-in engine in the
backend (`ROBOSCOPE_ENGINE=standin_engine`, `PYTHONPATH=cli/tests`,
`STANDIN_PAGE=e2e/fixtures/standin-page.json`) and runs only with `E2E_STANDIN_ENGINE=1`, as
`e2e.yml` sets it; without it that test is skipped.

Rules of thumb

- A backend test that takes `db_session` / `client` / `*_user` is `db`; otherwise it is `unit`.
  Marking a module `pytestmark = pytest.mark.slow` opts it out of the fast loop
  (`make test-backend-fast` = `not slow and not integration`).
- `integration` (browser) is excluded by `addopts` everywhere, including CI; run it
  with `make test-backend-integration` on a machine with `playwright install chromium`.
- The TestClient lifespan boots the real app against the app engine. `tests/conftest.py`
  points that engine at a per-xdist-worker SQLite file in the temp dir and sets a
  `SECRET_KEY`, so `pytest -n auto` works without a `.env` and without workers racing
  on `./roboscope.db`.
- Frontend: six specs test copied-inline logic rather than the real module
  (`RobotEditorEscapeRoundTrip`, `RobotEditorIframeRoundTrip`, `RobotEditorSidecarPrune`,
  `views/RecordingLauncherView.targetUrl`, `views/RecordingLiveView.*`). They catch nothing
  in production code and are not worth mutating; migrate them to import the module when touched.

## Mutation testing (unit tier only)

Coverage says a line ran; a mutation score says a test would notice if the line were wrong.
Both tools mutate only pure-logic modules that have dedicated unit specs — DB, HTTP and
Vue code are excluded because mutants there are slow to evaluate and mostly equivalent.

### Backend — mutmut (2.x)

Config: `backend/pyproject.toml` `[tool.mutmut]` (`paths_to_mutate` lists the modules) and
`backend/mutmut_config.py` (a `pre_mutation` hook that narrows the pytest command to the
module's own test files — `tests/<pkg>/test_<module>*.py` plus an explicit extras map).
mutmut is pinned `<3` because mutmut 3 assumes a src-layout and asserts on a package that is
literally named `src`, which this backend is.

```bash
make mutation-backend                                     # all configured modules (minutes)
cd backend && .venv/bin/mutmut run --paths-to-mutate src/encryption.py --rerun-all
cd backend && .venv/bin/mutmut results                    # summary
cd backend && .venv/bin/mutmut show <id>                  # the surviving diff
cd backend && .venv/bin/mutmut html && open html/index.html
```

mutmut 2 mutates the file **in place** (with a backup it restores afterwards) and caches
verdicts in `backend/.mutmut-cache` (git-ignored). If a run is killed hard, `git status`
shows the mutated file; `git checkout` it. `--rerun-all` re-checks every mutant that survived
the focused run against the whole unit tier before reporting it, so a missing entry in the
extras map costs time, not correctness.
Add a new pure module to `paths_to_mutate` when you give it a dedicated unit test file; add
non-conventional test files to `EXTRA_TESTS`.

### Frontend — Stryker

Config: `frontend/stryker.config.json` (`mutate` lists the modules, vitest runner, per-test coverage).

```bash
make mutation-frontend                                           # all configured modules
cd frontend && ./node_modules/.bin/stryker run --mutate src/utils/chartGaps.ts   # one module
open frontend/reports/mutation/index.html                        # HTML report
```

### Reading the score

- **Killed**: a unit test failed on the mutant. Good.
- **Survived**: no test noticed. Either add an assertion or accept it as equivalent
  (e.g. a logging string). Look at the diff before adding a test for the sake of a number.
- **No coverage**: the unit tier never executes that line. Either it needs a test or it
  belongs to a module that should not be in the mutate list.
- Thresholds are informational (`break: null`); nothing in CI gates on the score.

### Measured baseline (2026-10-28, local, 6 cores)

Backend (mutmut, `--rerun-all`, all 25 configured modules, 2517 mutants in one overnight run; `reports/parser.py` re-measured after `test_parser_deep.py` (30 % → 83 %) — budget ~1 h per 250 mutants):

| Module | Killed | Survived | Score |
|--------|-------:|---------:|------:|
| `src/auth/pii_hash.py` | 15 | 0 | 100 % |
| `src/utc_response.py` | 4 | 0 | 100 % |
| `src/auth/return_to.py` | 27 | 4 | 87 % |
| `src/recording/selector_verification.py` | 58 | 10 | 85 % |
| `src/reports/parser.py` | 261 | 52 | 83 % |
| `src/insecure_tls.py` | 23 | 6 | 79 % |
| `src/environments/venv_utils.py` | 113 | 36 | 76 % |
| `src/encryption.py` | 6 | 2 | 75 % |
| `src/debug/dap_protocol.py` | 25 | 9 | 74 % |
| `src/recording/selector_schema.py` | 45 | 20 | 69 % |
| `src/explorer/rf_sections.py` | 40 | 19 | 68 % |
| `src/recording/robot_emit.py` | 154 | 72 | 68 % |
| `src/recording/desktop_selector_synthesis.py` | 61 | 30 | 67 % |
| `src/ai/patch_apply.py` | 59 | 30 | 66 % |
| `src/ai/xray_bridge.py` | 139 | 77 | 64 % |
| `src/debug/output_xml_walker.py` | 47 | 28 | 63 % |
| `src/recording/v2_payload_translator.py` | 100 | 61 | 62 % |
| `src/ai/patch_extractor.py` | 17 | 11 | 61 % |
| `src/execution/resolver.py` (since moved to `cli/src/roboscope/run_resolver.py`, no longer mutated) | 92 | 63 | 59 % |
| `src/recording/selector_synthesis.py` | 156 | 125 | 56 % |
| `src/execution/modifiers/registry.py` | 83 | 74 | 53 % |
| `src/ai/encryption.py` | 3 | 3 | 50 % |
| `src/recording/generator.py` | 52 | 61 | 46 % |
| `src/auth/client_ip.py` | 13 | 16 | 45 % |
| `src/explorer/library_mapping.py` | 49 | 66 | 43 % |
| **all 25 modules** | **1642** | **875** | **65.2 %** |

Frontend (Stryker, 21 min for the configured list, 60.7 % overall):

| Module | Score | Note |
|--------|------:|------|
| `formatDuration.ts` | 100 % | |
| `errors.ts` | 89 % | |
| `healToggle.ts` | 89 % | |
| `formatDate.ts` | 88 % | |
| `robotEnvVars.ts` | 85 % | |
| `effectiveSelector.ts` | 84 % | |
| `chartGaps.ts` | 79 % | |
| `paletteView.ts` | 78 % | |
| `resourcePath.ts` | 77 % | |
| `robotTextIO.ts` | 55 % | 157 uncovered mutants — mostly error-message strings |
| `flowConverter.ts` | 44 % | 179 uncovered mutants — node-layout branches only exercised by Vue-mount specs |

`robotKeywordSignatures.ts` (30 %) and `robotLanguage.ts` (22 %) are deliberately not in the
`mutate` list: they are static tables (keyword signatures, CodeMirror theme/grammar), their
~2300 string-literal mutants cost 98 % of the run time (95 min vs. 21 min) and a surviving
`'#9AA5BF' → ''` tells you nothing.

## CI mapping

| Workflow | Tiers |
|----------|-------|
| `build.yml` (push to main) | backend `unit` + `db` + `slow`, frontend all |
| `phase4-gates.yml` (PRs) | Gate 10 recorder record-and-replay (Linux and Windows, no skips), Gate 2 boot invariant, Gate 3 auth/teams/audit (`db`), Gate 5 full backend + frontend, Gate 4 axe E2E, Gates 6/7 install smoke, Gate 9 CLI wheel in a clean env + `cli/tests` (steps in `cli-gate.yml`) |
| `cli-publish.yml` (tag `cli-v*`) | tag equals CLI version, Gate 9, build + `twine check`, publish to PyPI |
| `e2e.yml` (push + PRs) | E2E |

Mutation testing is a local / on-demand tool, not a gate.

## The assistant's action catalog: classifying an endpoint

Every endpoint under `/api/v1` is either classified in `backend/src/assistant/actions.py` (`CLASSIFICATION`) or lies in an excluded area (`EXCLUDED_AREAS`). `tests/assistant/test_actions.py` fails for a new endpoint until someone decides; an unclassified endpoint is invisible to the assistant. Classify by reading the handler, not the name:

| Class | Means | The assistant |
|-------|-------|---------------|
| `read` | Changes nothing and sends nothing out (a POST that only computes may be read; one that writes a row others see, starts a task, costs money or contacts a host the caller names is not) | calls it at once |
| `change` | Changes something that can be changed back | proposes it; it runs after the user approves it, alone or in a plan |
| `irreversible` | Deletes, overwrites without a way back, cancels, pushes or publishes to a remote, discards local changes, purges, or sends something outside the instance (a webhook) | proposes it; the user approves it on its own, even inside an approved plan |
| `excluded` | Sets or returns a secret, grants a role, is a file upload or a binary/HTML download, or is interactive in a view of its own (recorder, debugger); the reason stands beside it | never sees it |

Pinned invariants: every DELETE is `irreversible`, and the non-DELETE irreversible actions are an explicit list in `test_actions.py` (`IRREVERSIBLE_NOT_DELETE`), so a reclassification shows as a diff. A body field that is a secret and that the action works without goes into `WITHHELD` instead of excluding the whole action. A `change` whose values point at a host (an index URL, a Docker image, a Git URL) is listed in `IRREVERSIBLE_WITH` and becomes `irreversible` when it sets them. An excluded area (beside its reason) or an excluded action (`EXCLUDED_VIEWS`) may name the frontend route where a person does it; the assistant then says "not available in the chat; open <route>" and the chat links it. Webhook changes below `/webhooks/hooks` are gated in the chat (`gate`, #108): unavailable while the flag `assistantWebhooks` is off (registered off), and refused and audited below the floor `features.assistantWebhooks.role` (default admin), when proposed and again when approved (`tests/assistant/test_webhook_actions.py`). If the endpoint dispatches a background task, wrap the task function with `@finishes(kind)` (`assistant/operations.py`) and add the kind to `WHAT`: the conversation then waits for exactly the task its action dispatched and continues when it ends. Parity with the endpoint for each role is tested in `tests/assistant/test_open_actions.py`.
