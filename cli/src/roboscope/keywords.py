"""`roboscope keywords`: keyword discovery in three levels.

Sources, in Robot Framework's resolution order: the project's own keywords
(`.robot` and `.resource` files under the current directory), then the
non-standard libraries the project imports, then the standard libraries it
imports, with BuiltIn always present. Everything is read in-process with
Robot Framework's own libdoc, so it reflects the environment the CLI is
installed in.

With --env (server mode) the imported libraries come from the cached keyword
list of that team environment on the RoboScope server instead, so the agent
writes against what the team runs; project keywords and libraries given as a
path still come from the local checkout. The server keeps only the short
documentation of library keywords.

Robot Framework is imported where it is used, so that the other commands do
not pay for loading it.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from roboscope import server

# Output budgets (characters are a stand-in for tokens, about 4 per token).
MAX_SOURCES = 40  # overview lines
MAX_HITS = 30  # search hits
MAX_LINE = 160  # one search hit
MAX_DOC = 4000  # full documentation of one keyword
BUILD_WAIT = 120  # seconds to wait for the server to build an environment's keyword list

DESCRIPTION = f"""\
Find keywords available to this project.

  roboscope keywords              libraries and project files with keyword counts
  roboscope keywords TERM         keywords whose name contains every word of TERM,
                                  as name plus arguments, project keywords first
  roboscope keywords --doc NAME   full documentation of one keyword

Project keywords come from .robot and .resource files under the current
directory. Libraries are BuiltIn plus every library those files import, read
from the Python environment roboscope is installed in. Matching ignores case,
spaces and underscores. With --env ID the libraries come from team
environment ID on the RoboScope server in ROBOSCOPE_URL (server mode, API
token in ROBOSCOPE_TOKEN). Output is capped: {MAX_SOURCES} sources, {MAX_HITS} hits,
{MAX_DOC} characters of documentation."""


def register(subparsers):
    parser = subparsers.add_parser(
        "keywords",
        help="find keywords: overview, search, full documentation",
        description=DESCRIPTION,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("term", nargs="*", help="search term, one or more words")
    parser.add_argument("--doc", metavar="NAME", help="print the full documentation of NAME")
    parser.add_argument(
        "--env", type=int, metavar="ID", help="libraries of team environment ID (server mode)"
    )
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.set_defaults(func=run)


def run(args):
    try:
        by_library = None if args.env is None else _team_keywords(args.env)
    except server.ServerError as err:
        print(f"roboscope keywords: {err}", file=sys.stderr)
        return 2
    found = sources(Path.cwd(), by_library)
    term = " ".join(args.term).strip()
    if args.doc:
        data, text = doc(found, args.doc)
        code = 1 if "error" in data else 0
    elif term:
        data, text = search(found, term)
        code = 0 if data["hits"] else 1
    else:
        (data, text), code = overview(found), 0
    print(json.dumps(data) if args.json else text)
    return code


def _project_files(root):
    """Suite files before resource files: a suite's own keywords win over imported ones."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d
            for d in dirnames
            if not d.startswith(".")
            and d != "node_modules"
            and not Path(dirpath, d, "pyvenv.cfg").exists()
        ]
        found += [Path(dirpath, n) for n in filenames if n.endswith((".robot", ".resource"))]
    return sorted(found, key=lambda path: (path.suffix != ".robot", path))


def _library_imports(path):
    """Library imports of one file as libdoc specs: `name::arg1::arg2`."""
    from robot.api import get_model
    from robot.api.parsing import LibraryImport

    for section in get_model(path).sections:
        for statement in section.body:
            if isinstance(statement, LibraryImport) and statement.name:
                name, args = statement.name, statement.args
                if "${" in name:
                    continue  # ponytail: variable library names are not resolved
                if name.endswith(".py") or "/" in name or "\\" in name:
                    name = str((path.parent / name).resolve())
                if any("${" in arg for arg in args):
                    args = ()  # ponytail: variable arguments are not resolved
                yield "::".join([name, *args])


def sources(root, by_library=None):
    """The keyword sources of the project in `root`: list of (label, keywords or None,
    error) in resolution order, for `overview`, `search` and `doc`. Libraries are read with
    libdoc in this Python environment, or, given `by_library` (keywords by library name, as
    a team environment's cached list), taken from there."""
    library = _library if by_library is None else _team_library(by_library)
    from robot.errors import DataError
    from robot.libdocpkg import LibraryDocumentation
    from robot.libraries import STDLIBS

    project, libraries = [], ["BuiltIn"]
    for path in _project_files(root):
        label = path.relative_to(root).as_posix()
        try:
            project.append((label, _keywords(LibraryDocumentation(str(path)), label), None))
            libraries += [lib for lib in _library_imports(path) if lib not in libraries]
        except DataError as error:  # a broken file must not hide the rest
            project.append((label, None, _first_line(error)))
    project = [source for source in project if source[1] != []]
    # Robot Framework prefers other libraries over standard libraries.
    standard = [lib for lib in libraries if lib.split("::")[0] in STDLIBS]
    ordered = [lib for lib in libraries if lib not in standard] + standard
    return project + [library(spec) for spec in ordered]


