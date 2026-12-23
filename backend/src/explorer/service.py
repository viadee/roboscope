"""Explorer service: filesystem traversal, Robot file parsing, file operations."""

import os
import platform
import re
import subprocess
from pathlib import Path

from src.explorer.rf_sections import (
    KEYWORDS,
    SETTINGS,
    TASKS,
    TEST_CASES,
    build_section_matcher,
    is_section_start,
)
from src.explorer.schemas import FileContent, SearchResult, TestCaseInfo, TreeNode

# Directories and files to skip in the tree
IGNORE_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "node_modules",
    ".tox",
    ".pytest_cache",
    ".mypy_cache",
}
IGNORE_FILES = {".gitignore", ".DS_Store", "Thumbs.db"}

# Robot Framework file extensions
ROBOT_EXTENSIONS = {".robot", ".resource", ".py", ".yaml", ".yml"}


def build_tree(base_path: str, relative_path: str = "") -> TreeNode:
    """Build a file tree from a directory, filtering irrelevant files."""
    root = Path(base_path) / relative_path if relative_path else Path(base_path)

    if not root.exists() or not root.is_dir():
        return TreeNode(name=root.name, path=relative_path, type="directory", children=[])

    children: list[TreeNode] = []

    for item in sorted(root.iterdir(), key=lambda p: (p.is_file(), p.name.lower())):
        if item.name in IGNORE_DIRS or item.name in IGNORE_FILES:
            continue
        if item.name.startswith(".") and item.is_dir():
            continue

        rel = item.relative_to(Path(base_path)).as_posix()

        if item.is_dir():
            child = build_tree(base_path, rel)
            children.append(child)
        else:
            ext = item.suffix.lower()
            test_count = 0
            if ext == ".robot":
                test_count = _count_tests_in_file(str(item))
            children.append(
                TreeNode(
                    name=item.name,
                    path=rel,
                    type="file",
                    extension=ext,
                    test_count=test_count,
                )
            )

    root_node = TreeNode(
        name=root.name,
        path=relative_path or ".",
        type="directory",
        children=children,
        test_count=sum(c.test_count for c in children),
    )
    return root_node


def _count_tests_in_file(file_path: str) -> int:
    """Count test cases in a robot file."""
    try:
        content = Path(file_path).read_text(encoding="utf-8-sig", errors="replace")
        section_of = build_section_matcher(content)
        in_test_section = False
        count = 0
        for line in content.splitlines():
            stripped = line.strip()
            if is_section_start(line):
                kind = section_of(line)
                in_test_section = kind in (TEST_CASES, TASKS)
                continue
            if (
                in_test_section
                and stripped
                and not stripped.startswith("#")
                and not line.startswith((" ", "\t"))
            ):
                count += 1
        return count
    except Exception:
        return 0


def _is_binary_file(file_path: Path, chunk_size: int = 8192) -> bool:
    """Detect binary files by checking for null bytes in the first chunk."""
    try:
        with open(file_path, "rb") as f:
            return b"\x00" in f.read(chunk_size)
    except Exception:
        return False


def read_file(base_path: str, relative_path: str, force: bool = False) -> FileContent:
    """Read a file's content safely (preventing path traversal)."""
    target = _safe_resolve(base_path, relative_path)

    if not target.exists() or not target.is_file():
        raise FileNotFoundError(f"File not found: {relative_path}")

    is_binary = _is_binary_file(target)

    if is_binary and not force:
        return FileContent(
            path=relative_path,
            name=target.name,
            content="",
            extension=target.suffix.lower(),
            line_count=0,
            is_binary=True,
        )

    content = target.read_text(encoding="utf-8", errors="replace")
    return FileContent(
        path=relative_path,
        name=target.name,
        content=content,
        extension=target.suffix.lower(),
        line_count=len(content.splitlines()),
        is_binary=is_binary,
    )


