"""Stand-in for `roboscope.engine`: canned engine responses, no rf-mcp, no process.

Selected by the tests through `ROBOSCOPE_ENGINE=standin_engine` with this directory on
PYTHONPATH. A handle with `"alive": false` plays a stale engine.
"""


class EngineError(Exception):
    pass


def start(name, log_path):
    if name == "broken":
        raise EngineError(f"engine exited with code 1, see {log_path}")
    return {"alive": True}


def alive(handle):
    return handle["alive"]


def stop(handle):
    pass


def step(handle, keyword, args):
    if keyword == "Set Variable":
        return {"status": "PASS", "output": args[0], "length": len(args[0])}
    if keyword == "Should Be Equal":
        if args[0] == args[1]:
            return {"status": "PASS", "output": None, "length": 0}
        return {"status": "FAIL", "error": f"{args[0]} != {args[1]}"}
    if keyword == "Truncated By Engine":
        # rf-mcp caps long strings itself and reports the original length.
        return {"status": "PASS", "output": "y" * 100, "length": 5000}
    if keyword == "Cut Without Marker":
        return {"status": "PASS", "output": args[0][:12], "length": 12}
    return {"status": "FAIL", "error": f"No keyword with name '{keyword}' found."}
