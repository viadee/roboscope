"""Sessions in the tester's browser (GLOSSARY: Session; ADR-0009, ticket #116).

The second engine behind the session interface (`sessions`): the RoboScope
extension attaches one of the user's tabs to a conversation's session and
executes its steps there. The protocol it speaks is
`docs/browser-session-protocol.md`; the keyword subset is `KEYWORDS`.

As an engine this module has the harness's protocol (`start`, `alive`, `stop`,
`step`, `STRING_CAP`, `EngineError`), so `sessions` and the harness library
drive it like rf-mcp, and every step passes the harness's guard against the
target map first (`roboscope.session.execute`). On top, this engine:

- runs only the keywords of `KEYWORDS` (the model is refused with the list);
- sends a step only while the tab's address, which the extension reports with
  every result, is within the session's target; a tab that left ends in a
  refusal, never in a command. `Go To` must stay within the target too. Each
  command carries the target's addresses, so the extension checks again;
- resolves the arguments on the server (`%{NAME}` and Robot Framework's
  constants) and refuses a value that holds a secret: a secret never leaves the
  server, so a browser session cannot type one (the user types it in the tab);
- answers the harness observer's page scripts (`roboscope.observe`) with two
  commands, `Observe Page` and `Count Matches`, so the model gets the same
  digest as on the server; the screenshot is the visible tab's.

A session's live state is process memory (`_tabs`), like the task worker: the
application is one process (README). What a restart needs is in the session's row
(`handle`: the tab's id, the target's addresses, the attachment's hash, the tab's
last address), so a session goes on after a restart (`restore`) once the extension
opens its command stream again; the commands in flight then are lost, never sent
again. A stream that breaks ends the session only when it is not opened again
within `RECONNECT_SECONDS` (`lost`, which `sessions.reap_idle` checks).

The extension's endpoints (`router`, prefix `/browser-sessions`) act as the user
whose token signs the request, on that user's own conversations only.
"""

import asyncio
import base64
import hashlib
import json
import logging
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from roboscope import observe, session, targets
from robot.utils import timestr_to_secs, unescape
from robot.variables.search import search_variable
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from src.assistant import lease, operations, sessions
from src.assistant.models import AssistantSession, Conversation, Message
from src.assistant.router import _own_conversation, require_test_building, role_floor
from src.auth.dependencies import get_current_user
from src.auth.models import User
from src.database import get_db
from src.governance.dependencies import _audit_block, _role_at_least, require_feature

logger = logging.getLogger("roboscope.assistant")

STRING_CAP = 100_000  # characters of one answer the observer reads at once
COMMAND_SECONDS = 30  # how long the server waits for a command's result
KEEPALIVE_SECONDS = 15  # a comment on an idle stream: a lost connection shows
ATTACHMENT = "X-RoboScope-Attachment"  # the header naming the attachment
# How long an attached session waits for its command stream to be opened again
# (after a server restart or a network break): longer than the extension retries.
RECONNECT_SECONDS = 90

# The keyword subset (ADR-0009) in the Browser library's spelling, with its
# parameters as the extension receives them: `name` is required, `name=default`
# optional (sent with its default), `*name` one or more values (a list).
# docs/browser-session-protocol.md lists the same; a test holds them equal.
KEYWORDS = {
    "Go To": ("url",),
    "Click": ("selector", "button=left"),
    "Fill Text": ("selector", "txt", "force=False"),
    "Type Text": ("selector", "txt", "delay=0 ms", "clear=True"),
    "Press Keys": ("selector", "*keys"),
    "Select Options By": ("selector", "attribute", "*values"),
    "Check Checkbox": ("selector", "force=False"),
    "Hover": ("selector",),
    "Get Text": ("selector",),
    "Get Attribute": ("selector", "attribute"),
    "Wait For Elements State": ("selector", "state=visible", "timeout=10 s"),
}
_CHOICES = {
    "button": {"left", "middle", "right"},
    "state": {
        "attached",
        "detached",
        "visible",
        "hidden",
        "enabled",
        "disabled",
        "editable",
        "readonly",
        "selected",
        "deselected",
        "focused",
        "defocused",
        "checked",
        "unchecked",
        "stable",
    },  # fmt: skip
}
_SELECT_BY = {"value", "label", "text", "index"}
_BOOLS = {"true": True, "false": False}
_TIMES = {"delay", "timeout"}  # sent in milliseconds
_PROBE_CHECK = "() => String(!!window.__roboscopeIds)"  # the observer's "page still there?"

