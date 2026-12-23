# The chat records, drives a Windows program, and may take a proven change over by itself

With ADR-0010 a test is built in the chat with one click at the end. Three things were still outside it: recording a test, reaching a Windows program, and that last click.

**Recording.** The assistant can only *offer* a recording (`offer_recording` changes nothing). The user starts, does and saves it on a card, through the recorder's own endpoints and as themselves, so the recorder's rules (role, and for Windows programs a browser on this computer) hold, and the recorder endpoints stay out of the action catalog. The recorded test is saved into the conversation's workspace, never straight into the project. The server keeps the recording beside the workspace, where no tool can write: the change check compares a recorded test with it, so the imports and the program start the user recorded need no second approval, and whatever the model adds does.

**Desktop sessions.** A session may run on the desktop of the computer RoboScope runs on, with PlatynUI. That desktop is the user's own, with their mail and their password manager open, so its limits are tighter than a headless browser's:

- it needs its own flag (`assistantDesktop`, registered off) and always the user's click, in autonomous building too, and the click must come from a browser on this computer;
- the target map names the programs (`programs`); shells and interpreters are refused there. Every PlatynUI step, in a session and in a guarded run, must name its element by an XPath that begins at such a program and cannot leave it (`targets.stays_below`);
- the keywords are an allow-list, key sequences that leave the program (Windows key, Alt+Tab) are refused, and the server starts the program from the map, not from a command the model wrote;
- the assistant reads the program's element tree, never what a password field holds; the screenshot is for the user only;
- one session at a time, shown in the chat with a button that ends it.

A run of a desktop test is a run, not a session: it follows the rules of runs (the click, or autonomous building after the change check) and the target map holds it to the listed programs.

**Accepting.** *Accept all* approves everything that waits, as shown, with one click; it includes what cannot be undone and says how many. An irreversible step whose target is not known yet keeps waiting: nobody can approve what is not shown. Separately, the user can let a change whose run passed go into the project without a click (`auto_accept`). It belongs to autonomous building and goes off with it. It applies only when the server finds that the last run ran exactly this change and passed, and that the changed tests check no less than before; otherwise the card asks as before. Publishing, everything irreversible and every other action still ask.

## Considered Options

- **Approve every action automatically**: what "always accept" could mean, rejected as in ADR-0010: a page under test could then reach installs, settings and pushes.
- **Save a chat recording into the project**: rejected, the repair would then start from a file the user never accepted.
- **Desktop sessions without a list of programs**: rejected, one hostile text in a window would reach every other window.
- **The model starts the program with `Start Process`**: rejected, that is running a command.

## Consequences

With `auto_accept` nobody reads the diff before it is in the project; what is left is the run, the change check and Git's history. It is therefore off until the user ticks it. A guarded run (a repository with a target map) now refuses PlatynUI steps on programs the map does not list. What a program itself can open (a file dialog, a link) is part of that program and is not limited. On a locked or disconnected screen Windows accepts no clicks or keys: the steps fail and say so.
