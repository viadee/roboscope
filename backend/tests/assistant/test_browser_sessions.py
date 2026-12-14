"""Sessions in the tester's browser (#116, ADR-0009): the server side of the
extension engine, driven through the chat's HTTP API with the stand-in model and
a scripted extension client that talks to the server over HTTP as the extension
does (`docs/browser-session-protocol.md`): it lists the user's sessions, attaches
a tab, reads commands from the stream and posts results.

The command stream is read while a turn waits for its results, so the scripted
extension calls the application directly over ASGI on a thread of its own (the
test client buffers a whole response); its other requests go through the test
client.
"""

import asyncio
import base64
import json
import threading
import time
from pathlib import Path

import pytest

from src.assistant import browser, lease, sessions
from src.assistant.models import AssistantSession, Message
from src.environments.models import EnvironmentVariable
from src.main import app
from src.webhooks.service import create_api_token
from tests.assistant.conftest import new_conversation
from tests.assistant.test_approval import act, approve
from tests.assistant.test_sessions import (  # noqa: F401  (fixtures)
    PAGE,
    SECRET,
    building,
    harness_engine,
    repo,
    results,
    step,
    turn,
)
from tests.conftest import auth_header

URL = "/api/v1/browser-sessions"
PNG = b"\x89PNG\r\n\x1a\nextension screenshot"


class Extension:
    """The RoboScope extension, scripted: a tab showing `page` at `url`.

    `answer(command)` returns what the extension posts for a command; by default
    it plays the page: Go To moves the tab, Get Text reads "Hello", the
    observation returns the page's items, Count Matches its `matches`, Take
    Screenshot a PNG. Every command received is kept in `commands`."""

    def __init__(self, client, headers, url="https://shop.test/"):
        self.client, self.headers, self.url = client, headers, url
        self.commands: list[dict] = []
        self.events: list[tuple[str, dict]] = []
        self.posted: list = []  # the responses to the results posted
        self.attachment = None
        self.answer = self.play
        self.status = None
        self._open = threading.Event()
        self._done = threading.Event()

    # --- requests through the test client ---

    def sessions(self):
        r = self.client.get(URL, headers=self.headers)
        assert r.status_code == 200, r.text
        return r.json()

    def attach(self, cid, url=None):
        r = self.client.post(
            f"{URL}/{cid}/attach", json={"url": url or self.url}, headers=self.headers
        )
        if r.status_code == 200:
            self.attachment = r.json()["attachment"]
        return r

    def post(self, cid, result: dict):
        return self.client.post(
            f"{URL}/{cid}/results",
            json={"attachment": self.attachment, "url": self.url, **result},
            headers=self.headers,
        )

    def detach(self, cid):
        return self.client.post(
            f"{URL}/{cid}/detach", json={"attachment": self.attachment}, headers=self.headers
        )

    # --- the command stream ---

    def connect(self, cid, attachment=None):
        """Open the command stream on a thread of its own; returns its status."""
        self.cid = cid
        attachment = attachment or self.attachment
        threading.Thread(
            target=asyncio.run, args=(self._stream(cid, attachment),), daemon=True
        ).start()
        assert self._open.wait(10)
        return self.status

    def lose(self):
        """The connection breaks (the browser closed, the network went away)."""
        self._loop.call_soon_threadsafe(self._gone.set)
        assert self._done.wait(10)

    def wait_closed(self):
        assert self._done.wait(10)

    async def _stream(self, cid, attachment):
        self._loop, self._gone = asyncio.get_running_loop(), asyncio.Event()
        asked = False

        async def receive():
            nonlocal asked
            if not asked:
                asked = True
                return {"type": "http.request", "body": b"", "more_body": False}
            await self._gone.wait()
            return {"type": "http.disconnect"}

        buffer = ""

        async def send(message):
            nonlocal buffer
            if message["type"] == "http.response.start":
                self.status = message["status"]
                if self.status != 200:
                    self._open.set()
                return
            buffer += message.get("body", b"").decode()
            if self.status == 200:
                self._open.set()
            while "\n\n" in buffer:
                block, buffer = buffer.split("\n\n", 1)
                fields = dict(
                    line.split(": ", 1) for line in block.splitlines() if not line.startswith(":")
                )
                if "event" in fields:
                    self._event(fields["event"], json.loads(fields["data"]))

        headers = [
            (b"host", b"testserver"),
            (b"x-roboscope-attachment", (attachment or "").encode()),
        ]
        headers += [(k.lower().encode(), v.encode()) for k, v in self.headers.items()]
        path = f"{URL}/{cid}/commands"
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": headers,
            "client": ("testclient", 50000),
            "server": ("testserver", 80),
        }
        try:
            await app(scope, receive, send)
        finally:
            self._open.set()
            self._done.set()

    def _event(self, event, data):
        self.events.append((event, data))
        if event == "command":
            self.commands.append(data)
            result = self.answer(data)
            if result is not None:
                self.posted.append(self.post(self.cid, {"id": data["id"], **result}))

    def play(self, command):
        keyword, args = command["keyword"], command["args"]
        if keyword == "Go To":
            self.url = args["url"]
            return {"status": "PASS"}
        if keyword == "Get Text":
            return {"status": "PASS", "output": "Hello"}
        if keyword == "Observe Page":
            page = {"title": PAGE["title"], "url": self.url, "items": PAGE["items"]}
            return {"status": "PASS", "output": json.dumps(page)}
        if keyword == "Count Matches":
            hits = PAGE["matches"].get(args["selector"], [])
            n = len(hits)
            counts = {"total": n, "visible": n, "actionable": n, "hits": hits.count(args["item"])}
            return {"status": "PASS", "output": json.dumps(counts)}
        if keyword == "Take Screenshot":
            return {"status": "PASS", "screenshot": base64.b64encode(PNG).decode()}
        return {"status": "PASS"}