UNSUPPORTED = (
    "{keyword} cannot run in the user's browser. A browser session runs only these "
    "keywords: {names}; and observe_session. Use one of them."
)
NOT_ATTACHED = (
    "No tab is attached to this session yet: the user attaches one in the RoboScope "
    "extension (a tab showing an address of target {target}). Ask the user, then try again."
)
NOT_CONNECTED = (
    "The extension is not connected to this session (its command stream is closed). It "
    "reconnects by itself for a minute after a break; if it does not, ask the user to attach "
    "the tab again in the RoboScope extension."
)
LEFT = (
    "The user's tab has left target {target}: it shows {url}, outside {addresses}. Nothing "
    "was sent to it. Ask the user to go back to the target in that tab."
)
SECRET = (
    "An argument holds a secret value. A secret never leaves the server, so a browser "
    "session cannot type it: ask the user to fill it in the tab themselves, or use a "
    "session on the server."
)
ENDED = {
    "detached": "the user detached the tab in the extension",
    "lost": "the extension's connection was lost",
    "stopped": "it was stopped",
}

# What the conversation is told when its browser session ends by itself; in the
# conversation's language (Chinese reads English, as the interface does).
NOTES = {
    "en": {
        "waiting": "The browser session ended: no tab was attached within {minutes} minutes.",
        "idle": "The browser session ended after {minutes} minutes without a step.",
        "detached": "The browser session ended: the tab was detached in the extension.",
        "lost": "The browser session ended: the connection to the extension was lost.",
        "off": "The browser session ended: test building was switched off.",
        "restarted": "The browser session goes on after a server restart. A step that was "
        "running then did not finish: observe the page before the next step.",
    },
    "de": {
        "waiting": "Die Browser-Sitzung wurde beendet: Innerhalb von {minutes} Minuten wurde "
        "kein Tab verbunden.",
        "idle": "Die Browser-Sitzung wurde nach {minutes} Minuten ohne Schritt beendet.",
        "detached": "Die Browser-Sitzung wurde beendet: Der Tab wurde in der Erweiterung getrennt.",
        "lost": "Die Browser-Sitzung wurde beendet: Die Verbindung zur Erweiterung ist "
        "abgebrochen.",
        "off": "Die Browser-Sitzung wurde beendet: Das Erstellen von Tests wurde abgeschaltet.",
        "restarted": "Die Browser-Sitzung geht nach einem Neustart des Servers weiter. Ein "
        "Schritt, der dabei lief, wurde nicht beendet: Beobachten Sie die Seite vor dem "
        "nächsten Schritt.",
    },
    "fr": {
        "waiting": "La session du navigateur est terminée : aucun onglet n'a été attaché en "
        "{minutes} minutes.",
        "idle": "La session du navigateur est terminée après {minutes} minutes sans étape.",
        "detached": "La session du navigateur est terminée : l'onglet a été détaché dans "
        "l'extension.",
        "lost": "La session du navigateur est terminée : la connexion à l'extension a été perdue.",
        "off": "La session du navigateur est terminée : la création de tests a été désactivée.",
        "restarted": "La session du navigateur continue après un redémarrage du serveur. Une "
        "étape en cours à ce moment-là ne s'est pas terminée : observez la page avant l'étape "
        "suivante.",
    },
    "es": {
        "waiting": "La sesión del navegador terminó: no se adjuntó ninguna pestaña en "
        "{minutes} minutos.",
        "idle": "La sesión del navegador terminó tras {minutes} minutos sin ningún paso.",
        "detached": "La sesión del navegador terminó: la pestaña se separó en la extensión.",
        "lost": "La sesión del navegador terminó: se perdió la conexión con la extensión.",
        "off": "La sesión del navegador terminó: se desactivó la creación de pruebas.",
        "restarted": "La sesión del navegador continúa tras un reinicio del servidor. Un paso "
        "que se estaba ejecutando entonces no terminó: observe la página antes del siguiente "
        "paso.",
    },
}


class EngineError(Exception):
    pass


