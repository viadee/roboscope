"""Database targets (DatabaseLibrary): connect guard, write guard, schema and query digests.

The guard (`check_step`, called by `session.execute` for every step):
- `Connect To Database` is bound to DatabaseLibrary's signature, so a host passed
  positionally is seen. The host (or, for sqlite3, the database file) must be an address
  of a target with `technology = "database"`; the session remembers which target each
  connection alias belongs to. The two custom-connect keywords and DatabaseLibrary
  config files are refused: the addresses in them cannot be checked.
- A statement that writes runs only when every target it may reach has `writes = true`.
  A statement reads when it is one statement that starts like a query and names no
  writing command outside string literals and comments; dollar quoting and MySQL's
  `/*! */` comments count as writes. SQL that opens another database
  (`ATTACH`, `dblink`, ...) is refused on every target.
  ponytail: functions with side effects (`SELECT nextval(...)`), the contents of an SQL
  script file and Python run through `Evaluate` are not seen; a read-only database
  account is the hard guarantee.

Data comes back like the web observer's: reduced on the far side into a Robot Framework
variable, then fetched in pieces below the engine's string cap.
"""

import json
import re
from pathlib import Path

from roboscope import masking, session, targets

SCHEMA_BUDGET = 1600  # characters of the schema digest, about 400 tokens
LINE_MAX = 200  # characters of one digest line
ROWS_SHOWN = 5
CELL_MAX = 40  # characters of one value in a query digest
COLUMNS_MAX = 20
_ROWS = "__roboscope_rows"  # far-side variables
_JSON = "__roboscope_json"

_CONNECT_PARAMS = [
    "db_module", "db_name", "db_user", "db_password", "db_host", "db_port",
    "db_charset", "odbc_driver", "config_file", "oracle_driver_mode", "alias",
]  # fmt: skip
_RENAMED = {
    "dbapiModuleName": "db_module", "dbName": "db_name", "dbUsername": "db_user",
    "dbPassword": "db_password", "dbHost": "db_host", "dbPort": "db_port",
    "dbCharset": "db_charset", "dbDriver": "odbc_driver", "dbConfigFile": "config_file",
    "driverMode": "oracle_driver_mode",
}  # fmt: skip
# Custom connection parameters that would replace the address the guard checked, or run
# SQL it never sees (pymysql's init_command= runs at connect time).
_OVERRIDE = re.compile(
    r"database|db|dbname|dsn|host|hostaddr|hostname|server|port|service_name|path|uri|url"
    r"|\w*file|\w*socket|init_command",  # pymysql's read_default_file= and unix_socket= replace the host
    re.IGNORECASE,
)
_SQL_ARGS = {"select_statement", "selectStatement", "sql_string", "sqlString"}
_SQL_KEYWORDS = [
    "query", "rowcount", "description", "checkifexistsindatabase",
    "checkifnotexistsindatabase", "rowcountis0", "rowcountisequaltox",
    "rowcountisgreaterthanx", "rowcountislessthanx", "checkrowcount",
    "checkqueryresult", "executesqlstring",
]  # fmt: skip
_KINDS = {
    **dict.fromkeys(_SQL_KEYWORDS, "sql"),
    **dict.fromkeys(["executesqlscript", "deleteallrowsfromtable", "callstoredprocedure"], "write"),
    "connecttodatabase": "connect",
    "connecttodatabaseusingcustomparams": "custom",
    "connecttodatabaseusingcustomconnectionstring": "custom",
}
_NAMED = re.compile(r"([A-Za-z_]\w*)=(.*)", re.DOTALL)
_VARIABLE = re.compile(r"[$@&%]\{")
# String literals, quoted names and comments, read as standard SQL, with backslash escapes
# (MySQL, Postgres E'...') and with MySQL's `#` comments: a statement reads only if it reads
# every way. Lexings the guard does not model (Postgres dollar quotes, MySQL's executable
# `/*! */` comments) and more than one statement fail closed as writes (`_UNCLEAR`).
_QUOTED = r"\"(?:[^\"]|\"\")*\"|`[^`]*`|\[[^\]]*\]|--[^\n]*|/\*.*?\*/"
_LITERALS = [
    re.compile(rf"'(?:{chars})*'|{_QUOTED}{extra}", re.DOTALL)
    for chars, extra in [
        (r"[^']|''", ""),
        (r"[^'\\]|''|\\.", ""),
        (r"[^'\\]|''|\\.", r"|#[^\n]*"),
    ]
]
# Postgres dollar quotes (tags may be any letters), MySQL's executable comments and its
# `--x`, which is a comment elsewhere but `- -x` in MySQL, and a second statement.
# ponytail: read on the raw SQL, so `SELECT 'a;b'` or `'--x'` in a literal also counts as
# a write; a lexer per dialect would let those through.
_UNCLEAR = re.compile(r"\$(?:[^\W\d]\w*)?\$|/\*!|--(?![\s-]|$)|;(?!\s*$)")
# Reaches another database, whatever the target allows.
_ELSEWHERE = re.compile(
    r"\b(attach|dblink\w*|openrowset|opendatasource|openquery|load_extension)\b", re.IGNORECASE
)
_READ = re.compile(r"(select|with|values|explain|show|describe|desc)\b", re.IGNORECASE)
_WRITE = re.compile(
    r"\b(insert|update|delete|merge|upsert|replace|create|alter|drop|truncate|rename|grant"
    r"|revoke|attach|detach|vacuum|reindex|call|exec|execute|copy|lock|into|commit|rollback"
    r"|savepoint)\b(?!\s*\()",  # `replace(...)` is a function, not a statement
    re.IGNORECASE,
)
_SCHEMA = {
    "sqlite3": (
        "SELECT m.name, p.name, p.type FROM sqlite_master m JOIN pragma_table_info(m.name) p "
        "WHERE m.type IN ('table', 'view') AND m.name NOT LIKE 'sqlite_%' ORDER BY m.name, p.cid"
    ),
    "oracledb": (
        "SELECT table_name, column_name, data_type FROM user_tab_columns "
        "ORDER BY table_name, column_id"
    ),
}
_SCHEMA["cx_Oracle"] = _SCHEMA["oracledb"]
_INFORMATION_SCHEMA = (
    "SELECT table_schema, table_name, column_name, data_type FROM information_schema.columns "
    "WHERE table_schema NOT IN ('information_schema', 'pg_catalog', 'mysql', "
    "'performance_schema', 'sys') ORDER BY table_schema, table_name, ordinal_position"
)