@pytest.fixture(autouse=True)
def plain_variables(request, db_session):
    """Variables of no secret, of the repository's environment (the server's own
    environment never reaches a session)."""
    if "repo" not in request.fixturenames:
        return
    env_id = request.getfixturevalue("repo").environment_id
    for key, value in {"SHOP_USER": "shop-user", "ELSEWHERE": "https://elsewhere.example/"}.items():
        db_session.add(EnvironmentVariable(environment_id=env_id, key=key, value=value))
    db_session.flush()


def start_browser(client, standin, user, repo) -> int:
    """A conversation whose browser session the user approved: it waits for a tab."""
    cid = new_conversation(client, user)
    events = turn(
        client,
        standin,
        user,
        cid,
        act("s", "propose_session_start", repo_id=repo.id, target="shop", runs_in="browser"),
    )
    (pending,) = [d for e, d in events if e == "action"]
    assert pending["values"] == {
        "conversation_id": cid,
        "repo_id": repo.id,
        "target": "shop",
        "runs_in": "browser",
    }
    standin.replies = [[{"text": "waiting for your tab"}]]
    status, events = approve(client, user, cid, pending["id"])
    assert status == 200, events
    (done,) = [d for e, d in events if e == "action"]
    assert done["state"] == "executed", done
    assert '"status":"waiting"' in done["outcome"].replace(" ", ""), done["outcome"]
    return cid


def attached(client, standin, user, repo) -> tuple[int, Extension]:
    cid = start_browser(client, standin, user, repo)
    ext = Extension(client, auth_header(user))
    assert ext.attach(cid).status_code == 200
    assert ext.connect(cid) == 200
    return cid, ext


# --- start, attach, step, observe ------------------------------------------------------


