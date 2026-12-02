"""Stand-in for `roboscope.engine`: canned engine responses, no rf-mcp, no process.

Selected by the tests through `ROBOSCOPE_ENGINE=standin_engine` with this directory on
PYTHONPATH. A handle with `"alive": false` plays a stale engine.

`Evaluate JavaScript` plays an open web page described by the JSON file named in
`STANDIN_PAGE`: `{"title", "url", "items", "matches"}`. `items` is what the page-side
reduction produces; `matches` maps a locator to the item index of every element it
matches. Optional `regions` maps a region locator to the same `{"items", "matches"}`
shape for the elements inside it; after a region is reduced, probe indices refer to the
region's items (-1 stands for a matched element outside it). Without `STANDIN_PAGE` no
page is open. `Take Screenshot` writes `PNG` to its `filename=` plus `.png`. Returned strings are capped at
`STANDIN_CAP` characters (default 1000) and report their full length, as rf-mcp does.

DatabaseLibrary's statement keywords run their SQL on the SQLite file named in
`STANDIN_DB`. `assign` keeps a result in a variable for the same process, where `Evaluate`
reads it as `$name`, as Robot Framework does.
"""

import json
import os
import re
import sqlite3
from pathlib import Path

STRING_CAP = 1000
PNG = b"\x89PNG\r\n\x1a\nstand-in screenshot"  # what `Take Screenshot` writes


class EngineError(Exception):
    pass


def start(name, log_path, **options):  # options: env, python, cwd, secret_values
    if name == "broken":
        raise EngineError(f"engine exited with code 1, see {log_path}")
    return {"alive": True}


def alive(handle):
    return handle["alive"]


def stop(handle):
    pass


_VARIABLES = {}


def step(handle, keyword, args, assign=None):
    result = _step(keyword.removeprefix("BuiltIn."), args)
    value = result.pop("value", result.get("output"))
    if assign and result["status"] == "PASS":
        _VARIABLES[assign] = value
    return result


def _value(value):
    out = value if isinstance(value, str) else str(value)
    cap = int(os.environ.get("STANDIN_CAP", STRING_CAP))
    return {"status": "PASS", "output": out[:cap], "length": len(out), "value": value}


def _step(keyword, args):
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
    if keyword == "Evaluate JavaScript":
        return _evaluate(args)
    if keyword == "Take Screenshot":  # Browser's: `filename=` without extension, as a PNG
        if "STANDIN_PAGE" not in os.environ:
            return {"status": "FAIL", "error": "Error: Browser has no open page"}
        path = Path(dict(a.split("=", 1) for a in args)["filename"] + ".png")
        path.write_bytes(PNG)
        return {"status": "PASS", "output": str(path), "length": len(str(path))}
    if keyword == "Replace Variables":  # resolves %{NAME} from the environment, as RF does
        if "${" in args[0]:
            return {"status": "FAIL", "error": "Variable not found."}
        out = re.sub(r"%\{(\w+)\}", lambda m: os.environ[m.group(1)], args[0])
        return {"status": "PASS", "output": out[:STRING_CAP], "length": len(out)}
    if keyword == "Evaluate":
        return _value(
            eval(re.sub(r"\$(\w+)", r"_v['\1']", args[0]), {"json": json, "_v": _VARIABLES})
        )
    if keyword in ("Query", "Row Count", "Execute Sql String", "Delete All Rows From Table"):
        return _sql(keyword, args)
    if keyword in (
        "Go To",
        "Click",
        "Connect",
        "Connect To Database",
    ):  # library keywords that touch a target
        return {"status": "PASS", "output": None, "length": 0}
    return {"status": "FAIL", "error": f"No keyword with name '{keyword}' found."}


_observed = None  # what the last reduction covered: the page or one region of it


def _evaluate(args):
    global _observed
    if "STANDIN_PAGE" not in os.environ:
        return {"status": "FAIL", "error": "Error: Browser has no open page"}
    page = json.loads(Path(os.environ["STANDIN_PAGE"]).read_text())
    selector = args[0]
    named = dict(a.split("=", 1) for a in args[2:])
    if selector == "${None}" and "arg" not in named:  # reduce the whole page
        _observed = page
    elif "arg" not in named:  # reduce the region the locator names
        _observed = page.get("regions", {}).get(selector, {"items": [], "matches": {}})
    items = json.dumps(_observed["items"])
    if "arg" not in named:
        # A region the page lists exists even if it holds no interactive element.
        roots = {} if _observed is page else {"roots": int(selector in page.get("regions", {}))}
        out = json.dumps(
            {"title": page["title"], "url": page["url"], "length": len(items), **roots}
        )
    elif selector != "${None}":  # a locator probe for item `arg`
        hits = _observed["matches"].get(selector, [])
        n = len(hits)
        out = json.dumps(
            {"total": n, "visible": n, "actionable": n, "hits": hits.count(int(named["arg"]))}
        )
    else:  # one piece of the reduced page, `arg=<start>:<end>`
        start, end = map(int, named["arg"].split(":"))
        out = items[start:end]
    cap = int(os.environ.get("STANDIN_CAP", STRING_CAP))
    return {"status": "PASS", "output": out[:cap], "length": len(out)}


def _sql(keyword, args):
    named = dict(a.split("=", 1) for a in args if re.match(r"\w+=", a))
    statement = next(a for a in args if not re.match(r"\w+=", a))
    db = sqlite3.connect(os.environ["STANDIN_DB"], isolation_level=None)
    try:
        if keyword == "Delete All Rows From Table":
            db.execute(f"DELETE FROM {statement}")
            return {"status": "PASS", "output": None, "length": 0}
        if keyword == "Execute Sql String":
            db.executescript(statement)
            return {"status": "PASS", "output": None, "length": 0}
        cursor = db.execute(statement)
        rows = cursor.fetchall()
        if keyword == "Row Count":
            return _value(len(rows))
        if named.get("return_dict") == "True":
            rows = [dict(zip([d[0] for d in cursor.description], r)) for r in rows]
        return _value(rows)
    except sqlite3.Error as e:
        return {"status": "FAIL", "error": f"{type(e).__name__}: {e}"}
    finally:
        db.close()
