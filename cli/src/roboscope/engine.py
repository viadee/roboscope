"""The session engine: everything that talks to rf-mcp lives in this module (ADR-0003).

One rf-mcp 0.36 server per session, started detached with this environment's Python and
reached over MCP streamable HTTP on 127.0.0.1. rf-mcp 0.36 has no tool to end a session,
so closing a session ends its process, which releases every connection it held.

Every call blocks its own thread only: `_call` runs the MCP client on a fresh event loop
(`asyncio.run`), so it works from any thread that is not itself running a loop, also while
loops run in other threads of the process (a server calls it from a worker thread).

A handle is `{"pid", "port", "session_id"}`. The rf-mcp session id carries a random
suffix, so asking the server on that port for it proves the server is still ours.
"""

import asyncio
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import time

from roboscope import masking

START_TIMEOUT = 60  # seconds; the server listens after about one second
ALIVE_TIMEOUT = 5  # seconds an engine may take to confirm its session before it counts as stale
STRING_CAP = 1000  # characters of a returned string rf-mcp 0.36 passes on; `step` reports the rest


class EngineError(Exception):
    pass


def start(name, log_path, *, env, python=sys.executable, cwd=None, secret_values=()):
    """Start an engine with the interpreter `python` (its environment needs rf-mcp) in the
    directory `cwd`, with the environment mapping `env` minus ROBOSCOPE_TOKEN. Its log goes
    to `log_path` through a relay that masks `secret_values` and the secrets `env` holds
    under the names the target map in `cwd` declares. `env` is the whole environment of
    both processes: build it from `os.environ` (PATH, the INSECURE_TLS seam's variables)."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    # ponytail: the port could be taken between here and the server binding it; the start
    # then fails with the log path and a retry picks another port.
    # The engine logs resolved values; a relay masks secrets before they reach the log file.
    relay = subprocess.Popen(
        # The harness's own Python; the log path absolute, as the relay runs in `cwd`.
        [sys.executable, "-m", "roboscope.masking", os.path.abspath(log_path)],
        env={**env, masking.RELAY_VALUES: json.dumps(sorted(secret_values))},
        cwd=cwd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **_detached(),
    )
    proc = subprocess.Popen(
        [python, "-m", "robotmcp.server", "--transport", "http"]
        + ["--host", "127.0.0.1", "--port", str(port)],
        # A step could print the server API token as %{ROBOSCOPE_TOKEN}; the engine never needs it.
        env={k: v for k, v in env.items() if k != "ROBOSCOPE_TOKEN"},
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=relay.stdin,
        stderr=relay.stdin,
        **_detached(),
    )
    relay.stdin.close()  # the relay ends when the engine closes its end
    handle = {"pid": proc.pid, "port": port, "session_id": f"{name}-{secrets.token_hex(4)}"}
    deadline = time.monotonic() + START_TIMEOUT
    while not _listening(port):
        if proc.poll() is not None:
            raise EngineError(f"engine exited with code {proc.returncode}, see {log_path}")
        if time.monotonic() > deadline:
            stop(handle)
            raise EngineError(f"engine did not start within {START_TIMEOUT}s, see {log_path}")
        time.sleep(0.1)
    try:
        result = _call(handle, "manage_session", action="init", libraries=["BuiltIn"])
    except EngineError:
        stop(handle)
        raise
    if not result.get("success"):
        stop(handle)
        raise EngineError(f"engine refused the session: {json.dumps(result)[:300]}")
    return handle


def alive(handle):
    if not _listening(handle["port"]):
        return False
    try:
        state = _call(handle, "get_session_state", timeout=ALIVE_TIMEOUT, sections=["summary"])
    except EngineError:
        return False
    return state.get("sections", {}).get("summary", {}).get("success") is True


def stop(handle):
    """Only call for a handle that `alive` confirmed, so the pid is still the engine's.

    ponytail: an engine that hangs (port open, no answer) counts as stale and is left
    running, because by then its pid may belong to another process. Recording the
    process start time next to the pid would make ending it safe.
    """
    _signal(handle["pid"], signal.SIGTERM)
    deadline = time.monotonic() + 10
    while _listening(handle["port"]):
        if time.monotonic() > deadline:
            _signal(handle["pid"], getattr(signal, "SIGKILL", signal.SIGTERM))
            return
        time.sleep(0.1)


def _signal(pid, sig):
    try:
        if sys.platform == "win32":
            os.kill(pid, sig)  # ponytail: ends the engine only, library child processes survive
        else:
            os.killpg(pid, sig)  # the engine leads its own group: its children end with it
    except ProcessLookupError:
        pass


def step(handle, keyword, args, assign=None):
    """Run one keyword; `assign` names a variable (`${assign}`) that keeps its full value."""
    r = _call(
        handle,
        "execute_step",
        keyword=keyword,
        arguments=args,
        detail_level="minimal",
        raise_on_failure=False,
        **({"assign_to": assign} if assign else {}),
    )
    if r.get("status") != "pass":
        error = str(r.get("error") or r.get("_text") or "step failed without a message")
        return {"status": "FAIL", "error": error.removeprefix("Keyword execution failed: ")}
    out = r.get("output")
    length = None
    if isinstance(out, dict):  # rf-mcp's own summary of a long or unserialisable value
        length = out.get("_original_length")
        out = next((out[k] for k in ("_value", "_string_preview", "_string_repr") if k in out), out)
    if out is not None and not isinstance(out, str):
        out = json.dumps(out, default=str)
    return {"status": "PASS", "output": out, "length": len(out or "") if length is None else length}


def _call(handle, tool, timeout=None, **args):
    from fastmcp import Client  # imported here: only session commands pay for it

    async def go():
        async with Client(f"http://127.0.0.1:{handle['port']}/mcp", timeout=timeout) as client:
            r = await client.call_tool(
                tool, {"session_id": handle["session_id"], **args}, raise_on_error=False
            )
        if r.structured_content is not None:
            return r.structured_content
        return {"_text": " ".join(getattr(c, "text", "") for c in r.content)}

    try:
        return asyncio.run(go())
    except Exception as e:  # any client failure: the engine is unusable
        raise EngineError(f"engine call {tool} failed: {e}") from e


def _listening(port):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
        return True
    except OSError:
        return False


def _detached():
    # The engine must outlive the CLI call that started it.
    if sys.platform == "win32":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
        return {"creationflags": flags}
    return {"start_new_session": True}