def test_a_browser_session_waits_for_a_tab_then_steps_run_in_it(
    client, standin, admin_user, building, repo, db_session
):
    cid = start_browser(client, standin, admin_user, repo)
    h = auth_header(admin_user)
    state = client.get(f"/api/v1/sessions/{cid}", headers=h).json()
    assert state["runs_in"] == "browser" and state["status"] == "waiting"

    # Before a tab is attached, a step says so.
    out = results(turn(client, standin, admin_user, cid, step("x", "Go To", "https://shop.test/a")))
    assert out["x"].startswith("Error: No tab is attached") and "extension" in out["x"]

    ext = Extension(client, h)
    (listed,) = ext.sessions()
    assert listed == {
        "conversation_id": cid,
        "conversation_title": listed["conversation_title"],
        "target": "shop",
        "addresses": ["shop.test"],
        "status": "waiting",
    }
    r = ext.attach(cid)
    assert r.status_code == 200, r.text
    assert r.json()["addresses"] == ["shop.test"] and "Click" in r.json()["keywords"]
    assert ext.connect(cid) == 200
    assert ext.sessions()[0]["status"] == "attached"

    out = results(
        turn(
            client,
            standin,
            admin_user,
            cid,
            step("go", "Go To", "https://shop.test/orders"),
            step("t", "Get Text", "id=total"),
            step("f", "Fill Text", "#q", "%{SHOP_USER}"),
        )
    )
    assert out == {"go": "PASS", "t": "PASS  Hello", "f": "PASS"}
    go, text, fill = ext.commands
    assert go["keyword"] == "Go To" and go["args"] == {"url": "https://shop.test/orders"}
    assert go["allowed"] == ["shop.test"] and go["timeout"] == browser.COMMAND_SECONDS
    assert text["args"] == {"selector": "id=total"}
    assert fill["args"] == {"selector": "#q", "txt": "shop-user", "force": False}
    assert len({c["id"] for c in ext.commands}) == 3
    assert all(r.status_code == 204 for r in ext.posted)


def test_an_observation_gives_the_model_the_digest_and_the_user_the_screenshot(
    client, standin, admin_user, building, repo
):
    cid, ext = attached(client, standin, admin_user, repo)
    out = results(turn(client, standin, admin_user, cid, act("o", "observe_session")))
    assert out["o"].startswith('page "Orders for ***"'), out["o"]  # masked like on the server
    assert 'role=button[name="Save"]' in out["o"] or "#save" in out["o"]
    assert out["o"].endswith("A screenshot of the page is shown to the user (not to you).")
    shot = client.get(f"/api/v1/sessions/{cid}/screenshots/o", headers=auth_header(admin_user))
    assert shot.status_code == 200 and shot.content == PNG
    sent = json.dumps(standin.calls[-1]["messages"])
    assert "PNG" not in sent and SECRET not in sent


def test_the_extension_signs_in_with_the_users_api_token_capped_at_its_role(
    client, standin, admin_user, building, repo, db_session
):
    cid = start_browser(client, standin, admin_user, repo)
    _, editor = create_api_token(db_session, "extension", "editor", admin_user.id)
    _, viewer = create_api_token(db_session, "read-only", "viewer", admin_user.id)
    db_session.flush()
    ext = Extension(client, {"Authorization": f"Bearer {editor}"})
    assert [s["conversation_id"] for s in ext.sessions()] == [cid]
    assert ext.attach(cid).status_code == 200 and ext.connect(cid) == 200
    # The test's requests share one database session, so one user object: the
    # token's request left it marked as signed in by token; the chat is a person's.
    vars(admin_user).pop("_auth_via_api_token", None)
    db_session.refresh(admin_user)
    out = results(turn(client, standin, admin_user, cid, step("t", "Get Text", "h1")))
    assert out["t"] == "PASS  Hello"
    # A token scoped below the test-building floor gains nothing from its user's role.
    low = Extension(client, {"Authorization": f"Bearer {viewer}"})
    assert client.get(URL, headers=low.headers).status_code == 403
    assert low.attach(cid).status_code == 403
    assert low.post(cid, {"id": "x", "status": "PASS"}).status_code == 403


# --- the subset --------------------------------------------------------------------------


