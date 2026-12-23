"""Sessions on the server (GLOSSARY: Session; spec #102, ticket #113).

The assistant drives a headless session of the harness against a target of a
repository's target map, on the server: one per conversation at most, and at
most `assistant_sessions_max` at a time on the instance. The interface the
tools and endpoints use is `start`, `stop`, `step`, `observe` and `state`; the
harness library (`roboscope.session`, `roboscope.observe`) does the work, with
the engine module a session's row names (rf-mcp's `roboscope.engine`, or the
stand-in of the tests), so another engine plugs in as another module.

- The engine runs on the Python of the virtual environment of the repository's
  environment, with that environment's variables (secrets decrypted), in the
  repository's SHARED working copy (its `targets.toml`, which the assistant
  cannot write), and with a state directory outside every repository:
  `WORKSPACE_DIR/.assistant-sessions/c<conversation>/state`.
- Starting is a changing action (`START`, an endpoint in `router`) that waits
  for the user's approval and names the target. Steps, observations and the
  keyword search run without approval in the conversation's live session, behind
  the harness's own guards (`session.step` / `session.execute`): refused outside
  the map exactly as the CLI refuses them.
- An observation returns the text digest; the page's screenshot is stored beside
  the state and served to the conversation's owner only (`screenshot`).
- A session ends on stop, after the idle time (`reap_idle`, every minute), when
  its conversation is deleted, at shutdown (`stop_all`), and at the next start
  for what a stopped process left (`clean_leftovers`). A session in the user's
  browser outlives a restart instead: the next start restores it from its row.
"""

import hashlib
import importlib
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as Waiting
from pathlib import Path

from roboscope import database as databases
from roboscope import keywords, masking, session, targets
from roboscope import observe as observer
from sqlalchemy import delete, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from src.assistant import lease
from src.assistant.models import AssistantSession, Conversation
from src.assistant.tools import TOOLS, Tool, ToolContext
from src.auth.constants import ROLE_HIERARCHY, Role
from src.auth.models import User
from src.auth.permissions import effective_role
from src.config import settings
from src.database import SessionLocal
from src.environments.models import Environment, EnvironmentKeywordCache
from src.environments.service import resolve_env_vars
from src.environments.venv_utils import check_rfbrowser_initialized, get_python_path
from src.execution.masking import secret_values
from src.explorer.library_mapping import PINNED_VERSIONS
from src.governance.dependencies import _role_at_least
from src.governance.flags import resolve_flag
from src.insecure_tls import CHILD_ENV
from src.repos import target_map
from src.repos.models import Repository
from src.settings.service import get_setting_value

logger = logging.getLogger("roboscope.assistant")

FLAG = "assistantTestBuilding"
ROLE_KEY = "features.assistantTestBuilding.role"
MAX_KEY = "assistant_sessions_max"
IDLE_KEY = "assistant_session_idle_minutes"
START = "POST /sessions/{conversation_id}/{repo_id}"
ROOT = ".assistant-sessions"  # a leading dot: no repository can be named so
NAME = "chat"  # the harness's name of the session, inside its own state directory
REPO_ROLE = Role.RUNNER  # on the repository: a session runs keywords like a run does
BROWSER = "src.assistant.browser"  # the engine of a session in the user's browser (#116)
DESKTOP = "src.assistant.desktop"  # and of one on the computer's desktop (ADR-0011)
ENGINES = {"browser": BROWSER, "desktop": DESKTOP}

