# Robot Framework tests with roboscope ROBOSCOPE_VERSION

You build tests for targets you see only from the outside. `roboscope` is your harness: it holds sessions, digests pages and failures, and guards what you may touch. Every command explains itself with `--help`; add `--json` only when you need structure. Run it from the project root.

## Guard rails
- A refusal (exit 2) that says "Stop and ask the user" ends the attempt: ask the user, and wait for the answer before you touch that target again.
- Secrets stay names. Write `%{NAME}` in steps and test files; the user declares NAME under `secrets` in `targets.toml` and sets it in the environment before `roboscope session start`. Output shows the value as `***`.
- roboscope leaves test files to you; the only command that writes them is `roboscope failures --apply-heals`.

## 1. Read the target map
`roboscope targets` lists each target in `targets.toml`: technology, library, access approach, allowed addresses, secret names. Without a map only BuiltIn steps that touch no target run. Then run `roboscope facts`, agree technology, access, library and addresses per target with the user, and record each with `roboscope targets add`.

## 2. Explore in a session
- `roboscope session start` opens the session `default`; `roboscope session list` and `roboscope session close` manage it. Close it when you are done.
- `roboscope step KEYWORD ARG ...` runs one keyword, the same one the test will use: `PASS output` (exit 0) or `FAIL message` (exit 1). Put `--` before an argument that starts with a dash.
- Look a keyword up before guessing it: `roboscope keywords TERM`, then `roboscope keywords --doc NAME`. Project keywords come first; reuse them.

## 3. Observe
A web page needs Browser loaded and a page open: step `Import Library  Browser`, `New Browser  chromium`, `New Page  URL`. Then `roboscope observe` prints one line per interactive element with a locator verified unique on the live page. Use these locators as printed. `x200 ... >> nth=<i>` is a repeated element: put 0 to 199 for <i>. "no unique locator" means none exists yet; ask the user or anchor on a neighbour. The last line names the full page file.

## 4. Write the test
- `tests/<process>.robot`: business test cases in the user's language, calling only keywords from the layer below.
- `resources/<target>.resource`: the keywords for one target, built from the steps that passed.
- `resources/<target>_locators.resource` and `resources/<target>_data.resource`: locators and test data as variables, so a changed UI touches one file.
- First line of each test's `[Documentation]`: `Origin: exploration`, `Origin: recording <file>` or `Origin: document <file>, <section>`.
- Each test creates the data it needs, or generates unique values (`Generate Random String`, `Get Time  epoch`). Existing records get used up; a test that relies on them turns red for the wrong reason. Clean-up that writes to a target needs the user's yes.

## 5. Check and run
Dry run first, it catches unknown keywords and wrong argument counts: `robot --dryrun --outputdir results/dryrun tests`. Then run for real: `robot --outputdir results/run tests`. After either, read the failures with `roboscope failures results/<dryrun|run>/output.xml`.

## 6. Read the digest and repair
`roboscope failures OUTPUT_XML` groups failures by cause: test, file:line, keyword chain, locator, a short message, and paths to log and screenshots. Fix the cause in its layer (a locator in the locators file, a step in the target keywords), observe the live page again before you change a locator, then run again. A team run on the server: `roboscope failures --run ID` with `ROBOSCOPE_URL` and `ROBOSCOPE_TOKEN` set. Self-healing suggestions appear in the digest as a diff; `roboscope failures OUTPUT_XML --apply-heals` writes the confirmed ones (their test passed) and never the suspect ones. Rerun afterwards. A test is done after it passes and fails when the behaviour it checks breaks.