def parse_robot_testcases(base_path: str, relative_path: str) -> list[TestCaseInfo]:
    """Parse test cases from a .robot file."""
    full_path = Path(base_path) / relative_path
    if not full_path.exists():
        return []

    content = full_path.read_text(encoding="utf-8-sig", errors="replace")
    lines = content.splitlines()
    suite_name = full_path.stem
    section_of = build_section_matcher(content)

    testcases: list[TestCaseInfo] = []
    in_test_section = False
    current_test: dict | None = None

    for i, line in enumerate(lines, 1):
        stripped = line.strip()

        if is_section_start(line):
            if current_test:
                testcases.append(TestCaseInfo(**current_test))
                current_test = None
            in_test_section = section_of(line) in (TEST_CASES, TASKS)
            continue

        if not in_test_section:
            continue

        if stripped and not line.startswith((" ", "\t")) and not stripped.startswith("#"):
            # New test case
            if current_test:
                testcases.append(TestCaseInfo(**current_test))
            current_test = {
                "name": stripped,
                "file_path": relative_path,
                "suite_name": suite_name,
                "tags": [],
                "documentation": "",
                "line_number": i,
            }
        elif current_test and stripped.lower().startswith("[tags]"):
            tags_str = stripped[6:].strip()
            current_test["tags"] = [t.strip() for t in tags_str.split("    ") if t.strip()]
        elif current_test and stripped.lower().startswith("[documentation]"):
            current_test["documentation"] = stripped[15:].strip()

    if current_test:
        testcases.append(TestCaseInfo(**current_test))

    return testcases


# RF cell separator: a tab or a run of 2+ spaces (NOT exactly 4 — a file
# formatted with 2-space separators is just as valid).
_RF_CELL_SEP = re.compile(r"\t|[ ]{2,}")


def _rf_cells(text: str) -> list[str]:
    """Split a Robot Framework data row into its non-empty cells."""
    return [c.strip() for c in _RF_CELL_SEP.split(text) if c.strip()]


def parse_robot_keywords_in_repo(base_path: str) -> list[dict]:
    """Extract all user-defined keyword names from .robot/.resource files in a repo.

    Returns a list of {name, file_path, arguments, doc} dicts.

    `doc` carries the keyword's `[Documentation]` value so the editor's
    keyword palette can show it inline (project keywords never go through
    libdoc, so this parser is their ONLY doc source). RF joins cells within
    a row with a space and `...` continuation rows with a newline; we
    mirror both.
    """
    base = Path(base_path)
    if not base.exists():
        return []

    keywords: list[dict] = []

    for ext in (".robot", ".resource"):
        for rf_file in base.rglob(f"*{ext}"):
            # as_posix: the frontend splits on "/" (Windows gave "a\\b.resource").
            relative = rf_file.relative_to(base).as_posix()
            try:
                content = rf_file.read_text(encoding="utf-8-sig", errors="replace")
            except Exception:
                continue

            section_of = build_section_matcher(content)
            in_keyword_section = False
            current_kw: dict | None = None
            # True while the parser sits inside a `[Documentation]` value, so
            # the following `...` rows append instead of being ignored.
            in_doc = False

            for line in content.splitlines():
                stripped = line.strip()

                if is_section_start(line):
                    if current_kw:
                        keywords.append(current_kw)
                        current_kw = None
                    in_keyword_section = section_of(line) == KEYWORDS
                    in_doc = False
                    continue

                if not in_keyword_section:
                    continue

                if stripped and not line.startswith((" ", "\t")) and not stripped.startswith("#"):
                    if current_kw:
                        keywords.append(current_kw)
                    current_kw = {
                        "name": stripped,
                        "file_path": relative,
                        "arguments": [],
                        "doc": "",
                    }
                    in_doc = False
                elif current_kw and stripped.lower().startswith("[documentation]"):
                    current_kw["doc"] = " ".join(_rf_cells(stripped[len("[documentation]") :]))
                    in_doc = True
                elif current_kw and in_doc and stripped.startswith("..."):
                    cont = " ".join(_rf_cells(stripped[3:]))
                    current_kw["doc"] = (
                        f"{current_kw['doc']}\n{cont}" if current_kw["doc"] else cont
                    )
                elif current_kw and stripped.lower().startswith("[arguments]"):
                    args_str = stripped[11:].strip()
                    current_kw["arguments"] = [
                        a.strip() for a in args_str.split("    ") if a.strip()
                    ]
                    in_doc = False
                elif stripped:
                    # Any other non-blank body row ends the documentation block.
                    in_doc = False

            if current_kw:
                keywords.append(current_kw)

    return keywords


