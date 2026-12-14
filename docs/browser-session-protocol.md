# Browser session protocol (server ↔ RoboScope extension)

A session of the assistant can run in a tab of the tester's own browser instead of
headless on the server (ADR-0009). The server keeps the session, the target map
and every guard; the Chrome extension attaches one tab and executes the steps the
server sends. This document is the whole contract the extension implements. The
server side is `backend/src/assistant/browser.py`; the keyword table below is
checked against it by a test.

## Flow

1. In the chat the user approves a session start with `runs_in: "browser"`
   (`POST /api/v1/sessions/{conversation_id}/{repo_id}`, body
   `{"target": "shop", "runs_in": "browser"}`; the approval card says it runs in
   the user's own browser). The session now **waits** for a tab.
2. The extension lists the user's sessions (`GET /browser-sessions`) and offers a
   waiting one only for a tab whose address is within the session's `addresses`.
3. The user clicks *attach*: `POST /browser-sessions/{conversation_id}/attach`
   with the tab's address. The answer carries the `attachment`, a secret that
   names this extension's attachment in every later call. Mark the tab as
   attached.
4. The extension opens the command stream
   (`GET /browser-sessions/{conversation_id}/commands`) and keeps it open for as
   long as the tab is attached.
5. For each `command` event it checks the tab's address against the command's
   `allowed` addresses, executes the command in the tab and posts the result
   (`POST /browser-sessions/{conversation_id}/results`), always with the tab's
   current address.
6. The user detaches (`POST /browser-sessions/{conversation_id}/detach`), or the
   server ends the session (`end` event). Either way the session is over; a new
   one needs a new approval in the chat.

A waiting session that is not attached within the idle time
(`assistant_session_idle_minutes`, default 15) ends; so does an attached one
without a step for that long. The conversation is told in each case.

A session survives a server restart (see *The command stream*): the server keeps
what it needs in the session's row (the target's addresses, the tab's last
address, a SHA-256 hash of the attachment, never the attachment itself) and
restores the session at startup. The commands in flight are lost: never sent
again, and a result posted for one is refused (409). The conversation is told
that a step running at the restart did not finish.

## Authentication

Every request carries `Authorization: Bearer <token>`: the user's API token
(`rbs_…`, as the extension uses today) or a login JWT. The server acts as that
user, with the token's role (a token never gains rights beyond its scope).
Required: the assistant and test building switched on, the user's role at or above
both floors (default: editor for test building), and the runner role on the
session's repository for attaching. Only the user's own conversations exist for it:
another user's session answers 404, whatever the token.

Tokens never go into a URL; the stream is read with `fetch` and the header, not
with `EventSource`.

## Endpoints

All paths are below `/api/v1`.

| Method and path | Body | Answer |
|---|---|---|
| `GET /browser-sessions` | | 200, list of sessions (below) |
| `POST /browser-sessions/{conversation_id}/attach` | `{"url": "<tab address>"}` | 200, attachment (below) |
| `GET /browser-sessions/{conversation_id}/commands` | header `X-RoboScope-Attachment: <attachment>` | 200, `text/event-stream` |
| `POST /browser-sessions/{conversation_id}/results` | result (below) | 204 |
| `POST /browser-sessions/{conversation_id}/detach` | `{"attachment": "<attachment>"}` | 204 |

List entry (waiting and attached sessions of the user only):

```json
{"conversation_id": 7, "conversation_title": "Login test", "target": "shop",
 "addresses": ["shop.test", "*.shop.test:8443"], "status": "waiting"}
```

`status` is `waiting` (no tab yet) or `attached`.

Attachment:

```json
{"attachment": "k2…", "conversation_id": 7, "target": "shop",
 "addresses": ["shop.test"], "keywords": {"Go To": ["url"], "...": []}, "timeout": 30}
```

### Errors

| Status | When |
|---|---|
| 401 | No or invalid token |
| 403 | Feature off, role below a floor, token scoped too low; attach: the tab's address is outside the target |
| 404 | Not the user's conversation, or it has no live browser session (it ended: stop reconnecting) |
| 409 | attach: a tab is attached already. commands, results, detach: wrong or missing `attachment` (another extension); commands: a stream is open already; results: unknown, expired or already answered command id |
| 422 | Malformed body (a field missing, too long, `status` not PASS or FAIL) |

Detach works while test building is switched off; the other endpoints do not.

## Addresses