# As the harness's skill says: Playwright's default headless shell can hang every Click
# (and the observation's screenshot) on "stable" (seen on macOS); the full Chromium does not.
BROWSER_FORM = "New Browser chromium headless=True channel=chromium"
NO_SESSION = (
    "There is no session in this conversation. Propose one with propose_session_start; "
    "it starts when the user approves it."
)
HEADED = (
    "{keyword} would open a browser window on the server: a session here is headless. "
    f"Use {BROWSER_FORM}, then New Page."
)
_TRUE = {"true", "${true}", "1", "yes", "on"}
_NAMED = re.compile(r"\s*([A-Za-z_]\w*)\s*=(.*)", re.DOTALL)
# Of the server's environment, an engine, a dry run or a run the model steers gets only
# what it needs: an allow-list, so neither RoboScope's own configuration (SECRET_KEY,
# DATABASE_URL, ...) nor anything else the server process holds (tokens, cloud
# profiles) reaches it. The insecure-TLS switch and its variables do (the harness and
# its tools honour them); LC_* by prefix. Proxies are not taken: set them on the
# environment (a proxy URL may carry a password).
_NEEDED = {
    "PATH", "HOME", "USER", "LOGNAME", "TMPDIR", "TEMP", "TMP", "TZ", "LANG", "LANGUAGE",
    "DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "XAUTHORITY",  # a headed browser
    "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "USERPROFILE", "APPDATA",
    "LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA", "NUMBER_OF_PROCESSORS",
    "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",  # a CA
    "NODE_EXTRA_CA_CERTS", "GIT_SSL_CAINFO",
    "PLAYWRIGHT_BROWSERS_PATH", "INSECURE_TLS", *(k.upper() for k in CHILD_ENV),
}  # fmt: skip


def server_env() -> dict[str, str]:
    """The part of the server's environment a child the model steers gets (`_NEEDED`)."""
    return {
        k: v for k, v in os.environ.items() if k.upper() in _NEEDED or k.upper().startswith("LC_")
    }


# Which harness packages the environment's own Python has (not the server's).
_PROBE = (
    "import importlib.util as u, json; "
    "print(json.dumps({m: u.find_spec(m) is not None "
    "for m in ('roboscope', 'robotmcp', 'Browser', 'PlatynUI')}))"
)

_starting = threading.Lock()  # the limits' check and the new row: one step


# --- who may ------------------------------------------------------------------------


def refusal(db: Session, user: User) -> str | None:
    """Why `user` may not build tests with sessions now, or None."""
    if not resolve_flag(db, FLAG).value:
        return "Test building with sessions is switched off on this instance."
    try:
        floor = Role(get_setting_value(db, ROLE_KEY) or Role.EDITOR)
    except ValueError:
        floor = Role.ADMIN  # a mistyped floor closes, never opens
    if not _role_at_least(user, floor):
        return f"Test building with sessions needs the role {floor.value} or higher."
    return None


def offered(ctx: ToolContext) -> bool:
    return refusal(ctx.db, ctx.user) is None


def _repo(db: Session, user: User, repo_id, role: Role = REPO_ROLE) -> Repository:
    repo = db.get(Repository, repo_id) if type(repo_id) is int else None
    if repo is None:
        raise ValueError(f"There is no repository with the id {repo_id!r}.")
    if ROLE_HIERARCHY[effective_role(db, user, repo)] < ROLE_HIERARCHY[role]:
        raise ValueError(f"The user's role on repository {repo.id} is below {role.value}.")
    return repo


# --- where ---------------------------------------------------------------------------


def _folder(conversation_id: int) -> Path:
    return Path(settings.WORKSPACE_DIR) / ROOT / f"c{conversation_id}"


def _state(conversation_id: int) -> Path:
    return _folder(conversation_id) / "state"


def screenshot(conversation_id: int, call_id: str) -> Path:
    """Where the screenshot of the observation `call_id` (a tool call's id) is."""
    name = hashlib.sha256(call_id.encode()).hexdigest()[:32]
    return _folder(conversation_id) / "screenshots" / f"{name}.png"


def environment_of(db: Session, repo: Repository) -> Environment:
    """The repository's environment, else the default one, with a virtual environment."""
    env = db.get(Environment, repo.environment_id) if repo.environment_id else None
    env = env or db.scalar(select(Environment).where(Environment.is_default))
    if env is None:
        raise ValueError(f"Repository {repo.id} has no environment and there is no default one.")
    if not env.venv_path:
        raise ValueError(f"Environment {env.id} ({env.name}) has no Python virtual environment.")
    return env


def _child_env(db: Session, environment_id: int) -> dict[str, str]:
    """The engine's whole environment: what it needs of the server's (`server_env`),
    plus the environment's variables."""
    return {**server_env(), **resolve_env_vars(db, environment_id)}


def _secrets(db: Session, environment_id: int, root: Path, env: dict) -> frozenset[str]:
    """What is masked: the environment's secret values, and the values of the
    variables the target map names as secrets."""
    return frozenset(secret_values(db, environment_id)) | masking.values(root, env)


