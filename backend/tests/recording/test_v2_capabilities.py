"""Story DEPLOY-1 — recorder capability probe.

Covers the heuristic in `_web_playwright_viable`: headless Linux → no,
Linux with DISPLAY → yes, explicit override beats heuristic either way.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from src.auth.models import User
from src.recording.router import _on_this_computer
from tests.conftest import auth_header

ENDPOINT = "/api/v1/recordings/sessions/capabilities"


class TestPlatformHeuristic:
    def test_linux_without_display_returns_false(
        self, client: TestClient, admin_user: User, monkeypatch
    ) -> None:
        monkeypatch.setattr("sys.platform", "linux")
        monkeypatch.delenv("DISPLAY", raising=False)
        monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
        monkeypatch.delenv("ROBOSCOPE_HEADED_BROWSER", raising=False)
        resp = client.get(ENDPOINT, headers=auth_header(admin_user))
        assert resp.status_code == 200
        assert resp.json()["web_playwright_viable"] is False

    def test_linux_with_display_returns_true(
        self, client: TestClient, admin_user: User, monkeypatch
    ) -> None:
        monkeypatch.setattr("sys.platform", "linux")
        monkeypatch.setenv("DISPLAY", ":0")
        monkeypatch.delenv("ROBOSCOPE_HEADED_BROWSER", raising=False)
        resp = client.get(ENDPOINT, headers=auth_header(admin_user))
        assert resp.status_code == 200
        assert resp.json()["web_playwright_viable"] is True

    def test_linux_with_wayland_display_returns_true(
        self, client: TestClient, admin_user: User, monkeypatch
    ) -> None:
        monkeypatch.setattr("sys.platform", "linux")
        monkeypatch.delenv("DISPLAY", raising=False)
        monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
        monkeypatch.delenv("ROBOSCOPE_HEADED_BROWSER", raising=False)
        resp = client.get(ENDPOINT, headers=auth_header(admin_user))
        assert resp.json()["web_playwright_viable"] is True

    def test_darwin_defaults_to_true(
        self, client: TestClient, admin_user: User, monkeypatch
    ) -> None:
        monkeypatch.setattr("sys.platform", "darwin")
        monkeypatch.delenv("ROBOSCOPE_HEADED_BROWSER", raising=False)
        resp = client.get(ENDPOINT, headers=auth_header(admin_user))
        assert resp.json()["web_playwright_viable"] is True


class TestExplicitOverride:
    def test_override_false_beats_local_display(
        self, client: TestClient, admin_user: User, monkeypatch
    ) -> None:
        monkeypatch.setattr("sys.platform", "darwin")
        monkeypatch.setenv("ROBOSCOPE_HEADED_BROWSER", "false")
        resp = client.get(ENDPOINT, headers=auth_header(admin_user))
        assert resp.json()["web_playwright_viable"] is False

    def test_override_true_beats_headless_linux(
        self, client: TestClient, admin_user: User, monkeypatch
    ) -> None:
        monkeypatch.setattr("sys.platform", "linux")
        monkeypatch.delenv("DISPLAY", raising=False)
        monkeypatch.setenv("ROBOSCOPE_HEADED_BROWSER", "true")
        resp = client.get(ENDPOINT, headers=auth_header(admin_user))
        assert resp.json()["web_playwright_viable"] is True


class TestDesktopTransports:
    def test_desktop_windows_only_on_windows(
        self, client: TestClient, admin_user: User, monkeypatch
    ) -> None:
        monkeypatch.setattr("sys.platform", "darwin")
        resp = client.get(ENDPOINT, headers=auth_header(admin_user))
        body = resp.json()
        assert body["desktop_windows_viable"] is False
        assert body["desktop_macos_viable"] is False

        monkeypatch.setattr("sys.platform", "win32")
        monkeypatch.setattr("src.recording.router._on_this_computer", lambda _r: True)
        monkeypatch.setattr("importlib.util.find_spec", lambda _n: object())
        resp = client.get(ENDPOINT, headers=auth_header(admin_user))
        body = resp.json()
        assert body["desktop_windows_viable"] is True
        # DM.1 NO-GO lock — macOS stays false regardless of host platform.
        assert body["desktop_macos_viable"] is False

    @pytest.mark.parametrize(
        "host,headers,here",
        [
            ("127.0.0.1", {}, True),
            ("::1", {}, True),
            ("192.168.1.20", {}, False),
            ("127.0.0.1", {"x-forwarded-for": "192.168.1.20"}, False),
        ],
    )
    def test_only_the_person_at_this_computer_records_it(self, host, headers, here) -> None:
        """The recording sees every key pressed on the server's desktop."""
        request = SimpleNamespace(client=SimpleNamespace(host=host), headers=headers)
        assert _on_this_computer(request) is here  # type: ignore[arg-type]


class TestAuth:
    def test_requires_authentication(self, client: TestClient) -> None:
        resp = client.get(ENDPOINT)
        assert resp.status_code == 401
