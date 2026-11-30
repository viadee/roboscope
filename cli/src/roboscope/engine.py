"""The session engine: everything that talks to rf-mcp lives in this module (ADR-0003).

One rf-mcp 0.36 server per session, started detached with this environment's Python and
reached over MCP streamable HTTP on 127.0.0.1. rf-mcp 0.36 has no tool to end a session,
so closing a session ends its process, which releases every connection it held.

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

START_TIMEOUT = 60  # seconds; the server listens after about one second


class EngineError(Exception):
    pass


def start(name, log_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    # ponytail: the port could be taken between here and the server binding it; the start
    # then fails with the log path and a retry picks another port.
    with open(log_path, "ab") as log:
        proc = subprocess.Popen(
            [sys.executable, "-m", "robotmcp.server", "--transport", "http"]
            + ["--host", "127.0.0.1", "--port", str(port)],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            **_detached(),
        )
    handle = {"pid": proc.pid, "port": port, "session_id": f"{name}-{secrets.token_hex(4)}"}
    deadline = time.monotonic() + START_TIMEOUT
    while not _listening(port):
        if proc.poll() is not None:
            raise EngineError(f"engine exited with code {proc.returncode}, see {log_path}")
        if time.monotonic() > deadline:
            proc.kill()
            raise EngineError(f"engine did not start within {START_TIMEOUT}s, see {log_path}")
        time.sleep(0.1)
    result = _call(handle, "manage_session", action="init", libraries=["BuiltIn"])
    if not result.get("success"):
        stop(handle)
        raise EngineError(f"engine refused the session: {json.dumps(result)[:300]}")
    return handle


def alive(handle):
    if not _listening(handle["port"]):
        return False
    try:
        state = _call(handle, "get_session_state", sections=["summary"])
    except EngineError:
        return False
    return state.get("sections", {}).get("summary", {}).get("success") is True


def stop(handle):
    """Only call for a handle that `alive` confirmed, so the pid is still the engine's."""
    if sys.platform == "win32":
        os.kill(handle["pid"], signal.SIGTERM)
    else:
        os.killpg(handle["pid"], signal.SIGTERM)  # also ends libraries' child processes
    deadline = time.monotonic() + 10
    while _listening(handle["port"]) and time.monotonic() < deadline:
        time.sleep(0.1)


def step(handle, keyword, args):
    r = _call(
        handle,
        "execute_step",
        keyword=keyword,
        arguments=args,
        detail_level="minimal",
        raise_on_failure=False,
    )
    if r.get("status") != "pass":
        error = r.get("error") or r.get("_text") or "step failed without a message"
        return {"status": "FAIL", "error": error.removeprefix("Keyword execution failed: ")}
    out = r.get("output")
    length = None
    if isinstance(out, dict):  # rf-mcp's own summary of a long or unserialisable value
        length = out.get("_original_length")
        out = out.get("_value") or out.get("_string_preview") or out.get("_string_repr")
    elif out is not None and not isinstance(out, str):
        out = json.dumps(out)
    out = out if out is None else str(out)
    return {"status": "PASS", "output": out, "length": length or len(out or "")}


def _call(handle, tool, **args):
    from fastmcp import Client  # imported here: only session commands pay for it

    async def go():
        async with Client(f"http://127.0.0.1:{handle['port']}/mcp") as client:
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