def _engine(name: str | None = None):
    """The engine module: the one a session was started with, else the harness's
    choice (`ROBOSCOPE_ENGINE`, which the tests set to the stand-in)."""
    return importlib.import_module(name) if name else session._engine()


def _target(root: Path, target: str) -> None:
    """Refuse a start without a target map, or for a target not in it."""
    try:
        data = targets.load(root)
    except targets.MapError as e:
        raise ValueError(f"The target map cannot be read: {e}") from None
    if data is None:
        raise ValueError(
            "The repository has no target map (targets.toml), so no session may start. "
            "Ask the user to add the targets and addresses you may use to it."
        )
    if target not in data:
        raise ValueError(
            f"There is no target {target!r} in the target map; it lists: "
            f"{', '.join(data) or 'none'}."
        )


# --- the session interface -----------------------------------------------------------


def _row(db: Session, conversation_id: int) -> AssistantSession | None:
    return db.scalar(
        select(AssistantSession).where(AssistantSession.conversation_id == conversation_id)
    )


def on_desktop(ctx: ToolContext) -> bool:
    row = _row(ctx.db, ctx.conversation.id)
    return row is not None and row.engine == DESKTOP


def state(db: Session, conversation_id: int) -> dict | None:
    row = _row(db, conversation_id)
    if row is None:
        return None
    return {
        "conversation_id": conversation_id,
        "repo_id": row.repo_id,
        "environment_id": row.environment_id,
        "target": row.target,
        "used_at": row.used_at,
        **(_engine(row.engine).describe(row.handle) if row.engine in ENGINES.values() else {}),
    }


def start(
    db: Session, conversation_id: int, repo: Repository, target: str, runs_in: str = "server"
) -> dict:
    """Start the conversation's session against `target` of the repository's map;
    its `state`. ValueError with the reason when it may not start. In the user's
    browser (`runs_in` browser) it waits for a tab the extension attaches; on the
    desktop (`runs_in` desktop) it starts the target's program."""
    root = Path(repo.local_path)
    _target(root, target)
    listed = _desktop(db, root, target) if runs_in == "desktop" else []
    env_row = environment_of(db, repo)
    python = get_python_path(env_row.venv_path)
    if runs_in != "browser" and not Path(python).is_file():
        raise ValueError(
            f"Environment {env_row.id} has no Python at {python}. Check the readiness first."
        )
    # ponytail: one start at a time on the instance (an engine starts in about a
    # second); per-conversation locks if starts ever queue up.
    with _starting:
        if _row(db, conversation_id) is not None:
            raise ValueError("This conversation has a session already. Stop it first.")
        if runs_in == "desktop" and db.scalar(
            select(AssistantSession.id).where(AssistantSession.engine == DESKTOP)
        ):
            raise ValueError("Another session drives the desktop now: there is one mouse.")
        limit = _int_setting(db, MAX_KEY, 3)
        if db.scalar(select(func.count(AssistantSession.id))) >= limit:
            raise ValueError(
                f"The instance runs its limit of {limit} sessions at a time. "
                "Try again when one has ended."
            )
        env = _child_env(db, env_row.id)
        engine = _engine(ENGINES.get(runs_in))
        where = _state(conversation_id)
        shutil.rmtree(where, ignore_errors=True)  # nothing of an earlier session is taken over
        try:
            session.start(
                NAME,
                engine,
                root=root,
                env=env,
                python=python,
                state=where,
                secrets=_secrets(db, env_row.id, root, env),
            )
        except (session.Refused, engine.EngineError) as e:
            shutil.rmtree(where, ignore_errors=True)
            raise ValueError(
                f"The session did not start: {e}. Check the environment's readiness."
            ) from None
        handle = json.loads((where / "sessions" / f"{NAME}.json").read_text())
        if runs_in == "browser":
            addresses = targets.load(root)[target].get("addresses", [])
            engine.bind(handle, conversation_id, target, addresses)
        if runs_in == "desktop":
            try:
                engine.bind(handle, conversation_id, target, listed)
            except BaseException:
                _end(engine.__name__, handle, conversation_id)
                raise
        try:
            db.add(
                AssistantSession(
                    conversation_id=conversation_id,
                    repo_id=repo.id,
                    environment_id=env_row.id,
                    target=target,
                    engine=engine.__name__,
                    handle=handle,
                    used_at=time.time(),
                )
            )
            db.commit()
        except BaseException:
            db.rollback()
            _end(engine.__name__, handle, conversation_id)  # no engine without its row
            raise
    return state(db, conversation_id)