READ_ONLY = (
    "{targets} is read-only and {what} writes. Stop and ask the user; clean-up writes on a "
    "target need `writes = true` in its table in {map}."
)
FOREIGN = (
    '{address} is not an address of a database target in {map} (technology = "database"; '
    "file:PATH for an SQLite file). Stop and ask the user whether you may connect to it."
)


def _normal(keyword):
    return keyword.lower().replace(" ", "").replace("_", "").rsplit(".", 1)[-1]


def is_query(keyword):
    return _normal(keyword) == "query"


def check_step(keyword, args, resolve, handle, root):
    """Raise targets.Refused unless the step may run against the target map in `root`. For
    a connect, return the connection it makes as `{alias: {"target", "module"}}`."""

    def value(arg):
        if arg is None:
            return None
        return (resolve(arg) or arg) if _VARIABLE.search(arg) else targets.unescape(arg)

    kind = _KINDS.get(_normal(keyword))
    if kind is None:
        if "keyword" in _normal(keyword) and any(_KINDS.get(_normal(value(a))) for a in args):
            raise targets.Refused(
                "run database keywords as steps of their own, not through "
                f"{keyword}, so the guard can check them"
            )
        return None
    if kind == "custom":
        raise targets.Refused(
            f"{keyword} hides the address from the guard. Use Connect To Database with "
            "db_host and db_port (db_name for sqlite3)."
        )

    positional, named = _split(args)
    if kind == "connect":
        return _connect(positional, named, value, root)
    sql = next((named[k] for k in _SQL_ARGS if k in named), positional[0] if positional else None)
    sql = value(sql)
    if sql is not None and any(_ELSEWHERE.search(lit.sub(" ", sql)) for lit in _LITERALS):
        raise targets.Refused(
            f"`{sql[:80]}` reaches a database that is not in {targets.MAP}. Connect to each "
            "database with Connect To Database, or stop and ask the user."
        )
    if kind == "write":
        what = keyword
    elif sql is not None and not reads_only(sql):
        what = f"`{sql if len(sql) <= 80 else sql[:77] + '...'}`"
    else:
        return None
    connections = handle.get("databases", {})
    alias = value(named.get("alias"))
    if alias is None:
        reached = {c["target"] for c in connections.values()}
    else:
        reached = {connections[alias]["target"]} if alias in connections else set()
    data = targets.load(root) or {}
    read_only = sorted(t for t in reached if not data.get(t, {}).get("writes"))
    if read_only or not reached:
        names = ", ".join(read_only) or "the connection"
        raise targets.Refused(READ_ONLY.format(targets=names, what=what, map=targets.MAP))
    return None