def test_a_keyword_outside_the_subset_is_refused_with_the_list(
    client, standin, admin_user, building, repo
):
    cid, ext = attached(client, standin, admin_user, repo)
    out = results(
        turn(
            client,
            standin,
            admin_user,
            cid,
            step("js", "Evaluate JavaScript", "${None}", "() => document.cookie"),
            step("up", "Upload File By Selector", "#f", "/etc/passwd"),
            step("rv", "Replace Variables", "%{API_PASSWORD}"),
            step("shape", "Get Text", "h1", "==", "Hello"),
            step("var", "Fill Text", "#q", "${PASSWORD}"),
        )
    )
    listed = (
        "A browser session runs only these keywords: Go To, Click, Fill Text, Type Text, "
        "Press Keys, Select Options By, Check Checkbox, Hover, Get Text, Get Attribute, "
        "Wait For Elements State; and observe_session."
    )
    for key in ("js", "up", "rv"):
        assert out[key].startswith("Error: ") and listed in out[key], out[key]
    assert out["shape"] == "Error: Get Text takes: selector (too many arguments)"
    assert "${PASSWORD} is not available in a browser session" in out["var"]
    assert ext.commands == []  # nothing reached the tab


def test_the_keyword_list_is_the_one_the_protocol_documents():
    doc = Path(__file__).resolve().parents[3] / "docs" / "browser-session-protocol.md"
    rows = [line.split("|")[1:3] for line in doc.read_text().splitlines() if line.startswith("| `")]
    documented = {k.strip(" `"): tuple(a.strip(" `") for a in p.split(",")) for k, p in rows}
    keywords = {k: v for k, v in documented.items() if k in browser.KEYWORDS}
    assert keywords == browser.KEYWORDS


# --- the guards ----------------------------------------------------------------------------


def test_a_step_outside_the_map_or_the_target_never_reaches_the_tab(
    client, standin, admin_user, building, repo
):
    (Path(repo.local_path) / "targets.toml").write_text(
        '[shop]\naddresses = ["shop.test"]\nsecrets = ["API_PASSWORD"]\n'
        '[bank]\naddresses = ["bank.test"]\n'
    )
    cid, ext = attached(client, standin, admin_user, repo)
    out = results(
        turn(
            client,
            standin,
            admin_user,
            cid,
            step("evil", "Go To", "https://evil.example/"),
            step("locator", "Click", 'a[href="https://evil.example/x"]'),
            step("variable", "Go To", "%{ELSEWHERE}"),
            step("other", "Go To", "https://bank.test/"),  # in the map, not this target
            step("secret", "Fill Text", "#pw", "%{API_PASSWORD}"),
        )
    )
    assert out["evil"].startswith("Error: https://evil.example/ is not an allowed address")
    assert out["locator"].startswith("Error: https://evil.example/x is not an allowed address")
    assert out["variable"].startswith("Error: https://elsewhere.example/ is not an allowed")
    assert out["other"].startswith("Error: https://bank.test/ is outside target shop")
    assert out["secret"].startswith("Error: An argument holds a secret value.")
    assert ext.commands == []
    assert SECRET not in json.dumps(standin.calls)


def test_a_tab_that_left_the_target_gets_no_further_command(
    client, standin, admin_user, building, repo
):
    cid, ext = attached(client, standin, admin_user, repo)

    def wander(command):  # the click follows a link off the target
        ext.url = "https://evil.example/landing"
        return {"status": "PASS", "output": "secret page text"}

    ext.answer = wander
    out = results(
        turn(
            client,
            standin,
            admin_user,
            cid,
            step("c", "Click", "#link"),
            step("next", "Get Text", "h1"),
            act("o", "observe_session"),
        )
    )
    left = "Error: The user's tab has left target shop: it shows https://evil.example/landing"
    assert out["c"].startswith(left) and out["c"].endswith("The step's own result is withheld.")
    assert "secret page text" not in json.dumps(standin.calls)
    assert out["next"].startswith(left) and out["o"].startswith(left)
    assert len(ext.commands) == 1


def test_a_tab_outside_the_target_cannot_be_attached(
    client, standin, admin_user, building, repo, db_session
):
    cid = start_browser(client, standin, admin_user, repo)
    ext = Extension(client, auth_header(admin_user))
    r = ext.attach(cid, "https://evil.example/")
    assert r.status_code == 403 and "outside target shop" in r.json()["detail"]
    assert ext.sessions()[0]["status"] == "waiting"
    from src.audit.models import AuditLog

    blocked = db_session.query(AuditLog).filter_by(action="blocked").all()
    assert [b.detail for b in blocked] == ["browser_attach:outside_target"]