def _desktop(db: Session, root: Path, target: str) -> list[str]:
    """The programs a desktop session of `target` drives; ValueError when none may start."""
    engine = _engine(DESKTOP)
    if why := engine.refusal(db):
        raise ValueError(why)
    if not engine.here.get():
        raise ValueError(engine.NOT_HERE)
    return engine.programs(root, target)


def stop(db: Session, conversation_id: int) -> bool:
    """End the conversation's session, if it has one; whether it had."""
    row = _row(db, conversation_id)
    if row is None:
        return False
    _end(row.engine, row.handle, conversation_id)
    db.execute(delete(AssistantSession).where(AssistantSession.id == row.id))
    db.commit()
    return True


def _end(engine_name: str, handle: dict, conversation_id: int) -> None:
    """End an engine, then remove its state. The engine's process is ended only
    when it still answers as this session's engine (`engine.alive`: its port
    answers for the session id the start gave it, which carries a random
    suffix); a process that does not is never signalled, since its id may
    belong to another process by now."""
    try:
        engine = _engine(engine_name)
        if engine.alive(handle):
            engine.stop(handle)
    except Exception:
        logger.warning("Ending session of conversation %s failed", conversation_id, exc_info=True)
    shutil.rmtree(_state(conversation_id), ignore_errors=True)


def _live(ctx: ToolContext):
    """The conversation's live session: (row, engine, handle, root, secret values)."""
    db = ctx.db
    row = _row(db, ctx.conversation.id)
    if row is None:
        raise ValueError(NO_SESSION)
    repo = _repo(db, ctx.user, row.repo_id)
    engine = _engine(row.engine)
    if not engine.alive(row.handle):
        stop(db, ctx.conversation.id)
        raise ValueError(f"The session has ended (its engine stopped). {NO_SESSION}")
    root = Path(repo.local_path)
    env = _child_env(db, row.environment_id)
    values = _secrets(db, row.environment_id, root, env)
    handle = session.live_handle(
        NAME, engine, root=root, env=env, state=_state(ctx.conversation.id), secrets=values
    )
    return row, engine, handle, root, values


def _headless(keyword: str, args: list[str]) -> None:
    """Refuse a step that would open a browser window on the server."""
    name = keyword.lower().replace(" ", "").replace("_", "").rsplit(".", 1)[-1]
    if name in ("openbrowser", "newpersistentcontext"):
        raise ValueError(HEADED.format(keyword=keyword))
    positional = []
    for arg in args:
        named = _NAMED.fullmatch(arg)
        if named is None:
            positional.append(arg)
        elif named.group(1).lower() == "headless" and named.group(2).strip().lower() not in _TRUE:
            raise ValueError(HEADED.format(keyword=keyword))
    if name == "newbrowser" and len(positional) > 1 and positional[1].strip().lower() not in _TRUE:
        raise ValueError(HEADED.format(keyword=keyword))


def step(ctx: ToolContext, keyword: str, args: list[str]) -> str:
    """One keyword in the conversation's session, behind the harness's guards."""
    row, engine, handle, _, values = _live(ctx)
    if row.engine == BROWSER:
        engine.supported(keyword)  # the extension runs a subset only (ADR-0009)
    elif row.engine == DESKTOP:
        merged = {**handle, **row.handle}
        if targets._normal(keyword).rsplit(".", 1)[-1] == engine.START:
            return _masked(ctx, row, values, lambda: engine.starts(merged, keyword, args))
        keyword, args = engine.prepare(keyword, args)
    else:
        _headless(keyword, args)
    return _masked(ctx, row, values, lambda: session.step(engine, handle, keyword, args)[1])