def search_in_repo(base_path: str, query: str, file_type: str | None = None) -> list[SearchResult]:
    """Search for test cases, keywords, and files matching a query."""
    results: list[SearchResult] = []
    base = Path(base_path)
    query_lower = query.lower()

    # Determine which extensions to search
    extensions = ROBOT_EXTENSIONS
    if file_type == "robot":
        extensions = {".robot"}
    elif file_type == "resource":
        extensions = {".resource"}
    elif file_type == "library":
        extensions = {".py"}
    elif file_type == "variable":
        extensions = {".yaml", ".yml", ".py"}

    for file_path in base.rglob("*"):
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in extensions:
            continue
        if any(part in IGNORE_DIRS for part in file_path.parts):
            continue

        rel_path = file_path.relative_to(base).as_posix()

        # Match filename
        if query_lower in file_path.name.lower():
            results.append(
                SearchResult(
                    type="file",
                    name=file_path.name,
                    file_path=rel_path,
                )
            )

        # Search file content
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
            for i, line in enumerate(content.splitlines(), 1):
                if query_lower in line.lower():
                    # Determine type based on context
                    result_type = "file"
                    if file_path.suffix == ".robot":
                        stripped = line.strip()
                        if (
                            not line.startswith((" ", "\t"))
                            and stripped
                            and not stripped.startswith(("*", "#"))
                        ):
                            result_type = "testcase"

                    results.append(
                        SearchResult(
                            type=result_type,
                            name=line.strip()[:100],
                            file_path=rel_path,
                            line_number=i,
                            context=line.strip()[:200],
                        )
                    )
        except Exception:
            continue

        if len(results) >= 100:
            break

    return results


def list_all_testcases(base_path: str) -> list[TestCaseInfo]:
    """List all test cases in a repository."""
    base = Path(base_path)
    testcases: list[TestCaseInfo] = []

    for robot_file in base.rglob("*.robot"):
        if any(part in IGNORE_DIRS for part in robot_file.parts):
            continue
        rel_path = robot_file.relative_to(base).as_posix()
        testcases.extend(parse_robot_testcases(base_path, rel_path))

    return testcases


# Suite-level tag settings (RF6 Force/Default Tags + RF7 Test/Keyword Tags).
_SUITE_TAG_PREFIXES = ("force tags", "default tags", "test tags", "keyword tags")


def list_all_tags(base_path: str) -> list[str]:
    """Distinct tags across a repo's suites (EXEC.4 tag discovery).

    Aggregates per-test ``[Tags]`` plus suite-level ``Force Tags`` /
    ``Default Tags`` / ``Test Tags`` / ``Keyword Tags``. Resolver-free —
    powers the run-dialog tag picker so include/exclude is pick-from-list
    instead of free-text. Returns a sorted, de-duplicated list.
    """
    # A repo that has never been synced has no local_path / on-disk tree — the
    # picker must degrade to empty, not 500 on Path(None)/rglob.
    if not base_path or not Path(base_path).is_dir():
        return []

    base = Path(base_path)
    tags: set[str] = set()

    for tc in list_all_testcases(base_path):
        tags.update(tc.tags or [])

    for ext in (".robot", ".resource"):
        for rf_file in base.rglob(f"*{ext}"):
            if any(part in IGNORE_DIRS for part in rf_file.parts):
                continue
            try:
                content = rf_file.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            lines = content.splitlines()
            section_of = build_section_matcher(content)
            in_settings = False
            for line in lines:
                stripped = line.strip()
                if is_section_start(line):
                    # Suite-level tag settings only live in *** Settings ***;
                    # a body keyword named "Test Tags Helper" or a doc line must
                    # not be mis-read as a tag declaration.
                    in_settings = section_of(line) == SETTINGS
                    continue
                if not in_settings:
                    continue
                low = stripped.lower()
                for prefix in _SUITE_TAG_PREFIXES:
                    # Require a cell separator (tab / 2+ spaces) after the prefix
                    # so "Default Tagsfoo" doesn't match "default tags".
                    if low.startswith(prefix) and re.match(r"\t| {2,}", stripped[len(prefix) :]):
                        rest = stripped[len(prefix) :].strip()
                        # RF cell separator is a tab OR two-or-more spaces — NOT
                        # exactly four (the old split silently merged 2-/tab-
                        # separated tags into one bogus value).
                        tags.update(t.strip() for t in re.split(r"\t| {2,}", rest) if t.strip())
                        break

    return sorted(tags)