# --- the sessions, in process memory ------------------------------------------------------


@dataclass
class _Command:
    answered: threading.Event = field(default_factory=threading.Event)
    result: dict | None = None


@dataclass
class _Tab:
    env: dict  # the session's environment: %{NAME} resolves from it
    secrets: frozenset  # values that never leave the server
    conversation_id: int = 0
    target: str = ""
    addresses: list = field(default_factory=list)  # the target's, as the map lists them
    attachment: str | None = None  # the hash of the attached extension's secret, or None
    url: str = ""  # the tab's address, as last reported
    stream: tuple | None = None  # (event loop, asyncio.Queue) of the open command stream
    closed: float = field(default_factory=time.time)  # since when no stream is open
    waiting: dict = field(default_factory=dict)  # command id -> _Command
    observed: tuple | None = None  # (address, items JSON) of the last observation
    ended: str | None = None  # why, once ended


_tabs: dict[str, _Tab] = {}
_lock = threading.Lock()
_keeping = threading.Lock()  # `_keep`'s read and write of a row's handle
_reasons: dict[int, str] = {}  # conversation -> why its session ended, until it is told


def start(name, log_path, *, env, python=None, cwd=None, secret_values=()):
    """A session waiting for a tab: its handle. `bind` names its target."""
    tab_id = secrets.token_urlsafe(16)
    with _lock:
        _tabs[tab_id] = _Tab(env=dict(env), secrets=frozenset(s for s in secret_values if s))
    return {"tab": tab_id}


def bind(handle: dict, conversation_id: int, target: str, addresses: list[str]) -> None:
    """Name the session's target; its addresses go into `handle`, which the row keeps."""
    handle["addresses"] = list(addresses)
    with _lock:
        tab = _tabs[handle["tab"]]
        tab.conversation_id, tab.target, tab.addresses = conversation_id, target, list(addresses)
        _reasons.pop(conversation_id, None)


def restore(handle: dict, conversation_id: int, target: str, *, env, secret_values) -> str | None:
    """At startup: the session of a row the previous process left, again, without a
    stream until the extension opens it; or why it had ended (`_finish` ended it
    while a turn ran), and nothing is restored.
    ponytail: one process restores them all; with several workers each would hold its
    own copy, so the stream and the pending results would have to move between them."""
    if handle.get("ended"):
        return handle["ended"]
    if "addresses" not in handle:  # a row of a version before restarts were survived
        return "lost"
    with _lock:
        _tabs[handle["tab"]] = _Tab(
            env=dict(env),
            secrets=frozenset(s for s in secret_values if s),
            conversation_id=conversation_id,
            target=target,
            addresses=list(handle["addresses"]),
            attachment=handle.get("attachment"),
            url=handle.get("url", ""),
        )
    return None


def lost(handle: dict) -> bool:
    """Whether the attached session's stream has stayed closed too long."""
    tab = _tabs.get(handle.get("tab"))
    if tab is None or tab.attachment is None or tab.stream is not None:
        return False
    return time.time() - tab.closed > RECONNECT_SECONDS


def _hash(attachment: str) -> str:
    return hashlib.sha256(attachment.encode()).hexdigest()


def _keep(db: Session, row: AssistantSession, **facts) -> None:
    """Store facts of the session in its row's handle, for a restart, over what the
    row holds now (an `ended` another request stored stays). An update of the row
    only: a row deleted meanwhile (the session ended) stays deleted.
    ponytail: the read and the write are one step by a lock of this process; the
    application is one process (README)."""
    with _keeping:
        now = db.scalar(select(AssistantSession.handle).where(AssistantSession.id == row.id))
        if now is not None:
            db.execute(
                update(AssistantSession)
                .where(AssistantSession.id == row.id)
                .values(handle={**now, **facts})
            )
        db.commit()


def alive(handle: dict) -> bool:
    return handle.get("tab") in _tabs


def stop(handle: dict) -> None:
    _end(handle["tab"], "stopped")


def status(handle: dict) -> str:
    tab = _tabs.get(handle.get("tab"))
    return "ended" if tab is None else "attached" if tab.attachment else "waiting"


