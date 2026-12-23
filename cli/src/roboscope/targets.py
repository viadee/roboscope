"""The target map (`targets.toml`), the facts command and the address guard rail.

The target map is a TOML file in the test project's root (the directory `roboscope` runs
in; the library functions take it as `root`): one table per target with its technology,
access approach, library, allowed addresses and the NAMES of the environment variables
that hold its secrets. Python reads it with `tomllib`; `roboscope targets add` appends
tables as text, so a human's comments and layout survive.

The guard (`check_step`) decides before a step runs whether it may touch a target:
- A variable that is more than a plain name, a number or `${SPACE * n}`, with optional
  item access (`${x}[key]`), is Robot Framework's extended variable syntax: Python
  (`${VAR.__class__(...)}`). It is refused in every step, with or without a target map,
  before any argument reaches the engine; so is a whole argument `$VAR.<expr>`, which
  Browser's secret keywords resolve the same way. Inline Python `${{ }}` follows the
  next rules.
- BuiltIn keywords that run no other keyword, evaluate no Python (no `Evaluate`, no
  `Should Be True`, no `... If`, no inline `${{ }}`) and import nothing touch no target
  and always run, with or without a target map.
- Every other step needs a target map, and every address in its arguments must be an
  allowed address of some target. Arguments that use variables are checked as the
  engine resolves them; inline Python in such a step is refused.

What it cannot see: an address that is not in the arguments (a link clicked on an allowed
page, a redirect, a keyword from a resource file that opens its own address), and a bare
`name.domain` passed positionally (`Connect To Database  ...  db.prod  5432`), which looks
like a CSS locator or a file name. Named arguments (`db_host=`, `url=`) and URLs are seen.

A step of PlatynUI drives the desktop of the computer it runs on. It must name an element
by an XPath that starts at a program some target lists in `programs`, and stays below it
(`_check_desktop`), so it reaches no other window. What the program itself opens is part
of it.

`roboscope run` (and a server run in a directory with a target map) applies the same
guard to every library keyword of the run (`roboscope.run_guard`).
"""

import argparse
import functools
import json
import os
import re
import socket
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlsplit

MAP = Path("targets.toml")  # relative to the project root; messages name it like this
PROBE_TIMEOUT = 3  # seconds per address
HEADER = """\
# Target map: the targets the agent may touch, one table per target. Edit freely.
#   technology  web, database, api, ...         access  the agreed access approach
#   library     the Robot Framework library      secrets NAMES of environment variables
#   addresses   the only addresses a session may touch: host, host:port or a URL;
#               * matches within one part of a host name; a port, or a scheme without
#               a port, limits the port; paths are ignored. file:PATH names an SQLite
#               database file, relative to this directory.
#   programs    the only Windows programs a desktop session may drive: a file name or a path,
#               like notepad.exe
#   writes      true lets a database target take writing statements (clean-up);
#               without it the target is read-only.
"""
FIELDS = ["technology", "access", "library", "addresses", "programs", "secrets", "writes"]