# ---------------------------------------------------------------------------
# File operations (create, save, delete, rename, open in editor)
# ---------------------------------------------------------------------------


def _safe_resolve(base_path: str, relative_path: str) -> Path:
    """Resolve a path safely, preventing path traversal."""
    base = Path(base_path).resolve()
    target = (base / relative_path).resolve()
    # is_relative_to, not a string prefix: '/ws/orders' must not admit '/ws/orders-prod'.
    if not target.is_relative_to(base):
        raise ValueError("Path traversal detected")
    # .git is git's, not the user's: a core.fsmonitor/hook there runs commands,
    # and its config may hold the remote's credentials. Checked after resolution
    # (symlinks, '..'), case-insensitively, ignoring trailing dots/spaces (Windows).
    if any(p.lower().rstrip(". ") == ".git" for p in target.relative_to(base).parts):
        raise ValueError("The .git folder is not accessible")
    return target


def create_file(base_path: str, relative_path: str, content: str = "") -> FileContent:
    """Create a new file. Parent directories are created automatically."""
    target = _safe_resolve(base_path, relative_path)
    if target.exists():
        raise FileExistsError(f"File already exists: {relative_path}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return FileContent(
        path=relative_path,
        name=target.name,
        content=content,
        extension=target.suffix.lower() if target.suffix else None,
        line_count=len(content.splitlines()),
    )


def write_file(base_path: str, relative_path: str, content: str) -> FileContent:
    """Overwrite an existing file's content."""
    target = _safe_resolve(base_path, relative_path)
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(f"File not found: {relative_path}")
    target.write_text(content, encoding="utf-8")
    return FileContent(
        path=relative_path,
        name=target.name,
        content=content,
        extension=target.suffix.lower() if target.suffix else None,
        line_count=len(content.splitlines()),
    )


def delete_file(base_path: str, relative_path: str) -> None:
    """Delete a file or empty directory."""
    target = _safe_resolve(base_path, relative_path)
    if not target.exists():
        raise FileNotFoundError(f"Not found: {relative_path}")
    if target.is_file():
        target.unlink()
    elif target.is_dir():
        # Only delete if empty (safety measure)
        children = list(target.iterdir())
        if children:
            raise PermissionError("Directory is not empty")
        target.rmdir()
    else:
        raise ValueError("Unsupported file type")