# --- one user, one extension ------------------------------------------------------------------


def test_another_users_token_reaches_nothing_of_the_session(
    client, standin, admin_user, building, repo, db_session
):
    from src.auth.constants import Role
    from src.auth.models import User
    from src.auth.service import hash_password

    other = User(email="o@x.com", username="o", hashed_password=hash_password("x"), role=Role.ADMIN)
    db_session.add(other)
    db_session.flush()
    cid, ext = attached(client, standin, admin_user, repo)
    _, token = create_api_token(db_session, "theirs", "admin", other.id)
    db_session.flush()
    for headers in (auth_header(other), {"Authorization": f"Bearer {token}"}):
        thief = Extension(client, headers)
        thief.attachment = ext.attachment  # even knowing the attachment
        assert thief.sessions() == []
        assert thief.attach(cid).status_code == 404
        assert thief.post(cid, {"id": "x", "status": "PASS"}).status_code == 404
        assert thief.detach(cid).status_code == 404
        assert thief.connect(cid, ext.attachment) == 404
    assert ext.sessions()[0]["status"] == "attached"


def test_a_second_extension_cannot_attach_or_read_the_commands(
    client, standin, admin_user, building, repo
):
    cid, ext = attached(client, standin, admin_user, repo)
    second = Extension(client, auth_header(admin_user))
    r = second.attach(cid)
    assert r.status_code == 409 and "attached" in r.json()["detail"]
    assert second.connect(cid, "guessed") == 409
    third = Extension(client, auth_header(admin_user))
    assert third.connect(cid, ext.attachment) == 409  # one stream at a time
    second.attachment = "guessed"
    assert second.detach(cid).status_code == 409
    out = results(turn(client, standin, admin_user, cid, step("t", "Get Text", "h1")))
    assert out["t"] == "PASS  Hello" and len(ext.commands) == 1


def test_a_result_is_taken_once_and_only_for_a_live_command(
    client, standin, admin_user, building, repo, monkeypatch
):
    cid, ext = attached(client, standin, admin_user, repo)
    turn(client, standin, admin_user, cid, step("t", "Get Text", "h1"))
    (command,) = ext.commands
    replay = ext.post(cid, {"id": command["id"], "status": "PASS", "output": "forged"})
    assert replay.status_code == 409 and replay.json()["detail"] == "Unknown or expired command."
    assert ext.post(cid, {"id": "made-up", "status": "PASS"}).status_code == 409

    monkeypatch.setattr(browser, "COMMAND_SECONDS", 1)
    ext.answer = lambda command: None  # the extension never answers in time
    out = results(turn(client, standin, admin_user, cid, step("late", "Get Text", "h1")))
    assert out["late"] == "FAIL  The browser did not answer within 1 s."
    late = ext.post(cid, {"id": ext.commands[-1]["id"], "status": "PASS", "output": "late"})
    assert late.status_code == 409


# --- the end ------------------------------------------------------------------------------------


def notes(db_session, cid) -> list[str]:
    rows = db_session.query(Message).filter_by(conversation_id=cid, role="assistant").all()
    return [m.content for m in rows if m.content.startswith("The browser session ")]


def test_detaching_ends_the_session_and_tells_the_conversation(
    client, standin, admin_user, building, repo, db_session
):
    cid, ext = attached(client, standin, admin_user, repo)
    assert ext.detach(cid).status_code == 204
    ext.wait_closed()
    assert ext.events[-1] == ("end", {"reason": "detached"})
    assert client.get(f"/api/v1/sessions/{cid}", headers=auth_header(admin_user)).json() is None
    assert ext.sessions() == []
    assert notes(db_session, cid) == [
        "The browser session ended: the tab was detached in the extension."
    ]