def _team_keywords(env_id):
    """Library keywords of a team environment, from the server's cache, by library name."""
    deadline = time.monotonic() + BUILD_WAIT
    answer = server.get(f"environments/{env_id}/keywords")
    while answer["status"] == "building" and time.monotonic() < deadline:
        time.sleep(2)
        answer = server.get(f"environments/{env_id}/keywords")
    if not answer["keywords"]:
        raise server.ServerError(f"environment {env_id} has no keyword list yet; try again")
    by_library = {}
    for kw in answer["keywords"]:
        by_library.setdefault(kw["library"], []).append(
            {
                "name": kw["name"],
                "source": kw["library"],
                "args": ", ".join(kw["args"]),
                "doc": kw["shortdoc"],
            }
        )
    return by_library


def _team_library(by_library):
    """Read a library spec from the team environment; a library given as a path stays local."""

    def library(spec):
        name = spec.split("::")[0]
        if name.endswith(".py") or "/" in name or "\\" in name:
            return _library(spec)
        if name not in by_library:
            return (name, None, "not installed in the server environment")
        return (name, by_library[name], None)

    return library


def _library(spec):
    from robot.errors import DataError
    from robot.libdocpkg import LibraryDocumentation

    try:
        doc = LibraryDocumentation(spec)
    except DataError as error:
        name = spec.split("::")[0]
        return (Path(name).stem if name.endswith(".py") else name, None, _first_line(error))
    return (doc.name, _keywords(doc, doc.name), None)


def _keywords(doc, source):
    return [
        {"name": kw.name, "source": source, "args": str(kw.args), "doc": kw.doc}
        for kw in doc.keywords
    ]


def _norm(text):
    """Robot Framework's name normalization: ignore case, spaces and underscores."""
    return "".join(text.lower().split()).replace("_", "")


def _qualifier(source):
    """What Robot Framework puts before the dot: library name or resource file stem."""
    return Path(source).stem if source.endswith((".robot", ".resource")) else source


def _first_line(error):
    return (str(error).strip().splitlines() or [type(error).__name__])[0][:MAX_LINE]


def _all_keywords(sources):
    return [kw for _, keywords, _ in sources for kw in keywords or []]


def overview(sources):
    """Each source with its keyword count, capped; `(data, text)`."""
    shown, rest = sources[:MAX_SOURCES], max(len(sources) - MAX_SOURCES, 0)
    rows = [
        {"source": label, "keywords": len(kws or []), "error": error} for label, kws, error in shown
    ]
    lines = [
        f"{label}  not importable: {error}" if error else f"{label}  {len(keywords)}"
        for label, keywords, error in shown
    ]
    if rest:
        lines.append(f"... {rest} more")
    return {"sources": rows, "more": rest}, "\n".join(lines)


def search(sources, term):
    """Keywords whose name contains every word of `term`, capped; `(data, text)`,
    data["hits"] empty when none matches."""
    words = [_norm(word) for word in term.split()]
    hits = [kw for kw in _all_keywords(sources) if all(word in _norm(kw["name"]) for word in words)]
    shown, rest = hits[:MAX_HITS], max(len(hits) - MAX_HITS, 0)
    data = {"hits": [{key: kw[key] for key in ("name", "source", "args")} for kw in shown]}
    data["more"] = rest
    if not hits:
        return data, f"No keyword matches '{term}'. Run 'roboscope keywords' for the overview."
    lines = []
    for kw in shown:
        # Long signatures are cut at the end so the source stays visible.
        room = max(MAX_LINE - len(kw["name"]) - len(kw["source"]) - 6, 3)
        args = kw["args"] if len(kw["args"]) <= room else kw["args"][: room - 3] + "..."
        lines.append(f"{kw['name']}  {args}  [{kw['source']}]")
    if rest:
        lines.append(f"... {rest} more, refine the term")
    return data, "\n".join(lines)


def doc(sources, name):
    """Full documentation of keyword `name` (plain or qualified), capped; `(data, text)`,
    data {"error"} when there is none."""
    wanted = _norm(name)
    matches = [
        kw
        for kw in _all_keywords(sources)
        if wanted in (_norm(kw["name"]), _norm(f"{_qualifier(kw['source'])}.{kw['name']}"))
    ]
    if not matches:
        message = f"No keyword named '{name}'."
        return {"error": message}, f"{message} Search with 'roboscope keywords {name}'."
    kw, also_in = matches[0], [match["source"] for match in matches[1:]]
    text = kw["doc"]
    if len(text) > MAX_DOC:
        text = text[:MAX_DOC] + f"\n... {len(kw['doc']) - MAX_DOC} more characters"
    lines = [f"{kw['name']}  [{kw['source']}]", f"Arguments: {kw['args'] or '(none)'}"]
    if also_in:
        lines.append(f"Also in: {', '.join(also_in)} (in resolution order)")
    lines += ["", text or "(no documentation)"]
    return {**kw, "doc": text, "also_in": also_in}, "\n".join(lines)