def describe(handle: dict) -> dict:
    """What `sessions.state` adds for a browser session."""
    tab, now = _tabs.get(handle.get("tab")), status(handle)
    note = None
    if now == "waiting" and tab:
        note = (
            f"Waiting for the user to attach a tab of target {tab.target} in the RoboScope "
            "extension; steps are refused until then."
        )
    return {"runs_in": "browser", "status": now, "note": note}


def _end(tab_id: str, reason: str) -> _Tab | None:
    """Remove the session: a step waiting for its result is refused, the stream ends."""
    with _lock:
        tab = _tabs.pop(tab_id, None)
        if tab is None:
            return None
        tab.ended = reason
        if reason != "stopped":  # ended by the extension: the conversation is told why
            _reasons[tab.conversation_id] = reason
        for command in tab.waiting.values():
            command.answered.set()  # with no result: the session ended
        stream = tab.stream
    if stream:
        _put(stream, ("end", reason))
    return tab


def _put(stream, item) -> bool:
    loop, queue = stream
    try:
        loop.call_soon_threadsafe(queue.put_nowait, item)
        return True
    except RuntimeError:  # the stream's loop is gone
        return False


def _allowed(tab: _Tab, address: str) -> bool:
    hosts = targets.allowed_host_ports({"addresses": tab.addresses})
    return bool(address) and targets.address_allowed(address, hosts)


# --- the engine's step ------------------------------------------------------------------


def _normal(keyword: str) -> str:
    return keyword.lower().replace(" ", "").replace("_", "").removeprefix("browser.")


_NAMES = {_normal(k): k for k in KEYWORDS}


def supported(keyword: str) -> None:
    """Refuse, with the list, a keyword the extension does not run."""
    if _normal(keyword) not in _NAMES:
        raise ValueError(UNSUPPORTED.format(keyword=keyword, names=", ".join(KEYWORDS)))


def step(handle, keyword, args, assign=None):
    tab = _tabs.get(handle["tab"])
    if tab is None:
        raise EngineError("the browser session has ended")
    name = _normal(keyword)
    if name == "replacevariables":  # the guard's own resolution: answered here
        try:
            value = _resolve(args[0], tab.env)
        except session.Refused as e:
            return {"status": "FAIL", "error": str(e)}
        return {"status": "PASS", "output": value, "length": len(value)}
    if name == "evaluatejavascript":
        return _observer(tab, list(args))
    if name == "takescreenshot":
        return _screenshot(tab, list(args))
    if name not in _NAMES:
        raise session.Refused(UNSUPPORTED.format(keyword=keyword, names=", ".join(KEYWORDS)))
    keyword = _NAMES[name]
    values = _shape(keyword, list(args), tab)
    if keyword == "Go To" and not _allowed(tab, values["url"]):
        raise targets.Refused(
            f"{values['url']} is outside target {tab.target} ({', '.join(tab.addresses)}), "
            "the only addresses this browser session may open."
        )
    return _send(tab, keyword, values)


def _shape(keyword: str, args: list[str], tab: _Tab) -> dict:
    """The arguments by parameter name, resolved and converted; refused when they do
    not fit the keyword's parameters or hold a secret."""
    params = KEYWORDS[keyword]
    names = [p.lstrip("*").split("=")[0] for p in params]
    usage = f"{keyword} takes: {', '.join(params)}"
    values, positional = {}, []
    for arg in args:
        named = re.fullmatch(r"([A-Za-z_]\w*)=(.*)", arg, re.DOTALL)
        if named and named.group(1) in names and f"*{named.group(1)}" not in params:
            values[named.group(1)] = named.group(2)
        else:
            positional.append(arg)
    for param, pname in zip(params, names, strict=True):
        if param.startswith("*"):
            values[pname] = positional
            positional = []
            if not values[pname]:
                raise session.Refused(f"{usage} (at least one {pname})")
        elif positional and pname not in values:
            values[pname] = positional.pop(0)
        elif pname not in values:
            if "=" not in param:
                raise session.Refused(f"{usage} ({pname} is missing)")
            values[pname] = param.split("=", 1)[1]
    if positional:
        raise session.Refused(f"{usage} (too many arguments)")
    out = {}
    for pname, value in values.items():
        many = isinstance(value, list)
        resolved = [_resolve(v, tab.env) for v in value] if many else _resolve(value, tab.env)
        for v in resolved if many else [resolved]:
            if any(s in v for s in tab.secrets):
                raise session.Refused(SECRET)
        out[pname] = _convert(keyword, pname, resolved, usage)
    return out