def observe(ctx: ToolContext, region: str | None = None, target: str | None = None) -> str:
    """The digest of the open page (or of a region of it), or of a database target.
    A page's screenshot is stored for the user, under the observing call's id."""
    row, engine, handle, _, values = _live(ctx)

    def digest(text: str) -> str:
        # The harness's last line names the full file: a server path the model cannot read.
        return text.rsplit("\n", 1)[0]

    if target:
        return _masked(
            ctx, row, values, lambda: digest(databases.observe(engine, handle, target)[1])
        )

    shot = screenshot(ctx.conversation.id, ctx.call_id)
    shot.parent.mkdir(parents=True, exist_ok=True)
    if row.engine == DESKTOP:
        return _masked(ctx, row, values, lambda: engine.observe(row.handle, shot))

    def page() -> str:
        text = digest(observer.page(engine, handle, region)[1])
        # Forward slashes: Robot Framework reads a backslash as an escape.
        r = session.execute(
            engine, handle, "Take Screenshot", [f"filename={shot.with_suffix('').as_posix()}"]
        )
        if r["status"] == "PASS" and shot.is_file():
            return f"{text}\nA screenshot of the page is shown to the user (not to you)."
        return f"{text}\nNo screenshot could be taken."

    return _masked(ctx, row, values, page)


def search_keywords(ctx: ToolContext, term: str = "", name: str = "") -> str:
    """Keywords the project can use: its own files from the shared working copy,
    libraries from the environment's cached keyword list (not the server's Python)."""
    row, _, _, root, values = _live(ctx)
    cache = ctx.db.scalar(
        select(EnvironmentKeywordCache).where(
            EnvironmentKeywordCache.environment_id == row.environment_id
        )
    )
    listed = json.loads(cache.keywords_json or "[]") if cache else []
    if not listed:
        raise ValueError(
            f"Environment {row.environment_id} has no keyword list yet. Call the action "
            f"'GET /environments/{{env_id}}/keywords' with env_id {row.environment_id} (it "
            "starts building one), then search again."
        )
    by_library: dict[str, list] = {}
    for kw in listed:
        by_library.setdefault(kw["library"], []).append(
            {
                "name": kw["name"],
                "source": kw["library"],
                "args": ", ".join(kw.get("args", [])),
                "doc": kw.get("shortdoc", ""),
            }
        )

    def find() -> str:
        sources = keywords.sources(root, by_library=by_library)
        if name:
            return keywords.doc(sources, name)[1]
        return (keywords.search(sources, term) if term else keywords.overview(sources))[1]

    return _masked(ctx, row, values, find)


def _masked(ctx: ToolContext, row: AssistantSession, values: frozenset[str], work) -> str:
    """`work()` (a blocking harness call) run off the turn's thread while the lease
    is renewed, its text or its error masked with the session's secret values (the
    loop masks the instance's secrets on top). A stop request ends the session.

    The session counts as used from now: stored with the turn's step. Not flushed
    before: nothing may hold SQLite's write lock while the lease is renewed."""
    row.used_at = time.time()
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(work)
    pool.shutdown(wait=False)
    try:
        while True:
            try:
                return masking.mask_values(future.result(timeout=lease.RENEW_SECONDS), values)
            except Waiting:
                if _stopped(ctx):
                    stop(ctx.db, ctx.conversation.id)  # its engine was busy with this call
                    raise ValueError(
                        "Stopped by the user; the session was ended with the call."
                    ) from None
    except (session.Refused, targets.Refused) as e:
        raise ValueError(masking.mask_values(str(e), values)) from None
    except Exception as e:
        if isinstance(e, ValueError):
            raise
        raise ValueError(masking.mask_values(f"{type(e).__name__}: {e}", values)) from None


def _stopped(ctx: ToolContext) -> bool:
    """Renew the turn's lease while a call blocks; whether the turn must stop."""
    if not ctx.token:
        return False
    try:
        return lease.stopped(ctx.conversation.id, ctx.token, renew=True)
    except OperationalError:  # this request's own uncommitted write holds SQLite: not now
        return False


# --- ending ------------------------------------------------------------------------


def _int_setting(db: Session, key: str, default: int) -> int:
    try:
        return int(get_setting_value(db, key) or default)
    except ValueError:
        return default