# An address inside any argument: a URL with a host. `jdbc:postgresql://h` counts too, and
# so do the forms a browser also accepts for web URLs: `https:host`, `https:\\host`.
_URL = re.compile(
    r"[a-z][a-z0-9+.-]*:[/\\]{2}[^\s'\"<>`]+|(?<![a-z0-9+.-])(?:https?|wss?):[^\s'\"<>`]+",
    re.IGNORECASE,
)
_WEB_SCHEME = re.compile(r"^((?:https?|wss?):)/*", re.IGNORECASE)
# A named argument whose name says it holds an address: host=, db_host=, remote_url=, ...
_NAMED = re.compile(r"([A-Za-z_]\w*)=(.+)", re.DOTALL)
_ADDRESS_NAME = re.compile(r"host|url|uri|server|address|endpoint|dsn", re.IGNORECASE)
# A whole argument that can only be an address. A bare `name.domain` is not taken: it
# cannot be told apart from a CSS locator like `div.item` or a file name.
_BARE = re.compile(r"(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?", re.IGNORECASE)
_VARIABLE = re.compile(r"[$@&%]\{")
# Robot Framework's constants hold no address; resolving them would cost an engine call.
_CONSTANT = re.compile(r"\$\{(none|true|false|empty|space|-?\d+)\}", re.IGNORECASE)
# The inside of `${...}` that Robot Framework resolves without evaluating Python: a name,
# a number, or `SPACE * 4`. A name built from another variable (`${${n}}`) is not plain:
# the inner value could be an expression.
_PLAIN = re.compile(
    r"[\w ]+|[-+]?(?:\d[\d_]*(?:\.\d+)?(?:e[-+]?\d+)?|0[xob][\da-f_]+)|space *\* *\d{1,3}",
    re.IGNORECASE,
)
EXTENDED = (
    "{variable} uses extended variable syntax, which Robot Framework evaluates as Python. "
    "Use a plain variable name (with [item] access if needed), or Evaluate in a test file."
)
_DEFAULT_PORTS = {"http": 80, "https": 443, "ws": 80, "wss": 443}
_TOUCHES_TARGETS = re.compile(
    r"runkeyword|waituntilkeywordsucceeds|repeatkeyword|evaluate|callmethod|import"
    r"|reloadlibrary|setlibrarysearchorder"
    r"|shouldbetrue|shouldnotbetrue|if$|unless$"  # evaluate their conditions as Python
)

# PlatynUI's keywords no other common library has; the rest only with the library's name.
_DESKTOP = re.compile(
    r"platynui\b|(pointer(click|multiclick|press|release|moveto|scroll)|keyboard(type|press|release)"
    r"|(activate|close|maximize|minimize|move|resize|restore|moveandresize)window"
    r"|bringtofront|getelementatpoint)$"
)
_DESKTOP_FREE = ("setquerysettings", "getpointerposition")  # touch no element
_PROGRAM_ROOT = re.compile(r"/app:Application\[@Name=(?:\"([^\"]+)\"|'([^']+)')\](?=/)")
# Another way out of the program: a union, a parent or other axis, a path from the root,
# a function as a step (`/root()`), a comment, a variable.
_LEAVES = re.compile(
    r"\||\.\.|::|\bapp:|\(:|,\s*/|(?<![\w\])/])(?<!/\*)/|/\s*[\w:.-]+\s*\(|[$@&%]\{"
    r"|\b(?:union|intersect|except|return)\b"
)
# Shells and interpreters: a program that runs whatever is typed into it is no target.
_SHELLS = {
    "cmd", "powershell", "powershell_ise", "pwsh", "wt", "windowsterminal", "conhost", "bash",
    "wsl", "wscript", "cscript", "mshta", "python", "pythonw", "explorer", "regedit", "mmc",
    "rundll32", "taskmgr",
}  # fmt: skip