def _convert(keyword: str, name: str, value, usage: str):
    if isinstance(value, list):
        return value
    if name in ("force", "clear"):
        if value.lower() not in _BOOLS:
            raise session.Refused(f"{usage} ({name} is True or False)")
        return _BOOLS[value.lower()]
    if name in _TIMES:
        try:
            ms = round(timestr_to_secs(value) * 1000)
        except ValueError:
            raise session.Refused(f"{usage} ({name} is a time, e.g. 5 s)") from None
        limit = (COMMAND_SECONDS - 5) * 1000
        if not 0 <= ms <= limit:
            raise session.Refused(f"{usage} ({name} is at most {limit // 1000} s)")
        return ms
    choices = _SELECT_BY if keyword == "Select Options By" and name == "attribute" else None
    choices = _CHOICES.get(name, choices)
    if choices is None:
        return value
    if value.lower() not in choices:
        raise session.Refused(f"{usage} ({name} is one of {', '.join(sorted(choices))})")
    return value.lower()


_SPACES = re.compile(r"space\s*\*\s*(\d{1,3})")


def _resolve(text: str, env: dict) -> str:
    """`text` as Robot Framework would pass it: escapes removed, `%{NAME}` from the
    session's environment and the constants resolved. Any other variable is refused:
    a browser session has no suite to define one."""
    out = []
    while True:
        m = search_variable(text, ignore_errors=True)
        if m.match is None:
            out.append(unescape(text))
            return "".join(out)
        out.append(unescape(m.before))
        out.append(_value(m.match, m.identifier, m.base, m.items, env))
        text = m.after


def _value(match: str, identifier: str, base: str, items, env: dict) -> str:
    refused = session.Refused(
        f"{match} is not available in a browser session: only %{{NAME}} environment "
        "variables and Robot Framework's constants (${EMPTY}, ${SPACE}, ${TRUE}, numbers)."
    )
    if items or "{" in base:
        raise refused
    if identifier == "%":
        name, _, default = base.partition("=")
        if name in env:
            return env[name]
        if "=" in base:
            return default
        raise session.Refused(f"The environment variable {name} is not set in this session.")
    if identifier != "$":
        raise refused
    key = base.lower().replace(" ", "").replace("_", "")
    constants = {"empty": "", "space": " ", "true": "True", "false": "False", "none": "None"}
    if key in constants:
        return constants[key]
    if spaces := _SPACES.fullmatch(base.lower().strip()):
        return " " * int(spaces.group(1))
    for number in (lambda b: int(b, 0), float):
        try:
            return str(number(base.replace("_", "")))
        except ValueError:
            pass
    raise refused


def _send(tab: _Tab, keyword: str, args: dict) -> dict:
    """Send one command to the attached tab and wait for its result, in the
    harness's form. Blocks only its own thread: `sessions` calls the engine on a
    worker thread and renews the turn's lease meanwhile."""
    command_id = secrets.token_urlsafe(12)
    with _lock:
        if tab.ended:
            raise session.Refused(f"The browser session has ended: {ENDED[tab.ended]}.")
        if tab.attachment is None:
            raise session.Refused(NOT_ATTACHED.format(target=tab.target))
        if tab.stream is None:
            raise session.Refused(NOT_CONNECTED)
        if not _allowed(tab, tab.url):
            raise targets.Refused(_left(tab))
        command = tab.waiting[command_id] = _Command()
        stream = tab.stream
    sent = {
        "id": command_id,
        "keyword": keyword,
        "args": args,
        "allowed": tab.addresses,
        "timeout": COMMAND_SECONDS,
    }
    if not _put(stream, ("command", sent)):
        raise session.Refused(NOT_CONNECTED)
    answered = command.answered.wait(COMMAND_SECONDS)
    with _lock:
        tab.waiting.pop(command_id, None)  # a later result for it is refused
    if tab.ended:
        raise session.Refused(f"The browser session has ended: {ENDED[tab.ended]}.")
    if not answered or command.result is None:
        return {
            "status": "FAIL",
            "error": f"The browser did not answer within {COMMAND_SECONDS} s.",
        }
    result = command.result
    if not _allowed(tab, result["url"]):
        raise targets.Refused(_left(tab) + " The step's own result is withheld.")
    if result["status"] != "PASS":
        return {"status": "FAIL", "error": result.get("error") or f"{keyword} failed"}
    out = result.get("output")
    return {"status": "PASS", "output": out, "length": len(out or ""), "result": result}


