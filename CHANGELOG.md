# Changelog

## [Unreleased]

## [0.18.6] - 2027-01-02

### Fixed

- **An update overwrote your files in `examples/`**, such as `flows/recording.robot`, the default
  name of a recording. From now on a release never brings a folder `examples/`. When you update
  from 0.18.5 or earlier to this version, your files stay as they are.

## [0.18.5] - 2027-01-01

### Fixed

- **Run in the editor used the default environment** even if the project has its own. Its packages,
  variables and passwords were missing in the run.

## [0.18.4] - 2027-01-01

### Security

- **Recorder: passwords typed in a web page were written into the test file.** The value now never
  leaves the page; the test types it with `Type Secret` from the environment variable `PASSWORD`.
  Check tests recorded with an earlier version and change passwords you find there.
- Recorder: text such as `${...}` from a recorded page stays text and is never run as a variable.

### Added

- **Recorder: checks by right click.** The menu of the recorder browser adds a check (text, visible,
  checked), a wait or a step such as hovering. It never worked before.

### Fixed

- Recorder: a double click is replayed; it was written with a keyword that does not exist.
- Recorder: typed text longer than 60 characters is no longer cut off, and text with several
  spaces or lines is replayed as typed.

## [0.18.3] - 2026-12-26

### Fixed

- **Recorder: browser recording did not start on a fresh installation**, because the packages ship
  no Chromium. The recorder now opens the Chromium of a test environment, or an installed Chrome
  or Edge, and says what to do if there is none.
- **Recorder: text confirmed with Enter was lost** when the page empties the field (to-do lists,
  chats, searches).
- **Recorder: steps could be saved in the wrong order**, and a click or Enter that changes the
  address inside a single-page app was followed by a needless `Go To`.
- **Recorder: a click that changes its own element** (`Add to cart` becomes `Remove`) keeps the
  element's test id as its selector instead of the text of a neighbour.
- **Recorder: starting a new recording while another one was still open hung** at "Starting
  Chromium"; the old recording is stopped now.
- The Explorer opens the recording that was just saved.

## [0.18.2] - 2026-12-26

### Added

- **Set up the environment from the editor**: a project without an environment shows a button that
  creates the default environment and assigns it to the project, without leaving the file.
- **Rename a test case or keyword in the flow editor**: click its Start node and edit the name.

### Removed

- **The guided tour**: it no longer starts by itself after the first login, and its button in
  the header is gone. The documentation and the welcome page stay.

### Fixed

- The example texts in the "Add Project" dialog follow the interface language.

## [0.18.1] - 2026-12-26

### Fixed

- **Explorer: a new file looked empty after leaving the page and coming back**, and saving
  then would have emptied it. The editor starts with the content of the open file again.
- "Just now" and the other relative times follow the interface language; they were always German.

## [0.18.0] - 2026-12-23

One click on Windows, recording and repairing Windows programs, and recording,
automatic repair and accepting changes in the chat. The new assistant switches are off
after an upgrade; note the entries marked **Behaviour change**.

### Added

- **One click on Windows**: extract the ZIP and double-click `start-windows.bat`. It
  installs RoboScope into its own folder when needed (first start, new release, moved
  folder) and opens the browser. The offline package brings Python 3.12, so the PC needs
  no Python, no admin rights and no internet.
- `scripts/test-e2e-windows.ps1` tests the package from the ZIP to a test report on a PC
  without Python, Node and Git; the release build runs it.
- **Record a Windows application**: the recorder's *Desktop (Windows)* now works. It starts
  the program, records clicks, typing, shortcuts and the wheel with PlatynUI, checks each
  selector in the running application, and writes a test for `PlatynUI.BareMetal`. Passwords
  are never recorded. Only for a browser on the RoboScope computer itself.
- **Repair automatically**: a failed run has a button that lets the assistant find the cause,
  change the test in its workspace and run it until it passes.
- The auto mode of the assistant (`assistantAutonomousBuilding`) is switched at the prompt, on
  the start page too. A change can be proposed only after a run of exactly this change
  passed; the card warns when the tests check less than before.
- **Record in the chat**: ask the assistant to record a test, in the browser or in a Windows
  program. A card starts it, shows the steps as they arrive and saves them; the assistant then
  runs the recording and repairs it.
- **The assistant drives Windows programs**: a session on the desktop of the RoboScope computer,
  only for programs the target map lists (`programs`), only after your click in a browser on
  that computer, and with a button that ends it. Off by default (`assistantDesktop`).
- **Accept all** approves everything that waits in a conversation with one click.
- **Always accept passed changes at once**, a switch of the auto mode: a change goes into the
  project without a click when its last run passed and its tests check no less than before.

### Changed

- **Behaviour change**: in a repository with a target map, a run refuses steps on a Windows
  program the map does not list in `programs`.
- **Behaviour change**: a new installation on Windows listens on `127.0.0.1` only, so
  Windows asks for no firewall permission. A team server sets `HOST=0.0.0.0` in `.env`.
  Existing `.env` files keep their value, and `start-windows.bat` now honours it.

### Fixed

- Windows: the installer reports a failure and stops instead of printing "installed
  successfully"; `stop-windows.bat` and the port check work on non-English Windows, and
  stopping leaves no child processes behind.
- Offline packages (all platforms): test environments could not be created because the
  app did not find the bundled `uv`, and the packages then showed "installing" forever.
- RoboScope did not start on a computer without Git.
- `robotframework-browser-batteries`: Chromium is downloaded after the install or an
  upgrade, and the environment view shows when it is missing; it is not part of that package.
- The self-healing library is installed into test environments from release packages too.
- Windows: runs of another branch, deleting and adding a Git project again, publishing to
  a local remote (`C:\...`), and backslashes in the paths the API and the CLI return.
- The CLI `roboscope` crashed on Windows when a test name, a message or a page held a
  character outside the system code page; piped output is UTF-8 there now.
- The example Git project showed "Sync interrupted" on the very first start.
- The selector check of a run stopped at an ambiguous selector, and showed wrong percentages.
- The failure digest names the element that covers the one to click.
- The assistant rewrote a file again and again, because it did not see what it had written.
- The process examples use the running Python instead of `python3`, `date` and `pwd`.

## [0.17.0] - 2026-12-14

