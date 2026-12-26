"""The recorder finds a browser although no distribution ships one."""

import asyncio

import pytest

from src.config import settings
from src.recording import browser

MISSING = "BrowserType.launch: Executable doesn't exist at C:\\x\\chrome.exe"
NO_CHANNEL = "BrowserType.launch: Chromium distribution 'chrome' is not found at C:\\x"


class Chromium:
    def __init__(self, works=None, error=None):
        self.works, self.error, self.calls = works, error, []

    def launch(self, **options):
        self.calls.append(options)
        if self.works is not None and self.works(options):
            return "browser"
        raise Exception(self.error or (NO_CHANNEL if "channel" in options else MISSING))


class AsyncChromium(Chromium):
    async def launch(self, **options):
        return super().launch(**options)


@pytest.fixture(params=["sync", "async"])
def run(request):
    if request.param == "sync":
        return lambda *a, **k: browser.launch_sync(Chromium(*a, **k), headless=False)
    return lambda *a, **k: asyncio.run(browser.launch_async(AsyncChromium(*a, **k), headless=False))


@pytest.fixture(autouse=True)
def venvs(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "VENVS_DIR", str(tmp_path))
    return tmp_path


def test_playwrights_own_chromium_comes_first():
    chromium = Chromium(works=lambda o: True)
    assert browser.launch_sync(chromium, headless=False) == "browser"
    assert chromium.calls == [{"headless": False}]


@pytest.mark.parametrize(
    "path",
    [
        ("Lib", "chrome-win64/chrome.exe"),
        ("lib/python3.12", "chrome-linux64/chrome"),
        ("lib/python3.12", "chrome-mac-arm64/Chrome.app/Contents/MacOS/Chrome"),
    ],
)
def test_then_the_chromium_of_a_test_environment(run, venvs, path):
    lib, program = path
    exe = venvs / "env" / lib / browser._IN_VENV.replace("*", "1260") / program
    exe.parent.mkdir(parents=True)
    exe.touch()
    assert run(works=lambda o: o.get("executable_path") == str(exe)) == "browser"


@pytest.mark.parametrize("channel", ["chrome", "msedge"])
def test_then_an_installed_browser(run, channel):
    assert run(works=lambda o: o.get("channel") == channel) == "browser"


def test_without_any_browser_the_message_says_what_to_do(run):
    with pytest.raises(RuntimeError, match="Set up an environment"):
        run()


def test_another_launch_error_is_not_hidden(run):
    with pytest.raises(Exception, match="cannot open display"):
        run(error="cannot open display")