def _left(tab: _Tab) -> str:
    return LEFT.format(target=tab.target, url=tab.url[:200], addresses=", ".join(tab.addresses))


def _observer(tab: _Tab, args: list[str]) -> dict:
    """The harness observer's page scripts (`roboscope.observe`), answered with the
    extension's observation; any other JavaScript is refused."""
    script = args[1] if len(args) > 1 else ""
    named = dict(a.split("=", 1) for a in args[2:] if "=" in a)
    if script in (observe._PAGE, observe._REGION):
        region = {"region": args[0]} if script == observe._REGION else {}
        r = _send(tab, "Observe Page", region)
        if r["status"] != "PASS":
            return r
        page = json.loads(r["output"] or "{}")
        items = json.dumps(page.get("items", []))
        tab.observed = (tab.url, items)
        out = json.dumps(
            {
                "title": str(page.get("title", ""))[:200],
                "url": str(page.get("url", ""))[:300],
                "length": len(items),
                "roots": int(page.get("roots", 1)),
            }
        )
    elif script == observe._PIECE and tab.observed:
        start, end = (int(i) for i in named["arg"].split(":"))
        out = tab.observed[1][start:end]
    elif script == observe._PROBE:
        # ponytail: one round trip per candidate locator, as rf-mcp makes one call per
        # probe on the server; send all candidates in one command if observing is slow.
        r = _send(tab, "Count Matches", {"selector": args[0], "item": int(named["arg"])})
        r.pop("result", None)
        return r
    elif script == _PROBE_CHECK:
        out = "true" if tab.observed and tab.observed[0] == tab.url else "false"
    else:
        names = ", ".join(KEYWORDS)
        raise session.Refused(UNSUPPORTED.format(keyword="Evaluate JavaScript", names=names))
    return {"status": "PASS", "output": out, "length": len(out)}


def _screenshot(tab: _Tab, args: list[str]) -> dict:
    """The visible tab as PNG, written where the observer asked (`filename=`, without
    the extension), as Browser's Take Screenshot writes it on the server."""
    filename = dict(a.split("=", 1) for a in args if "=" in a).get("filename")
    if not filename:
        raise session.Refused("Take Screenshot runs only for observe_session here.")
    r = _send(tab, "Take Screenshot", {})
    if r["status"] != "PASS":
        return r
    try:
        png = base64.b64decode(r["result"].get("screenshot") or "", validate=True)
    except ValueError:
        png = b""
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        return {"status": "FAIL", "error": "The extension sent no PNG screenshot."}
    path = Path(filename + ".png")
    path.write_bytes(png)
    return {"status": "PASS", "output": str(path), "length": len(str(path))}


# --- the end of a session ------------------------------------------------------------------


def _finish(conversation_id: int, tab_id: str, reason: str) -> None:
    """The extension detached: the session ends. Its row and the note to the
    conversation wait while a turn of it runs (the turn's step hears the end;
    `sessions.reap_idle` ends the row afterwards); the row says it ended before
    the session ends in memory, so a restart from then on does not bring it back,
    and the step waiting on it goes on only once that is stored."""
    if not alive({"tab": tab_id}):
        return  # ended already
    try:
        with sessions.SessionLocal() as db:
            row = sessions._row(db, conversation_id)
            ours = row is not None and row.handle.get("tab") == tab_id
            if ours and lease.held(conversation_id):
                _keep(db, row, ended=reason)
                _end(tab_id, reason)
                return
            if _end(tab_id, reason) is None or not ours:
                return
            sessions.stop(db, conversation_id)
            tell(db, conversation_id, ended_reason(conversation_id, reason))
    except Exception:
        _end(tab_id, reason)  # ended in memory whatever the database did
        logger.exception("Ending the browser session of conversation %s failed", conversation_id)


def ended_reason(conversation_id: int, default: str) -> str:
    """Why the conversation's browser session ended by itself, once."""
    with _lock:
        return _reasons.pop(conversation_id, default)