def reap_idle() -> None:
    """Every minute: end each session unused for the idle time, unless a turn of
    its conversation runs now (a step's use is stored only with the turn's
    step); and every session once test building is switched off. A browser
    session waits for its tab for the idle time too, and one whose extension
    detached while a turn ran, or whose command stream stayed closed for
    `browser.RECONNECT_SECONDS`, ends now; its conversation is told why."""
    with SessionLocal() as db:
        off = not resolve_flag(db, FLAG).value
        minutes = _int_setting(db, IDLE_KEY, 15)
        browser = _engine(BROWSER)
        rows = [  # all listed first: each stop commits
            (r.conversation_id, r.used_at < time.time() - minutes * 60, r.engine, r.handle)
            for r in db.scalars(select(AssistantSession)).all()
        ]
        for cid, idle, engine, handle in rows:
            gone = engine == BROWSER and (not browser.alive(handle) or browser.lost(handle))
            if not (off or idle or gone) or (not off and lease.held(cid)):
                continue
            why = "off" if off else "lost" if gone else None
            if engine == BROWSER and not why:
                why = "waiting" if browser.status(handle) == "waiting" else "idle"
            stop(db, cid)
            if engine == BROWSER:
                browser.tell(db, cid, browser.ended_reason(cid, why), minutes)


def stop_all() -> None:
    """At shutdown: no session on the server outlives the application; one in the
    user's browser does (`restore_browser_sessions`)."""
    with SessionLocal() as db:
        query = select(AssistantSession.conversation_id).where(AssistantSession.engine != BROWSER)
        for cid in db.scalars(query).all():
            stop(db, cid)


def restore_browser_sessions() -> None:
    """At startup: the browser sessions the previous process left go on, with the
    environment as a start would give it now; one that cannot ends, and its
    conversation is told. An attached one whose turn was running (its lease is
    still held) is told too: a step running at the restart was lost (it is never
    sent again)."""
    browser = _engine(BROWSER)
    with SessionLocal() as db:
        query = select(AssistantSession).where(AssistantSession.engine == BROWSER)
        for row in db.scalars(query).all():  # all listed first: each stop commits
            cid = row.conversation_id
            try:
                repo = db.get(Repository, row.repo_id)
                env = _child_env(db, row.environment_id)
                values = _secrets(db, row.environment_id, Path(repo.local_path), env)
                ended = browser.restore(row.handle, cid, row.target, env=env, secret_values=values)
            except Exception:
                logger.warning("Restoring the browser session of %s failed", cid, exc_info=True)
                ended = "lost"
            try:  # one row that fails does not keep the others from going on
                if ended:
                    stop(db, cid)
                    browser.tell(db, cid, ended)
                elif row.handle.get("attachment") and lease.held(cid):
                    browser.tell(db, cid, "restarted")  # the lease of a turn that died with it
            except Exception:
                db.rollback()
                logger.warning("Ending the browser session of %s failed", cid, exc_info=True)


def clean_leftovers() -> None:
    """At startup: end the sessions on the server the previous process left, restore
    those in the user's browser, and remove the folders of conversations deleted
    meanwhile."""
    stop_all()
    restore_browser_sessions()
    folder = Path(settings.WORKSPACE_DIR) / ROOT
    with SessionLocal() as db:
        for f in folder.glob("c*") if folder.is_dir() else ():
            if not f.name[1:].isdigit() or db.get(Conversation, int(f.name[1:])) is None:
                shutil.rmtree(f, ignore_errors=True)


def remove_conversation(db: Session, conversation_id: int) -> None:
    """When a conversation is deleted: its session and its screenshots."""
    stop(db, conversation_id)
    shutil.rmtree(_folder(conversation_id), ignore_errors=True)


# --- readiness -------------------------------------------------------------------------