NO_PROGRAM = (
    "{what}: a step on the desktop must name its element by an XPath that starts with "
    '/app:Application[@Name="..."] for a program in {map} (programs: {names}) and stays below '
    "it. Stop and ask the user before you touch another program."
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


def load(root):
    """The target map in `root` as a dict of targets, or None when there is none."""
    try:
        text = (Path(root) / MAP).read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise MapError(f"{MAP}: {e}") from None
    for name, target in data.items():
        if not isinstance(target, dict):
            raise MapError(f"{MAP}: {name} must be a table, written [{name}]")
        for key in ("addresses", "programs", "secrets"):
            value = target.get(key, [])
            if not (isinstance(value, list) and all(isinstance(v, str) for v in value)):
                raise MapError(f'{MAP}: {name}.{key} must be a list of strings, like ["a"]')
        if not isinstance(target.get("writes", False), bool):
            raise MapError(f"{MAP}: {name}.writes must be true or false")
        for address in target.get("addresses", []):
            if not _readable(address):
                raise MapError(f"{MAP}: {name}.addresses: {address!r} is not an address")
        for program in target.get("programs", []):
            if not _drivable(program):
                raise MapError(
                    f"{MAP}: {name}.programs: {program!r} is not a program a session may drive "
                    "(a file name or path of an application; no shell or interpreter)"
                )
    return data


def _drivable(program):
    name = program_name(program).lower()
    return bool(name) and '"' not in name and name not in _SHELLS


def _readable(address):
    if is_file(address):
        return bool(urlsplit(address).path)
    try:
        return bool(_host_port(address)[0])
    except ValueError:
        return False


def program_name(program):
    """What PlatynUI calls the application of `program`: its file name without the ending."""
    name = re.split(r"[\\/]", program.strip().strip('"'))[-1]
    return re.sub(r"\.exe$", "", name, flags=re.IGNORECASE)


def programs(data):
    """The names of the programs the map's targets list."""
    return [program_name(p) for t in data.values() for p in t.get("programs", [])]


def is_file(address):
    """A `file:` address names a database file, not a host (`roboscope.database`)."""
    return address.lower().startswith("file:")


def file_path(address):
    return Path(unquote(urlsplit(address).path))


def secret_names(root):
    """Secret names declared in the target map. Called for every line of output."""
    path = Path(root) / MAP
    try:
        stat = path.stat()
    except FileNotFoundError:
        return ()
    return _secret_names(os.path.abspath(path), stat.st_mtime_ns, stat.st_size)


@functools.cache
def _secret_names(path, mtime, size):  # the arguments only key the cache
    names = (s for t in (load(Path(path).parent) or {}).values() for s in t.get("secrets", []))
    return tuple(dict.fromkeys(names))


# --- guard rail -------------------------------------------------------------------


@functools.cache
def _builtin_names():
    from robot.running import TestLibrary

    return frozenset(_normal(k.name) for k in TestLibrary.from_name("BuiltIn").keywords)


@functools.cache
def _builtin_without_targets():
    return {n for n in _builtin_names() if not _TOUCHES_TARGETS.search(n)}


def _normal(keyword):
    keyword = keyword.lower().replace(" ", "").replace("_", "")
    return keyword.removeprefix("builtin.")


def check_step(keyword, args, resolve, root):
    """Raise Refused unless the step may run against the target map in `root`.
    `resolve(arg)` returns the argument with its variables resolved by the engine, or None
    when they cannot be resolved."""
    for arg in args:
        check_variables(arg)
        # Browser's secret keywords (Fill Secret, ...) resolve a whole `$name` argument
        # themselves, through Robot Framework's variable lookup: extended syntax included.
        # (BuiltIn's own `$name` users, Evaluate and the like, run Python only with a map.)
        named = _NAMED.fullmatch(arg)
        for value in {arg, named.group(2) if named else arg}:
            if (
                value[:1] == "$"
                and value[1:2] not in ("{", "")
                and not _PLAIN.fullmatch(value[1:])
                and _normal(keyword) not in _builtin_names()
            ):
                raise Refused(EXTENDED.format(variable=value))
    inline_python = any("${{" in arg for arg in args)  # runs inside any keyword
    if _normal(keyword) in _builtin_without_targets() and not inline_python:
        return
    data = load(root)
    if data is None:
        raise Refused(NO_MAP.format(map=MAP))
    if inline_python and _normal(keyword) not in _builtin_without_targets():
        # It cannot be resolved ahead without running it twice.
        raise Refused(
            "inline Python ${{ }} in a step that may touch a target cannot be checked for "
            "addresses. Write the value literally or as a variable; if that is not possible, "
            "stop and ask the user."
        )
    _check_desktop(keyword, args, data)
    allowed = [allowed_host_ports(t) for t in data.values()]
    allowed = [a for host_ports in allowed for a in host_ports]
    for arg in args:
        if _VARIABLE.search(_CONSTANT.sub("", arg)) and "${{" not in arg:
            arg = resolve(arg) or arg
        else:  # as the keyword receives it: `https://a\@b` reaches b
            arg = unescape(arg)
        for address in _addresses(arg):
            try:
                host = _host_port(address)[0]
            except ValueError:
                host = address  # unreadable: matches no allowed address
            if host and not address_allowed(address, allowed):
                raise Refused(FOREIGN.format(address=address, map=MAP))


def _check_desktop(keyword, args, data):
    """A PlatynUI step stays inside a program of the map (see the module's text)."""
    name = _normal(keyword)
    if not _DESKTOP.search(name) or name.rsplit(".", 1)[-1] in _DESKTOP_FREE:
        return
    names = programs(data)
    locator = args[0] if args else ""
    if named := re.fullmatch(r"(descriptor|expression|locator)=(.*)", locator, re.DOTALL):
        locator = named.group(2)
    if not stays_below(locator, names):
        what = f"{keyword} {locator[:80]!r}"
        raise Refused(NO_PROGRAM.format(what=what, map=MAP, names=", ".join(names) or "none"))


def stays_below(locator, names):
    """Whether the XPath `locator` can only find elements of the programs `names`."""
    text = locator.strip()
    if whole := re.fullmatch(r"\((.*)\)\[\d+\]", text, re.DOTALL):
        text = whole.group(1)
    root = _PROGRAM_ROOT.match(text)
    if not root or (root[1] or root[2]).lower() not in [n.lower() for n in names]:
        return False
    rest = "s" + re.sub(r"\"[^\"]*\"|'[^']*'", "s", text[root.end() :])  # names may hold anything
    return "'" not in rest and '"' not in rest and not _LEAVES.search(rest)


def unescape(arg):
    from robot.utils import unescape

    return unescape(arg)


def check_variables(text):
    """Raise Refused for extended variable syntax anywhere in `text`, nested ones too.
    An escaped `\\${...}` counts as well: `Replace Variables`, `Get Variable Value` and
    the like resolve the text once it is unescaped.
    ponytail: fails closed, so a literal `\\${a.b}` is refused too."""
    i = 0
    while i < len(text):
        if text[i] == "\\" and text[i + 1 : i + 2] not in tuple("$@&%"):
            i += 2
            continue
        if text[i] in "$@&%" and text.startswith("{", i + 1):
            end, depth = i + 2, 1
            while end < len(text) and depth:
                if text[end] == "\\":
                    end += 1
                elif text[end] == "{":
                    depth += 1
                elif text[end] == "}":
                    depth -= 1
                end += 1
            body = text[i + 2 : end - 1]
            if not body.startswith("{"):  # inline Python ${{ }} has its own rules
                check_variables(body)  # an environment variable's default, `%{X=${y}}`
                name = body.split("=", 1)[0] if text[i] == "%" else body
                if not _PLAIN.fullmatch(name):
                    raise Refused(EXTENDED.format(variable=text[i:end]))
            i = end
        else:
            i += 1


def allowed_host_ports(target):
    return [_host_port(a) for a in target.get("addresses", []) if not is_file(a)]


def address_allowed(address, host_ports):
    """Whether `address` (host, host:port or URL) matches one of `host_ports`."""
    try:
        host, port = _host_port(address)
    except ValueError:
        return False
    return bool(host) and any(
        _host_matches(host, h) and (None in (p, port) or p == port) for h, p in host_ports
    )


def _host_matches(host, pattern):
    # `*` stays within one part of a host name: `*.test.local` never matches `a.b.test.local`
    return re.fullmatch(re.escape(pattern).replace(r"\*", "[^.]*"), host) is not None


def _addresses(arg):
    found = _URL.findall(arg)
    named = _NAMED.fullmatch(arg)
    value = named.group(2) if named else arg
    if not _URL.search(value) and (
        (named and _ADDRESS_NAME.search(named.group(1))) or _BARE.fullmatch(value)
    ):
        found.append(value)
    return found


def _host_port(address):
    """(host, port) of an address as a browser reads it; port is None when the address
    leaves it open. Raises ValueError for an address that cannot be read."""
    # Browsers read `\` as `/` and accept `https:host` without slashes.
    address = _WEB_SCHEME.sub(r"\1//", address.replace("\\", "/"))
    parts = urlsplit(address if "://" in address else f"//{address}")
    return parts.hostname, parts.port or _DEFAULT_PORTS.get(parts.scheme)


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
        "add", help=f"add a target to {MAP}; change or remove one by editing the file"
    )
    # SUPPRESS: a `--json` given before `add` must survive the subcommand's default.
    add.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print JSON")
    add.add_argument("name", type=_name)
    add.add_argument("--technology", help="web, database, api, ...")
    add.add_argument("--access", help="the access approach agreed with the user")
    add.add_argument("--library", help="the Robot Framework library used")
    add.add_argument(
        "--address", action="append", dest="addresses", type=_address,
        help="an address the agent may touch (repeat for several)",
    )  # fmt: skip
    add.add_argument(
        "--program", action="append", dest="programs",
        help="a Windows program the agent may drive, like notepad.exe (repeat for several)",
    )  # fmt: skip
    add.add_argument(
        "--writes", action="store_true", default=None,
        help="allow writing statements (clean-up) on this database target",
    )  # fmt: skip
    add.add_argument(
        "--secret", action="append", dest="secrets", type=_secret,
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


def _secret(value):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise argparse.ArgumentTypeError(f"{value!r} is not an environment variable name")
    return value


def _address(value):
    if not _readable(value):
        raise argparse.ArgumentTypeError(f"{value!r} is not a host, host:port or URL")
    return value


def _line(name, target):
    get = target.get
    line = f"{name}  {get('technology', '?')}  {get('library', '?')}  {get('access', '?')}"
    line += "  " + " ".join(get("addresses", [])) if get("addresses") else ""
    line += f"  programs: {' '.join(get('programs'))}" if get("programs") else ""
    line += f"  secrets: {' '.join(get('secrets'))}" if get("secrets") else ""
    return line + ("  writes allowed" if get("writes") else "")


def _read(args):
    return read(Path())


def _add(args):
    return add(Path(), args.name, {k: getattr(args, k) for k in FIELDS if getattr(args, k)})


def _facts(args):
    return facts(Path())


def read(root):
    """The target map of `root` as `(data, text)`: data the targets, text one line each."""
    data = load(root)
    if data is None:
        text = f"no target map ({MAP}). Agree targets with the user: roboscope targets add --help"
        return {}, text
    return data, "\n".join(_line(n, t) for n, t in data.items()) or f"{MAP} lists no targets"


def add(root, name, target):
    """Append target `name` (a dict of FIELDS) to the map in `root`; `(data, text)`."""
    data = load(root) or {}
    if name in data:
        raise MapError(f"{name} is already in {MAP}; edit the file to change it")
    path = Path(root) / MAP
    old = path.read_text(encoding="utf-8") if path.exists() else HEADER
    table = "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in target.items())
    text = f"{old.rstrip()}\n\n[{name}]\n{table}"
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise MapError(f"cannot write this target as TOML: {e}") from None
    path.write_text(text, encoding="utf-8")
    return {name: target}, _line(name, target)


def facts(root):
    """Facts of this Python environment and the reachability of the addresses in the map
    of `root`, as `(data, text)`."""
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
    data = load(root) or {}
    probes = [(n, a) for n, t in data.items() for a in t.get("addresses", [])]
    with ThreadPoolExecutor(max_workers=8) as pool:
        states = list(pool.map(_probe, [a for _, a in probes], [root] * len(probes)))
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


def _probe(address, root):
    if is_file(address):
        return "file exists" if (Path(root) / file_path(address)).is_file() else "file missing"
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
    except ConnectionRefusedError:  # its text is translated on Windows
        return "unreachable (Connection refused)"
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
