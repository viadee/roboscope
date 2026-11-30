"""The target map (`targets.toml`), the facts command and the address guard rail.

The target map is a TOML file in the test project's root (the directory `roboscope` runs
in): one table per target with its technology, access approach, library, allowed
addresses and the NAMES of the environment variables that hold its secrets. Python reads
it with `tomllib`; `roboscope targets add` appends tables as text, so a human's comments
and layout survive.

The guard (`check_step`) decides before a step runs whether it may touch a target:
- BuiltIn keywords that run no other keyword, evaluate no Python and import nothing
  touch no target and always run, with or without a target map.
- Every other step needs a target map, and every address in its arguments must be an
  allowed address of some target. Arguments that use variables are checked as the
  engine resolves them.
"""

import argparse
import fnmatch
import functools
import json
import os
import re
import socket
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

MAP = Path("targets.toml")
PROBE_TIMEOUT = 3  # seconds per address
HEADER = """\
# Target map: the targets the agent may touch, one table per target. Edit freely.
#   technology  web, database, api, ...         access  the agreed access approach
#   library     the Robot Framework library      secrets NAMES of environment variables
#   addresses   the only addresses a session may touch: host, host:port or a URL;
#               * matches part of a host name; a port, or a scheme without a port,
#               limits the port; paths are ignored.
"""
FIELDS = ["technology", "access", "library", "addresses", "secrets"]

# An address inside any argument: a URL with a host. `jdbc:postgresql://h` counts too.
_URL = re.compile(r"[a-z][a-z0-9+.-]*://[^\s'\"<>`]+", re.IGNORECASE)
# A named argument whose name says it holds an address: host=, db_host=, remote_url=, ...
_NAMED = re.compile(r"([A-Za-z_]\w*)=(.+)", re.DOTALL)
_ADDRESS_NAME = re.compile(r"host|url|uri|server|address|endpoint|dsn", re.IGNORECASE)
# A whole argument that can only be an address. A bare `name.domain` is not taken: it
# cannot be told apart from a CSS locator like `div.item` or a file name.
_BARE = re.compile(r"(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?", re.IGNORECASE)
_VARIABLE = re.compile(r"[$@&%]\{")
_DEFAULT_PORTS = {"http": 80, "https": 443, "ws": 80, "wss": 443}
_TOUCHES_TARGETS = re.compile(
    r"runkeyword|waituntilkeywordsucceeds|repeatkeyword|evaluate|callmethod|import"
    r"|reloadlibrary|setlibrarysearchorder"
)

NO_MAP = (
    "no target map ({map}), so no step may touch a target. Stop and ask the user which "
    "targets and addresses you may use, then record them with `roboscope targets add`."
)
FOREIGN = (
    "{address} is not an allowed address of any target in {map}. Stop and ask the user "
    "whether you may touch it; do not try another address."
)


class MapError(Exception):
    pass


class Refused(Exception):
    pass


def load():
    """The target map as a dict of targets, or None when there is none."""
    try:
        text = MAP.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise MapError(f"{MAP}: {e}") from None
    for name, target in data.items():
        if not isinstance(target, dict):
            raise MapError(f"{MAP}: {name} must be a table, written [{name}]")
        for key in ("addresses", "secrets"):
            value = target.get(key, [])
            if not (isinstance(value, list) and all(isinstance(v, str) for v in value)):
                raise MapError(f'{MAP}: {name}.{key} must be a list of strings, like ["a"]')
    return data


def secret_names():
    """Secret names declared in the target map. Called for every line of output."""
    try:
        stat = MAP.stat()
    except FileNotFoundError:
        return ()
    return _secret_names(os.path.abspath(MAP), stat.st_mtime_ns, stat.st_size)


@functools.cache
def _secret_names(path, mtime, size):  # the arguments only key the cache
    names = (s for t in (load() or {}).values() for s in t.get("secrets", []))
    return tuple(dict.fromkeys(names))


# --- guard rail -------------------------------------------------------------------


@functools.cache
def _builtin_without_targets():
    from robot.running import TestLibrary

    names = {_normal(k.name) for k in TestLibrary.from_name("BuiltIn").keywords}
    return {n for n in names if not _TOUCHES_TARGETS.search(n)}


def _normal(keyword):
    keyword = keyword.lower().replace(" ", "").replace("_", "")
    return keyword.removeprefix("builtin.")


def check_step(keyword, args, resolve):
    """Raise Refused unless the step may run. `resolve(arg)` returns the argument with its
    variables resolved by the engine, or None when they cannot be resolved."""
    if _normal(keyword) in _builtin_without_targets():
        return
    data = load()
    if data is None:
        raise Refused(NO_MAP.format(map=MAP))
    allowed = [_host_port(a) for t in data.values() for a in t.get("addresses", [])]
    for arg in args:
        # Inline Python (`${{ }}`) is not resolved ahead: it would run twice.
        if _VARIABLE.search(arg) and "${{" not in arg:
            arg = resolve(arg) or arg
        for address in _addresses(arg):
            host, port = _host_port(address)
            if host and not any(
                fnmatch.fnmatchcase(host, h) and p in (None, port) for h, p in allowed
            ):
                raise Refused(FOREIGN.format(address=address, map=MAP))


def _addresses(arg):
    found = _URL.findall(arg)
    named = _NAMED.fullmatch(arg)
    value = named.group(2) if named else arg
    if "://" not in value and (
        (named and _ADDRESS_NAME.search(named.group(1))) or _BARE.fullmatch(value)
    ):
        found.append(value)
    return found