def readiness(db: Session, repo: Repository) -> str:
    """What the repository's environment lacks for a session, with the actions
    that install it. Reads the environment's own Python, not the server's."""
    root, lines, ready = Path(repo.local_path), [], True
    try:
        data = targets.load(root)
    except targets.MapError as e:
        data, ready = None, False
        lines.append(f"Target map: cannot be read: {e}")
    else:
        if data is None:
            ready = False
            named = ", ".join(f"{url} ({rel})" for url, rel in target_map.opened(root).items())
            lines.append(
                "Target map: none (targets.toml), and a session needs one. Set it with the action "
                "'PUT /repos/{repo_id}/targets' (or in the repository's target map form): the "
                "addresses the test in question opens, and those the repository's other tests "
                "open, since the map then guards every run. Ask the user only for addresses the "
                "tests do not name."
                + (f" The tests open: {named}." if named else " The tests name no web address.")
            )
        else:
            listed = "; ".join(
                f"{n} ({', '.join([*t.get('addresses', []), *t.get('programs', [])])})"
                for n, t in data.items()
            )
            lines.append(f"Target map: {listed or 'no targets'}")
    from src.recording.router import _web_playwright_viable

    # Web unless every target of the map is a program.
    web = not data or any(not t.get("programs") for t in data.values())
    desktop = any(t.get("programs") for t in (data or {}).values())
    why = _engine(DESKTOP).refusal(db)
    lines.append(
        "Windows programs: "
        + (
            why
            or "a session can drive one on this computer's desktop (propose_session_start with "
            "runs_in 'desktop'), for a target that lists it in 'programs'"
        )
    )
    lines.append(
        "The user's browser: a session can also run in a tab of the user's own browser through "
        "the RoboScope extension (propose_session_start with runs_in 'browser'), for a target "
        "the server cannot reach or when the user asks; it needs the target map and the "
        "environment (its variables), not the harness, the Browser library or browsers."
        + ("" if _web_playwright_viable() else " This server cannot show a browser window.")
    )
    try:
        env = environment_of(db, repo)
    except ValueError as e:
        return "\n".join([*lines, f"Environment: {e}", "Not ready."])
    lines.append(f"Environment: {env.id} ({env.name})")
    python = get_python_path(env.venv_path)
    try:
        out = subprocess.run(
            [python, "-c", _PROBE],
            capture_output=True,
            text=True,
            timeout=60,
            env=_child_env(db, env.id),
        )
        found = json.loads(out.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        lines.append(
            f"Python: not runnable at {python}. Build the environment again "
            f"(the environment's view, /environments)."
        )
        return "\n".join([*lines, "Not ready."])
    install = (
        f"propose the action 'POST /environments/{{env_id}}/packages' with env_id {env.id} and"
    )
    if found["roboscope"] and found["robotmcp"]:
        lines.append("Harness (robotframework-roboscope with rf-mcp): installed")
    else:
        ready = False
        lines.append(
            "Harness (robotframework-roboscope with rf-mcp): missing; "
            f"{install} package_name 'robotframework-roboscope' (the one RoboScope ships)"
        )
    if desktop and not found.get("PlatynUI"):
        ready = False
        lines.append(
            "PlatynUI (Windows programs): missing; "
            f"{install} package_name 'robotframework-platynui', version "
            f"'{PINNED_VERSIONS['robotframework-platynui']}'"
        )
    elif desktop:
        lines.append("PlatynUI (Windows programs): installed")
    if not web:
        pass  # no target needs a browser
    elif not found["Browser"]:
        ready = False
        lines.append(
            "Browser library (web targets): missing; "
            f"{install} package_name 'robotframework-browser' (it also installs the browsers)"
        )
    elif check_rfbrowser_initialized(env.venv_path):
        lines.append("Browser library and its browsers: installed")
    else:
        ready = False
        lines.append(
            "Browsers of the Browser library: missing; propose the action "
            f"'POST /environments/{{env_id}}/rfbrowser-init' with env_id {env.id}"
        )
    lines.append("Ready for a session." if ready else "Not ready.")
    return "\n".join(lines)


# --- the assistant's tools --------------------------------------------------------------


def _readiness_tool(args: dict, ctx: ToolContext) -> str:
    return readiness(ctx.db, _repo(ctx.db, ctx.user, args.get("repo_id"), Role.VIEWER))


def _propose_start(args: dict, ctx: ToolContext) -> str:
    from src.assistant.approval import propose

    repo = _repo(ctx.db, ctx.user, args.get("repo_id"))
    target = str(args.get("target", ""))
    _target(Path(repo.local_path), target)  # refused now, not only after approval
    if _row(ctx.db, ctx.conversation.id) is not None:
        raise ValueError("This conversation has a session already: step in it, or stop it first.")
    values = {"conversation_id": ctx.conversation.id, "repo_id": repo.id, "target": target}
    if args.get("runs_in") in ENGINES:  # the approval card names where it runs
        values["runs_in"] = args["runs_in"]
    if values.get("runs_in") == "desktop":
        if why := _engine(DESKTOP).refusal(ctx.db):
            raise ValueError(why)
        _engine(DESKTOP).programs(Path(repo.local_path), target)
    return propose(ctx, START, values)


def _step_tool(args: dict, ctx: ToolContext) -> str:
    keyword, arguments = args.get("keyword"), args.get("args") or []
    if not isinstance(keyword, str) or not keyword.strip():
        raise ValueError("keyword must be the name of a Robot Framework keyword")
    if not (isinstance(arguments, list) and all(isinstance(a, str) for a in arguments)):
        raise ValueError("args must be a list of strings, one per argument")
    from src.assistant import autonomous

    if why := autonomous.step_refusal(ctx, keyword.strip(), arguments):
        return why
    return step(ctx, keyword.strip(), arguments)


def _observe_tool(args: dict, ctx: ToolContext) -> str:
    return observe(ctx, args.get("region") or None, args.get("target") or None)


def _keywords_tool(args: dict, ctx: ToolContext) -> str:
    return search_keywords(ctx, str(args.get("term") or ""), str(args.get("name") or ""))


def _stop_tool(args: dict, ctx: ToolContext) -> str:
    if stop(ctx.db, ctx.conversation.id):
        return "The session was ended."
    return "There was no session in this conversation."


def _params(required: list[str], **props) -> dict:
    return {"type": "object", "properties": props, "required": required}


_STR = {"type": "string"}
for _tool in (
    Tool(
        "check_session_readiness",
        "Say what a repository's environment lacks for a session on the server (the target "
        "map, the harness, the Browser library and its browsers), and the actions to propose "
        "to install it.",
        _params(["repo_id"], repo_id={"type": "integer"}),
        _readiness_tool,
        offered,
    ),
    Tool(
        "propose_session_start",
        "Propose to the user to start a headless browser or database session against a target "
        "of the repository's target map, on the server. It does not run at once: the user "
        "approves or declines it. Then step and observe in it without approval. With runs_in "
        "'browser' it runs in a tab of the user's own browser instead (for a target the server "
        "cannot reach, or when the user asks): it waits until the user attaches a tab in the "
        "RoboScope extension, and runs only a subset of Browser keywords. With runs_in 'desktop' "
        "it drives a Windows program of the target on this computer's own desktop.",
        _params(
            ["repo_id", "target"],
            repo_id={"type": "integer"},
            target={**_STR, "description": "A target's name in targets.toml"},
            runs_in={"type": "string", "enum": ["server", "browser", "desktop"]},
        ),
        _propose_start,
        offered,
    ),
    Tool(
        "session_step",
        "Execute one Robot Framework keyword in this conversation's session, e.g. Go To, "
        f"Click, Fill Text. For a web page: Import Library Browser, {BROWSER_FORM}, New Page "
        "URL. Only addresses of the target map are allowed. Pass a secret by name as %{NAME}. "
        "Returns PASS or FAIL with a short result.",
        _params(
            ["keyword"],
            keyword=_STR,
            args={"type": "array", "items": _STR, "description": "One string per argument"},
        ),
        _step_tool,
        offered,
    ),
    Tool(
        "observe_session",
        "Digest of the open web page in this conversation's session, with verified locators; "
        "of the windows of a desktop session's program; or, given target, of that connected "
        "database target. The user also sees a screenshot.",
        _params(
            [],
            region={**_STR, "description": "Locator of a region: only the elements inside it"},
            target={**_STR, "description": "A database target instead of the page"},
        ),
        _observe_tool,
        offered,
    ),
    Tool(
        "search_keywords",
        "Find keywords the session's project can use (its own files and the environment's "
        "libraries): no arguments for an overview, term for names containing its words, name "
        "for one keyword's documentation.",
        _params([], term=_STR, name=_STR),
        _keywords_tool,
        offered,
    ),
    Tool(
        "stop_session",
        "End this conversation's session; runs at once.",
        _params([]),
        _stop_tool,
        offered,
    ),
):
    TOOLS[_tool.name] = _tool
