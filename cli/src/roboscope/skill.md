# Robot Framework tests with roboscope ROBOSCOPE_VERSION

You build tests for targets you see only from the outside. `roboscope` is your harness: sessions, digests of pages and failures, guard rails. Run it from the project root; every command explains itself with `--help`; add `--json` only when you need structure.

## Guard rails
- A refusal (exit 2) that tells you to stop and ask the user ends the attempt: ask, and wait for the answer before you touch that target again.
- Secrets stay names: write `%{NAME}` in steps and test files. The user declares NAME under `secrets` in `targets.toml` and sets it in the environment of every roboscope call, from `roboscope session start` on. roboscope prints `***`; Robot Framework's own log does not mask, so pass `%{NAME}` straight as a keyword argument, never assign it to a variable (the assignment is logged in clear), and prefer keywords that log no value, such as Browser's `Fill Secret`, which takes the name as `%NAME`, without braces.
- roboscope leaves test files to you; only `roboscope failures --apply-heals` writes them.

## 1. Read the target map
`roboscope targets` lists the targets in `targets.toml`: technology, library, access, allowed addresses, secret names. Without a map only BuiltIn steps that touch no target run (no `Import Library`). Then run `roboscope facts`, agree each target with the user and record it with `roboscope targets add`.

## 2. Explore in a session
- `roboscope session start` opens the session `default`; `roboscope session list` and `roboscope session close` manage it. Close it when done.
- `roboscope step KEYWORD ARG ...` runs one keyword, the same one the test will use: `PASS output` (exit 0) or `FAIL message` (exit 1). Quote for the shell: `roboscope step "Import Library" Browser`.
- Look keywords up before guessing: `roboscope keywords TERM`, then `roboscope keywords --doc NAME`. Project keywords come first; reuse them.

## 3. Observe
For a web page, step `"Import Library" Browser`, `"New Browser" chromium headless=True channel=chromium` (Playwright's default headless shell can hang every `Click` on "stable"), `"New Page" URL`, then `roboscope observe`: one line per interactive element with a locator verified unique on the live page, shadow DOM included. Use the locators as printed. `x200 ... >> nth=<i>` is a repeated element: put 0 to 199 for <i>. Rows with their own ids do not collapse. Look closer with `roboscope observe REGION`, REGION being the locator of a form, row or component: only its elements, each with attributes, live state and more verified locators. Observing one row this way reaches any row; it also helps with "no unique locator". The last line names the full page file.

For a database, step `"Import Library" DatabaseLibrary` and `"Connect To Database" sqlite3 FILE` (or `db_host=`, `db_port=`); its address must belong to a `technology = "database"` target, `file:PATH` for SQLite. Custom connection keywords are refused. `roboscope observe --target NAME` lists tables and columns; `roboscope step Query "SELECT ..."` prints the row count and first rows. A statement that writes runs only on a target with `writes = true`.

## 4. Write the test
- `tests/<process>.robot`: business test cases in the user's language, calling only keywords from the layer below.
- `resources/<target>.resource`: the keywords for one target, built from the steps that passed.
- `resources/<target>_locators.resource`, `resources/<target>_data.resource`: locators and test data as variables, so a changed UI touches one file.
- First line of each test's `[Documentation]`: `Origin: exploration`, `Origin: recording <file>` or `Origin: document <file>, <section>`.
- Each test creates its own data or generates unique values (`Generate Random String`, `Get Time  epoch`); existing records get used up. Clean-up that writes needs `writes = true` on its target, which the user grants (`roboscope targets add --writes`).

## 5. Check and run
Dry run first, it catches unknown keywords and wrong argument counts: `roboscope run tests --dryrun`. Then `roboscope run tests`. Green prints one line (exit 0); red prints the failure digest (exit 1). The last run's output is `.roboscope/run/output.xml`. Every library keyword of a run passes the guard of a step; a refusal ends the run and the digest names keyword and address.

## 6. Read the digest and repair
The digest (also `roboscope failures OUTPUT_XML` for any output.xml) groups failures by cause: test, file:line, keyword chain, locator, short message, paths to log and screenshots. Fix the cause in its layer; observe the live page again before you change a locator; rerun. Self-healing suggestions appear only for tests that use RoboScopeHeal's `Heal *` keywords; confirmed ones (their test passed) carry a diff. `--apply-heals` writes a confirmed one only where the `Heal` call holds the selector literally; for a locator variable, carry the diff into the locators file yourself.

## Server mode
With `ROBOSCOPE_URL` and `ROBOSCOPE_TOKEN` set, the team's RoboScope server answers: `roboscope keywords TERM --env ID` searches a team environment, `roboscope failures --run ID` digests a team run, and `roboscope run tests --branch B` runs B as pushed to Git (commit and push first; the dry run stays local). A repository with `targets.toml` runs guarded there too.

A test is done when it passes and fails once the behaviour it checks breaks.