def test_a_lost_stream_waits_for_the_extension_to_reconnect_then_ends(
    client, standin, admin_user, building, repo, db_session, monkeypatch
):
    cid, ext = attached(client, standin, admin_user, repo)
    ext.lose()  # a network break: the extension reconnects with its attachment
    sessions.reap_idle()
    assert sessions.state(db_session, cid)["status"] == "attached"
    out = results(turn(client, standin, admin_user, cid, step("t", "Get Text", "h1")))
    assert out["t"].startswith("Error: The extension is not connected") and ext.commands == []
    again = reconnect(client, ext, cid)
    out = results(turn(client, standin, admin_user, cid, step("t", "Get Text", "h1")))
    assert out["t"] == "PASS  Hello" and len(again.commands) == 1

    again.lose()  # and this time it does not come back
    monkeypatch.setattr(browser, "RECONNECT_SECONDS", 0)
    sessions.reap_idle()
    assert sessions.state(db_session, cid) is None
    assert notes(db_session, cid) == [
        "The browser session ended: the connection to the extension was lost."
    ]


def reconnect(client, ext, cid) -> Extension:
    """The extension opens its command stream again, with the attachment it holds."""
    again = Extension(client, ext.headers, ext.url)
    again.attachment = ext.attachment
    assert again.connect(cid) == 200
    return again


def restart():
    """The server stops and starts again: what it held in memory is gone."""
    sessions.stop_all()  # its shutdown, if it gets to one
    browser._tabs.clear()
    browser._reasons.clear()
    sessions.clean_leftovers()  # its startup


def test_an_attached_session_goes_on_after_a_server_restart(
    client, standin, admin_user, building, repo, db_session
):
    cid, ext = attached(client, standin, admin_user, repo)
    out = results(
        turn(client, standin, admin_user, cid, step("go", "Go To", "https://shop.test/cart"))
    )
    assert out["go"] == "PASS"
    (before,) = ext.commands
    restart()  # between turns: nothing was lost, the conversation is not told
    assert notes(db_session, cid) == []
    dead = lease.take(cid)  # a turn of it runs when the process ends
    ext.lose()  # the process ends: its stream breaks
    restart()

    # What the server kept: never the attachment itself, only its hash.
    handle = sessions._row(db_session, cid).handle
    assert ext.attachment not in json.dumps(handle)
    assert handle["url"] == "https://shop.test/cart"
    # A command of the previous process is never sent again, nor its late result taken.
    late = ext.post(cid, {"id": before["id"], "status": "PASS", "output": "late"})
    assert late.status_code == 409
    assert notes(db_session, cid) == [
        "The browser session goes on after a server restart. A step that was running then "
        "did not finish: observe the page before the next step."
    ]
    lease.free(cid, dead)  # the dead turn's lease runs out
    # Only the attached extension reconnects; then the session goes on.
    thief = Extension(client, ext.headers)
    assert thief.connect(cid, "guessed") == 409
    again = reconnect(client, ext, cid)
    out = results(turn(client, standin, admin_user, cid, step("t", "Get Text", "h1")))
    assert out["t"] == "PASS  Hello"
    assert [c["keyword"] for c in again.commands] == ["Get Text"]
    assert again.commands[0]["allowed"] == ["shop.test"]


def test_a_waiting_session_still_waits_after_a_server_restart(
    client, standin, admin_user, building, repo, db_session
):
    cid = start_browser(client, standin, admin_user, repo)
    restart()
    ext = Extension(client, auth_header(admin_user))
    assert [s["status"] for s in ext.sessions()] == ["waiting"]
    assert ext.attach(cid).status_code == 200 and ext.connect(cid) == 200
    out = results(turn(client, standin, admin_user, cid, step("t", "Get Text", "h1")))
    assert out["t"] == "PASS  Hello"
    assert notes(db_session, cid) == []


def test_a_session_that_ended_stays_ended_after_a_server_restart(
    client, standin, admin_user, building, repo, db_session
):
    cid, ext = attached(client, standin, admin_user, repo)
    # The user detaches while a turn runs: the row waits for the turn to end.
    ext.answer = lambda command: ext.detach(cid) and None
    out = results(turn(client, standin, admin_user, cid, step("t", "Get Text", "h1")))
    assert out["t"].startswith("Error: The browser session has ended")
    ext.wait_closed()
    restart()  # before the reaper ended the row
    assert sessions.state(db_session, cid) is None
    assert Extension(client, ext.headers).connect(cid, ext.attachment) == 404
    assert notes(db_session, cid) == [
        "The browser session ended: the tab was detached in the extension."
    ]


