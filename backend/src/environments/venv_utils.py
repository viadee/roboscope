"""Cross-platform venv path utilities + uv command builders."""

import logging
import re
import shutil
import sys
from pathlib import Path

from src.config import settings
from src.insecure_tls import uv_insecure_host_args

logger = logging.getLogger("roboscope.environments.venv_utils")

# Python versions known to work well with uv and the RF ecosystem
KNOWN_STABLE_VERSIONS = {"3.9", "3.10", "3.11", "3.12", "3.13"}
# Versions that exist but may have limited package availability
KNOWN_PRERELEASE_VERSIONS = {"3.14"}

_VERSION_RE = re.compile(r"^3\.(\d{1,2})(\.\d+)?$")


class PythonVersionError(ValueError):
    """Raised when a Python version string is invalid."""


class PythonVersionWarning:
    """Warning info about a Python version choice."""

    def __init__(self, version: str, message: str):
        self.version = version
        self.message = message


def validate_python_version(version: str) -> str:
    """Validate and normalize a Python version string.

    Accepts formats like "3.12", "3.12.0", "3.14".
    Returns the normalized major.minor form (e.g. "3.12").
    Raises PythonVersionError for invalid formats.
    """
    version = version.strip()
    match = _VERSION_RE.match(version)
    if not match:
        raise PythonVersionError(
            f"Invalid Python version '{version}'. Expected format: 3.X or 3.X.Y (e.g. 3.12, 3.13.1)"
        )
    minor = int(match.group(1))
    if minor < 9:
        raise PythonVersionError(
            f"Python 3.{minor} is not supported. Minimum supported version is 3.9."
        )
    # Return normalized major.minor
    return f"3.{minor}"


def check_python_version_compatibility(version: str) -> PythonVersionWarning | None:
    """Check if a Python version may have compatibility issues.

    Returns a warning object if there are potential issues, None otherwise.
    """
    normalized = validate_python_version(version)
    if normalized in KNOWN_PRERELEASE_VERSIONS:
        return PythonVersionWarning(
            normalized,
            f"Python {normalized} is very new and many packages (including some Robot Framework "
            f"libraries) may not have pre-built wheels available yet. Package installations may "
            f"fail or require compilation. Consider using Python 3.12 or 3.13 for best compatibility.",
        )
    if normalized not in KNOWN_STABLE_VERSIONS and normalized not in KNOWN_PRERELEASE_VERSIONS:
        return PythonVersionWarning(
            normalized,
            f"Python {normalized} is not a recognized version. If this is a future release, "
            f"package availability may be limited.",
        )
    return None


def get_uv_path() -> str:
    """Return path to uv binary. Checks settings.UV_PATH first, then PATH."""
    if settings.UV_PATH:
        return settings.UV_PATH
    uv = shutil.which("uv")
    if uv:
        return uv
    # The offline bundles ship their own uv in `uv-bin/` beside `src/`.
    bundled = sorted((Path(__file__).resolve().parents[2] / "uv-bin").glob("uv-*"))
    if bundled:
        return str(bundled[0])
    raise FileNotFoundError(
        "uv not found. Install via: curl -LsSf https://astral.sh/uv/install.sh | sh"
    )


def get_python_path(venv_path: str) -> str:
    """Cross-platform Python path inside a venv.

    Falls back to ``bin/python3`` (system/Homebrew prefixes ship no bare
    ``python``) and to a root ``python.exe`` (conda on Windows) so imported
    interpreters work too. The canonical path is returned when nothing exists
    yet (a managed venv that is about to be created).
    """
    venv = Path(venv_path)
    if sys.platform == "win32":
        candidates = [venv / "Scripts" / "python.exe", venv / "python.exe"]
    else:
        candidates = [venv / "bin" / "python", venv / "bin" / "python3"]
    for c in candidates:
        if c.exists():
            return str(c)
    return str(candidates[0])


def roboscope_python_prefix() -> str:
    """The prefix of the interpreter RoboScope itself runs in."""
    return sys.prefix


def is_managed_venv(venv_path: str | None) -> bool:
    """True when RoboScope created (and therefore owns) this venv.

    Only managed venvs may be auto-created or deleted from disk. Imported
    venvs and RoboScope's own interpreter live outside ``VENVS_DIR`` and must
    never be ``rmtree``-d.
    """
    if not venv_path:
        return False
    try:
        return Path(venv_path).resolve().is_relative_to(Path(settings.VENVS_DIR).resolve())
    except OSError:
        return False


def venv_kind(venv_path: str | None) -> str:
    """``managed`` | ``system`` (RoboScope's own interpreter) | ``external``."""
    if is_managed_venv(venv_path):
        return "managed"
    if venv_path and Path(venv_path).resolve() == Path(sys.prefix).resolve():
        return "system"
    return "external"