def _host_port(address):
    """(host, port) of an address; port is None when the address leaves it open."""
    parts = urlsplit(address if "://" in address else f"//{address}")
    try:
        port = parts.port
    except ValueError:
        port = None
    return parts.hostname, port or _DEFAULT_PORTS.get(parts.scheme)


# --- commands ---------------------------------------------------------------------


def register(commands):
    as_json = argparse.ArgumentParser(add_help=False)
    as_json.add_argument("--json", action="store_true", help="print JSON instead of text")

    p = commands.add_parser(
        "targets",
        help="read the target map, one line per target, or add a target",
        parents=[as_json],
        description=f"Read {MAP}: name, technology, library, access, addresses, secrets.",
    )
    actions = p.add_subparsers(dest="action")
    p.set_defaults(func=run, command=_read)
    add = actions.add_parser(
        "add",
        help=f"add a target to {MAP}; change or remove one by editing the file",
        parents=[as_json],
    )
    add.add_argument("name", type=_name)
    add.add_argument("--technology", help="web, database, api, ...")
    add.add_argument("--access", help="the access approach agreed with the user")
    add.add_argument("--library", help="the Robot Framework library used")
    add.add_argument(
        "--address", action="append", dest="addresses", type=_address,
        help="an address the agent may touch (repeat for several)",
    )  # fmt: skip
    add.add_argument(
        "--secret", action="append", dest="secrets",
        help="NAME of an environment variable holding a secret (repeat for several)",
    )  # fmt: skip
    add.set_defaults(command=_add)

    commands.add_parser(
        "facts",
        help="OS, Python, Robot Framework, installed libraries, reachability of map addresses",
        parents=[as_json],
        description=(
            "Facts for choosing an access approach per target. Opens a connection only to "
            f"the addresses in {MAP}, to tell whether each is reachable."
        ),
    ).set_defaults(func=run, command=_facts)


def _name(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise argparse.ArgumentTypeError(f"invalid target name {value!r} (letters, digits, _ -)")
    return value


def _address(value):
    if not _host_port(value)[0]:
        raise argparse.ArgumentTypeError(f"{value!r} is not a host, host:port or URL")
    return value


def _line(name, target):
    get = target.get
    line = f"{name}  {get('technology', '?')}  {get('library', '?')}  {get('access', '?')}"
    line += "  " + " ".join(get("addresses", [])) if get("addresses") else ""
    return line + (f"  secrets: {' '.join(get('secrets'))}" if get("secrets") else "")


def _read(args):
    data = load()
    if data is None:
        text = f"no target map ({MAP}). Agree targets with the user: roboscope targets add --help"
        return {}, text
    return data, "\n".join(_line(n, t) for n, t in data.items()) or f"{MAP} lists no targets"


def _add(args):
    data = load() or {}
    if args.name in data:
        raise MapError(f"{args.name} is already in {MAP}; edit the file to change it")
    target = {k: getattr(args, k) for k in FIELDS if getattr(args, k)}
    old = MAP.read_text(encoding="utf-8") if MAP.exists() else HEADER
    table = "".join(f"{k} = {json.dumps(v)}\n" for k, v in target.items())
    text = f"{old.rstrip()}\n\n[{args.name}]\n{table}"
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise MapError(f"cannot write this target as TOML: {e}") from None
    MAP.write_text(text, encoding="utf-8")
    return {args.name: target}, _line(args.name, target)


def _facts(args):
    import platform
    from importlib.metadata import distributions, version

    libraries = {}
    for d in distributions():
        name = d.metadata["Name"] or ""
        classifiers = d.metadata.get_all("Classifier") or []
        if name.lower() != "robotframework-roboscope" and (
            name.lower().startswith("robotframework-")
            or "Framework :: Robot Framework :: Library" in classifiers
        ):
            libraries[name] = d.version
    data = load() or {}
    probes = [(n, a) for n, t in data.items() for a in t.get("addresses", [])]
    with ThreadPoolExecutor(max_workers=8) as pool:
        states = list(pool.map(_probe, [a for _, a in probes]))
    facts = {
        "os": f"{platform.platform(terse=True)} {platform.machine()}",
        "python": platform.python_version(),
        "robotframework": version("robotframework"),
        "libraries": dict(sorted(libraries.items(), key=lambda kv: kv[0].lower())),
        "targets": [{"target": n, "address": a, "state": s} for (n, a), s in zip(probes, states)],
    }
    lines = [f"{k}: {facts[k]}" for k in ("os", "python", "robotframework")]
    libs = ", ".join(f"{n} {v}" for n, v in facts["libraries"].items())
    lines.append(f"libraries: {libs or 'standard libraries only'}")
    lines += [f"{t['target']}  {t['address']}  {t['state']}" for t in facts["targets"]]
    if not data:
        lines.append(f"targets: none in {MAP}; only its addresses are probed")
    return facts, "\n".join(lines)


def _probe(address):
    host, port = _host_port(address)
    if "*" in host:
        return "pattern, not probed"
    try:
        if port is None:
            socket.getaddrinfo(host, None)
            return "name resolves (no port to probe)"
        socket.create_connection((host, port), timeout=PROBE_TIMEOUT).close()
        return "reachable"
    except socket.gaierror:
        return "unreachable (name not resolved)"
    except TimeoutError:
        return "unreachable (timed out)"
    except OSError as e:
        return f"unreachable ({e.strerror or e})"


def run(args):
    try:
        data, text = args.command(args)
    except MapError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(data) if args.json else text)
    return 0