`addresses` (and a command's `allowed`) are the target's entries from
`targets.toml`: `host`, `host:port` or a URL. A tab address matches an entry
when its host matches and, if the entry names a port (or a scheme without a port:
`https` = 443, `http` = 80), its port matches too; paths are ignored. `*` matches
within one label of a host name only: `*.shop.test` matches `a.shop.test`, not
`a.b.shop.test` or `shop.test`. Entries starting with `file:` are database files:
ignore them.

## The command stream

Server-sent events, one session, one stream. The connection is open when the
response starts (flip the UI to *connected* then, not on the first event). The
server writes a comment (`: connected`, `: keepalive`) at the start and every 15
seconds without a command.

```
event: command
data: {"id": "Xy3…", "keyword": "Click", "args": {"selector": "#buy", "button": "left"},
       "allowed": ["shop.test"], "timeout": 30}

event: end
data: {"reason": "stopped"}
```

- `command`: execute it (below) and post its result within `timeout` seconds. A
  later result is refused. Commands come one at a time: the next follows the
  previous one's result.
- `end`: the session is over. `reason` is `detached` (this extension detached)
  or `stopped` (ended on the server: by the user or the assistant, after the idle
  time, or because test building was switched off). Close the stream and unmark
  the tab.

If the stream breaks (the server restarts, the network goes away), open it again
with the same `X-RoboScope-Attachment` header, every 2 seconds for up to a minute;
a 404 means the session is over, stop then. Keep the tab marked meanwhile. The
server keeps an attached session for at least 90 seconds without a stream (a step
meanwhile is refused: the extension is not connected), then ends it at its next
check (every minute) and tells the conversation. A 409 *a command stream is open already* right after a break means
the server has not yet noticed the old stream: try again. If the stream cannot be
opened again in time, post `detach` and unmark the tab. An extension that loses
its attachment (the extension reloaded, the browser closed) cannot reconnect: the
session ends after those 90 seconds. The extension
reads the stream in its service worker (`extension/src/browser-session.js`). Chrome
stops an idle service worker after 30 seconds, but every extension API call resets
that timer (Chrome 110 and later), so while a tab is attached the worker calls one
every 20 seconds and stays alive. The side panel was not chosen because closing it
would end the session; an offscreen document would need a new permission and still
send every tab and scripting call through the worker.

Before executing any command: if the tab's address is not within `allowed`, do not
act; post `FAIL` with the error `tab outside the target` and the tab's address. For
`Go To`, check the destination too. The extension also requires the address to be
within the `addresses` it was given when it attached, and the executor in the page
checks its own address once more before it acts. Only `http` and `https` addresses count as within a target in the extension. A
keyword not in the tables below
is a `FAIL` (`Unknown keyword: <name>`); a command that arrives after the tab was
detached is dropped.

The attached tab carries a badge on the extension's icon (set by the extension,
for that tab only) and a frame with a label in the page. The page can remove or
imitate the frame; the badge is the mark it cannot touch.

## Results

```json
{"attachment": "k2…", "id": "Xy3…", "status": "PASS", "url": "https://shop.test/cart",
 "output": "3 items", "error": null, "screenshot": null}
```

- `url`: the tab's address after the command, always. If it is outside the target,
  the server withholds the result from the assistant and sends no further command
  until the tab is back.
- `output`: the keyword's return value as a string (Get Text, Get Attribute, the
  observation commands), else null. At most 2,000,000 characters.
- `error`: with `FAIL`, a short message like the Browser library's (e.g.
  `Element not found: #buy`). At most 10,000 characters.
- `screenshot`: only for `Take Screenshot`: the visible tab as PNG, base64.

## Keywords

The extension runs exactly these Browser-library keywords; the server refuses any
other before it reaches the extension. `args` arrive by parameter name, resolved
(variables replaced, escapes removed) and with every optional parameter filled
with its default. `*name` is a list of one or more strings.

| Keyword | Parameters | Does | Output |
|---|---|---|---|
| `Go To` | `url` | Navigate the tab to `url` (it is within `allowed`; check again) and wait until the DOM is loaded | null |
| `Click` | `selector`, `button=left` | Click the element; `button` is `left`, `middle` or `right` | null |
| `Fill Text` | `selector`, `txt`, `force=False` | Clear the input and set its value to `txt`, firing input and change events | null |
| `Type Text` | `selector`, `txt`, `delay=0 ms`, `clear=True` | Type `txt` key by key, `delay` milliseconds apart, after clearing if `clear` | null |
| `Press Keys` | `selector`, `*keys` | Focus the element and press each key in order: a key name (`Enter`, `Tab`, `ArrowDown`, `a`) or a combination joined by `+` (`Control+a`) | null |
| `Select Options By` | `selector`, `attribute`, `*values` | In a `<select>`, select the options whose `attribute` (`value`, `label`, `text`, `index`) is one of `values` | null |
| `Check Checkbox` | `selector`, `force=False` | Check the checkbox (no change when checked) | null |
| `Hover` | `selector` | Move the pointer over the element (mouseover, mouseenter, mousemove) | null |
| `Get Text` | `selector` | Read the element's text (an input's value) | the text |
| `Get Attribute` | `selector`, `attribute` | Read an attribute of the element | its value, or `FAIL` if missing |
| `Wait For Elements State` | `selector`, `state=visible`, `timeout=10 s` | Wait until the element is in `state`: `attached`, `detached`, `visible`, `hidden`, `enabled`, `disabled`, `editable`, `readonly`, `selected`, `deselected`, `focused`, `defocused`, `checked`, `unchecked`, `stable` | null |

