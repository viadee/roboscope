# A session in the tester's browser executes a keyword subset through the extension

A session normally runs headless on the server, driven by rf-mcp (ADR-0003). A server without a display, or one that cannot reach the system under test, cannot do that. For these cases the Chrome extension attaches the tester's own tab to the conversation and becomes a second engine behind the same session interface: the server sends a step, the extension executes it in the page and returns the result. The server checks every step against the target map with the tab's address, and the extension checks the address again before acting.

The extension does not run Robot Framework. It implements a fixed subset of Browser-library keywords on the page itself (go to, click, fill, type, press keys, select, check, hover, get text, get attribute, wait for state) and the observation. Any other keyword is refused with the list, and the assistant picks another. The test that is written is ordinary Robot Framework and later runs on the server.

## Considered Options

- **Remote-control the tester's browser over the debugging protocol**: full fidelity, but needs the browser started with a debugging port or a native helper, which the target users cannot install.
- **Stream a server browser to the tester** (remote desktop in a tab): keeps fidelity, does not help when the server cannot reach the target, and adds a streaming stack.
- **Execute a keyword subset in the extension** (chosen): works with what users already have installed.

## Consequences

Behaviour in the extension can differ from the Browser library in edge cases (waiting, strict mode, shadow roots), so a test built this way is confirmed by a real run before it is accepted. The subset is a list to maintain. Attaching is an explicit click and the attached tab is marked, because the extension holds permissions on every site.