def rename_file(base_path: str, old_path: str, new_path: str) -> FileContent:
    """Rename / move a file within the repo."""
    source = _safe_resolve(base_path, old_path)
    dest = _safe_resolve(base_path, new_path)
    if not source.exists():
        raise FileNotFoundError(f"Source not found: {old_path}")
    if dest.exists():
        raise FileExistsError(f"Destination already exists: {new_path}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    source.rename(dest)
    content = dest.read_text(encoding="utf-8", errors="replace") if dest.is_file() else ""
    return FileContent(
        path=new_path,
        name=dest.name,
        content=content,
        extension=dest.suffix.lower() if dest.suffix else None,
        line_count=len(content.splitlines()),
    )


def extract_libraries(base_path: str) -> list[dict]:
    """Scan all .robot/.resource files and extract Library imports from *** Settings ***."""
    base = Path(base_path)
    library_map: dict[str, set[str]] = {}  # library_name -> set of files

    for file_path in base.rglob("*"):
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in {".robot", ".resource"}:
            continue
        if any(part in IGNORE_DIRS for part in file_path.parts):
            continue

        rel_path = file_path.relative_to(base).as_posix()

        try:
            content = file_path.read_text(encoding="utf-8-sig", errors="replace")
            section_of = build_section_matcher(content)
            in_settings = False
            for line in content.splitlines():
                stripped = line.strip()
                if is_section_start(line):
                    in_settings = section_of(line) == SETTINGS
                    continue
                if not in_settings:
                    continue
                if not stripped or stripped.startswith("#"):
                    continue

                # Split on 2+ spaces or tabs
                parts = re.split(r"  +|\t+", stripped)
                if parts and parts[0].lower() == "library" and len(parts) > 1:
                    lib_name = parts[1].strip()
                    if lib_name:
                        if lib_name not in library_map:
                            library_map[lib_name] = set()
                        library_map[lib_name].add(rel_path)
        except Exception:
            continue

    return [
        {"library_name": name, "files": sorted(files)}
        for name, files in sorted(library_map.items())
    ]


def check_libraries_against_env(base_path: str, installed_packages: list[dict]) -> list[dict]:
    """Check extracted libraries against installed packages in an environment.

    Args:
        base_path: Repository local path.
        installed_packages: List of dicts with 'name' and 'version' keys from pip list.

    Returns:
        List of dicts with library_name, pypi_package, status, installed_version, files.
    """
    from src.explorer.library_mapping import BUILTIN_LIBRARIES, resolve_pypi_package

    libraries = extract_libraries(base_path)

    # Normalize installed packages for lookup: lower + replace - with _
    installed_map: dict[str, str] = {}
    for pkg in installed_packages:
        normalized = pkg.get("name", "").lower().replace("-", "_")
        installed_map[normalized] = pkg.get("version", "")

    results: list[dict] = []
    for lib in libraries:
        lib_name = lib["library_name"]

        if lib_name in BUILTIN_LIBRARIES:
            results.append(
                {
                    "library_name": lib_name,
                    "pypi_package": None,
                    "status": "builtin",
                    "installed_version": None,
                    "files": lib["files"],
                }
            )
            continue

        pypi_package = resolve_pypi_package(lib_name)
        if pypi_package is None:
            # Path-based or relative import, treat as builtin/skip
            results.append(
                {
                    "library_name": lib_name,
                    "pypi_package": None,
                    "status": "builtin",
                    "installed_version": None,
                    "files": lib["files"],
                }
            )
            continue

        # Check if installed (normalize pypi_package for comparison)
        normalized_pypi = pypi_package.lower().replace("-", "_")
        if normalized_pypi in installed_map:
            results.append(
                {
                    "library_name": lib_name,
                    "pypi_package": pypi_package,
                    "status": "installed",
                    "installed_version": installed_map[normalized_pypi],
                    "files": lib["files"],
                }
            )
        else:
            results.append(
                {
                    "library_name": lib_name,
                    "pypi_package": pypi_package,
                    "status": "missing",
                    "installed_version": None,
                    "files": lib["files"],
                }
            )

    return results


def open_in_editor(base_path: str, relative_path: str) -> None:
    """Open a file in the system's default editor."""
    target = _safe_resolve(base_path, relative_path)
    if not target.exists():
        raise FileNotFoundError(f"File not found: {relative_path}")
    system = platform.system()
    if system == "Darwin":
        subprocess.Popen(["open", str(target)])
    elif system == "Windows":
        # `os.startfile` calls Windows ShellExecuteW directly. The
        # previous implementation used `subprocess.Popen(["start", "",
        # str(target)], shell=True)` — `start` is a cmd.exe builtin,
        # so the args were re-joined and passed to cmd.exe which
        # interprets `& | > <` and friends. A user with EDITOR rights
        # could create a file whose name contains shell metachars and
        # trigger backend-host command execution by clicking "Open in
        # editor". `os.startfile` does NOT go through cmd, so the
        # filename is treated as a single ShellExecute lpFile arg.
        os.startfile(str(target))  # type: ignore[attr-defined]  # Windows-only
    else:
        subprocess.Popen(["xdg-open", str(target)])


def open_in_file_browser(base_path: str, relative_path: str) -> None:
    """Open a folder in the system's file browser (Finder/Explorer/Nautilus)."""
    target = _safe_resolve(base_path, relative_path)
    if not target.exists():
        raise FileNotFoundError(f"Not found: {relative_path}")
    # For files, open the containing directory
    folder = target if target.is_dir() else target.parent
    system = platform.system()
    if system == "Darwin":
        subprocess.Popen(["open", str(folder)])
    elif system == "Windows":
        subprocess.Popen(["explorer", str(folder)])
    else:
        subprocess.Popen(["xdg-open", str(folder)])