def probe_python_version(venv_path: str) -> str:
    """Return ``major.minor`` of the interpreter in ``venv_path``.

    Raises ValueError if there is no runnable Python there.
    """
    import subprocess

    python = get_python_path(venv_path)
    if not Path(python).is_file():
        raise ValueError(f"No Python interpreter found in '{venv_path}'")
    try:
        out = subprocess.run(
            [python, "-c", "import sys;print('%d.%d' % sys.version_info[:2])"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ValueError(f"Python in '{venv_path}' is not runnable: {e}") from e
    if out.returncode != 0:
        raise ValueError(f"Python in '{venv_path}' is not runnable: {out.stderr.strip()[:300]}")
    return out.stdout.strip()


def get_venv_bin_dir(venv_path: str) -> str:
    """Cross-platform bin/Scripts directory."""
    if sys.platform == "win32":
        return str(Path(venv_path) / "Scripts")
    return str(Path(venv_path) / "bin")


def create_venv_cmd(venv_path: str, python_version: str | None = None) -> list[str]:
    """Build command to create a venv with uv.

    If python_version is provided, it is validated and normalized.
    """
    uv = get_uv_path()
    cmd = [uv, "venv", str(venv_path)]
    if python_version:
        normalized = validate_python_version(python_version)
        cmd += ["--python", normalized]
    return cmd


def pip_install_cmd(
    venv_path: str,
    *packages: str,
    index_url: str | None = None,
    extra_index_url: str | None = None,
) -> list[str]:
    """Build uv pip install command targeting a venv.

    Args:
        venv_path: Path to the virtual environment.
        packages: Package specifiers to install.
        index_url: Custom primary PyPI index URL (replaces default).
        extra_index_url: Additional index URL to search (e.g. private registry).
    """
    uv = get_uv_path()
    cmd = [uv, "pip", "install", "--python", get_python_path(venv_path)]
    if index_url:
        cmd += ["--index-url", index_url]
    if extra_index_url:
        cmd += ["--extra-index-url", extra_index_url]
    cmd += uv_insecure_host_args(index_url, extra_index_url)
    cmd += list(packages)
    return cmd


def pip_uninstall_cmd(venv_path: str, *packages: str) -> list[str]:
    """Build uv pip uninstall command targeting a venv."""
    uv = get_uv_path()
    return [uv, "pip", "uninstall", "--python", get_python_path(venv_path), *packages]


def pip_show_cmd(venv_path: str, package: str) -> list[str]:
    """Build uv pip show command targeting a venv."""
    uv = get_uv_path()
    return [uv, "pip", "show", "--python", get_python_path(venv_path), package]


def pip_list_cmd(venv_path: str) -> list[str]:
    """Build uv pip list command targeting a venv."""
    uv = get_uv_path()
    return [uv, "pip", "list", "--python", get_python_path(venv_path), "--format=json"]


def rfbrowser_init_cmd(venv_path: str, batteries: bool = False) -> list[str]:
    """Build command to run 'rfbrowser init' from a venv.

    The batteries variant brings its own Node.js, so it needs no 'init' (npm), but
    it ships no browser: 'rfbrowser install chromium' downloads one.
    """
    bin_dir = Path(get_venv_bin_dir(venv_path))
    if sys.platform == "win32":
        rfbrowser = str(bin_dir / "rfbrowser.exe")
    else:
        rfbrowser = str(bin_dir / "rfbrowser")
    return [rfbrowser, "install", "chromium"] if batteries else [rfbrowser, "init"]


def check_rfbrowser_initialized(venv_path: str) -> bool:
    """Check if rfbrowser init has been run successfully.

    Verifies that the Browser wrapper's node_modules directory exists,
    which is created by 'rfbrowser init'.
    """
    venv = Path(venv_path)
    # Unix: lib/python3.X/site-packages/Browser/wrapper/node_modules
    # Windows: Lib/site-packages/Browser/wrapper/node_modules
    if sys.platform == "win32":
        wrapper = venv / "Lib" / "site-packages" / "Browser" / "wrapper" / "node_modules"
        return wrapper.is_dir()
    # Unix — python version in path varies, use glob
    matches = list(venv.glob("lib/python*/site-packages/Browser/wrapper/node_modules"))
    return len(matches) > 0


def check_batteries_browser_installed(venv_path: str) -> bool:
    """True when the batteries variant's Playwright has downloaded a Chromium."""
    browsers = "site-packages/Browser/wrapper/node_modules/playwright-core/.local-browsers"
    venv = Path(venv_path)
    return any(any(venv.glob(f"{lib}/{browsers}/chromium*")) for lib in ("lib/python*", "Lib"))