Value forms as sent: `force`, `clear` are JSON booleans; `delay`, `timeout` are
integers in milliseconds (at most 25000); `button`, `state` and the `attribute` of
Select Options By are lower case.

Actions wait up to 10 seconds for their element to be attached, visible and enabled,
as the Browser library does, then `FAIL`. A selector that matches several elements
is a `FAIL` (strict mode), except with `>> nth=<i>`. Get Text and Get Attribute wait
for the element to be attached; Wait For Elements State is strict too, except for
`detached`.

The extension acts with DOM events, not with the browser's input: a click is
pointer and mouse events with the button asked for, typing is key events plus the
value set as the key would set it. Default actions it adds: a printable key and
Backspace change an editable element's value, Enter adds a line in a text area and
submits the form of an input. Other keys (Tab, arrows) only send their events. After
an action, a navigation it started within 200 ms is waited for until the new
document's DOM is loaded, before the result is sent; Go To always waits for it.

### Selectors

The Browser library's selector syntax, as far as the observation produces it and
testers write it:

- `css=<css>` or plain CSS (`#save`, `form#login button.primary`)
- `xpath=<xpath>` or a selector starting with `//` or `..`
- `text=<text>` (contains, case-insensitive) or `text="<text>"` (exact)
- `id=<id>`, `data-testid=<value>` (also `data-test-id`, `data-qa`, `data-test`)
- `role=<role>[name="<name>"]` (ARIA role, accessible name exact)
- chaining with ` >> ` (the right part inside the left match; a shadow host's
  open shadow root is entered), and `>> nth=<i>` (zero-based; negative counts from
  the end)

CSS, `text=`, `id=`, `data-testid=` and `role=` also find elements inside open shadow
roots, as Playwright's engines do; XPath does not. Anything else is a `FAIL` that
names it: frames (`>>>`), closed shadow roots, other engines (`internal:…`,
`visible=…`, Playwright's `getByRole(…)` text). The executor runs only in the tab's
top frame.

## Observation commands

`observe_session` in the chat sends these. The server builds the same text digest
as for a server session from them (`cli/src/roboscope/observe.py`).

| Keyword | Args | Output |
|---|---|---|
| `Observe Page` | `{}` or `{"region": "<selector>"}` | JSON string, below |
| `Count Matches` | `{"selector": "<selector>", "item": <i>}` | JSON string `{"total", "visible", "actionable", "hits"}` |
| `Take Screenshot` | `{}` | null; the PNG in `screenshot` (`FAIL` when the tab is not the visible one of its window) |

`Observe Page` reduces the page (or the elements inside every match of `region`,
and those matches themselves if interactive) to its distinct visible interactive
elements, exactly as `_COLLECT` in `cli/src/roboscope/observe.py` does: the same
element selection, the same snapshot per element
(`tag`, `attributes`, `text`, `aria_role`, `aria_name`, `ancestors`, `in_shadow_dom`,
with a region also `state`), identical snapshots collapsed with a count `n`.
Its output:

```json
{"title": "Orders", "url": "https://shop.test/orders", "roots": 1,
 "items": [{"tag": "button", "attributes": {"id": "save"}, "text": "Save",
            "aria_role": "button", "aria_name": "Save",
            "ancestors": [{"tag": "form", "attributes": {"id": "order"}}],
            "in_shadow_dom": false, "n": 1}]}
```

`roots` is the number of elements `region` matched (1 without a region). Never
include a password field's value. Remember which element belongs to which item
index until the next `Observe Page` or navigation.

`Count Matches` counts the elements `selector` matches on the page: `total`;
`visible` (in layout, not hidden, non-zero size); `actionable` (visible and not
disabled or `aria-disabled`); `hits`, how many of them belong to item `item` of
the last observation. `FAIL` if the selector cannot be parsed or nothing was
observed on this page.

## What the server guarantees before a command is sent

- The step passed the harness's guard against the target map (an address in any
  argument, a locator included, must be in the map).
- `Go To` goes to an address of this session's target.
- The tab's last reported address is within the target.
- No argument holds a secret value: secrets are never sent to the browser. A step
  that needs one is refused; the user types it into the tab.
- The keyword is one of the table above, its arguments fit its parameters.

The extension's own check of `allowed` before acting is the second line of
defence, not optional.
