"""What broke RoboScope on Windows once; each case also holds on POSIX."""

import os
import stat
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.assistant.publish import _where
from src.environments import tasks, venv_utils
from src.environments.models import Environment, EnvironmentPackage
from src.explorer.service import build_tree
from src.fs import remove_tree
from src.repos.schemas import RepoCreate
from src.repos.service import export_branch


def test_remove_tree_removes_read_only_files(tmp_path):
    """Git's pack files are read-only: a deleted clone left its `.git` behind."""
    pack = tmp_path / "clone" / ".git" / "objects" / "x.pack"
    pack.parent.mkdir(parents=True)
    pack.write_bytes(b"x")
    pack.chmod(stat.S_IREAD)
    remove_tree(tmp_path / "clone")
    assert not (tmp_path / "clone").exists()


def test_remove_tree_of_nothing(tmp_path):
    remove_tree(tmp_path / "none", ignore_errors=True)
    with pytest.raises(FileNotFoundError):
        remove_tree(tmp_path / "none")


@pytest.mark.slow
def test_another_branch_is_exported(tmp_path):
    """GitPython refuses `kill_after_timeout` on Windows, so every branch run failed."""

    def git(cwd, *args):
        who = ["-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", *who, *args], cwd=cwd, check=True, capture_output=True)

    seed = tmp_path / "seed"
    seed.mkdir()
    git(seed, "init", "-q", "-b", "main")
    (seed / "a.robot").write_text("main")
    git(seed, "add", ".")
    git(seed, "commit", "-q", "-m", "one")
    git(tmp_path, "clone", "-q", str(seed), "clone")
    git(seed, "checkout", "-q", "-b", "fix")
    (seed / "a.robot").write_text("fix")
    git(seed, "commit", "-q", "-am", "two")

    export_branch(str(tmp_path / "clone"), "fix", tmp_path / "out")

    assert (tmp_path / "out" / "a.robot").read_text() == "fix"
    assert (tmp_path / "clone" / "a.robot").read_text() == "main"


def test_explorer_paths_use_forward_slashes(tmp_path):
    (tmp_path / "tests" / "sub").mkdir(parents=True)
    (tmp_path / "tests" / "sub" / "a.robot").write_text("*** Test Cases ***\nA\n    No Operation\n")
    leaf = build_tree(str(tmp_path)).children[0].children[0].children[0]
    assert leaf.path == "tests/sub/a.robot"


@pytest.mark.parametrize("url", [r"C:\repos\x.git", "C:/repos/x.git", "d:x/y.git"])
def test_a_windows_drive_is_no_git_host(url):
    assert _where(url) is None


def test_the_uv_a_bundle_ships_is_found(tmp_path, monkeypatch):
    module = tmp_path / "src" / "environments" / "venv_utils.py"
    (tmp_path / "uv-bin").mkdir()
    uv = tmp_path / "uv-bin" / "uv-windows.exe"
    uv.touch()
    monkeypatch.setattr(venv_utils, "__file__", str(module))
    monkeypatch.setattr(venv_utils.shutil, "which", lambda _name: None)
    monkeypatch.setattr(venv_utils.settings, "UV_PATH", "")
    assert venv_utils.get_uv_path() == str(uv)


@pytest.fixture
def browser_env(db_session, admin_user, tmp_path):
    env = Environment(
        name="e", venv_path=str(tmp_path / "venv"), python_version="3.12", created_by=admin_user.id
    )
    db_session.add(env)
    db_session.flush()
    pkg = EnvironmentPackage(
        environment_id=env.id,
        package_name="robotframework-browser-batteries",
        install_status="pending",
    )
    db_session.add(pkg)
    db_session.flush()
    with (
        patch("src.environments.tasks.get_sync_session") as session,
        patch("src.environments.tasks._broadcast_package_status"),
    ):
        session.return_value.__enter__ = MagicMock(return_value=db_session)
        session.return_value.__exit__ = MagicMock(return_value=False)
        yield env, pkg


def test_a_package_does_not_stay_installing_without_uv(browser_env, monkeypatch):
    env, pkg = browser_env
    monkeypatch.setattr("src.environments.tasks.is_managed_venv", lambda _p: True)
    monkeypatch.setattr(
        "src.environments.tasks.create_venv_cmd", MagicMock(side_effect=FileNotFoundError("no uv"))
    )
    assert tasks.install_package(env.id, pkg.package_name)["status"] == "error"
    assert pkg.install_status == "failed" and "no uv" in pkg.install_error


@pytest.mark.parametrize("returncode", [0, 1])
def test_batteries_download_chromium_and_stay_installed_without(browser_env, returncode):
    """The variant ships Node.js but no browser; offline, the library stays installed."""
    env, pkg = browser_env
    Path(env.venv_path).mkdir()

    def run(cmd, **_):
        failed = returncode if "chromium" in cmd else 0
        out = MagicMock(returncode=failed, stdout="Version: 1.0", stderr="offline")
        return out

    with patch("subprocess.run", side_effect=run) as ran:
        result = tasks.install_package(env.id, pkg.package_name)
    assert result["status"] == "success" and pkg.install_status == "installed"
    assert ran.call_args_list[-1].args[0][1:] == ["install", "chromium"]
    assert os.path.basename(ran.call_args_list[-1].args[0][0]).startswith("rfbrowser")


@pytest.mark.slow
def test_the_app_imports_without_git(tmp_path):
    """A PC without Git: the app starts, only cloning fails, with a reason."""
    backend = Path(__file__).resolve().parents[1]
    code = (
        "import src.main, git\n"
        "from src.repos.tasks import _reason\n"
        "try: git.Repo.clone_from('https://x.invalid/x.git', 'x')\n"
        "except Exception as e: print(_reason(e))"
    )
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PATH", "GIT_PYTHON_REFRESH")}
    # Keep Windows' own folders: Python needs them for its DLLs, and they hold no git.
    env["PATH"] = str(Path(os.environ.get("SYSTEMROOT", "/nonexistent")) / "System32")
    env["PYTHONPATH"] = str(backend)
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path, env=env, capture_output=True, text=True
    )
    assert "Git is not installed" in out.stdout, out.stderr[-2000:]


@pytest.mark.parametrize(
    "url", [r"C:\repos\shop.git", r"file://C:\repos\shop", "C:/repos/shop.git"]
)
def test_the_project_name_of_a_windows_path_is_its_last_part(url):
    assert RepoCreate(repo_type="git", git_url=url).name == "shop"


def test_a_release_bundle_installs_the_heal_library_from_its_wheel(tmp_path, monkeypatch):
    wheel = tmp_path / "wheels" / "robotframework_roboscopeheal-1.0-py3-none-any.whl"
    wheel.parent.mkdir()
    wheel.touch()
    monkeypatch.setattr(tasks, "__file__", str(tmp_path / "src" / "environments" / "tasks.py"))
    assert tasks._shipped_vendor_path("robotframework-roboscopeheal") == wheel