Chat-first RoboScope: the agent harness (#72, PR #88), the Assistant in the chat
(#89, stages C1 and C2) and test building, sessions, publishing and unattended
repair (#102). Every new switch is off after an upgrade; an instance that turns
none of them on keeps working as before, except for the changes marked
**BREAKING** or **Behaviour change** below.

### Added

- **Agent harness CLI `robotframework-roboscope`** (#72, PR #88): a command line
  tool (`roboscope`) for coding agents such as Claude Code, Copilot, Cursor or
  Codex, installed into the test project's own Python environment. Sessions
  against the system under test (`session start/list/close`, `step`), a web page
  digest with verified unique locators (`observe`, regions, open shadow roots), a
  database observer with write protection, keyword search (`keywords`), run and
  dry run answering with a failure digest (`run`, `failures`) including
  self-healing suggestions, the target map `targets.toml` with allowed addresses
  and secret names (`targets`, `facts`), secret masking in every output, server
  mode against a RoboScope server for team environments, team keywords and branch
  runs, and `roboscope skill`, which writes the agent instructions into the project.
  It makes no model calls and sends no telemetry.
- **The CLI on PyPI** (#109): `pip install robotframework-roboscope` once the
  first release is published. `.github/workflows/cli-publish.yml` publishes on a
  tag `cli-v*` by PyPI trusted publishing (no stored token); the owner registers
  the publisher once (release playbook).
- **The Assistant** (#89 C1, flag `assistant`, off by default): after login the
  start page shows a prompt, example tiles and the user's recent conversations
  above the former dashboard. Answers stream, can be stopped, are stored
  privately per user, can be renamed and deleted, and come in the interface
  language. The assistant reads the application through a curated action catalog
  generated from the API schema and shows the application's own building blocks
  (run card, failure digest, repository, environment) linked to their views.
  What it may not do (secrets, roles, identity providers, API tokens, the
  emergency bypass) it answers with the view to open. Token usage per
  conversation, budgets per conversation and per user and day
  (`assistant_tokens_per_conversation`, `assistant_tokens_per_user_day`), a role
  floor (`features.assistant.role`), retention like runs, and a usage table per
  user for administrators (Settings, AI & Generation).
- **Model providers for the Assistant**: an administrator opts each provider in
  ("The assistant may send conversations to this provider"); providers say whether
  the model can call tools. The loop is our own and speaks the Anthropic and the
  OpenAI-compatible formats (OpenAI, OpenRouter, Ollama, LiteLLM); outbound calls
  honour `INSECURE_TLS`.
- **Plans and approvals** (#89 C2): changing actions wait as pending actions until
  the user approves them, singly or as a whole plan; values can be edited before
  approving; deleting and anything irreversible is approved on its own even inside
  an approved plan. Approval is enforced by the server and carries a digest of what
  was shown; pending actions survive a reload. Repositories, checkout and sync,
  environments and packages, runs, schedules and files can be changed through the
  chat. Long operations (runs, builds, clones) continue the conversation when they
  end. Every action is in the audit log with its conversation; blocked and
  declined ones too.
- **A conversation has a page of its own** (#103): `/assistant/<id>`, full window
  height; reload, back and forward keep it.
- **Target map form** (#111): a **Target map** button on each repository edits
  `targets.toml` in a form; `GET` and `PUT /api/v1/repos/{repo_id}/targets`
  validate it with the harness's loader and refuse an invalid map with the reason.
- **Test building in the chat** (#112, #113, #114): the assistant writes in a workspace of its own per conversation and
  repository (a git worktree on `assistant/c<id>`, or a copy of a local folder),
  shows the diff as a building block, and the user accepts it with an approval
  (editor role). It looks at the application in a headless session on the server
  against a target of the target map, after the user approves the start;
  observations show a screenshot to the user (never sent to the model). It dry
  runs what it wrote without asking and runs it after an approval that shows the
  diff; the run's end continues the conversation. It repairs a failed test the
  same way, starting from the failure digest. The workspace tools come with the
  Assistant; sessions, dry runs and runs need the flag `assistantTestBuilding`
  (off by default, role floor `features.assistantTestBuilding.role`, default
  editor). Settings `assistant_sessions_max`
  (3) and `assistant_session_idle_minutes` (15); sessions left by a stopped server
  are cleaned up at the next start. New tiles "Build a test" and "Repair the last
  failed run".
- **Sessions in the tester's browser** (#116, ADR-0009): when the server cannot
  show or reach a target, a session can run in a tab of the user's own browser
  through the RoboScope Chrome extension, executing a fixed subset of Browser
  keywords; the server keeps every guard. Server side: `/api/v1/browser-sessions`
  and `docs/browser-session-protocol.md`.
- **Publishing a change as a pull request** (#118): an approved action pushes the
  workspace branch as `roboscope/assistant-c<id>-<base>` and opens a pull request
  (GitHub) or merge request (GitLab); without a token it pushes the branch and
  links the compare page. A per-repository **Hosting** dialog stores the host kind
  and an access token, encrypted, never shown and never set by the assistant.
- **Unattended repair** (#119, ADR-0008, flag `assistantUnattendedRepair`, off by
  default): a failed scheduled or webhook-triggered run of a repository whose
  editor switched repair on (Hosting dialog) starts a repair in a fixed envelope,
  as that user. It ends in a pull request, a pushed branch or a proposal waiting
  in the conversation, and proposes only when the changed test passed; nothing is
  merged. Limits `assistant_repair_tokens` (200000), `assistant_repairs_per_repo_day`
  (3), `assistant_repair_minutes` (30). The result arrives as a notification, as
  a conversation marked **Unattended**, and as the new webhook event
  `repair.finished`.
- **Whole-run guard** (#106): a run started through the harness gets a listener
  that applies the session step guard to every library keyword before it executes;
  a refusal ends the run naming keyword and address. Locally every real run is
  guarded; on the server every run whose directory holds a `targets.toml`.
- **Webhook actions in the chat** (#108): behind their own flag
  `assistantWebhooks` (off by default) and role floor
  `features.assistantWebhooks.role` (default admin).
- **Operations note**: RoboScope runs as exactly one server process (README, "Run
  as one process"); the conversation lease and stop request are stored in the
  database and a lease not renewed for three minutes frees itself (#105).
- **Autonomous building** (ADR-0010): in a conversation its user can switch on
  autonomous building; starting a session and starting a workspace run then need
  no click. Every guard still runs, a run is first checked like an unattended
  repair's change and falls back to the approval card when the check refuses, and
  accepting the workspace into the repository, publishing and everything outside
  test building still ask. Automatic actions are marked in the chat and audited.
  Flag `assistantAutonomousBuilding` (off by default), role floor
  `features.assistantAutonomousBuilding.role` (default editor).
- **Setting up the assistant from the start page**: while the assistant is not
  ready the start page shows a setup card; for an admin each missing step opens
  the settings at the exact place. Once ready, the sidebar has an Assistant entry.
- **The assistant's answers render as markdown**: headings, lists, tables and code;
  links and raw HTML from an answer are never rendered.
- **`assistant_steps_per_answer`** (default 40): the model calls one answer may
  take. It was fixed at ten, which building a test reached quickly.
- **Browser sessions survive a server restart** and a short network break
  (extension 0.9.1 reconnects for up to 60 seconds). An ended session stays ended.
- **Live run output** in the run detail while a run is pending or running.
- **Masking stored run output**: `POST /audit/masking/run` (admin) masks the
  output of earlier runs with the current secret values.
- **Read-only Flow editor** for users without the editor role on the repository.
- CI: the backend suite also runs on Python 3.13 before a merge.

### Changed

- **Behaviour change: the Explorer follows the repository role** (#104). Viewers
  and runners see no create, rename, delete, save, publish or recorder controls,
  a read-only banner and read-only editors; the server refuses their file writes
  (see Security).
- **Behaviour change: repository names are validated**: one plain folder name,
  no `* ? " < > |`; a Git repository whose folder another repository already uses
  is refused with 409.
- **Behaviour change: `.git` is hidden** in the Explorer tree and can be neither
  read nor written through the Explorer.
- **Behaviour change: webhook actions in the chat are off by default**
  (`assistantWebhooks`); with the flag off the assistant names the Webhooks view.
- **Behaviour change: runs of a repository with a target map are guarded**: a
  library keyword that touches an address outside `targets.toml` ends the run.
  The Docker runner refuses a run whose directory holds a target map, since the
  container cannot load the guard. Repositories without a map run as before.
- **Behaviour change: secret values are masked in run artifacts** (#107): after a
  run, the secret values of its environment (and the hosting tokens) are masked in
  every text file of its output, and `output.xml`, `log.html` and `report.html`
  are produced again from the masked output; run and report text endpoints mask
  on the way out and the live output is masked before it is broadcast.
- **Behaviour change: the run output endpoint** (`GET /runs/{run_id}/output`)
  accepts only `stream=stdout` or `stream=stderr` and needs the read role on the
  run's repository.
- With the Assistant on and a provider opted in, the start page is the prompt; the
  dashboard cards stay below it. Without a provider it is the plain dashboard.
- The CLI's server mode honours `INSECURE_TLS`.
- **The settings page is reworked**: every setting has a name and a description in
  four languages with its key underneath, switches and role pickers replace
  dropdowns and text fields, and tabs, groups and settings follow a fixed order.
  Everything about the assistant sits in the tab "AI & Assistant".
- **Behaviour change: uploading a report needs the runner role.**
- **Behaviour change: runs started for the assistant get an allow-list of the
  server's environment** (no proxy variables: set a proxy on the environment).
  Ordinary runs keep the server's environment without `SECRET_KEY` and
  `DATABASE_URL`.
- The Spec editor validates again, in the browser.
- The report delete control follows the role on the report's repository.

### Fixed

- A branch run (server mode) checks out outside the run output, cleans up, and
  never records a branch it did not run.
- A scoped API token no longer demotes its owner in the database (see Security).
- The unattended repair works on Python 3.13 (Telnet's keywords are denied from a
  fixed list where the library no longer imports).
- Template cells, variable values and suite settings in the Flow editor commit
  on input; text typed while keyword signatures arrived was lost.
- A queued package installation no longer shows as failed.
- Masking no longer aborts on a folder a Docker run left owned by root.
- The assistant is told the browser start form that works headless on macOS, and
  a refused hosting token is reported as such.
- The target map form uses the role on the repository and warns before a save
  drops comments.

### Security

The first seven shipped in 0.16.2 already.

- **Explorer writes need the editor role on the repository**: creating, saving,
  renaming and deleting a file depended only on a login, so a viewer or runner
  could change and delete test files.
- **Path guard by containment**: a string-prefix check let a repository named
  `orders` reach the files of `orders-prod`.
- **`.git` can neither be written nor read** through the Explorer: writing
  `.git/config` could run a command at the next `git status`, reading it showed the
  remote URL with its credentials. The tree no longer lists folders outside the
  repository or `.git`.
- **Repository names cannot place or delete a folder outside the workspace**
  (absolute names or `../`); a local folder is never removed on delete.
- **A new Git repository never clones over another repository's folder** (also
  case-insensitively).
- **A scoped API token no longer demotes its owner**: an administrator who used a
  runner-scoped token once was stored as runner.
- **The old accept job could not write a generated file into `.git`** (the job is
  removed with the generation in this release).
- **An API token cannot drive the chat**: every `/assistant` endpoint answers a
  caller authenticated by API token with 403 (the extension's
  `/browser-sessions` endpoints take the user's token on purpose).
- **Secrets never reach the model**: content is masked with every secret the
  instance holds (environment secrets, webhook signing secrets, provider keys,
  hosting tokens, credentials in URLs) before it is sent or stored; content from
  pages, output and files is passed as data, never as instructions.
- **Run artifacts, run and report endpoints and live output are masked**, and a
  run's output needs the read role on its repository; the archive upload checks
  paths by containment (#107).
- **Harness guard rails**: steps, observations and whole runs reach only the
  addresses of the target map; arguments are checked as Robot Framework will see
  them (unescaped); a guarded run on Robot Framework below 7.1 executes nothing;
  SQL writes only on targets marked `writes`; extended variable syntax refused;
  the CLI never prints credentials from `ROBOSCOPE_URL` and keeps the API token
  off redirects and out of the engine.
- **The change check of unattended repair sees every changed file**: a file whose
  name git quotes (non-ASCII) or a binary file escaped the check and could have
  run a denied keyword.
- Files and folders named after a secret are renamed when run output is masked.
- The observe digest no longer passes a server file path to the model.

### Removed

- **BREAKING: the single-prompt generation is gone** (#115). The Generate and
  Extract Spec dialogs in the Explorer and the endpoints behind them
  (`POST /ai/generate`, `POST /ai/reverse`, `POST /ai/accept`, `POST /ai/validate`,
  `GET /ai/drift/{repo_id}`) are removed, as is the Validate button of the
  `.roboscope` spec editor. Build tests in the chat with the Assistant instead
  (start it from the start page). Failure analysis, patch application, provider
  management, keyword knowledge, the spec editor and the Xray bridge are unchanged.
  Job rows of the old generation stay in the database and still read through
  `GET /ai/status/{job_id}`.

## [0.16.2] - 2026-12-02

### Security

- **Repository folders stay inside the workspace**: a repository name can no longer place or
  delete a folder outside the workspace, and a new Git repository never clones over another
  repository's folder.
- **Explorer path guard**: the guard compared string prefixes, which let a repository reach
  its sibling folders. It now compares resolved paths.
- **`.git` is off limits in the explorer**: the folder can neither be read nor written, the
  tree does not list it, and the AI accept job cannot write a generated file into it.
- **Writing a file needs EDITOR on the repository**, not only the global role.
- **Scoped API tokens**: a request with a scoped token no longer demotes its owner's role in
  the database.

## [0.16.1] - 2026-10-28

### Security

- **Dependency bumps** (Dependabot alerts opened after the 0.16.0 merge, all in
  `backend/uv.lock`): authlib 1.8.0 → 1.9.1 (incl. one critical), dnspython 2.8.0 → 2.9.0,
  msgpack 1.2.2 → 1.2.4. `authlib>=1.9.1` is now the declared floor.

## [0.16.0] - 2026-10-28

### Changed

- **Backend is ruff-clean**: `ruff check` and `ruff format --check` pass over `src/` and
  `tests/` (was ~430 findings and 103 unformatted files). Mechanical pass only — import
  order, `datetime.UTC`, `raise … from`, `contextlib.suppress`, collapsed conditions; no
  behaviour change. E501 / N806 / N817 are now ignored by config (the formatter owns line
  length). `make lint` is green again.

### Added

- **Deep output.xml parser pinned by unit tests**: `tests/reports/test_parser_deep.py`
  covers `parse_output_xml_deep`, the statistics block, defused-parser rejection and both
  `_calc_duration` timestamp formats (written against the mutmut survivors).
- **`INSECURE_TLS=true` for corporate MITM proxies**: one `.env` switch disables
  certificate verification on every outbound path — uv/pip installs, `rfbrowser init`
  (npm + Playwright download), git, in-process HTTP clients (LLM, RF knowledge,
  webhooks, PyPI search, OIDC), the generated Dockerfile and recorder browser
  contexts. Off by default; the startup log warns when it is on. The docs recommend
  `SSL_CERT_FILE` / `NODE_EXTRA_CA_CERTS` / `GIT_SSL_CAINFO` first.
- **Test tiers and mutation testing**: backend tests are auto-marked `unit` / `db`
  (plus explicit `slow` / `integration`), with `make test-unit`, `make test-backend-db`
  and friends. `make mutation` runs mutmut (backend) and Stryker (frontend) over the
  pure-logic modules; `docs/TESTING.md` documents tiers, commands and the measured
  baseline.

### Fixed

- **Undefined CSS token `--color-text-secondary`**: 29 uses relied on six different
  ad-hoc grey fallbacks, several below WCAG AA. All now use the defined
  `--color-text-muted` (#5A6380).

- **In-place upgrade from ≤0.14 broke runs and schedules** (#66): the columns
  `execution_runs.advanced_config`, `schedules.variables` and
  `schedules.advanced_config` existed only in an Alembic revision, which never runs
  on boot. The startup migrations now add them on SQLite and PostgreSQL; a new test
  boots a pre-0.15 schema and checks every model column is present afterwards.
- **Deep links survive a login redirect**: the router guard now sends
  `/login?return_to=…` (the key the SSO flow and backend already use) and also when a
  stale token is detected; the login view honours `return_to` and the old `redirect`.
- **Brand palette passes WCAG AA** (#38): `--color-primary` `#3B7DD8 → #2D63B0`,
  `--color-primary-dark` `#2A5FA8 → #1F4E8C` (5.96:1 on white, 5.54:1 on the page
  background); hard-coded fallbacks and `rgba(59,125,216,…)` tints follow. The
  `color-contrast` axe rule is enabled again in the accessibility gate.
- **E2E config honours `BASE_URL` / `API_URL`**; the never-wired `global-setup.ts`
  is gone. Six frontend specs that tested copied-in logic now import the real code
  (`robotTextIO`, `utils/recorderLaunch`, `utils/recorderPhase`, `router/authGuard`).

### Security

- Dependency bumps for all open Dependabot alerts: Pillow 13, GitPython 3.2.1,
  virtualenv 21.15, filelock 4.2.4, fastmcp 3.4.11, opentelemetry-api 1.45.1
  (backend lockfile); dompurify, vite, `@vitest/mocker`, undici, follow-redirects,
  qs, source-map-js (frontend); undici, serialize-javascript, source-map-js
  (extension).

## [0.15.0] - 2026-09-28

### Added

- **Custom Dockerfile and your own container image**: in an environment's Docker
  section the Dockerfile is now editable. Change the generated one or import your
  own file, save it, and every following build uses it (no packages required);
  "Reset to generated" goes back. Alternatively enter an existing image under
  "Use your own image": it is marked as a custom image, never reported as
  outdated, and pulled on first use; building a RoboScope image again switches
  back. The image must provide `python` with `robotframework` installed (the
  container runs `python -m robot`) plus your test libraries. Both actions need
  the Docker-build permission and are unavailable when package management is
  disabled.
- **Flow Editor checks `%{ENV}` references**: each `%{NAME}` in the "Environment
  variables used" chips and on the node's `%{}` badge is compared against the
  variable names of the repository's environment (its own, else the default).
  Names the environment does not define are marked orange with a tooltip; refs
  with an inline default stay neutral. It is a warning only, since the server's
  own environment may still provide the variable. Only names are read, never values.
- **JUnit/xUnit report export**: "Export JUnit" next to "Export CSV"/"Export JSON"
  (report detail and run panel) downloads `report_<id>_xunit.xml`, Robot
  Framework's own xUnit output converted with `rebot`, for Jenkins, GitLab and
  Azure DevOps test dashboards. Also available as
  `GET /api/v1/reports/{id}/export?format=junit`. Works for uploaded reports and
  Docker runs; returns 404 when `output.xml` is gone (retention) and 422 when it
  cannot be converted. Runs still never emit `--xunit`, and advanced run args
  still reject it.
- **Automatic retries on failure**: the run dialog has a *Retries on failure*
  option (0–3). A run that ends `failed` or `timeout` re-executes the whole run
  until it passes or the retries are used up; passed, cancelled and errored runs
  are never retried. Each attempt is its own run and report, labelled
  "Attempt n of m" in the runs table and run details. A retry of a scheduled run
  stays linked to its schedule, so the next slot never overlaps it. Retries are
  refused together with advanced run options (422).

### Fixed

- **The environment chosen when adding a project was ignored**: the "Default
  environment" picked in the add-project dialog (and "pre-run sync" for Git
  projects) was sent to the server but not stored, so new projects ran against
  the global default environment until someone changed it on the project card.
  Both settings are now saved on creation.

### Removed

- **Inert run options**: `parallel: true` on `POST /runs` now returns 422
  ("Parallel execution is not supported"; `false` is still accepted), and the
  `max_parallel_runs` setting is no longer seeded or shown — the executor has
  always run one task at a time.

## [0.14.0] - 2026-09-24

### Added

- **Run tests with RoboScope's own Python, or import an existing venv**: creating
  an environment now offers three Python sources. *New virtual environment* is
  the previous behaviour. *RoboScope's own Python environment* runs tests with the
  interpreter RoboScope itself was started in, so every library RoboScope ships
  (Robot Framework, Browser, RoboScopeHeal, …) works without building a venv.
  *Import existing virtual environment* points RoboScope at a venv that already
  exists on the server; its Python version is detected by running it. Both new
  sources are Admin-only, are never auto-created and are never deleted from disk
  (deleting the environment only removes it from RoboScope). Uninstalling
  packages from RoboScope's own interpreter is refused, since it could break
  RoboScope itself. Imported interpreters without a bare `python` (Homebrew,
  conda on Windows) are found via `python3` / a root `python.exe`.
- **Scheduled runs actually fire**: schedules could be created, edited and
  toggled, but nothing ever started a run from them. A once-a-minute job now
  starts due schedules, skipping a schedule whose previous run is still pending
  or running and collapsing slots missed during downtime into one run. Cron
  expressions are validated on save (422 instead of silently storing garbage),
  and the schedule list shows *Last run* / *Next run*. A new **Run now** button
  (`POST /schedules/{id}/run`, Runner role on the repo) starts a schedule
  immediately. Scheduled runs never read the schedule's advanced configuration,
  so they cannot bypass the advanced-execution gate.
- **Environment variables reach the test run**: variables defined on an
  environment were stored but never passed to the test process. They are now
  injected into both the subprocess and Docker runner and can be read in suites
  as `%{NAME}`; secrets are decrypted only at injection time. Variables can now
  be edited and deleted (`PATCH` / `DELETE`), not only created. Names that could
  hijack the interpreter (`PATH`, `PYTHONPATH`, `PYTHONHOME`, `LD_PRELOAD`,
  `DYLD_*`, `NODE_OPTIONS`, …) are rejected.
- **Export report results as CSV or JSON**: `GET /reports/{id}/export` and two
  buttons on the report detail view and the run detail panel. Cells that a
  spreadsheet would evaluate as a formula are neutralised.
- **Delete a single report**: previously only "delete all" existed, for Admins
  only. `DELETE /reports/{id}` needs Editor on the report's repository (global
  Editor for uploaded reports) and only removes that report's own folder inside
  the reports directory.
- **Per-file diff in the Publish dialog**: every changed file gets a *Show
  changes* toggle that loads a unified diff against `HEAD` on demand
  (`GET /repos/{id}/diff`). Paths are guarded against traversal and symlink
  escape, git pathspec magic is disabled, and diffs are capped at 200 KB.

### Security

- **Listing environment variables could overwrite stored secrets**: the list
  endpoint masked secret values by writing `********` onto the database row, and
  the request session committed afterwards. Masking now happens on the response
  only; the create response is masked too (it used to return the ciphertext).

### Changed

- **Dependency upgrade**: frontend on Vite 8, Vitest 5, vue-tsc 3,
  TypeScript 5.9, vue-i18n 11, Pinia 4 and Vue Router 5; backend lock refreshed
  (Robot Framework 7.5, FastAPI 0.141, cryptography 50, reportlab 5,
  rf-mcp 0.35, fastmcp 3.4) with raised floors for security-relevant packages;
  Playwright 1.63 for e2e and the Chrome extension (Docker images aligned).
  `npm audit` is clean in all three Node projects.
- **Node 24 LTS** replaces the end-of-life Node 20 in CI and the frontend Docker
  image.

### Fixed

- **Resource keywords still missing from the step dropdown**
  ([#58](https://github.com/viadee/roboscope/issues/58)): 0.13.0 fixed section
  header recognition for the Explorer and the Flow Editor palette, but the
  visual editor's keyword search scans the repository with a second parser that
  kept the old rules. A resource file saved with a UTF-8 byte-order mark (common
  on Windows) or using translated headers such as `*** 关键字 ***` contributed no
  keywords there. It now uses the same header rules and reads files BOM-safe.
  A single Chinese character is now enough to start a keyword search (previously
  two characters were required). On Windows, resource paths reached the Flow
  Editor palette with backslashes, which broke grouping and deduplication.
- **A failed `git pull` was reported as a successful sync**
  ([#36](https://github.com/viadee/roboscope/issues/36)): when git refused a pull,
  for example because an uncommitted edit from the in-app editor would have been
  overwritten, the repository still showed a green "synced" state. The sync now
  ends in an error with git's message, and the local edit stays untouched.
- **Deleting a repository left orphaned data behind**: SQLite does not enforce
  foreign keys, so runs, reports, schedules, recordings and statistics of a
  deleted repository stayed in the database, pointing at a repository that no
  longer existed. They could then be neither deleted nor cancelled, even by an
  Admin. On PostgreSQL the delete failed with a 500 instead. Deleting a
  repository now removes everything that references it, including report files
  on disk. It is refused with a clear message while one of the repository's runs
  is still pending or running. The confirmation dialog says what is deleted.
- **Deleting a schedule with runs failed** on the foreign key; its runs are now
  unlinked first.
- **Deleting a report failed on PostgreSQL** when an AI analysis job referenced
  it; the reference is cleared first.

## [0.13.0] - 2026-07-31

### Added

- **Keyword documentation inline in the Flow Editor palette**: clicking a keyword
  lifts it into the add-bar above the tree, which now shows the keyword's
  documentation and its source (library name, or repo-relative file path for a
  project keyword) right there — choosing between similarly-named keywords no
  longer means opening the doc modal first. libdoc HTML is flattened to text for
  the narrow palette column rather than rendered; BuiltIn docs, which the
  wildcard preload skips, are lazy-loaded on selection and memoized.
- **Project keywords now carry their `[Documentation]`**: the repo keyword parser
  only extracted `[Arguments]`, and project keywords never pass through libdoc,
  so keywords defined in a repo's own `.robot` / `.resource` files had no
  documentation anywhere in the UI. The parser now reads `[Documentation]`,
  joining cells in a row with a space and `...` continuation rows with a newline
  the way Robot Framework does. Keyword lookup consults project keywords ahead of
  libraries, matching the precedence already used for argument signatures.

### Fixed

- **Valid Robot Framework files could show no keywords, tests or tags at all**
  ([#58](https://github.com/viadee/roboscope/issues/58)): the Explorer recognised
  section headers only in their single canonical spelling `*** Keywords ***`.
  Every other form Robot Framework accepts — `***Keywords***`, `* Keywords`,
  `**** Keywords ****`, `*** Keywords` without a closing run, the singular
  `*** Keyword ***`, a leading UTF-8 byte-order mark, and translated headers such
  as `*** 关键字 ***` in a file declaring `Language:` — fell through to a branch
  that *closed* the section instead of opening it. A file using any of them
  parsed and ran perfectly in Robot Framework while RoboScope showed an empty
  keyword palette. The same check backed four surfaces at once, so keyword
  discovery, test-case listing, tag discovery and the file tree's test counts all
  went blank together. Header recognition now lives in one module that mirrors
  Robot Framework's own rules, taking translated section names from Robot
  Framework itself rather than a local table, and deliberately still rejecting
  what RF rejects (tab-padded headers; translated headers with no `Language:`
  declaration) so the Explorer never advertises keywords RF cannot resolve.
  `*** Tasks ***` sections now count towards a file's test count as well.
  The editor's own `.robot` parser had the same blind spot and rendered such a
  file as an empty Flow Editor (its content always survived a save, so no data
  was ever lost); it now accepts the same asterisk and BOM forms. Translated
  headers remain backend-only there, since that needs Robot Framework's
  translation table, which the browser does not have.
- **Adding a keyword from a local resource asked to pip-install it**: picking a
  keyword from a `.robot` resource file that sits in the same directory as the
  open file wrote an invalid `Library    09_database.robot` import and popped the
  "install this package?" dialog. Same-directory resources resolve to a bare
  filename, which the import classifier read as a third-party library name. Import
  classification now recognises every Robot Framework resource-file extension
  (`.robot`, `.resource`, `.txt`, `.tsv`).

## [0.12.1] - 2026-07-20

### Security

- **Advanced-args deny-list bypass (arbitrary code execution)**: freeform
  `robot` arguments were matched against an exact lowercase string list, but
  Robot Framework resolves long options case- and hyphen/underscore-insensitively
  and lets short options carry an attached value. `--Listener`, `--python-path`,
  `-P/path`, `-Vfile.py` and similar variants slipped past the gate and loaded
  code — reachable by an Editor, without the Admin role or code-load consent the
  policy requires. The validator now canonicalises flags the way RF does before
  matching.
- **User-code modifiers ran without code-load consent**: non-curated (user-code)
  pre-run / post-run modifiers loaded arbitrary code via `--prerunmodifier`
  without the explicit server-side consent that custom listeners and the
  file-based levers already required. Consent is now enforced for them too.

### Fixed

- **WebSocket connections no longer exhaust the database pool**: the
  `/ws/notifications` and `/ws/runs/{id}` endpoints held one pooled DB connection
  for the entire lifetime of each open socket, so a handful of concurrent live
  views could starve the pool and stall every HTTP request. The connection is now
  released immediately after the authentication check.

## [0.12.0] - 2026-07-13

### Robot Framework execution configuration (Epic EXEC)

- The **New Run dialog gains a governed "Advanced" section** (Editor and up,
  behind the `executionAdvancedArgs` feature flag): a **variables** key/value
  editor and a **freeform `robot` arguments** field. Arguments are validated by
  a single resolver seam against a three-zone safety model — output-owning and
  code-loading flags (`--outputdir`, `--listener`, `--pythonpath`,
  `--variablefile`, `--argumentfile`, …, including short aliases and
  abbreviations) are **always rejected, for every role** — and are passed as a
  list, never through a shell. Every advanced run is audited.
- **Tag discovery**: include/exclude tag fields now offer the tags actually
  present in your repo's suites as a pick-list (free-typing still allowed).
- **Long name & structural id** of each test are surfaced read-only in the
  report detail view.
- **`__init__.robot` suite-init files** are editable in the editor, with a
  non-blocking warning when an init file declares a `*** Test Cases ***`
  section (which Robot Framework forbids).
- **DataDriver** dynamic test generation from a CSV data source is available
  behind the `executionDataDriver` flag.

### Curated & organization-extensible execution modifiers and listeners

- A **curated registry** of pre-run / post-run **modifiers** and live
  **listeners** with three trust tiers: RoboScope-shipped (vendor), your
  **organization's own** (registered via the `roboscope.modifiers` entry-point
  or a `ROBOSCOPE_MODIFIERS_CONFIG` file — backend config, no UI), and
  admin-gated runtime user code. Post-run modifiers (`--prerebotmodifier`) and
  live listeners are the hook to **push results to a test-management system** or
  emit custom reports as a run finishes — without ever exposing a free-typed
  code-loading flag.
- Admin-only, repository-confined **`--pythonpath`** and **`--variablefile`**
  levers, each behind its own default-off flag and an explicit code-loading
  consent.
- Full in-app documentation (EN/DE/FR/ES) covering the trust tiers, both
  organization-registration mechanisms, and the live-vs-post-run distinction.

### Settings — clarity & safety

- A **sticky "unsaved changes" bar** on the General tab (with a per-row marker,
  a Discard action, and a leave guard) so edits are never silently abandoned
  before the far-below Save button.
- Toggling a feature flag now **takes effect immediately** (no hard reload).
- The **advanced-execution feature flags** appear as toggles under
  Settings → Features (all default off).
- **All settings descriptions and category headers are now localized**
  (EN/DE/FR/ES/ZH) instead of always English.

### Security & permissions hardening (audit sweep)

- **Recording endpoints are repo-scoped**: create / start / stop / cancel /
  delete on a recording now check your effective role **for that recording's
  own repository** (global + team + project grants), not a global role floor.
  A project grant on repo A no longer authorizes acting on repo B.
- **"Cancel all runs"** only cancels runs in repositories the caller holds
  RUNNER (or higher) on, instead of every run on the server.
- The **live run WebSocket** (`/ws/runs/{id}`) rejects unknown run ids and
  tokens of deactivated users instead of accepting the upgrade.
- **Feature-gate denials are always audited**: blocks raised by
  `require_feature` now write the same audit-log entries as package-operation
  blocks (the audit middleware skips ≥400 responses, so gates log themselves).
- **Default-password rotation enforcement got cheaper and stronger**: accounts
  that log in with the well-known default password are flagged for forced
  rotation at login time; the boot-time bcrypt sweep runs once per database
  instead of on every start — removing a multi-second, O(users) hang from
  backend startup.

### Reliability & fixes

- **Duplicate-work guards**: a second click on Docker image build or git sync
  while one is already in flight no longer starts a duplicate build/sync.
- **`/health`, the boot banner and the startup log report the real version**
  again (they had been stuck at "0.10.0" since that release).
- **Environments created via the UI get their venv (and the vendored
  self-healing library) immediately** — previously only the
  "default environment" setup path seeded them.
- **Login no longer overwrites what you're typing**: the demo-credential
  prefill only fills empty fields, so a fast typist can't be silently logged
  in as the seed admin.
- **Cancelling a run near its natural end is filed as CANCELLED**, not
  FAILED, in both the subprocess and Docker runners.
- **Timestamps from the API are parsed as UTC everywhere** — relative times
  ("2 hours ago") no longer jump by your UTC offset in views that parsed
  naive timestamps directly.
- **Flow editor**: trailing comments on a step survive the flow-node
  round-trip; curated **listeners** validate correctly in the Advanced run
  section.

### Developer experience

- The backend test suite runs in ~6 minutes (was over 3 hours — the
  default-password sweep ran per test); `make test-backend-fast` gives a
  parallel sub-minute loop that skips subprocess/venv/browser-spawning tests.

## [0.11.0] - 2026-06-19

### Flow Editor — your repository keywords are first-class

- A dedicated, top-pinned **"Your resources"** section groups the keywords from
  your repo's `.robot`/`.resource` files (file glyph + relative-path subtitle),
  separate from the library list; the imports panel now splits into distinct
  **Resources** and **Libraries** lists.
- Inserting a resource keyword shows a **localized import-confirmation toast**
  (the auto-`Resource`-import is no longer silent) and **pre-fills the node's
  required argument slots** from the keyword's `[Arguments]` signature.
- Long keyword names get a **hover tooltip** (full name) and stay legible; a new
  **sort control** (Most used / A–Z / Imported first) and a **"what's shown"
  filter** with an *adaptive default* (hides not-installed example libraries for
  repos that already have an environment and a non-trivial test file) let you
  shape the palette. All choices persist.
- Fixed a duplicate where a repo's resource keywords appeared both under
  "Your resources" and again as a library group.

### Explorer — quiet, repo-scoped keyword loading

- Keyword data is now cached **per repository**: switching files no longer
  re-invalidates and refetches the whole keyword set every time (it only
  refreshes on real changes — imports added, package installs, saves).
- The "Loading keywords…" indicator is now a **subtle slim line** instead of a
  prominent bar, and only appears on first repo open.

### Deployment governance (Epic GOV)

- Operators can **lock down feature areas per deployment** — first up, package
  management. Flags resolve **ENV > DB > default-on**; enforcement is
  per-endpoint (a disabled feature returns **403 even for admins**) and audited.
  A token-guarded `useFeatureFlags()` gates the UI; an env override locks the
  matching Settings toggle.

### Robot Framework execution config (Epic EXEC)

- The **New Run dialog exposes Include/Exclude tags**, threaded to the existing
  `robot --include/--exclude` runner.

### AI provider & output (Epic AIX)

- Added a **LiteLLM** provider type (gateway to many models) and a
  **verbosity control** for AI failure analysis.

### Security

- Cleared **all open Dependabot advisories**: `cryptography` → 49.0.0,
  `PyJWT` → 2.13.0, `starlette` → 1.3.1 (with `fastapi` → 0.137.2 and
  `robotframework-roboview` → 1.0.0), and `dompurify` → 3.4.11
  (GHSA-cmwh-pvxp-8882).

### CI / Docs

- New **i18n & docs consistency** gate keeps EN/FR/ES documentation subsections
  in lockstep so a section can't ship in one language but not the others.

## [0.10.0] - 2026-06-17

### Flow Editor — control-structure authoring

- Added **EXCEPT** and **FINALLY** palette items, and adding a **TRY** now
  scaffolds `TRY → EXCEPT → END` so the block is valid Robot Framework the
  moment it is added (a bare `TRY … END` is a syntax error and could not be
  completed through the UI before). New E2E coverage builds IF/ELSE and
  TRY/EXCEPT through the Flow Editor and asserts they land cleanly in the
  Code tab, on disk after Save, and across a reload.

### AI failure analysis — localized output + one-click fixes

- The analysis now runs in the **frontend's current language** (EN/DE/FR/ES/ZH);
  prose is translated while code, keywords, and patches stay verbatim.
- Suggested unified-diff patches can now be **applied automatically** with one
  click. The backend applies them context-first and refuses (HTTP 422) when the
  hunks no longer match the file, so a stale patch can never corrupt a test.
- The analysis is **scoped to its execution/report** — it no longer lingers
  when switching to a different run, and is discarded on leave.

### Statistics

- The **success-rate-over-time** chart now renders one slot per calendar day:
  days without executions keep their width and show a faint baseline instead of
  collapsing the gap, so the time axis is continuous and evenly spaced.

### Internationalization

- **Complete Simplified Chinese (中文)** translation — every section of the UI
  is now translated. Previously only high-traffic sections were covered and the
  rest fell back to English; zh still deep-merges over en so future keys resolve
  until translated.

### Security & CI

- Bumped **fastmcp to >=3.2.4,<4** and cleared all remaining open Dependabot
  advisories (closes #35).
- Added a **Windows online-install smoke gate** to the Phase 4 release gates (#49).

### Self-healing library distribution model

- **`robotframework-roboscopeheal` now visible + installable from
  the Package Management UI.** The library is added to the
  `/api/v1/environments/packages/popular` list with a new
  `shipped_with_roboscope: true` flag. The Environments view renders
  a blue "ships with RoboScope" / "mit RoboScope ausgeliefert" badge
  on entries that carry the flag (translated in EN/DE/FR/ES).
- **Install resolution: vendor for default, PyPI for explicit
  pins.** The install path (`environments/tasks.py::install_package`)
  now consults a `_SHIPPED_VENDOR_PACKAGES` registry. When the UI
  asks to install a shipped package WITHOUT specifying a version,
  the install resolves to the on-disk vendored source tree
  (`backend/vendor/<dir>/`) and the wheel is built from there. An
  EXPLICIT version request bypasses the vendor and goes to PyPI —
  that's the "I want to upgrade past what RoboScope ships" path.
  Today this means a no-version click installs heal 0.2.1 from the
  bundled tree; tomorrow (once PyPI carries the package) a pinned
  `0.4.0` request fetches PyPI as expected. No code change needed
  at flip-time other than potentially removing entries from the
  registry when a vendored library is replaced by a hard PyPI
  dependency. Backend test pin in
  `test_tasks.py::test_shipped_no_version_installs_from_vendor_path`
  + `test_shipped_with_version_goes_to_pypi`. Registry contract
  pinned in `test_vendored_heal_auto_install.py` (case-insensitive
  lookup, missing-vendor-dir warns + falls back to None).

### Recorder lifecycle visibility (RECORDER-VIS epic)

- **RECORDER-VIS-1 — lifecycle SSE events + Restart browser.** The
  Live recording view now shows what the recorder is actually
  doing instead of an ambiguous "Connecting…" badge. The backend
  SSE `/commands` stream carries a new `event: lifecycle` channel
  alongside the existing `event: command` channel; `v2_recorder_
  task` emits four phases as it boots and runs:
  - `browser_starting` — right before `pw.chromium.launch(...)`.
  - `browser_ready` — after the initial `page.goto` (or
    `new_page` when there is no target URL) — the user can click
    and see events.
  - `browser_restarting` — emitted by the new
    `POST /recordings/sessions/{id}/restart-browser` endpoint
    just before it tears the current task down.
  - `browser_crashed` — emitted in `_on_disconnect` when the
    browser dies without a prior user stop, and from the outer
    `except` wrapper with the exception message when the
    Playwright loop raises (e.g. missing `$DISPLAY` on a Linux
    server).
  `RecordingLiveView.vue` consumes the channel, renders a phase
  pill + live `mm:ss` uptime counter once ready, and offers an
  always-visible "Restart browser" button enabled in
  `browser_ready` / `browser_crashed` and disabled during the
  transient `browser_starting` / `browser_restarting` phases.
  Captured commands are preserved across a restart — the in-
  process FIFO is keyed by session id, not task id, so the new
  task slots into the same queue + DB row.
- Internal: `v2_command_queue` generalised to a heterogeneous
  `RecordedCommand | LifecycleEvent` stream via the new
  `iterate_events()` iterator. `iterate_commands()` is kept as a
  filter-only wrapper for backward compatibility. The recorder
  task wrapper moved its terminal-status update
  (`_mark_status(COMPLETED)`) out of the inner `_recorder_loop`
  and into the wrapper so it can distinguish stop-for-restart
  (skip mark, keep queue) from clean stop (mark, finalise).
- 14 new backend tests in `test_v2_recorder_vis.py` cover the
  queue's heterogeneous yield order, `signal_restart_v2`
  behaviour, the restart endpoint's 404 / 403 / 409 / 501 paths
  plus two happy-path branches (with and without a live task),
  and end-to-end SSE multiplexing of `event: lifecycle` +
  `event: command` over the streaming response. 17 frontend
  tests in `RecordingLiveView.lifecycle.spec.ts` pin the
  state-machine transitions across every lifecycle entry point,
  the command-first fallback, and the `mm:ss` uptime formatter.
- i18n complete in EN/DE/FR/ES.

### Self-Healing opt-in ergonomics (HEAL epic)

- **HEAL-1 — per-step toggle in the Flow Editor.** When the
  currently selected keyword step is one of the 13 RoboScopeHeal-
  supported Browser keywords (Click, Fill Text, Hover, Press Keys,
  Wait For Elements State, Upload File, Check Checkbox, Uncheck
  Checkbox, Select Options By, Get Text, Get Element Count,
  Drag And Drop, Type Text), the detail panel renders a
  *Self-Healing* checkbox. Toggling rewrites that single step's
  keyword name (`Click` ↔ `Heal Click`) via the form path — never
  via raw-text regex — and adds or removes the bare
  `Library    RoboScopeHeal` row in Settings based on whether any
  Heal* keyword is left in the file. A user-configured library
  row (`Library    RoboScopeHeal    budget=…`) is always
  preserved.
- **HEAL-2 — suite-level toggle in the editor toolbar.** A
  `Self-Healing: On / Off` button next to the `.robot` badge,
  visible only when the file contains heal-able keywords. One
  click promotes every supported Browser keyword to its Heal
  variant (and adds the library import); one more click reverts.
  Operates through the same parsed-form path as HEAL-1 — every
  rewrite is a one-line source diff the user reviews and saves
  explicitly. The existing `no-heal` Robot tag is still the
  per-test runtime opt-out layered on top of this source choice.
- Both toggles share the new `frontend/src/utils/healToggle.ts`
  utility (`HEAL_VARIANTS` map + `applyHealToForm` rewrite
  function), pinned by 42 unit tests covering the 13-keyword map,
  library-row idempotence, the `Run Keyword    Click ...`
  edge case (keyword-as-argument is never rewritten), Heal-
  prefixed user keywords outside the supported set (e.g.,
  `Heal Login`) being left alone, and immutability of input
  forms. i18n complete in EN/DE/FR/ES.

## [0.9.0] — 2026-05-06

Headline: a substantial round of UX polish + stabilization driven
by hands-on user testing — Flow Editor, Recorder, Reports, Repos
and Dashboard all touched.

### Security

- New `SECURITY.md` documenting the disclosure process, supported
  versions, and known third-party advisories. Three open Dependabot
  alerts on `fastmcp 2.14.x` (transitive via `rf-mcp`) are
  documented as not exploitable in RoboScope's usage — none of
  the vulnerable APIs (`OpenAPIProvider`, `OAuthProxy`,
  `gemini-cli`) are reached. Tracked for the bump in #35.
- `picomatch` advisory (GHSA-3v7f-55p6-f55p) closed via top-level
  override pinning `>= 4.0.4`; `follow-redirects` advisory closed
  by the axios 1.16 bump merged from main.

### Dashboard rebuild

The landing page is now a card grid pointing into every navigable
section of the app (Repos, Explorer, Runs, Stats, Recorder,
Environments, Docs, Settings) plus a "Tip of the day" card that
rotates through 30 RoboScope-specific tips daily. The previous
KPIs / recent-runs / repo-grid layout is retired — KPIs and
recent-runs live under their dedicated views (Stats, Runs).

### Default "Robot Framework Examples" git project

First-time users get a ready-to-use reference suite seeded on
startup: <https://github.com/raffelino/robot-framework-examples>
— public repo, Apache-2.0, 61 headless tests covering BuiltIn,
Collections, String, DateTime, OperatingSystem, Process,
RequestsLibrary, Browser (headless), DatabaseLibrary plus
control-flow + templates + setup/teardown + variables-file +
custom-library concepts. Auto-sync is off by default; manual sync
button still works.

### Recorder — visibility-aware selector verification

The Story S.3 verifier evolved beyond uniqueness:

- `LocatorFactory` now returns `MatchInfo(total, visible, actionable)`
  rather than a plain count. Playwright resolves each candidate's
  visibility + enabled state in one `evaluate_all` round-trip per
  candidate (was N×2 RPC calls before — pushed e2e budgets past
  30 s).
- Candidates rank by `actionable_rank` (0 = gold, 1 = visible-only,
  2 = hidden, 3 = unverified-multi) then quality_score — gold
  candidates always sort before disambiguated multi-match ones.
- Penalty schedule: visible-but-disabled −5; total ≥ 1 visible 0
  −25 (kept as fallback for auto-heal but always loses to a
  visible alternative).
- Page-level scrolls (no element captured) are dropped — Browser
  library's `Scroll To Element` requires a selector and crashed
  replay with "expected 1 argument, got 0".
- Targeted-keyword-without-selector lines are now emitted as pure
  RF comments (`# RBSCOPE: dropped …`) instead of
  `<Keyword>    # WARNING:` (which RF parsed as a zero-arg call
  and crashed at replay).

### Reports — clickable HTML report + Detailbericht merge

- Run-Detail panel and standalone `/reports/<id>` view now ship
  the keyword tree (formerly the "Detailbericht" tab) inside the
  summary tab so the deep view is one scroll away rather than a
  tab click. HTML Report keeps its own tab.
- The HTML report's iframe loads from
  `/api/v1/reports/{id}/assets/report.html?at=<token>` (302 from
  the legacy `/html` endpoint) so JS-driven navigation
  (`location.href = "log.html#xxx"`) lands at the right path.
- HTML files served by the asset endpoint get a `<base href>`
  injection carrying a freshly minted asset token + a
  fragment-fix script for `<a href="#…">` clicks. Clicking on a
  test row now opens its log, no more "authentication required".
- Two new "↗ open in new tab" affordances: one on the
  Detailbericht header (opens `/reports/<id>/detailed`, a minimal
  layout that renders ONLY the keyword tree), one on the HTML
  Report tab (pops the iframe URL out).

### Repos — UX and stability

- Clicking a repo name or URL/path in the Repos card now jumps
  straight into the Explorer for that project.
- New `(i)` info pills next to Sync / Auto-Sync / Pre-Run-Sync
  with click-toggle popovers explaining each term.
- Auto-recovery for stale `sync_status='syncing'` rows: the
  5-min auto-sync tick now scans for rows with
  `updated_at < now − 10 min` and resets them to `error` with a
  clear message so the user is no longer stuck waiting for a
  backend restart.

### Flow Editor — many small fixes

- Backspace (Mac) / Delete (Win/Linux) on a selected node deletes
  it.
- Library palette categories sort by usage in the current file —
  the libs you use most bubble to the top.
- Project: category for the currently-open file is pinned to the
  top of the palette and badged "this file".
- Switching files auto-collapses the palette; explorer keyword
  refresh re-collapses too — palette always opens condensed.
- Selected element gets a thicker primary-color outline + halo +
  10 % tint background.
- "+" palette add inserts directly after the selected node, not
  at the bottom.
- Adding the first return-variable to a `keyword` step
  auto-promotes it to `assignment` syntax (`${var}=  Keyword …`);
  removing the last var flips it back.
- Detail panel spans the full canvas height; left-edge resizer
  lets the user widen it for keywords with many arguments.
- Library auto-imports trigger after save (not before), and the
  RF-bundled set (Collections, String, DateTime, …) is no longer
  filtered from libdoc introspection — explicitly imported
  bundled libs now show their full keyword surface, not the
  curated 10-keyword "(examples)" subset.
- Keyword doc modal renders libdoc HTML output directly; doc cap
  raised from 200 → 4000 chars; `doc_format` field now flows
  through search-keywords schema → router → store → modal.

### Code Editor

- `\#` is now treated as a single escape token; the inline
  comment regex no longer eats the rest of the line after a
  backslashed hash.

### Stats / Heal-rate

- Heal-rate KPI card moved from the top of Overview to the bottom
  (under Flaky Tests). Lila gradient and accent border replaced
  with the standard card chrome — the card reads as one of N
  stats rather than a hero metric.

### Navigation

- Identity Providers and Teams entries are marked `preview` in
  the sidebar (small accent pill) — features are still in active
  development.

---

Older work that landed during the same release window
(`feat/recorder-and-bmad` branch) follows.

### Recorder quality (loop session 2026-04-29 evening)

Landed as 14 commits all driven by hands-on user testing on
heise.de. The flow:

1. **Stuck-recorder reset button** (`b8fb5ff`) — new "Reset stuck
   recordings" panic button on the launcher view. Idempotent
   `POST /recordings/sessions/reset` cleans up any DB rows in
   `RECORDING` for the current user (graceful stop signals + force
   to `CANCELLED`). For the case where the recorder thread crashed
   but the DB and orphan Chromium are still around. 5 backend tests.
2. **Cross-origin iframe capture** (`feb0029`) — Sourcepoint /
   OneTrust / TCF consent banners live in cross-origin iframes; the
   capture script aborted in non-top frames and silently dropped
   every cookie-accept click. Now runs in every frame, tags payloads
   with `frame_url`, emitter wraps the active selector with
   `iframe[src*="<host>"] >>> <inner>` (Browser-library cross-frame
   piercer). 12 tests.
3. **Iframe-origin chip in RecordingLiveView** (`c1b0feb`) — small
   `⇣ <host>` badge next to each command from a non-top frame so the
   user can tell at a glance which clicks came from the consent
   widget vs. the page under test.
4. **Ad/tracker iframe deny-list** (`3a39e1d`) — server-side
   suppression of events from doubleclick / criteo / taboola / 17
   total well-known ad networks. Conservative — Sourcepoint /
   OneTrust / Stripe / reCAPTCHA / OAuth iframes pass through. 7
   tests.
5. **Per-step delete in RecordingLiveView** (`92d5b1f`) — small `✕`
   button per row for noise the deny-list misses. Local prune; saved
   sidecar excludes pruned rows. Visually subdued (40% opacity until
   hover). 5 tests.
6. **`wait_until=domcontentloaded` in recorded `New Page`**
   (`4648b9d`, earlier) — the Playwright default `wait_until="load"`
   waits for every ad/tracker subresource and reliably exceeds the
   Browser-library 10s timeout on real sites (run 32 hit this on
   heise.de). Both emitters write the explicit form. 26 tests.
7. **`${HEADLESS}` is defined under `*** Variables ***`**
   (`dce2ced`, earlier) — the recorder referenced `${HEADLESS}` in
   its bootstrap but never declared it; RF refused to start with
   "Variable not found." Now emits a Variables block with default
   `${HEADLESS}    false`.
8. **`verify_candidates` actually wired into capture**
   (`d339584`) — the Story-S.3 verifier (run each candidate against
   `page.locator(...).count()`, mark unique, demote multi-match) was
   implemented months ago but never called by the v2 recorder; every
   sidecar shipped with `verified_unique=False` on every candidate.
   Now plumbed through `_verify_command_candidates` in
   `v2_recorder_task.on_capture`, scoped to the originating frame
   (not the top page) so iframe selectors verify in their own
   document.
9. **Multi-match disambiguation for text/aria/testid via
   `>> nth=0`** (`af43856`) — the verifier already disambiguated CSS
   / xpath / pw_locator with `:nth-match(1)` / `[1]` / `.first`, but
   text / aria / testid passed through unchanged with
   `verified_unique=False`. On heise.de's Sourcepoint banner
   `text=Zustimmen` matched 3 elements (paragraph + 2 buttons),
   strict-mode rejected the click, replay failed. Playwright's
   chained-locator `<base> >> nth=0` now disambiguates these too.
10. **Exact-match `text="..."` instead of substring `text=...`**
    (`57f58bb`) — substring match caught the paragraph "Unter
    Einstellungen können Sie zustimmen" together with the actual
    button on heise.de. Exact match scopes to elements whose
    textContent equals the recorded string after trim. Tests with
    embedded `"` in the value drop the text candidate and fall back
    to CSS / testid (escape complexity in the .robot wire format
    isn't worth it).
11. **Autogen-class heuristic catches CSS-in-JS / CSS-modules
    hashes** (`fd370f6`) — old `_looks_autogenerated` only flagged
    20+ char alphanumerics. Real heise.de class `div.jw8mI` (5
    chars, letter-digit-letter sandwich) sailed through. Three new
    pattern checks: short letter-digit-letter sandwich, CSS-modules
    `__<hash>` suffix, Emotion `^css-…digit…$` prefix. Negative
    guard so human-named `btn1 step3` keep working. 4 tests.
12. **RF token escape for leading `#`** (`e4406d1`,
    `5b14d56`) — Robot Framework treats any token starting with `#`
    as a comment marker. A recorded CSS-ID selector like
    `#login-form` rendered as `Click    #login-form` made Click
    silently run with zero arguments. Backend
    `_escape_rf_token` adds `\#`; FE serializer mirrors with
    `escapeRfToken`; FE parser unescapes via `unescapeRfToken` so
    the picker compares logical values. Mirror pair must stay in
    lockstep. 6 backend + 7 frontend tests.
13. **Position-independent command id (RECORDER-IDMAP, two
    phases)** (`9035768` + `65dc45f`) — the structural fix the user
    explicitly asked for. The selector group ↔ Robot step mapping
    used pure positional lookup in `flowConverter.matchStepToCommand`
    (`sidecar.commands[recordedIndex(...)]`); reorder / delete /
    insert in the FlowEditor silently shifted candidate groups onto
    the wrong rows. Now:
    - Backend mints a 12-char hex id per `RecordedCommand`.
    - Emitter writes `# rbs:<id>` as a trailing line comment.
    - Frontend parser extracts it onto `RobotStep.rbs_id`.
    - Matcher prefers id-lookup; falls back to positional only when
      no step in the file has an id (legacy recordings). Mid-file
      "step has no id but other steps do" returns null instead of
      phantom-matching, so hand-inserted rows don't show wrong
      selectors.
    - Serializer re-appends `# rbs:<id>` on save → identity round-
      trips through full edit cycles. 5 backend + 8 frontend tests.

### Fixes — User-reported papercuts (loop session 2026-04-29)

#### Timezone display ("vor 2 Std." right after a sync)
- **Frontend `parseBackendDate`** — naive ISO strings (no `Z` / no
  offset) are now treated as UTC. Was: JS parsed `2026-04-29T07:58:04`
  as local time, so a CEST user saw a fresh sync as 2 hours old.
  Applied at four `now − parsed` sites: `formatTimeAgo`,
  `useBypassStatus.remainingMinutes`,
  `IdpProviderListView.formatRelative`, `StatsView.stalenessText`.
- **Backend `UtcJSONResponse`** — wired as FastAPI's
  `default_response_class`, post-processes outgoing JSON so naive
  datetime literals always carry `Z` on the wire. Belt-and-suspenders
  for the frontend fix; either layer alone closes the bug, both layers
  protect future endpoints.

#### FlowEditor papercuts
- **Detail panel closed mid-keystroke** — `stepsToFlow`'s
  `step: { ...step }` left `args` / `returnVars` / `loopValues` as
  shared array references with the form. v-model writes during typing
  fired the deep `props.form` watcher and reset selection. Fix: deep-
  clone the step's array fields in a new `cloneStep()` helper. Form is
  updated on blur via `Object.assign` as before.
- **Add-arg picker clipped by panel scroll** — popover Teleported to
  `<body>` with `position: fixed` and a bounding-rect-derived inline
  style; outside-click handler updated to allow clicks inside the
  popover (Teleport breaks the wrapper-subtree check).
- **Bool checkbox dropped `name=` prefix on toggle** — toggling
  `force=True` overwrote the slot with bare `True`, so on re-render
  `specForSlot` fell back to a different positional spec and the
  checkbox vanished. Fix: regex strips the `name=` prefix in both
  `isBoolChecked` and `onBoolToggle`; signature default is consulted
  for empty value-half (`force=`) slots; `pickAddArg` pre-fills the
  default so freshly-added named args are valid `.robot`.
- **Bool↔text input toggle** — small `{}` button next to any typed
  control (bool/select/number/duration) flips into free-text input
  for that slot, so users can enter `${HEADLESS}` on a bool slot.
  Reverts via the same button (icon flips to `⌨`). Auto-text mode
  still triggered when value-half is a Robot variable reference;
  detection now strips the `name=` prefix so `headless=${HEADLESS}`
  is correctly recognised as variable-bearing.
- **Move up/down lost selection** — selection was pinned to the OLD
  position-id which after the swap pointed at the SWAPPED step.
  `rebuildAndReselect(targetId?)` now accepts an explicit override;
  `moveStepUp/Down` pass the moved step's NEW slot id so the user can
  press Up repeatedly to walk a step to the top.
- **Drag-arm hold delay** — keyword/control node drag handles only
  flip `draggable=true` after a 200 ms hold. Brief misclicks no
  longer start a reorder. Visual highlight (blue/amber) while armed.
- **Drop-zone math respects node heights** — `findInsertIndex` and
  `getDropIndicatorY` now use each node's midpoint and actual gap
  geometry via `estimateNodeHeight()`. Was top-edge-only, so the
  insertion point felt like a fixed grid; tall arg-heavy nodes
  pushed the boundary to wrong place.

#### Recorder
- **`New Page    <url>    wait_until=domcontentloaded`** — was the
  Playwright default `wait_until="load"` which on real-world pages
  (heise.de etc.) waited for every ad/tracker subresource and timed
  out at 10 s even though the page was visually loaded. Run 32
  reproduced this exactly. Both emitters (`generator.py`,
  `robot_emit.py`) now write the explicit `wait_until=`.
- **`${HEADLESS}` is now defined** — recorder emits a
  `*** Variables ***` block with `${HEADLESS}    false` so Robot
  Framework doesn't refuse the test with "Variable not found." The
  reference itself was already there (so users could flip head/headless
  without editing the body); the block defining it was missing.

#### Repository management
- **`name` optional on Git repos** — derived from the Git URL
  basename when omitted (`viadee/roboscope.git` → `roboscope`,
  `git@host:owner/repo.git` → `repo`). Local repos still require an
  explicit name. Validator handles HTTPS, SSH-shorthand, and
  filesystem-unsafe basenames (collapsed to `-`).

### Security hardening
- **XXE / billion-laughs on `output.xml`** — switched
  `src/reports/parser.py` and `src/recording/heal/heal_report.py`
  to `defusedxml.ElementTree`. Robot's `output.xml` is built from
  user-authored `.robot` tests, so external-entity payloads in the
  XML could exfiltrate files or DoS the parser. Custom exception
  bridging (`ValueError → ET.ParseError`) keeps existing callers
  working.
- **Windows authenticated-RCE on Open-In-Editor** —
  `subprocess.Popen(["start", "", target], shell=True)` interpreted
  shell metacharacters in the target path. EDITOR-rights user could
  create a file named `foo&calc.exe.txt` and trigger backend-host
  command execution. Fix: `os.startfile(target)` (Windows
  ShellExecuteW directly, no cmd.exe).
- **Production asserts compiled out under `python -O`** —
  4 `assert db is not None` mypy-hint asserts in `retention_cleanup.py`
  replaced with `if db is None: db = SessionLocal()` so flow-typing
  narrows naturally and behaviour survives `-O`.

### Type-strict cleanups
- **mypy `--strict` clean on `roboscope-rfheal/src/`** — caught a
  latent `@library(scope="TEST SUITE", ...)` bug: Robot's typing
  stubs declare scope as `Literal['GLOBAL','SUITE','TEST','TASK']`,
  the legacy "TEST SUITE" alias would break with a future RF release.
  Switched to `SUITE`. Same fix mirrored in the in-tree
  `src/recording/heal/library.py`.
- **Real-bug filter on backend `mypy --strict`** —
  `_broadcast_docker_build_log` was the lone helper missing the
  `_event_loop.is_running()` guard (every other broadcast helper had
  it). `oidc_discovery.py` lacked null narrowing on `jwks_data` and
  emitted `str` where `Literal["passed","failed"]` was expected.
  Variable-shadow `browser_pkg = ....scalars().all()` rebound to
  `Sequence | None` cleaned up.

Highlights from the prior loop session of 2026-04-28/29 (24 stories
on top of the Phase-4 SSO/Teams + Recorder + BMAD foundation):

### Features
- **REPO save loop for non-Git users** (REPO-1) — `GET /repos/{id}/status`,
  `POST /repos/{id}/commit`, `/push`, `/publish` endpoints; in-app
  Save modal with conflict-recovery state; tree-header `Save N changes`
  badge in Explorer.
- **Auto-Sync actually pulls on schedule** (REPO-2) — APScheduler
  5-minute heartbeat invokes `due_repos(now)`; per-repo
  `sync_interval_minutes` honoured. Was previously a stored-but-unused
  toggle.
- **Pre-run sync** (REPO-3) — opt-in per-repo flag pulls
  `origin/<default_branch>` synchronously before each run, with a
  60 s wall-clock timeout and graceful fall-through on failure.
- **Webhook pre-sync** (REPO-4) — `POST /webhooks/git` now dispatches
  `sync_repo` before `execute_test_run`; the single-worker task
  executor guarantees order.
- **Default-password banner** (SECURITY-1, revised) — non-blocking
  yellow banner shown when an admin still uses the seed password,
  links to a `POST /auth/change-password` endpoint. Server logs a
  WARNING on every flagged login.

### Security
- **Authenticated report assets** (REPORT-1) — `/reports/{id}/assets/`
  was anonymous; now requires Bearer header or `?token=<jwt>`. Closes
  the first item under CLAUDE.md known issues.
- **Asset token replaces JWT in iframe URLs** (SECURITY-3) — new
  HMAC-signed, report-scoped, 1-hour-TTL `?at=<asset_token>` embedded
  in `<base href>` instead of the user's JWT. Iframe URLs leaking out
  no longer expose the user's full access token.
- **Streaming upload size guard** (ROBUSTNESS-1) — `/reports/upload`
  previously read the full body into RAM before the 500 MB check. Now
  streamed in 1 MiB chunks with an early-abort plus a Content-Length
  pre-check.

### Performance
- **Lazy-loaded docs locales** (PERF-1) — DocsView chunk shrunk from
  413 kB → 4 kB (gzipped 124 kB → 1.8 kB). Each locale's content
  streams on demand.

### Robustness / Ops
- **Deep `/health` endpoint** (ROBUSTNESS-1) — runs `SELECT 1`; returns
  503 with `{"status":"unhealthy","reason":"database_unreachable"}`
  on DB outage so kubelet liveness probes can flag the pod.
- **Request-ID correlation in logs** (LOGGING-1) — every log record
  emitted during an HTTP request carries the `X-Request-ID` header
  value via a `ContextVar`, propagated automatically through the
  pythonjsonlogger formatter.

### Refactor / DevEx
- **Single Docker client bootstrap** (REFACTOR-1) — three near-identical
  copies of the `from_env()` + `docker context inspect` recipe
  replaced with `src/docker_client.py:get_docker_client()`.
- **`as any` cleanup** (TYPE-1..TYPE-4) — went 25 → 0 real casts in
  source. New exported unions (`AnalysisStatus`, `PackageInstallStatus`),
  discriminated union for the keyword palette, runtime type-guard
  for drag-drop step-type strings.

### Accessibility
- **A11Y baseline pass** (A11Y-1) — `<html lang>` follows i18n locale,
  icon-only AppHeader buttons get `aria-label`, language switcher
  gets `aria-pressed`, skip-to-main link mounted in DefaultLayout.

### Tests (5 new files, 99 new tests)
- WebSocket `ConnectionManager` (TEST-1, 15)
- DockerRunner (TEST-2, 24)
- AI provider CRUD endpoints (TEST-3, 19)
- AI generate / reverse / analyze / status / accept (TEST-4, 20)
- `execute_test_run` early-exit branches (TEST-5, 3)

### Sibling repos (local-only, pre-publish)
- `roboscope-rfheal/` — heal package, packaged for PyPI; commit
  ready, not pushed.
- `roboscope-examples/` — Apache-2.0 starter examples for the most-used
  Robot Framework libraries (Collections, String/DateTime, Process/OS,
  RequestsLibrary, DatabaseLibrary, JSONLibrary, Browser); 26 tests
  green via `uv run robot examples/`. Initial commit ready, not
  pushed.
## [0.8.2] - 2026-03-26

### Features
- **YouTube Demo Videos on Landing Page** — Embedded YouTube demo videos (DE/EN) on the landing/login page for new users

### Fixes
- **Windows Offline Build** — Split Windows build to native PowerShell script (`build-windows.ps1`) running on Windows host, fixing missing `tzdata` and other Windows-conditional dependencies that could not be resolved when cross-building on Linux CI
- Fix test venv directory creation in rfbrowser tests for CI

### Build
- New `scripts/build-windows.ps1` and `scripts/test-install-windows.ps1` for native Windows builds
- CI workflow now runs Windows offline build on `windows-latest` instead of `ubuntu-latest`
- `build-mac-and-linux.sh` simplified to only handle Linux/macOS platforms

## [0.8.1] - 2026-03-26

### Features
- **Browser Library Variant Support** — Support for `robotframework-browser-batteries` (self-contained, no Node.js needed) as alternative to standard `robotframework-browser`. Conflict detection prevents installing both variants simultaneously. Dockerfile generation skips Node.js/rfbrowser init for batteries variant.
- **rfbrowser init Status in Environments** — Browser packages now show initialization status: ✅ "Browser initialized" or ⚠️ "rfbrowser init required" with a manual trigger button. `POST /environments/{id}/rfbrowser-init` endpoint for manual init.
- **Default Environment Auto-Assignment** — Explorer auto-assigns the "default" environment to projects that have none. Environment badge displayed next to the project selector with link to configuration.
- **Keyword Autocomplete from All Installed Libraries** — rf_knowledge now discovers all RF-related packages in the venv (not just explicitly imported ones), providing broader keyword autocomplete coverage.
- **Keyword Cache Invalidation** — `POST /ai/rf-knowledge/keywords/invalidate` endpoint to force re-scan of keywords when environment packages change.
- **Browser-Batteries as Default** — `setup-default` environment now installs `robotframework-browser-batteries` instead of `robotframework-browser`.

### Fixes
- Fix keyword search wildcard `*` not returning any results (preloadKeywords was broken)
- Fix stuck package installations showing perpetual spinner — packages in `pending`/`installing` without an active task are auto-reset to `failed`
- Fix package install retry failing when venv doesn't exist — auto-creates venv before pip install
- Fix E2E test flakiness for explorer run overlay (handle all intermediate dialogs)

### Tests
- 885 backend tests passing (up from 865)
- New tests for browser variant conflict detection, auto-create venv on retry
- E2E test robustness improvements for execution run overlay

## [0.8.0] - 2026-03-23

### Features
- **Visual Flow Editor** — Node-based graphical editor as third tab "Flow" in RobotEditor. Vue Flow with custom nodes: KeywordNode (library calls + arguments), ControlNode (IF/FOR/WHILE/TRY), StartEndNode. MiniMap, Controls, Background Grid, Detail Panel on node click.
- **Flow Editor Keyword Palette** — 5 categories (BuiltIn, Collections, String, Browser, Control), search filter, click-to-add and drag & drop, dynamic loading from rf-mcp libraries and .resource files.
- **Flow Editor UX** — Editable node panel, accordion palette, node reorder & delete, expand/collapse all, select-then-add mode, stable viewport on move.
- **CI/CD Integration (Phase 1)** — API Tokens with SHA256 hash, `rbs_` prefix, role scoping (RUNNER/EDITOR), expiry dates. Auth accepts JWT + API Token. CRUD under `/api/v1/webhooks/tokens`. Frontend: Settings tab "API Tokens".
- **Outbound Webhooks** — HMAC-SHA256 signed (`X-RoboScope-Signature`), 6 events (run.started/passed/failed/error/cancelled/timeout), retry with backoff, test ping, delivery log. Frontend: Settings tab "Webhooks".
- **Git Webhook Trigger** — `POST /api/v1/webhooks/git` accepts GitHub/GitLab push payloads, matches repo via `git_url`, auto-creates ExecutionRun.
- **Audit Log (Phase 2)** — `AuditLog` model with automatic middleware for all POST/PUT/PATCH/DELETE. Admin UI: filterable log, CSV export, manual `audit()` helper.
- **Retention Enforcement** — APScheduler (24h interval) deletes reports/runs older than `report_retention_days`. Dry-run mode, manual trigger via API.
- **Secrets Encryption** — Fernet encryption (derived from SECRET_KEY) for environment variables with `is_secret=True`. Legacy plaintext graceful degradation.
- **Demo Video Recording** — Playwright-based automated demo video generation with overlay text injection, TTS voice-over (OpenAI), EN/DE versions. `DEMO_VIDEO=1 DEMO_LANG=de` env vars.

### Fixes
- Fix Google Fonts CDN links for offline compatibility (#29)
- Fix auth redirect loop in Safari (stale token + HMR reload)
- Fix Flow Editor detail panel stays open on arg add/reorder, viewport stable on move (#28)
- Fix greenlet as explicit dependency for offline package builds
- Fix default environment name and human-readable validation errors
- Fix audit middleware DB writes in daemon thread to avoid event loop blocking

### Security
- Secrets encryption at rest for environment variables (Fernet)
- API Token authentication with SHA256 hashing
- HMAC-SHA256 webhook signatures

### Tests
- 865 backend tests passing (up from 792)
- 267 E2E tests passing
- 113 frontend tests passing
- 34 new tests for API tokens, webhooks, audit log, secrets encryption

### Docs
- In-app documentation updated for API Tokens, Webhooks, Audit Log, Secrets, Flow Editor (EN/DE/FR/ES)
- Demo video scripts and TTS voice-over in EN/DE

## [0.7.0] - 2026-03-12

### Features
- **RobotEditor Visual Improvements** — Section colors, variable highlighting, expand/collapse, lazy keyword loading, vertical args overflow
- **Docker Error Handling** — `DockerNotAvailableError`, `DockerImageNotFoundError` with translated error banners
- **Docker Image Staleness Detection** — `docker_image_built_at`, `packages_changed_at`, computed `docker_image_stale`, amber warnings in Execution + Explorer views
- **Persistent Docker Build Status** — `docker_build_status`/`docker_build_error` on Environment model, server-driven UI
- **Docker Build Terminal Output** — WebSocket-streamed live build logs with terminal component (pulsing dot, auto-scroll, show/hide toggle)
- **Docker Build Robustness** — Playwright base image, pre-build disk space check, large base image hint, dangling image cleanup, enriched Docker error messages
- **Execution View** — Project name column in runs table and detail panel, duration column
- **rfbrowser Init Visibility** — Post-install node_modules verification, pre-run Browser lib check, "initializing" UI status
- **Run Cancellation** — Actually kills spawned subprocess via runner registry pattern; status check after execution prevents overwrite
- **Branch Switching** — `POST /repos/{id}/checkout` endpoint, branch dropdown on project cards
- **Auto-Sync Toggle** — Checkbox on project cards to enable/disable periodic Git sync

### Fixes
- **Report Tree** — Fix `.//tag` XPath finding keyword descendant tags as test tags (now `tags/tag`); fix CSS connector lines (`:first-child` → `:last-child`)
- **Explorer Editor Chain** — Fix v-if/v-else-if chain where no-environment banner blocked RobotEditor from rendering
- **Startup Cleanup** — Reset stuck `docker_build_status=building` → `error` and stuck packages on app start
- **Windows Offline Build** — Fix missing httptools wheels by using separate `requirements-windows.txt` without `uvicorn[standard]` extras (#12)

### Tests
- 136 new backend tests (656 → 792 total) covering previously untested modules:
  - `task_executor.py` (15 tests), `ai/encryption.py` (15 tests), `ai/llm_client.py` (35 tests)
  - `websocket/manager.py` (42 tests), `execution/tasks.py` (21 tests)
  - `repos/service.py` branch functions (8 tests), `repos/router.py` checkout endpoints (13 tests)
- All 267 E2E tests passing

### Docs
- In-app documentation updated for Docker build terminal, image staleness, branch switching, auto-sync, run cancellation, rfbrowser init (EN/DE/FR/ES)

## [0.6.0] - 2026-03-11

### Features
- **RoboView Code Quality KPIs**: 6 new Deep Analysis KPIs integrated from `robotframework-roboview` — keyword reuse rate, unused keywords, keyword duplicates, keyword similarity, documentation coverage, Robocop violations (#11)
- **Private Registry Support**: `index_url` / `extra_index_url` per environment for custom PyPI registries (#6)
- **RF Keyword Library Scan** + SpecEditor help text (#7)
- **Python Version Validation**: normalize patch versions (3.12.5→3.12), reject unsupported versions, warn on pre-release (#5)

### Security
- Remove default SECRET_KEY — require explicit configuration (startup error if unset) (#4)
- Move JWT tokens from URL query params to Authorization headers for report HTML/ZIP endpoints (#4)
- Add optional auth + audit logging on report asset endpoint (#4)
- Add global API rate limiting via slowapi (1000/min default, stricter on expensive endpoints) (#4, #11)
- Add upload size limits: Nginx 500m + FastAPI 500MB check (HTTP 413) (#4)
- Add subprocess resource limits (RLIMIT_AS 2GB) on Linux/macOS (#4)
- Add thread safety to WebSocket manager (lock + copy-iterate pattern) (#4)
- Replace plaintext logging with structured JSON logging (python-json-logger) (#4)
- Add request-ID middleware for log correlation (X-Request-ID header) (#4)
- Add PostgreSQL `pool_recycle` (3600s) to prevent stale connections (#4)

### Fixes
- Hardened private registry: validation, credential masking, migrations (#9)
- Fix interleaved test functions in `environments/test_router.py` from bad merge (#11)
- AI ProviderConfig: curated model dropdowns with current model IDs (#11)
- **Makefile**: `make install` now creates `.venv` automatically; all targets use `.venv/bin/` prefix so the 3-step install works on fresh clones
- CI: set SECRET_KEY for build workflow and dist test scripts

### Tests
- 13 new security E2E tests: API auth, WebSocket auth, request-ID, health check, rate limiting (#11)
- 4 new code quality KPI E2E tests: API + UI for RoboView integration (#11)
- 40 backend tests for RoboView compute functions (#11)

### Docs
- In-app documentation updated for security hardening, code quality KPIs (EN/DE/FR/ES) (#11)