def tell(db: Session, conversation_id: int, reason: str, minutes: int = 0) -> None:
    """Tell the conversation that its browser session ended by itself (or went on
    after a restart, `restarted`), and its owner's
    open browsers that it changed."""
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        return
    notes = NOTES.get((conv.locale or "en")[:2], NOTES["en"])
    text = notes[reason].format(minutes=minutes)
    db.add(Message(conversation_id=conversation_id, role="assistant", content=text))
    db.commit()
    operations.notify(conv.owner_id, conversation_id, "idle")


# --- the extension's endpoints ----------------------------------------------------------------


def require_chat_floor(
    request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> None:
    """The chat's role floor, for a person or an API token alike: the extension
    signs in with the user's token, whose role is capped at the token's."""
    if not _role_at_least(user, role_floor(db)):
        if request.method != "GET":
            _audit_block(db, request, user, f"insufficient_role:assistant:{user.role}", "assistant")
        raise HTTPException(status_code=403, detail="insufficient_role")


router = APIRouter(
    dependencies=[Depends(require_feature("assistant")), Depends(require_chat_floor)]
)


class Attach(BaseModel):
    url: str = Field(..., min_length=1, max_length=2000, description="The tab's address")


class Result(BaseModel):
    attachment: str = Field(..., max_length=100)
    id: str = Field(..., max_length=100, description="The command's id")
    status: str = Field(..., pattern="^(PASS|FAIL)$")
    url: str = Field(..., max_length=2000, description="The tab's address after the command")
    output: str | None = Field(None, max_length=2_000_000)
    error: str | None = Field(None, max_length=10_000)
    screenshot: str | None = Field(None, max_length=15_000_000, description="PNG, base64")


class Detach(BaseModel):
    attachment: str = Field(..., max_length=100)


def _own_tab(
    conversation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> tuple[AssistantSession, str, _Tab]:
    """The user's own conversation's live browser session; 404 for anyone else's."""
    _own_conversation(db, user, conversation_id)
    row = sessions._row(db, conversation_id)
    tab_id = (row.handle or {}).get("tab") if row and row.engine == __name__ else None
    tab = _tabs.get(tab_id) if tab_id else None
    if tab is None:
        raise HTTPException(status_code=404, detail="No browser session in this conversation")
    return row, tab_id, tab


def _attachment(tab: _Tab, given: str | None) -> None:
    if not (tab.attachment and given and secrets.compare_digest(tab.attachment, _hash(given))):
        raise HTTPException(
            status_code=409, detail="This session is attached to another extension, or to none."
        )


@router.get("", dependencies=[Depends(require_test_building)])
def list_sessions(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list:
    """The user's browser sessions that wait for a tab or have one, with the target's
    addresses, so that the extension offers only a tab that shows one of them."""
    rows = db.execute(
        select(AssistantSession, Conversation.title)
        .join(Conversation, Conversation.id == AssistantSession.conversation_id)
        .where(Conversation.owner_id == user.id, AssistantSession.engine == __name__)
        .order_by(AssistantSession.id)
    ).all()
    out = []
    for row, title in rows:
        tab = _tabs.get((row.handle or {}).get("tab"))
        if tab is not None:
            out.append(
                {
                    "conversation_id": row.conversation_id,
                    "conversation_title": title,
                    "target": tab.target,
                    "addresses": tab.addresses,
                    "status": status(row.handle),
                }
            )
    return out


@router.post("/{conversation_id}/attach", dependencies=[Depends(require_test_building)])
def attach(
    body: Attach,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    own=Depends(_own_tab),
) -> dict:
    """Attach the tab showing `url` to the session: one extension per session."""
    row, _, tab = own
    if getattr(user, "_auth_via_api_token", False):
        allowed = _role_at_least(user, sessions.REPO_ROLE)  # the token's role, no grants
    else:
        try:
            sessions._repo(db, user, row.repo_id)
            allowed = True
        except ValueError:
            allowed = False
    # Refusals audit themselves: the audit middleware skips error responses.
    if not allowed:
        _audit_block(
            db, request, user, f"insufficient_role:browser_attach:{user.role}", "assistant"
        )
        raise HTTPException(status_code=403, detail=f"Needs the role {sessions.REPO_ROLE.value}.")
    if not _allowed(tab, body.url):
        _audit_block(db, request, user, "browser_attach:outside_target", "assistant")
        raise HTTPException(
            status_code=403,
            detail=f"The tab's address is outside target {tab.target} "
            f"({', '.join(tab.addresses)}). Open the target in the tab first.",
        )
    with _lock:
        if tab.ended:
            raise HTTPException(status_code=404, detail="No browser session in this conversation")
        if tab.attachment:
            raise HTTPException(
                status_code=409, detail="A tab is attached to this session already."
            )
        attachment = secrets.token_urlsafe(24)
        tab.attachment, tab.url, tab.closed = _hash(attachment), body.url, time.time()
    row.used_at = time.time()  # the idle time counts from here
    _keep(db, row, attachment=tab.attachment, url=body.url)  # its hash, never the secret
    return {
        "attachment": attachment,
        "conversation_id": row.conversation_id,
        "target": tab.target,
        "addresses": tab.addresses,
        "keywords": {k: list(v) for k, v in KEYWORDS.items()},
        "timeout": COMMAND_SECONDS,
    }


@router.get("/{conversation_id}/commands", dependencies=[Depends(require_test_building)])
async def commands(
    request: Request, db: Session = Depends(get_db), own=Depends(_own_tab)
) -> StreamingResponse:
    """The attached extension's command stream (server-sent events): `command` for
    each step, `end` when the session ends. One stream per session."""
    _, _, tab = own
    # The request's session lives as long as the stream: what it wrote (an API
    # token's last use) is committed now, or SQLite stays locked for every writer.
    db.commit()
    queue: asyncio.Queue = asyncio.Queue()
    with _lock:
        if tab.ended:
            raise HTTPException(status_code=404, detail="No browser session in this conversation")
        _attachment(tab, request.headers.get(ATTACHMENT))
        if tab.stream is not None:
            raise HTTPException(status_code=409, detail="A command stream is open already.")
        tab.stream = (asyncio.get_running_loop(), queue)

    async def events():
        try:
            yield ": connected\n\n"
            while True:
                try:
                    kind, data = await asyncio.wait_for(queue.get(), KEEPALIVE_SECONDS)
                except TimeoutError:
                    if await request.is_disconnected():
                        return
                    yield ": keepalive\n\n"
                    continue
                if kind == "end":
                    yield f"event: end\ndata: {json.dumps({'reason': data})}\n\n"
                    return
                yield f"event: command\ndata: {json.dumps(data)}\n\n"
        finally:
            # A stream that breaks does not end the session: the extension opens it
            # again (after a restart, a network break), else `lost` ends it later.
            with _lock:
                if tab.stream and tab.stream[1] is queue:
                    tab.stream, tab.closed = None, time.time()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@router.post(
    "/{conversation_id}/results", status_code=204, dependencies=[Depends(require_test_building)]
)
def post_result(body: Result, db: Session = Depends(get_db), own=Depends(_own_tab)) -> Response:
    """The result of a command, once: an unknown, expired or answered id is refused
    (a command of the process before a restart too: it is never sent again)."""
    row, _, tab = own
    with _lock:
        _attachment(tab, body.attachment)
        command = tab.waiting.pop(body.id, None)
        if command is None:
            raise HTTPException(status_code=409, detail="Unknown or expired command.")
        moved, tab.url = body.url != tab.url, body.url
        command.result = body.model_dump()
    # Stored before the step goes on: a restart after it checks the next step
    # against this address. The command is this request's alone once popped.
    try:
        if moved:
            _keep(db, row, url=body.url)
    finally:
        command.answered.set()
    return Response(status_code=204)


# Outside the test-building gate, like stopping: a tab can always be detached.
@router.post("/{conversation_id}/detach", status_code=204)
def detach(body: Detach, db: Session = Depends(get_db), own=Depends(_own_tab)) -> Response:
    """Detach the tab: the session ends and the conversation is told."""
    row, tab_id, tab = own
    with _lock:
        _attachment(tab, body.attachment)
    conversation_id = row.conversation_id
    db.commit()  # nothing written: this request holds no lock while `_finish` writes with its own session
    _finish(conversation_id, tab_id, "detached")
    return Response(status_code=204)