def test_a_session_whose_repository_is_gone_ends_at_the_restart(
    client, standin, admin_user, building, repo, db_session
):
    cid, ext = attached(client, standin, admin_user, repo)
    ext.lose()
    sessions._row(db_session, cid).repo_id = 999_999
    db_session.flush()
    restart()
    assert sessions.state(db_session, cid) is None
    assert notes(db_session, cid) == [
        "The browser session ended: the connection to the extension was lost."
    ]


def test_a_detach_during_a_step_ends_the_step_then_the_session(
    client, standin, admin_user, building, repo, db_session
):
    cid, ext = attached(client, standin, admin_user, repo)
    ext.answer = lambda command: ext.detach(cid) and None  # the user detaches meanwhile
    out = results(turn(client, standin, admin_user, cid, step("t", "Get Text", "h1")))
    assert out["t"] == (
        "Error: The browser session has ended: the user detached the tab in the extension."
    )
    sessions.reap_idle()  # the next minute, once the turn has ended
    assert sessions.state(db_session, cid) is None
    assert notes(db_session, cid) == [
        "The browser session ended: the tab was detached in the extension."
    ]


def test_a_wait_never_answered_ends_after_the_idle_time(
    client, standin, admin_user, building, repo, db_session
):
    cid = start_browser(client, standin, admin_user, repo)
    db_session.get(AssistantSession, sessions._row(db_session, cid).id).used_at = (
        time.time() - 16 * 60
    )
    db_session.flush()
    sessions.reap_idle()
    assert sessions.state(db_session, cid) is None
    assert notes(db_session, cid) == [
        "The browser session ended: no tab was attached within 15 minutes."
    ]


def test_browser_sessions_count_toward_the_instance_limit(
    client, standin, admin_user, building, repo, db_session
):
    from src.settings.models import AppSetting

    db_session.add(AppSetting(key=sessions.MAX_KEY, value="1", value_type="int", category="ai"))
    db_session.flush()
    start_browser(client, standin, admin_user, repo)
    other = new_conversation(client, admin_user)
    r = client.post(
        f"/api/v1/sessions/{other}/{repo.id}",
        json={"target": "shop"},
        headers=auth_header(admin_user),
    )
    assert r.status_code == 409 and "limit of 1 sessions" in r.json()["detail"]


def test_switched_off_the_extension_is_refused_but_can_detach(
    client, standin, admin_user, building, repo, monkeypatch
):
    cid, ext = attached(client, standin, admin_user, repo)
    monkeypatch.setenv("ROBOSCOPE_FEATURE_ASSISTANT_TEST_BUILDING", "false")
    assert client.get(URL, headers=ext.headers).status_code == 403
    assert ext.post(cid, {"id": "x", "status": "PASS"}).status_code == 403
    assert ext.detach(cid).status_code == 204


# --- the chat offers the user's browser (#117) ---------------------------------------------


@pytest.mark.parametrize("display", ["false", "true"])
def test_the_model_is_told_whether_the_server_can_show_a_browser(
    client, standin, admin_user, building, display, monkeypatch
):
    monkeypatch.setenv("ROBOSCOPE_HEADED_BROWSER", display)
    cid = new_conversation(client, admin_user)
    turn(client, standin, admin_user, cid, act("x", "list_workspace_files"))
    system = standin.calls[0]["system"]
    assert "attaches a tab in the RoboScope extension" in system
    offered = "This server cannot show a browser window: for a web target, offer" in system
    assert offered == (display == "false")


def test_without_test_building_the_browser_is_not_mentioned(
    client, standin, admin_user, monkeypatch
):
    monkeypatch.setenv("ROBOSCOPE_HEADED_BROWSER", "false")
    cid = new_conversation(client, admin_user)
    turn(client, standin, admin_user, cid, act("x", "list_workspace_files"))
    assert "RoboScope extension" not in standin.calls[0]["system"]