def _split(args):
    positional, named = [], {}
    for arg in args:
        m = _NAMED.fullmatch(arg)
        if m:
            named[m.group(1)] = m.group(2)
        else:
            positional.append(arg)
    return positional, named


def reads_only(sql):
    if _UNCLEAR.search(sql):
        return False
    return all(_reads(literals.sub(" ", sql)) for literals in _LITERALS)


def _reads(code):
    statements = [s.strip() for s in code.split(";") if s.strip()]
    return bool(statements) and all(_READ.match(s) and not _WRITE.search(s) for s in statements)


def _connect(positional, named, value, root):
    params = dict(zip(_CONNECT_PARAMS, positional))
    for name, v in named.items():
        name = _RENAMED.get(name, name)
        if name not in _CONNECT_PARAMS and _OVERRIDE.fullmatch(name):
            raise targets.Refused(
                f"{name}= would replace the address or the SQL the guard checks. Name the "
                "database only through db_host, db_port and db_name."
            )
        params[name] = v
    params = {k: value(v) for k, v in params.items()}
    if params.get("config_file") is not None or (Path(root) / "resources/db.cfg").exists():
        raise targets.Refused(
            "a DatabaseLibrary config file (config_file=, or resources/db.cfg) adds connection "
            "parameters the guard cannot check. Pass them as arguments, or ask the user."
        )
    module = params.get("db_module")
    databases = {
        n: t for n, t in (targets.load(root) or {}).items() if t.get("technology") == "database"
    }
    if module == "sqlite3":
        address = params.get("db_name") or "(no db_name)"
        path = (Path(root) / address).resolve()  # the engine runs in root
        found = [
            n
            for n, t in databases.items()
            for a in t.get("addresses", [])
            if targets.is_file(a) and (Path(root) / targets.file_path(a)).resolve() == path
        ]
    else:
        host, port = params.get("db_host"), params.get("db_port")
        address = f"{host}:{port}" if host and port else host or "(no db_host)"
        found = [
            n
            for n, t in databases.items()
            if host and targets.address_allowed(address, targets.allowed_host_ports(t))
        ]
    if not found:
        raise targets.Refused(FOREIGN.format(address=address, map=targets.MAP))
    return {params.get("alias", "default"): {"target": found[0], "module": module}}


# --- digests ----------------------------------------------------------------------


def query_step(engine, handle, keyword, args):
    """`roboscope step Query ...`: the row count, the column names and the first rows."""
    if not any(re.match(r"(return_dict|returnAsDict)=", a) for a in args):
        args = [*args, "return_dict=True"]
    r = session.execute(engine, handle, keyword, args, assign=_ROWS)
    if r["status"] != "PASS":
        error = session._shorten(r["error"], len(r["error"]))
        return {"status": "FAIL", "error": error}, f"FAIL  {error}"
    v = "$" + _ROWS
    cell = f"(lambda s: s if len(s) <= {CELL_MAX} else s[:{CELL_MAX - 1}] + '…')"
    got = _fetch(
        engine,
        handle,
        f"{{'n': len({v}), "
        f"'columns': [str(c) for c in {v}[0].keys()][:{COLUMNS_MAX}] "
        f"if {v} and hasattr({v}[0], 'keys') else None, "
        f"'rows': [[None if x is None else {cell}(str(x)) "
        f"for x in list(r.values() if hasattr(r, 'keys') else r)[:{COLUMNS_MAX}]] "
        f"for r in {v}[:{ROWS_SHOWN}]]}}",
    )
    n, columns, rows = got["n"], got["columns"], got["rows"]
    lines = [f"PASS  {n} row{'' if n == 1 else 's'}"]
    if n > len(rows):
        lines[0] += f", first {len(rows)} shown"
    if columns and rows:
        lines.append(_cut(" | ".join(columns)))
    lines += [_cut(" | ".join("NULL" if x is None else x for x in row)) for row in rows]
    data = {"status": "PASS", "rows": n, "columns": columns, "first": rows}
    return data, "\n".join(lines)


