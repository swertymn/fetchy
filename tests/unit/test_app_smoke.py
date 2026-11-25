"""Smoke tests for the application scaffold and primary navigation."""

from __future__ import annotations

from importlib.metadata import entry_points
from pathlib import Path
from typing import Any

import pytest
from textual.screen import Screen
from textual.widgets import Header, Static, Tab

from fetchy import __version__
from fetchy.app import FetchyApp
from fetchy.domain.models import AppSettings, DependencyReport, DependencyStatus
from fetchy.ui.screens import (
    AboutScreen,
    DashboardScreen,
    DownloadsScreen,
    HistoryScreen,
    SettingsScreen,
)
from fetchy.ui.widgets.empty_state import EmptyState
from fetchy.ui.widgets.navigation import Navigation

FAKE_REPORT = DependencyReport(
    yt_dlp=DependencyStatus(
        name="yt-dlp",
        available=True,
        path=Path("/usr/bin/yt-dlp"),
        version="2026.11.25",
    ),
    ffmpeg=DependencyStatus(
        name="ffmpeg",
        available=True,
        path=Path("/usr/bin/ffmpeg"),
        version="7.1.1",
    ),
)

SCREEN_KEYS: tuple[tuple[str, str, type[Screen[Any]]], ...] = (
    ("1", "dashboard", DashboardScreen),
    ("2", "downloads", DownloadsScreen),
    ("3", "history", HistoryScreen),
    ("4", "settings", SettingsScreen),
    ("5", "about", AboutScreen),
)


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))

    async def fake_detect(settings: AppSettings, *, timeout: float = 5.0) -> DependencyReport:
        return FAKE_REPORT

    monkeypatch.setattr("fetchy.app.detect_dependencies", fake_detect)


async def test_app_starts_on_dashboard() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.is_running
        assert app.theme == "fetchy"
        assert isinstance(app.screen, DashboardScreen)
        assert app.screen.query_one(Navigation).active == "dashboard"


async def test_header_is_static_and_does_not_expand() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        header = app.screen.query_one("#app-header")
        height = header.size.height

        await pilot.click("#app-header")
        await pilot.pause()

        assert header.size.height == height
        assert not app.screen.query(Header)


async def test_navigation_stays_in_sync_when_returning_to_cached_screen() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        navigation = app.screen.query_one(Navigation)
        navigation.focus()

        await pilot.press("right")
        await pilot.pause()
        assert isinstance(app.screen, DownloadsScreen)

        await pilot.press("1")
        await pilot.pause()
        assert isinstance(app.screen, DashboardScreen)
        assert app.screen.query_one(Navigation).active == "dashboard"


@pytest.mark.parametrize(("key", "nav_id", "screen_type"), SCREEN_KEYS)
async def test_number_keys_switch_screens(
    key: str, nav_id: str, screen_type: type[Screen[Any]]
) -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.press(key)
        await pilot.pause()

        assert isinstance(app.screen, screen_type)
        assert app.screen.query_one(Navigation).active == nav_id


async def test_navigation_tabs_follow_arrow_keys() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        navigation = app.screen.query_one(Navigation)
        navigation.focus()
        await pilot.press("right")
        await pilot.pause()

        assert isinstance(app.screen, DownloadsScreen)
        assert app.screen.query_one(Navigation).active == "downloads"


async def test_focused_active_tab_stays_readable() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        navigation = app.screen.query_one(Navigation)
        navigation.focus()
        await pilot.pause()

        tab = navigation.active_tab
        assert isinstance(tab, Tab)
        style = tab.rich_style
        assert style.color != style.bgcolor


async def test_placeholder_screens_show_empty_states() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        for key in ("1", "2", "3", "4"):
            await pilot.press(key)
            await pilot.pause()
            assert app.screen.query_one(EmptyState)


async def test_about_screen_shows_version() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.press("5")
        await pilot.pause()

        assert isinstance(app.screen, AboutScreen)
        version = app.screen.query_one("#about-version", Static)
        assert __version__ in str(version.render())


async def test_narrow_terminal_uses_compact_layout() -> None:
    app = FetchyApp()

    async with app.run_test(size=(60, 20)) as pilot:
        await pilot.pause()
        assert app.screen.has_class("narrow")
        assert not app.screen.has_class("too-small")


async def test_too_small_terminal_shows_message_instead_of_shell() -> None:
    app = FetchyApp()

    async with app.run_test(size=(40, 10)) as pilot:
        await pilot.pause()
        screen = app.screen
        assert screen.has_class("too-small")

        message = screen.query_one("#terminal-too-small", Static)
        assert message.styles.display == "block"


async def test_normal_terminal_hides_too_small_message() -> None:
    app = FetchyApp()

    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause()
        screen = app.screen
        assert not screen.has_class("too-small")

        message = screen.query_one("#terminal-too-small", Static)
        assert message.styles.display == "none"


async def test_dashboard_shows_dependency_status() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        summary = app.screen.query_one("#dependency-summary", Static)
        text = str(summary.render())
        assert "yt-dlp" in text
        assert "2026.11.25" in text
        assert "ffmpeg" in text
        assert "7.1.1" in text


async def test_about_shows_dependencies_and_locations() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.press("5")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        details = str(app.screen.query_one("#about-dependencies", Static).render())
        assert "yt-dlp" in details
        assert "2026.11.25" in details
        assert "ffmpeg" in details
        assert "7.1.1" in details

        config_path = str(app.screen.query_one("#about-config-path", Static).render())
        assert config_path == str(app.paths.config_file)


async def test_about_warns_about_broken_config(tmp_path: Path) -> None:
    config = tmp_path / "broken.toml"
    config.write_text("[general\n", encoding="utf-8")
    app = FetchyApp(config_path=config)

    async with app.run_test() as pilot:
        await pilot.press("5")
        await pilot.pause()

        warning = app.screen.query_one("#about-config-warning", Static)
        assert "TOML" in str(warning.render())


async def test_dependency_check_failure_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    async def failing_detect(settings: AppSettings, *, timeout: float = 5.0) -> DependencyReport:
        raise RuntimeError("boom")

    monkeypatch.setattr("fetchy.app.detect_dependencies", failing_detect)
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        summary = app.screen.query_one("#dependency-summary", Static)
        assert "not found" in str(summary.render())


def test_console_entry_point_is_registered() -> None:
    scripts = {entry.name: entry.value for entry in entry_points(group="console_scripts")}
    assert scripts.get("fetchy") == "fetchy.app:main"
