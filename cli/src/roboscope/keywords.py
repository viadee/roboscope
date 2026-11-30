"""`roboscope keywords`: keyword discovery in three levels.

Sources, in Robot Framework's resolution order: the project's own keywords
(`.robot` and `.resource` files under the current directory), then the
non-standard libraries the project imports, then the standard libraries it
imports, with BuiltIn always present. Everything is read in-process with
Robot Framework's own libdoc, so it reflects the environment the CLI is
installed in.

Robot Framework is imported where it is used, so that the other commands do
not pay for loading it.
"""

import argparse
import json
import os
from pathlib import Path

# Output budgets (characters are a stand-in for tokens, about 4 per token).
MAX_SOURCES = 40  # overview lines
MAX_HITS = 30  # search hits
MAX_LINE = 160  # one search hit
MAX_DOC = 4000  # full documentation of one keyword

DESCRIPTION = f"""\
Find keywords available to this project.

  roboscope keywords              libraries and project files with keyword counts
  roboscope keywords TERM         keywords whose name contains every word of TERM,
                                  as name plus arguments, project keywords first
  roboscope keywords --doc NAME   full documentation of one keyword

Project keywords come from .robot and .resource files under the current
directory. Libraries are BuiltIn plus every library those files import, read
from the Python environment roboscope is installed in. Matching ignores case,
spaces and underscores. Output is capped: {MAX_SOURCES} sources, {MAX_HITS} hits,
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
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.set_defaults(func=run)


def run(args):
    sources = _sources(Path.cwd())
    term = " ".join(args.term).strip()
    if args.doc:
        return _doc(sources, args.doc, args.json)
    if term:
        return _search(sources, term, args.json)
    return _overview(sources, args.json)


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


def _sources(root):
    """List of (label, keywords or None, error) in resolution order."""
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
    return project + [_library(spec) for spec in ordered]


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


def _overview(sources, as_json):
    shown, rest = sources[:MAX_SOURCES], max(len(sources) - MAX_SOURCES, 0)
    if as_json:
        rows = [
            {"source": label, "keywords": len(kws or []), "error": error}
            for label, kws, error in shown
        ]
        print(json.dumps({"sources": rows, "more": rest}))
        return 0
    for label, keywords, error in shown:
        print(f"{label}  not importable: {error}" if error else f"{label}  {len(keywords)}")
    if rest:
        print(f"... {rest} more")
    return 0


def _search(sources, term, as_json):
    words = [_norm(word) for word in term.split()]
    hits = [kw for kw in _all_keywords(sources) if all(word in _norm(kw["name"]) for word in words)]
    shown, rest = hits[:MAX_HITS], max(len(hits) - MAX_HITS, 0)
    if as_json:
        rows = [{key: kw[key] for key in ("name", "source", "args")} for kw in shown]
        print(json.dumps({"hits": rows, "more": rest}))
        return 0 if hits else 1
    if not hits:
        print(f"No keyword matches '{term}'. Run 'roboscope keywords' for the overview.")
        return 1
    for kw in shown:
        # Long signatures are cut at the end so the source stays visible.
        room = max(MAX_LINE - len(kw["name"]) - len(kw["source"]) - 6, 3)
        args = kw["args"] if len(kw["args"]) <= room else kw["args"][: room - 3] + "..."
        print(f"{kw['name']}  {args}  [{kw['source']}]")
    if rest:
        print(f"... {rest} more, refine the term")
    return 0


def _doc(sources, name, as_json):
    wanted = _norm(name)
    matches = [
        kw
        for kw in _all_keywords(sources)
        if wanted in (_norm(kw["name"]), _norm(f"{_qualifier(kw['source'])}.{kw['name']}"))
    ]
    if not matches:
        message = f"No keyword named '{name}'."
        if as_json:
            print(json.dumps({"error": message}))
        else:
            print(f"{message} Search with 'roboscope keywords {name}'.")
        return 1
    kw, also_in = matches[0], [match["source"] for match in matches[1:]]
    doc = kw["doc"]
    if len(doc) > MAX_DOC:
        doc = doc[:MAX_DOC] + f"\n... {len(kw['doc']) - MAX_DOC} more characters"
    if as_json:
        print(json.dumps({**kw, "doc": doc, "also_in": also_in}))
        return 0
    print(f"{kw['name']}  [{kw['source']}]")
    print(f"Arguments: {kw['args'] or '(none)'}")
    if also_in:
        print(f"Also in: {', '.join(also_in)} (in resolution order)")
    print()
    print(doc or "(no documentation)")
    return 0