def observe(engine, handle, target):
    """`roboscope observe --target NAME`: tables and columns of the connected database
    `target` in the session of `handle` (`session.live_handle`); `(data, text)`. The full
    schema is written, masked with the session's secret values, to `<state>/observe/`."""
    name = handle["session"]
    connections = handle.get("databases", {})
    aliases = [a for a, c in connections.items() if c["target"] == target]
    if not aliases:
        raise session.Refused(
            f"session '{name}' has no database connection to {target}. Connect "
            f"first: roboscope step --session {name} Connect To Database ..."
        )
    alias = aliases[-1]
    module = connections[alias]["module"]
    sql = _SCHEMA.get(module, _INFORMATION_SCHEMA)
    r = session.execute(engine, handle, "Query", [sql, f"alias={alias}"], assign=_ROWS)
    if r["status"] != "PASS":
        raise session.Refused(f"cannot read the schema of {target}: {r['error'][:300]}")
    tables = {}
    for *table, column, kind in _fetch(engine, handle, f"[[str(x) for x in r] for r in ${_ROWS}]"):
        tables.setdefault(".".join(table), []).append([column, kind])

    observed = handle["state"] / "observe"
    artifact = observed / f"{name}.{target}.json"
    columns = sum(len(c) for c in tables.values())
    header = f"database {target}  {module}  {len(tables)} tables, {columns} columns"
    footer = f"full schema: {artifact.as_posix()}"
    lines, shown = [header], {}
    used = len(header) + len(footer) + 60  # room for the "more" line
    for name, cols in tables.items():
        line = _table_line(name, cols)
        if used + len(line) + 1 > SCHEMA_BUDGET:
            break
        used += len(line) + 1
        lines.append(line)
        shown[name] = cols
    more = len(tables) - len(shown)
    if more:
        lines.append(f"... {more} more tables, see the full schema")
    lines.append(footer)

    observed.mkdir(parents=True, exist_ok=True)
    (observed.parent / ".gitignore").write_text("*\n")  # all of .roboscope/
    full = {"target": target, "module": module, "tables": tables}
    artifact.write_text(masking.mask_values(json.dumps(full, indent=1), handle["secret_values"]))
    data = {
        "database": target,
        "module": module,
        "tables": {n: [" ".join(c).strip() for c in cols] for n, cols in shown.items()},
        "more": more,
        "artifact": artifact.as_posix(),
    }
    return data, "\n".join(lines)


def _table_line(name, columns):
    line = f"{name}: "
    for i, column in enumerate(columns):
        part = " ".join(column).strip() + (", " if i < len(columns) - 1 else "")
        rest = f"... +{len(columns) - i} columns"
        if len(line) + len(part) > LINE_MAX - (0 if i == len(columns) - 1 else len(rest)):
            return line + rest
        line += part
    return line


def _cut(line):
    return line if len(line) <= LINE_MAX else line[: LINE_MAX - 1] + "…"


def _fetch(engine, handle, expression):
    """Evaluate `expression` far side as JSON and bring it back in pieces below the cap."""

    def evaluate(code, assign=None):
        r = session.execute(engine, handle, "Evaluate", [code], assign)
        if r["status"] != "PASS":
            raise session.Refused(f"cannot read the database result: {r['error'][:300]}")
        return r

    first = evaluate(f"json.dumps({expression}, default=str)", assign=_JSON)
    text, total = first["output"], first["length"]
    if total != len(text):
        chunk = engine.STRING_CAP - 100  # room for the engine's own wrapping
        pieces = []
        for i in range(0, total, chunk):
            r = evaluate(f"${_JSON}[{i}:{i + chunk}]")
            if r["length"] != len(r["output"]):
                raise engine.EngineError(f"the engine shortened a {r['length']}-character result")
            pieces.append(r["output"])
        text = "".join(pieces)
    return json.loads(text)
