"""Smoke tests for the application scaffold and primary navigation."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from datetime import date
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any

import pytest
from textual.screen import Screen
from textual.widgets import (
    Button,
    Checkbox,
    Header,
    Input,
    RadioButton,
    RichLog,
    Select,
    SelectionList,
    Static,
    Tab,
    Tabs,
)

from fetchy import __version__
from fetchy.app import FetchyApp
from fetchy.config.defaults import default_settings
from fetchy.config.manager import load_settings, save_settings
from fetchy.core.downloader import DownloadResult, ProgressCallback
from fetchy.core.ffmpeg_runner import FFmpegResult
from fetchy.domain.enums import (
    AudioFormat,
    ContentKind,
    MediaMode,
    TaskState,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.errors import ClipboardError, DownloadError, InspectionError
from fetchy.domain.models import (
    AppSettings,
    DependencyReport,
    DependencyStatus,
    DownloadOptions,
    DownloadProgress,
    DownloadTask,
    FFmpegOptions,
    MediaFormat,
    MediaInfo,
    MediaLanguage,
    MediaProgress,
    PlaylistEntry,
    PlaylistInfo,
)
from fetchy.services.thumbnail_preview import PLACEHOLDER_CHAR, PNG_SIGNATURE
from fetchy.services.updater import UpdateCheck, UpdateResult
from fetchy.ui.screens import (
    AboutScreen,
    DashboardScreen,
    DebugScreen,
    DownloadsScreen,
    FFmpegScreen,
    HistoryScreen,
    SettingsScreen,
)
from fetchy.ui.screens.confirm import ConfirmScreen
from fetchy.ui.screens.file_picker import FilePickerScreen
from fetchy.ui.screens.help import HelpScreen
from fetchy.ui.widgets.download_setup import DownloadSetup
from fetchy.ui.widgets.empty_state import EmptyState
from fetchy.ui.widgets.filename_builder import FilenameBuilder
from fetchy.ui.widgets.navigation import Navigation
from fetchy.ui.widgets.playlist_selection import PlaylistSelection
from fetchy.ui.widgets.thumbnail_preview import KittyThumbnailPreview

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

FAKE_MEDIA = MediaInfo(
    url="https://www.youtube.com/watch?v=abc123",
    content_kind=ContentKind.VIDEO,
    webpage_url="https://www.youtube.com/watch?v=abc123",
    title="A test video",
    uploader="Test Channel",
    duration_seconds=212,
    upload_date=date(2024, 1, 2),
    thumbnail_url="https://example.com/thumb.jpg",
)

FAKE_MEDIA_WITH_FORMATS = replace(
    FAKE_MEDIA,
    formats=(
        MediaFormat(
            id="137",
            ext="mp4",
            height=1080,
            fps=30,
            vcodec="avc1.640028",
            acodec="none",
            filesize=50_000_000,
        ),
        MediaFormat(
            id="299",
            ext="webm",
            height=1080,
            fps=60,
            vcodec="vp9",
            acodec="none",
            filesize=60_000_000,
        ),
        MediaFormat(
            id="298",
            ext="webm",
            height=720,
            fps=60,
            vcodec="vp9",
            acodec="none",
            filesize=25_000_000,
        ),
        MediaFormat(
            id="135",
            ext="mp4",
            height=480,
            fps=30,
            vcodec="avc1.4d401f",
            acodec="none",
            filesize=10_000_000,
        ),
        MediaFormat(
            id="140",
            ext="m4a",
            vcodec="none",
            acodec="mp4a.40.2",
            language="en",
            filesize=3_000_000,
        ),
        MediaFormat(
            id="251",
            ext="webm",
            vcodec="none",
            acodec="opus",
            language="de",
        ),
    ),
    audio_languages=(
        MediaLanguage(code="en", name="English"),
        MediaLanguage(code="de", name="German"),
    ),
    subtitle_languages=(
        MediaLanguage(code="en", name="English"),
        MediaLanguage(code="de", name="German"),
        MediaLanguage(code="en", name="English", automatic=True),
    ),
)

FAKE_PLAYLIST = MediaInfo(
    url="https://www.youtube.com/playlist?list=PL123",
    content_kind=ContentKind.PLAYLIST,
    webpage_url="https://www.youtube.com/playlist?list=PL123",
    title="A test playlist",
    uploader="Test Channel",
    playlist=PlaylistInfo(
        id="PL123",
        title="A test playlist",
        entry_count=2,
        entries=(
            PlaylistEntry(
                url="https://www.youtube.com/watch?v=one",
                title="First entry",
                id="one",
            ),
            PlaylistEntry(
                url="https://www.youtube.com/watch?v=two",
                title="Second entry",
                id="two",
            ),
        ),
    ),
)

FAKE_OPTIONS = DownloadOptions(
    mode=MediaMode.VIDEO,
    destination=Path("/tmp/fetchy-tests"),
    filename_template="%(title)s.%(ext)s",
    video_quality=VideoQuality.LOWEST,
    video_container=VideoContainer.AUTO,
    audio_format=AudioFormat.BEST,
    embed_metadata=False,
    embed_thumbnail=False,
    download_subtitles=False,
)


def _fake_task(
    *,
    task_id: str = "task-1",
    state: TaskState,
    progress: DownloadProgress | None = None,
    output_path: Path | None = None,
    error_summary: str | None = None,
    error_suggestion: str | None = None,
) -> DownloadTask:
    return DownloadTask(
        id=task_id,
        url="https://www.youtube.com/watch?v=abc",
        title="Test download",
        mode=MediaMode.VIDEO,
        options=FAKE_OPTIONS,
        state=state,
        progress=progress,
        output_path=output_path,
        error_summary=error_summary,
        error_suggestion=error_suggestion,
    )


SCREEN_KEYS: tuple[tuple[str, str, type[Screen[Any]]], ...] = (
    ("1", "dashboard", DashboardScreen),
    ("2", "downloads", DownloadsScreen),
    ("3", "history", HistoryScreen),
    ("4", "settings", SettingsScreen),
    ("5", "about", AboutScreen),
    ("6", "debug", DebugScreen),
    ("7", "ffmpeg", FFmpegScreen),
)


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    monkeypatch.setenv("LC_ALL", "en_US.UTF-8")

    async def fake_detect(settings: AppSettings, *, timeout: float = 5.0) -> DependencyReport:
        return FAKE_REPORT

    async def fake_check(
        *,
        yt_dlp_available: bool = True,
        fetchy_fetcher: object = None,
        yt_dlp_fetcher: object = None,
        timeout: float = 10.0,
    ) -> UpdateCheck:
        return UpdateCheck(
            fetchy_latest=__version__,
            yt_dlp_latest=FAKE_REPORT.yt_dlp.version if yt_dlp_available else None,
        )

    monkeypatch.setattr("fetchy.app.detect_dependencies", fake_detect)
    monkeypatch.setattr("fetchy.app.check_latest_versions", fake_check)


async def test_app_starts_on_dashboard() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.is_running
        assert app.theme == "fetchy"
        assert isinstance(app.screen, DashboardScreen)
        assert app.screen.query_one(Navigation).active == "dashboard"
        assert app.task_manager.max_concurrent == app.settings.max_concurrent_downloads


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


async def test_question_mark_opens_keyboard_help() -> None:
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        await pilot.press("question_mark")
        await pilot.pause()

        assert isinstance(app.screen, HelpScreen)
        body = str(app.screen.query_one("#help-body", Static).render())
        assert "Keyboard shortcuts" not in body
        assert "Downloads" in body

        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, DashboardScreen)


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


async def test_active_tab_is_highlighted_without_navigation_focus() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        navigation = app.screen.query_one(Navigation)
        navigation.focus()
        await pilot.pause()
        focused_tab = navigation.active_tab
        assert isinstance(focused_tab, Tab)
        focused_background = focused_tab.rich_style.bgcolor

        app.set_focus(None)
        await pilot.pause()
        tab = navigation.active_tab
        assert isinstance(tab, Tab)
        background = tab.rich_style.bgcolor
        assert background is not None
        assert background == focused_background
        assert background.get_truecolor().hex == app.current_theme.primary


async def test_secondary_placeholder_screens_show_empty_states() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        for key in ("2", "3"):
            await pilot.press(key)
            await pilot.pause()
            assert app.screen.query_one(EmptyState)


async def test_dashboard_shows_update_status_at_startup() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        notice = str(app.screen.query_one("#update-notice", Static).render())
        assert f"yt-dlp is up to date ({FAKE_REPORT.yt_dlp.version})" in notice
        assert f"Fetchy is up to date ({__version__})" in notice


async def test_startup_updates_newer_ytdlp_automatically(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    updated_report = DependencyReport(
        yt_dlp=DependencyStatus(
            name="yt-dlp",
            available=True,
            path=Path("/usr/bin/yt-dlp"),
            version="2026.12.12",
        ),
        ffmpeg=FAKE_REPORT.ffmpeg,
    )
    calls: list[str] = []

    async def fake_check(
        *,
        yt_dlp_available: bool = True,
        fetchy_fetcher: object = None,
        yt_dlp_fetcher: object = None,
        timeout: float = 10.0,
    ) -> UpdateCheck:
        return UpdateCheck(
            fetchy_latest=__version__,
            yt_dlp_latest="2026.12.12",
        )

    async def fake_update(executable: str, **_: object) -> UpdateResult:
        calls.append(executable)
        return UpdateResult(0, "yt-dlp was updated with pipx.", "ok")

    async def fake_detect(settings: AppSettings, *, timeout: float = 5.0) -> DependencyReport:
        return updated_report if calls else FAKE_REPORT

    monkeypatch.setattr("fetchy.app.check_latest_versions", fake_check)
    monkeypatch.setattr("fetchy.app.update_ytdlp", fake_update)
    monkeypatch.setattr("fetchy.app.detect_dependencies", fake_detect)
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert calls == ["/usr/bin/yt-dlp"]
        notice = str(app.screen.query_one("#update-notice", Static).render())
        assert "yt-dlp updated: 2026.11.25 → 2026.12.12." in notice
        summary = str(app.screen.query_one("#dependency-summary", Static).render())
        assert "2026.12.12" in summary


async def test_about_shows_and_updates_available_fetchy_release(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_check(
        *,
        yt_dlp_available: bool = True,
        fetchy_fetcher: object = None,
        yt_dlp_fetcher: object = None,
        timeout: float = 10.0,
    ) -> UpdateCheck:
        return UpdateCheck(
            fetchy_latest="9.9.9",
            yt_dlp_latest=FAKE_REPORT.yt_dlp.version,
        )

    updated_versions: list[str | None] = []

    async def fake_update(*, version: str | None = None, **_: object) -> UpdateResult:
        updated_versions.append(version)
        return UpdateResult(
            0,
            f"Fetchy {version} was installed. Restart Fetchy to use the new version.",
            "ok",
        )

    monkeypatch.setattr("fetchy.app.check_latest_versions", fake_check)
    monkeypatch.setattr("fetchy.ui.screens.about.update_fetchy", fake_update)
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()
        notice = str(app.screen.query_one("#update-notice", Static).render())
        assert "Fetchy update available" in notice
        assert "9.9.9" in notice

        await pilot.press("5")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert isinstance(app.screen, AboutScreen)
        button = app.screen.query_one("#update-fetchy-button", Button)
        assert not button.disabled
        status = str(app.screen.query_one("#fetchy-update-status", Static).render())
        assert "9.9.9" in status

        button.focus()
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.click("#confirm-yes")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert updated_versions == ["9.9.9"]
        status = str(app.screen.query_one("#fetchy-update-status", Static).render())
        assert "9.9.9" in status
        assert "Restart Fetchy" in status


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
        author = app.screen.query_one("#about-author", Static)
        assert str(author.render()) == "swertykk"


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


async def test_dashboard_has_url_input_and_inspect_button() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        assert app.screen.query_one("#url-input", Input)
        assert app.screen.query_one("#inspect-button", Button)
        await pilot.pause()


async def test_empty_url_shows_a_validation_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def unexpected_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        raise AssertionError("inspection must not run for an empty URL")

    monkeypatch.setattr("fetchy.app.inspect_url", unexpected_inspection)
    app = FetchyApp()

    async with app.run_test() as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()

        status = app.screen.query_one("#inspect-status", Static)
        assert "Enter a URL" in str(status.render())


async def test_invalid_url_shows_a_validation_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def unexpected_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        raise AssertionError("inspection must not run for an invalid URL")

    monkeypatch.setattr("fetchy.app.inspect_url", unexpected_inspection)
    app = FetchyApp()

    async with app.run_test() as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = "ftp://example.com/video"
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()

        status = app.screen.query_one("#inspect-status", Static)
        assert "http" in str(status.render()).lower()


async def test_successful_inspection_opens_media_summary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        assert url == FAKE_MEDIA.url
        assert executable == "/usr/bin/yt-dlp"
        return FAKE_MEDIA

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp()

    async with app.run_test() as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert isinstance(app.screen, DashboardScreen)
        summary = app.screen.query_one("#summary-view")
        assert summary.display
        assert not app.screen.query_one("#inspect-view").display

        title = app.screen.query_one("#media-title", Static)
        assert str(title.render()) == "A test video"
        assert not app.screen.query("#specific-format")
        assert not app.screen.query("#specific-audio-format")
        assert not app.screen.query_one("#audio-language-row").display
        assert app.screen.query_one("#subtitles-select", Select).disabled
        assert "No subtitles" in str(
            app.screen.query_one("#subtitle-availability", Static).render()
        )
        assert str(app.screen.query_one("#media-formats", Static).render()) == (
            "No format details reported"
        )
        quality_select = app.screen.query_one("#video-quality", Select)
        assert [str(label) for label, _ in quality_select._options] == [
            "Best available",
            "Lowest available",
        ]

        await pilot.press("escape")
        await pilot.pause()
        assert not summary.display
        assert app.screen.query_one("#inspect-view").display
        status = app.screen.query_one("#inspect-status", Static)
        assert "Tab to the URL field" in str(status.render())


async def test_media_summary_renders_kitty_thumbnail_when_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    png = PNG_SIGNATURE + b"\x00" * 32

    async def fake_fetch(
        url: str,
        *,
        ffmpeg_executable: str | None,
        **_: object,
    ) -> bytes:
        assert url == FAKE_MEDIA.thumbnail_url
        return png

    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA

    writes: list[str] = []
    monkeypatch.setattr(KittyThumbnailPreview, "_can_render", lambda self: True)
    monkeypatch.setattr(
        "fetchy.ui.widgets.thumbnail_preview.fetch_thumbnail_png",
        fake_fetch,
    )
    monkeypatch.setattr(
        KittyThumbnailPreview,
        "_write_terminal",
        lambda self, data: writes.append(data),
    )
    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        preview = app.screen.query_one(KittyThumbnailPreview)
        assert preview.display
        rendered = str(preview.render())
        assert PLACEHOLDER_CHAR in rendered
        assert any("U=1" in write and "a=T" in write for write in writes)
        assert any("a=d,d=I,i=16" in write for write in writes)

        inspect_view = app.screen.query_one("#inspect-view")
        await pilot.press("escape")
        await pilot.pause()
        assert inspect_view.display


async def test_format_analysis_and_audio_language_are_shown_when_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA_WITH_FORMATS

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp()

    async with app.run_test(size=(100, 50)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA_WITH_FORMATS.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert str(app.screen.query_one("#media-formats", Static).render()) == (
            "6 formats (4 video, 2 audio)"
        )
        quality_select = app.screen.query_one("#video-quality", Select)
        quality_labels = [str(label) for label, _ in quality_select._options]
        assert quality_labels == [
            "Best available",
            "1080p60",
            "720p60",
            "480p",
            "Lowest available",
        ]
        assert not any("2160" in label for label in quality_labels)

        quality_select.value = "format:299"
        language_select = app.screen.query_one("#audio-language", Select)
        assert app.screen.query_one("#audio-language-row").display
        assert [str(label) for label, _ in language_select._options] == [
            "Automatic",
            "English (en)",
            "German (de)",
        ]
        language_select.value = "de"
        assert language_select.value == "de"
        subtitles_select = app.screen.query_one("#subtitles-select", Select)
        assert [str(label) for label, _ in subtitles_select._options] == [
            "Off",
            "English (en)",
            "English (en, auto)",
            "German (de)",
        ]
        subtitles_select.value = "auto:en"

        setup = app.screen.query_one(DownloadSetup)
        options = setup.build_options()
        assert options.format_id == "299"
        assert options.format_has_audio is False
        assert options.video_quality.value == "1080p"
        assert options.audio_language == "de"
        assert options.download_auto_subtitles is True
        assert options.download_subtitles is False
        assert options.subtitle_languages == "en"

        await pilot.click("#mode-audio")
        await pilot.pause()
        options = setup.build_options()
        assert options.format_id is None
        assert options.audio_language == "de"
        assert options.download_auto_subtitles is True

        # Regression: the audio-language row used to expand to 1fr and push the
        # Start download button below the viewport.
        start = app.screen.query_one("#start-button", Button)
        content = app.screen.query_one("#content")
        assert start.display
        assert start.region.bottom <= content.region.bottom


async def test_download_form_uses_current_settings_as_editable_defaults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA_WITH_FORMATS

    config = tmp_path / "config.toml"
    save_settings(
        config,
        replace(
            default_settings(),
            filename_template="from-settings.%(ext)s",
            video_quality="720p",
            download_subtitles=True,
            subtitle_language="de,en",
        ),
    )
    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp(config_path=config)

    async with app.run_test(size=(100, 50)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA_WITH_FORMATS.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        filename_input = app.screen.query_one("#filename-input", Input)
        assert filename_input.value == "from-settings.%(ext)s"
        filename_input.value = "custom-for-this-download.%(ext)s"
        assert filename_input.value == "custom-for-this-download.%(ext)s"
        quality_select = app.screen.query_one("#video-quality", Select)
        assert quality_select.value == "format:298"
        assert app.screen.query_one("#subtitles-select", Select).value == "manual:de"


async def test_dashboard_summary_survives_tab_switch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp()

    async with app.run_test() as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert app.screen.query_one("#summary-view").display

        await pilot.press("2")
        await pilot.pause()
        assert isinstance(app.screen, DownloadsScreen)
        await pilot.press("1")
        await pilot.pause()

        assert isinstance(app.screen, DashboardScreen)
        assert app.screen.query_one("#summary-view").display
        title = app.screen.query_one("#media-title", Static)
        assert str(title.render()) == "A test video"
        assert app.screen.query_one("#url-input", Input).value == FAKE_MEDIA.url


async def test_playlist_summary_is_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_PLAYLIST

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp()

    async with app.run_test(size=(100, 50)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_PLAYLIST.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert isinstance(app.screen, DashboardScreen)
        assert app.screen.query_one("#summary-view").display
        selection = app.screen.query_one(PlaylistSelection)
        assert selection.display
        start = app.screen.query_one("#start-playlist-button", Button)
        assert start.disabled
        assert app.screen.query_one("#playlist-selected-count", Static)

        selection_list = app.screen.query_one("#playlist-list", SelectionList)
        assert selection_list.option_count == 2
        assert selection_list.size.height >= 5
        await pilot.click("#playlist-list", offset=(2, 1))
        await pilot.pause()
        assert selection_list.selected == [0]
        assert start.disabled is False
        assert "1" in str(app.screen.query_one("#playlist-selected-count", Static).render())


async def test_playlist_download_queues_selected_entries(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_PLAYLIST

    async def fake_download(
        url: str,
        options: DownloadOptions,
        executable: str,
        *,
        progress_callback: ProgressCallback | None = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> DownloadResult:
        return DownloadResult(0, tmp_path / "media" / "item.mp4", "")

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    monkeypatch.setattr("fetchy.app.download_media", fake_download)
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_PLAYLIST.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        app.screen.query_one("#destination-input", Input).value = str(tmp_path / "media")
        select_all = app.screen.query_one("#playlist-select-all", Button)
        select_all.focus()
        await pilot.press("enter")
        await pilot.pause()
        start = app.screen.query_one("#start-playlist-button", Button)
        assert start.disabled is False

        start.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.task_manager.wait_for_idle()
        await pilot.pause()

        assert isinstance(app.screen, DownloadsScreen)
        tasks = app.tasks_snapshot
        assert len(tasks) == 2
        assert {task.url for task in tasks} == {
            "https://www.youtube.com/watch?v=one",
            "https://www.youtube.com/watch?v=two",
        }
        assert all(task.state is TaskState.COMPLETED for task in tasks)


def test_playlist_download_requires_selected_entries(tmp_path: Path) -> None:
    app = FetchyApp()
    options = replace(FAKE_OPTIONS, destination=tmp_path / "media")

    with pytest.raises(DownloadError):
        app.start_playlist_download(FAKE_PLAYLIST, options, entries=())


async def test_inspection_error_is_shown_inline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def failing_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        raise InspectionError(
            "This video is private.",
            suggestion="Try a public video.",
        )

    monkeypatch.setattr("fetchy.app.inspect_url", failing_inspection)
    app = FetchyApp()

    async with app.run_test() as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = "https://www.youtube.com/watch?v=private"
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert isinstance(app.screen, DashboardScreen)
        status = app.screen.query_one("#inspect-status", Static)
        text = str(status.render())
        assert "private" in text.lower()
        assert "Try a public video" in text
        assert status.has_class("inspect-error")


async def test_paste_button_inspects_immediately(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pasted_url = "https://www.youtube.com/watch?v=pasted"

    async def fake_clipboard() -> str:
        return pasted_url

    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        assert url == pasted_url
        return FAKE_MEDIA

    monkeypatch.setattr("fetchy.ui.screens.dashboard.read_clipboard_text", fake_clipboard)
    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.click("#paste-button")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert app.screen.query_one("#url-input", Input).value == pasted_url
        assert app.screen.query_one("#summary-view").display
        title = app.screen.query_one("#media-title", Static)
        assert str(title.render()) == "A test video"


async def test_pasted_text_that_is_not_a_url_shows_an_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_clipboard() -> str:
        return "not a URL"

    async def unexpected_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        raise AssertionError("inspection must not run for pasted non-URL text")

    monkeypatch.setattr("fetchy.ui.screens.dashboard.read_clipboard_text", fake_clipboard)
    monkeypatch.setattr("fetchy.app.inspect_url", unexpected_inspection)
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.click("#paste-button")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert not app.screen.query_one("#summary-view").display
        status = app.screen.query_one("#inspect-status", Static)
        assert status.has_class("inspect-error")
        assert "URL" in str(status.render())


async def test_clipboard_error_is_shown_inline(monkeypatch: pytest.MonkeyPatch) -> None:
    async def failing_clipboard() -> str:
        raise ClipboardError(
            "No clipboard tool is available.",
            suggestion="Use Ctrl+Shift+V to paste.",
        )

    monkeypatch.setattr("fetchy.ui.screens.dashboard.read_clipboard_text", failing_clipboard)
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.click("#paste-button")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        status = app.screen.query_one("#inspect-status", Static)
        text = str(status.render())
        assert "clipboard tool" in text.lower()
        assert status.has_class("inspect-error")


async def test_loading_state_is_visible(monkeypatch: pytest.MonkeyPatch) -> None:
    release = asyncio.Event()

    async def slow_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        await release.wait()
        return FAKE_MEDIA

    monkeypatch.setattr("fetchy.app.inspect_url", slow_inspection)
    app = FetchyApp()

    async with app.run_test() as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()

        status = app.screen.query_one("#inspect-status", Static)
        assert "Inspecting" in str(status.render())
        assert input_widget.disabled

        release.set()
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert isinstance(app.screen, DashboardScreen)
        assert app.screen.query_one("#summary-view").display


async def test_download_setup_switches_between_video_and_audio(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert app.screen.query_one("#video-options").display
        assert not app.screen.query_one("#audio-options").display

        await pilot.click("#mode-audio")
        await pilot.pause()

        assert not app.screen.query_one("#video-options").display
        assert app.screen.query_one("#audio-options").display
        assert app.screen.query_one("#mode-audio", RadioButton).value


async def test_start_video_download_shows_progress_on_downloads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    captured: list[tuple[str, DownloadOptions]] = []

    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA

    async def fake_download(
        url: str,
        options: DownloadOptions,
        executable: str,
        *,
        progress_callback: ProgressCallback | None = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> DownloadResult:
        captured.append((url, options))
        callback = progress_callback
        if callback is not None:
            callback(
                DownloadProgress(
                    status="downloading",
                    downloaded_bytes=512,
                    total_bytes=1024,
                    speed_bytes_per_second=2048.0,
                    eta_seconds=3,
                )
            )
            callback(
                DownloadProgress(
                    status="finished",
                    downloaded_bytes=1024,
                    total_bytes=1024,
                )
            )
        return DownloadResult(
            returncode=0,
            output_path=tmp_path / "media" / "result.mp4",
            stderr="",
        )

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    monkeypatch.setattr("fetchy.app.download_media", fake_download)
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        app.screen.query_one("#destination-input", Input).value = str(tmp_path / "media")
        start = app.screen.query_one("#start-button", Button)
        start.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.task_manager.wait_for_idle()
        await pilot.pause()

        assert isinstance(app.screen, DownloadsScreen)
        tasks = app.tasks_snapshot
        assert len(tasks) == 1
        task = tasks[0]
        assert task.state is TaskState.COMPLETED
        assert task.output_path == tmp_path / "media" / "result.mp4"
        assert captured

        bar = app.screen.query_one("#task-bar", Static)
        assert "100.0%" in str(bar.render())
        path = app.screen.query_one("#task-result", Static)
        assert "result.mp4" in str(path.render())

        stored = await asyncio.to_thread(app.history_repository.list_tasks)
        assert [record.id for record in stored] == [task.id]


async def test_audio_mode_passes_audio_options(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    captured: list[DownloadOptions] = []

    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA

    async def fake_download(
        url: str,
        options: DownloadOptions,
        executable: str,
        *,
        progress_callback: ProgressCallback | None = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> DownloadResult:
        captured.append(options)
        return DownloadResult(
            returncode=0,
            output_path=tmp_path / "media" / "result.m4a",
            stderr="",
        )

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    monkeypatch.setattr("fetchy.app.download_media", fake_download)
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        await pilot.click("#mode-audio")
        await pilot.pause()
        app.screen.query_one("#destination-input", Input).value = str(tmp_path / "media")
        start = app.screen.query_one("#start-button", Button)
        start.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.task_manager.wait_for_idle()
        await pilot.pause()

        assert app.tasks_snapshot
        assert app.tasks_snapshot[0].mode is MediaMode.AUDIO
        assert captured
        assert captured[0].mode is MediaMode.AUDIO


async def test_missing_ffmpeg_fails_without_starting_download(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    called = False

    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA

    async def fake_download(
        url: str,
        options: DownloadOptions,
        executable: str,
        *,
        progress_callback: ProgressCallback | None = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> DownloadResult:
        nonlocal called
        called = True
        return DownloadResult(0, None, "")

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    monkeypatch.setattr("fetchy.app.download_media", fake_download)
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        app.dependency_report = replace(
            FAKE_REPORT,
            ffmpeg=DependencyStatus(
                name="ffmpeg",
                available=False,
                detail="Install ffmpeg.",
            ),
        )
        app.screen.query_one("#destination-input", Input).value = str(tmp_path / "media")
        start = app.screen.query_one("#start-button", Button)
        start.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.task_manager.wait_for_idle()
        await pilot.pause()

        assert isinstance(app.screen, DownloadsScreen)
        assert app.tasks_snapshot
        assert app.tasks_snapshot[0].state is TaskState.FAILED
        assert not called
        error = app.screen.query_one("#task-error", Static)
        assert "ffmpeg" in str(error.render()).lower()
        stored = await asyncio.to_thread(app.history_repository.list_tasks)
        assert len(stored) == 1
        assert stored[0].state is TaskState.FAILED


async def test_downloads_screen_renders_task_updates() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.press("2")
        await pilot.pause()
        assert app.screen.query_one("#tasks-empty").display

        app.tasks_snapshot = (
            _fake_task(
                state=TaskState.DOWNLOADING,
                progress=DownloadProgress(
                    downloaded_bytes=512,
                    total_bytes=1024,
                    speed_bytes_per_second=2048.0,
                    eta_seconds=3,
                ),
            ),
        )
        await pilot.pause()

        assert not app.screen.query_one("#tasks-empty").display
        bar = app.screen.query_one("#task-bar", Static)
        assert "50.0%" in str(bar.render())
        stats = app.screen.query_one("#task-stats", Static)
        assert "Speed" in str(stats.render())
        note = app.screen.query_one("#task-note", Static)
        assert "Quitting Fetchy" in str(note.render())

        app.tasks_snapshot = (
            _fake_task(
                state=TaskState.COMPLETED,
                progress=DownloadProgress(
                    downloaded_bytes=1024,
                    total_bytes=1024,
                ),
                output_path=Path("/tmp/media/video.mp4"),
            ),
        )
        await pilot.pause()

        result = app.screen.query_one("#task-result", Static)
        assert "/tmp/media/video.mp4" in str(result.render())

        app.tasks_snapshot = (
            _fake_task(
                state=TaskState.FAILED,
                error_summary="The download failed.",
                error_suggestion="Try again.",
            ),
        )
        await pilot.pause()

        error = app.screen.query_one("#task-error", Static)
        assert "The download failed." in str(error.render())
        retry = app.screen.query_one("#retry-button", Button)
        assert not retry.disabled
        cancel = app.screen.query_one("#cancel-button", Button)
        assert cancel.disabled
        delete = app.screen.query_one("#delete-button", Button)
        assert not delete.disabled


async def test_invalid_destination_is_shown_in_download_setup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        app.screen.query_one("#destination-input", Input).value = "relative/path"
        start = app.screen.query_one("#start-button", Button)
        start.focus()
        await pilot.press("enter")
        await pilot.pause()

        status = app.screen.query_one("#download-setup-status", Static)
        assert "absolute path" in str(status.render()).lower()
        assert isinstance(app.screen, DashboardScreen)


async def test_debug_screen_shows_ytdlp_and_ffmpeg_logs() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        app.debug_log.yt_dlp.info("visible yt-dlp line")
        app.debug_log.ffmpeg.warning("visible ffmpeg line")

        await pilot.press("6")
        await pilot.pause()

        assert isinstance(app.screen, DebugScreen)
        app.screen.refresh_logs()
        rich_log = app.screen.query_one("#debug-log", RichLog)
        rendered = "\n".join(line.text for line in rich_log.lines)
        assert "visible yt-dlp line" in rendered
        assert "visible ffmpeg line" in rendered

        path = app.screen.query_one("#debug-path", Static)
        assert str(app.paths.log_file) in str(path.render())


async def test_cancel_running_download_from_downloads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    started = asyncio.Event()

    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA

    async def fake_download(
        url: str,
        options: DownloadOptions,
        executable: str,
        *,
        progress_callback: ProgressCallback | None = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> DownloadResult:
        started.set()
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    monkeypatch.setattr("fetchy.app.download_media", fake_download)
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        app.screen.query_one("#destination-input", Input).value = str(tmp_path / "media")
        start = app.screen.query_one("#start-button", Button)
        start.focus()
        await pilot.press("enter")
        await asyncio.wait_for(started.wait(), timeout=3)
        await pilot.pause()

        assert isinstance(app.screen, DownloadsScreen)
        assert app.tasks_snapshot[0].state is TaskState.DOWNLOADING

        await pilot.click("#cancel-button")
        await app.task_manager.wait_for_idle()
        await pilot.pause()

        task_id = app.tasks_snapshot[0].id
        cancelled = app.task_manager.get(task_id)
        assert cancelled is not None
        assert cancelled.state is TaskState.CANCELLED
        meta = app.screen.query_one("#task-meta", Static)
        assert "Cancelled" in str(meta.render())
        stored = await asyncio.to_thread(app.history_repository.list_tasks)
        assert [record.id for record in stored] == [task_id]

        delete = app.screen.query_one("#delete-button", Button)
        assert not delete.disabled
        await pilot.click("#delete-button")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert app.tasks_snapshot == ()
        assert app.screen.query_one("#tasks-empty").display
        assert await asyncio.to_thread(app.history_repository.list_tasks) == []


async def test_retry_failed_download_from_downloads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    attempts = 0

    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA

    async def fake_download(
        url: str,
        options: DownloadOptions,
        executable: str,
        *,
        progress_callback: ProgressCallback | None = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> DownloadResult:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return DownloadResult(1, None, "ERROR: Requested format is not available")
        return DownloadResult(0, tmp_path / "media" / "retried.mp4", "")

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    monkeypatch.setattr("fetchy.app.download_media", fake_download)
    app = FetchyApp()

    async with app.run_test(size=(100, 40)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        app.screen.query_one("#destination-input", Input).value = str(tmp_path / "media")
        start = app.screen.query_one("#start-button", Button)
        start.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.task_manager.wait_for_idle()
        await pilot.pause()

        assert app.tasks_snapshot[0].state is TaskState.FAILED

        await pilot.click("#retry-button")
        await pilot.pause()
        await app.task_manager.wait_for_idle()
        await pilot.pause()

        assert len(app.tasks_snapshot) == 2
        assert app.tasks_snapshot[0].state is TaskState.FAILED
        assert app.tasks_snapshot[1].state is TaskState.COMPLETED
        assert attempts == 2


async def test_cancel_all_downloads_from_downloads_screen(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async def fake_download(
        url: str,
        options: DownloadOptions,
        executable: str,
        *,
        progress_callback: ProgressCallback | None = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> DownloadResult:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    monkeypatch.setattr("fetchy.app.download_media", fake_download)
    app = FetchyApp()
    options = replace(
        FAKE_OPTIONS,
        destination=tmp_path / "media",
        embed_metadata=False,
        embed_thumbnail=False,
    )

    async with app.run_test(size=(100, 40)) as pilot:
        await pilot.pause()
        await app.workers.wait_for_complete()
        for _ in range(3):
            app.start_download(FAKE_MEDIA, options)
        await pilot.pause()

        assert {task.state for task in app.tasks_snapshot} == {
            TaskState.DOWNLOADING,
            TaskState.QUEUED,
        }

        await pilot.press("2")
        await pilot.pause()

        button = app.screen.query_one("#cancel-all-button", Button)
        assert not button.disabled
        button.focus()
        await pilot.press("enter")
        await pilot.pause()

        assert isinstance(app.screen, ConfirmScreen)
        await pilot.click("#confirm-yes")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await app.task_manager.wait_for_idle()
        await pilot.pause()

        assert isinstance(app.screen, DownloadsScreen)
        assert all(task.state is TaskState.CANCELLED for task in app.tasks_snapshot)


async def test_quitting_cancels_active_downloads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    started = asyncio.Event()

    async def fake_download(
        url: str,
        options: DownloadOptions,
        executable: str,
        *,
        progress_callback: ProgressCallback | None = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> DownloadResult:
        started.set()
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    monkeypatch.setattr("fetchy.app.download_media", fake_download)
    app = FetchyApp()
    options = replace(
        FAKE_OPTIONS,
        destination=tmp_path / "media",
        video_quality=VideoQuality.LOWEST,
        video_container=VideoContainer.AUTO,
        embed_metadata=False,
        embed_thumbnail=False,
    )

    async with app.run_test() as pilot:
        await pilot.pause()
        await app.workers.wait_for_complete()
        task = app.start_download(FAKE_MEDIA, options)
        await asyncio.wait_for(started.wait(), timeout=3)

        await app.action_quit()

        cancelled = app.task_manager.get(task.id)
        assert cancelled is not None
        assert cancelled.state is TaskState.CANCELLED


async def test_all_primary_screens_open_at_minimum_size() -> None:
    app = FetchyApp()

    async with app.run_test(size=(50, 12)) as pilot:
        for key in ("2", "3", "4", "5", "6", "1"):
            await pilot.press(key)
            await pilot.pause()
            assert app.is_running
            assert not app.screen.has_class("too-small")


async def test_russian_interface_is_loaded_from_config(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    save_settings(config, replace(default_settings(), interface_language="ru"))
    app = FetchyApp(config_path=config)

    async with app.run_test() as pilot:
        await pilot.pause()
        navigation = app.screen.query_one(Navigation)
        tab = navigation.query_one("#dashboard", Tab)
        assert tab.label_text == "Панель"
        title = app.screen.query_one(".screen-title", Static)
        assert str(title.render()) == "Проверить ссылку YouTube"
        assert "Панель" in {binding.description for _, binding in app._bindings}
        assert "Выход" in {binding.description for _, binding in app._bindings}
        assert "Назад" in {binding.description for _, binding in app.screen._bindings}


async def test_playlist_controls_use_russian_translation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_PLAYLIST

    config = tmp_path / "config.toml"
    save_settings(config, replace(default_settings(), interface_language="ru"))
    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp(config_path=config)

    async with app.run_test(size=(100, 50)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_PLAYLIST.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert app.screen.query_one("#playlist-search", Input).placeholder == ("Поиск по плейлисту")
        assert str(app.screen.query_one("#playlist-select-all", Button).label) == ("Выбрать все")
        assert str(app.screen.query_one("#playlist-clear", Button).label) == ("Сбросить выбор")
        assert str(app.screen.query_one("#start-playlist-button", Button).label) == (
            "Скачать выбранные"
        )
        assert "Выбрано 0 из 2" in str(
            app.screen.query_one("#playlist-selected-count", Static).render()
        )


async def test_settings_screen_saves_values(tmp_path: Path) -> None:
    app = FetchyApp()
    media_dir = tmp_path / "media"
    media_dir.mkdir()
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")

    async with app.run_test(size=(100, 50)) as pilot:
        await pilot.press("4")
        await pilot.pause()

        app.screen.query_one("#settings-destination", Input).value = str(media_dir)
        app.screen.query_one(FilenameBuilder).set_template("custom.%(ext)s")
        app.screen.query_one("#max-downloads-select", Select).value = "4"
        app.screen.query_one("#settings-quality", Select).value = "720p"
        app.screen.query_one("#settings-container", Select).value = "mkv"
        app.screen.query_one("#settings-audio", Select).value = "mp3"
        app.screen.query_one("#existing-files-select", Select).value = "overwrite"
        app.screen.query_one("#theme-select", Select).value = "nord"
        app.screen.query_one("#language-select", Select).value = "en"
        app.screen.query_one("#cookies-file", Input).value = str(cookies)

        save = app.screen.query_one("#save-settings", Button)
        save.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        loaded = load_settings(app.config_path)
        assert loaded.error is None
        assert loaded.settings.download_directory == media_dir
        assert loaded.settings.filename_template == "custom.%(ext)s"
        assert loaded.settings.max_concurrent_downloads == 4
        assert loaded.settings.video_quality == "720p"
        assert loaded.settings.video_container == "mkv"
        assert loaded.settings.audio_format == "mp3"
        assert loaded.settings.existing_file_policy.value == "overwrite"
        assert loaded.settings.theme == "nord"
        assert loaded.settings.interface_language == "en"
        assert loaded.settings.cookies_file == str(cookies)
        assert app.settings == loaded.settings
        assert app.theme == "nord"
        assert app.task_manager.max_concurrent == 4


async def test_settings_screen_has_no_duplicate_title_and_explains_tools() -> None:
    app = FetchyApp()

    async with app.run_test(size=(100, 50)) as pilot:
        await pilot.press("4")
        await pilot.pause()

        assert list(app.screen.query(".screen-title")) == []
        sections = {str(title.render()) for title in app.screen.query(".section-title")}
        assert "File naming" in sections
        assert "External tools" in sections
        assert app.screen.query_one(FilenameBuilder).size.height > 5
        fields = app.screen.query_one("#filename-fields")
        assert len(fields.children) == 6
        assert fields.size.height > 1
        app.screen.query_one("#content").scroll_to_widget(fields, animate=False)
        await pilot.pause()
        await pilot.click("#filename-fields", offset=(2, 1))
        await pilot.pause()
        assert "%(title)s" in app.screen.query_one("#filename-manual", Input).value

        theme_select = app.screen.query_one("#theme-select", Select)
        theme_select.value = "dracula"
        assert theme_select.value == "dracula"


async def test_settings_rejects_missing_cookies_file(tmp_path: Path) -> None:
    app = FetchyApp()

    async with app.run_test(size=(100, 50)) as pilot:
        await pilot.press("4")
        await pilot.pause()
        app.screen.query_one("#cookies-file", Input).value = str(tmp_path / "missing-cookies.txt")

        save = app.screen.query_one("#save-settings", Button)
        save.focus()
        await pilot.press("enter")
        await pilot.pause()

        status = app.screen.query_one("#settings-status", Static)
        assert "cookies" in str(status.render()).lower()
        assert not app.config_path.exists()


def test_console_entry_point_is_registered() -> None:
    scripts = {entry.name: entry.value for entry in entry_points(group="console_scripts")}
    assert scripts.get("fetchy") == "fetchy.app:main"


def test_prepare_download_options_always_applies_configured_cookies() -> None:
    app = FetchyApp()
    app.settings = replace(app.settings, cookies_browser="firefox")
    previous = replace(FAKE_OPTIONS, cookies_file=Path("/tmp/old-cookies.txt"))

    prepared = app.prepare_download_options(previous)

    assert prepared.cookies_file is None
    assert prepared.cookies_browser == "firefox"


def test_prepare_download_options_applies_cookies_file(tmp_path: Path) -> None:
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    app = FetchyApp()
    app.settings = replace(app.settings, cookies_file=str(cookies), cookies_browser=None)

    prepared = app.prepare_download_options(replace(FAKE_OPTIONS, cookies_browser="firefox"))

    assert prepared.cookies_file == cookies
    assert prepared.cookies_browser is None


async def test_inspect_media_passes_configured_cookies(monkeypatch: pytest.MonkeyPatch) -> None:
    app = FetchyApp()
    app.settings = replace(app.settings, cookies_browser="firefox")
    calls: list[dict[str, object]] = []

    async def fake_inspect(
        url: str,
        executable: str,
        *,
        logger: logging.Logger | None = None,
        **kwargs: object,
    ) -> MediaInfo:
        calls.append({"url": url, "executable": executable, **kwargs})
        return FAKE_MEDIA

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspect)

    media = await app.inspect_media(FAKE_MEDIA.url)

    assert media is FAKE_MEDIA
    assert calls
    assert calls[0]["cookies_browser"] == "firefox"
    assert calls[0]["cookies_file"] is None


def test_prepare_download_options_attaches_js_runtime() -> None:
    app = FetchyApp()
    app.dependency_report = replace(
        FAKE_REPORT,
        js_runtime=DependencyStatus(
            name="node",
            available=True,
            path=Path("/usr/bin/node"),
            version="22.17.0",
        ),
    )

    prepared = app.prepare_download_options(FAKE_OPTIONS)

    assert prepared.js_runtime == "node"
    assert prepared.remote_components is True


def test_prepare_download_options_skips_ejs_for_old_ytdlp() -> None:
    app = FetchyApp()
    app.dependency_report = replace(
        FAKE_REPORT,
        yt_dlp=DependencyStatus(
            name="yt-dlp",
            available=True,
            path=Path("/usr/bin/yt-dlp"),
            version="2025.10.22",
        ),
        js_runtime=DependencyStatus(
            name="deno",
            available=True,
            path=Path("/usr/bin/deno"),
            version="2.5.5",
        ),
    )

    prepared = app.prepare_download_options(FAKE_OPTIONS)

    assert prepared.js_runtime is None
    assert prepared.remote_components is False


async def test_ffmpeg_screen_switches_formats_by_operation() -> None:
    app = FetchyApp()

    async with app.run_test(size=(100, 50)) as pilot:
        await pilot.press("7")
        await pilot.pause()

        assert isinstance(app.screen, FFmpegScreen)
        assert app.screen.query_one(Navigation).active == "ffmpeg"
        assert app.screen.query_one("#ffmpeg-encoding-column").display
        assert not app.screen.query_one("#ffmpeg-quality-column").display
        assert not app.screen.query_one("#ffmpeg-scale-column").display
        assert not app.screen.query_one("#ffmpeg-audio-quality-column").display

        encoding = app.screen.query_one("#ffmpeg-encoding", Select)
        encoding.value = "reencode"
        await pilot.pause()
        assert app.screen.query_one("#ffmpeg-quality-column").display
        assert app.screen.query_one("#ffmpeg-scale-column").display

        operation_tabs = app.screen.query_one("#ffmpeg-operation-tabs", Tabs)
        operation_tabs.active = "extract_audio"
        await pilot.pause()
        targets = app.screen.query_one("#ffmpeg-target", Select)
        values = [value for _, value in targets._options]
        assert "mp3" in values
        assert "aac" in values
        assert "mp4" not in values
        assert not app.screen.query_one("#ffmpeg-quality-column").display
        assert not app.screen.query_one("#ffmpeg-scale-column").display
        assert not app.screen.query_one("#ffmpeg-encoding-column").display
        assert app.screen.query_one("#ffmpeg-audio-quality-column").display

        operation_tabs.active = "compress"
        await pilot.pause()
        values = [value for _, value in targets._options]
        assert "mp4" in values
        assert "webm" in values
        assert "avi" not in values
        assert app.screen.query_one("#ffmpeg-quality-column").display
        assert app.screen.query_one("#ffmpeg-scale-column").display
        assert not app.screen.query_one("#ffmpeg-encoding-column").display
        assert not app.screen.query_one("#ffmpeg-audio-quality-column").display

        operation_tabs.active = "convert"
        await pilot.pause()
        values = [value for _, value in targets._options]
        assert "avi" in values
        assert "ts" in values
        assert app.screen.query_one("#ffmpeg-encoding-column").display
        assert app.screen.query_one("#ffmpeg-quality-column").display
        assert app.screen.query_one("#ffmpeg-scale-column").display


async def test_ffmpeg_screen_runs_a_local_job(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = tmp_path / "source.mkv"
    source.write_text("fake media", encoding="utf-8")

    async def fake_probe(
        ffprobe: str | None,
        input_path: Path,
        *,
        logger: logging.Logger | None = None,
    ) -> float | None:
        return None

    async def fake_run(
        options: FFmpegOptions,
        executable: str,
        *,
        duration_seconds: float | None = None,
        progress_callback: Any = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> FFmpegResult:
        options.output_path.parent.mkdir(parents=True, exist_ok=True)
        options.output_path.write_text("converted", encoding="utf-8")
        if progress_callback is not None:
            progress_callback(MediaProgress(processed_seconds=5, total_seconds=10))
            progress_callback(MediaProgress(processed_seconds=10, total_seconds=10))
        return FFmpegResult(0, options.output_path, "")

    monkeypatch.setattr("fetchy.app.probe_duration", fake_probe)
    monkeypatch.setattr("fetchy.app.run_ffmpeg", fake_run)
    app = FetchyApp()

    async with app.run_test(size=(120, 50)) as pilot:
        await pilot.press("7")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, FFmpegScreen)
        screen.add_input_files([source])
        app.screen.query_one("#ffmpeg-output-folder", Input).value = str(tmp_path / "out")
        app.screen.query_one("#ffmpeg-output-name", Input).value = "result"

        start = app.screen.query_one("#ffmpeg-start", Button)
        start.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.ffmpeg_manager.wait_for_idle()
        await pilot.pause()

        jobs = app.ffmpeg_jobs_snapshot
        assert len(jobs) == 1
        assert jobs[0].state.value == "completed"
        assert jobs[0].output_path == tmp_path / "out" / "result.mp4"
        assert jobs[0].output_path.exists()
        assert jobs[0].progress is not None
        assert jobs[0].progress.percent == 100.0


async def test_ffmpeg_preview_shows_the_output_and_compression(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.mkv"
    source.write_bytes(b"fake media" * 1024)
    app = FetchyApp()

    async with app.run_test(size=(120, 60)) as pilot:
        await pilot.press("7")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, FFmpegScreen)
        screen.add_input_files([source])
        app.screen.query_one("#ffmpeg-output-folder", Input).value = str(tmp_path / "out")
        app.screen.query_one("#ffmpeg-output-name", Input).value = "clip"
        app.screen.query_one("#ffmpeg-trim-start", Input).value = "00:30"
        app.screen.query_one("#ffmpeg-trim-end", Input).value = "01:00"
        operation_tabs = app.screen.query_one("#ffmpeg-operation-tabs", Tabs)
        operation_tabs.active = "compress"
        await pilot.pause()
        app.screen.query_one("#ffmpeg-target", Select).value = "webm"
        app.screen.query_one("#ffmpeg-quality", Select).value = "small"
        app.screen.query_one("#ffmpeg-scale", Select).value = "720p"
        await pilot.pause()

        preview = str(app.screen.query_one("#ffmpeg-preview", Static).render())
        assert str(tmp_path / "out" / "clip.webm") in preview
        assert "WebM" in preview
        assert "VP9 + Opus" in preview
        assert "CRF 40" in preview
        assert "Resolution: 720p" in preview
        assert "Trim: 00:00:30 to 00:01:00 (0:30)" in preview
        assert "Source size" in preview

        operation_tabs.active = "extract_audio"
        await pilot.pause()
        app.screen.query_one("#ffmpeg-audio-quality", Select).value = "high"
        await pilot.pause()
        preview = str(app.screen.query_one("#ffmpeg-preview", Static).render())
        assert "Audio quality: High quality" in preview
        assert "MP3" in preview


async def test_ffmpeg_batch_queues_one_job_per_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    first = tmp_path / "first.mkv"
    second = tmp_path / "second.mkv"
    first.write_text("one", encoding="utf-8")
    second.write_text("two", encoding="utf-8")

    async def fake_probe(
        ffprobe: str | None,
        input_path: Path,
        *,
        logger: logging.Logger | None = None,
    ) -> float | None:
        return None

    async def fake_run(
        options: FFmpegOptions,
        executable: str,
        *,
        duration_seconds: float | None = None,
        progress_callback: Any = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> FFmpegResult:
        options.output_path.parent.mkdir(parents=True, exist_ok=True)
        options.output_path.write_text("converted", encoding="utf-8")
        return FFmpegResult(0, options.output_path, "")

    monkeypatch.setattr("fetchy.app.probe_duration", fake_probe)
    monkeypatch.setattr("fetchy.app.run_ffmpeg", fake_run)
    app = FetchyApp()

    async with app.run_test(size=(120, 50)) as pilot:
        await pilot.press("7")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, FFmpegScreen)
        screen.add_input_files([first, second])
        app.screen.query_one("#ffmpeg-output-folder", Input).value = str(tmp_path / "out")
        output_name = app.screen.query_one("#ffmpeg-output-name", Input)
        assert output_name.disabled
        assert app.screen.query_one("#ffmpeg-start", Button).label == "Start job (2)"

        start = app.screen.query_one("#ffmpeg-start", Button)
        start.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.ffmpeg_manager.wait_for_idle()
        await pilot.pause()

        jobs = app.ffmpeg_jobs_snapshot
        assert len(jobs) == 2
        assert {job.state.value for job in jobs} == {"completed"}
        assert {job.output_path.name if job.output_path else "" for job in jobs} == {
            "first.mp4",
            "second.mp4",
        }
        assert all(job.output_path is not None and job.output_path.exists() for job in jobs)


async def test_ffmpeg_batch_rejects_duplicate_outputs(tmp_path: Path) -> None:
    first = tmp_path / "one" / "clip.mkv"
    second = tmp_path / "two" / "clip.mkv"
    first.parent.mkdir()
    second.parent.mkdir()
    first.write_text("one", encoding="utf-8")
    second.write_text("two", encoding="utf-8")
    app = FetchyApp()

    async with app.run_test(size=(120, 50)) as pilot:
        await pilot.press("7")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, FFmpegScreen)
        screen.add_input_files([first, second])
        app.screen.query_one("#ffmpeg-output-folder", Input).value = str(tmp_path / "out")

        start = app.screen.query_one("#ffmpeg-start", Button)
        start.focus()
        await pilot.press("enter")
        await pilot.pause()

        assert app.ffmpeg_jobs_snapshot == ()
        status = str(app.screen.query_one("#ffmpeg-status", Static).render())
        assert "same output file" in status


async def test_file_picker_filters_and_adds_all_matching(tmp_path: Path) -> None:
    video = tmp_path / "video.mp4"
    video.write_text("video", encoding="utf-8")
    other = tmp_path / "other.mkv"
    other.write_text("other", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("notes", encoding="utf-8")
    app = FetchyApp()
    picked: list[tuple[Path, ...] | None] = []

    async with app.run_test(size=(120, 50)) as pilot:
        app.push_screen(FilePickerScreen(tmp_path, app.translator), picked.append)
        await pilot.pause()

        picker = app.screen
        assert isinstance(picker, FilePickerScreen)
        files = picker.query_one("#picker-files", SelectionList)
        assert files.option_count == 3

        picker.query_one("#picker-extensions", Input).value = "mp4"
        await pilot.pause()
        assert files.option_count == 1

        await pilot.click("#picker-add-all")
        await pilot.pause()

        assert picked == [(video,)]


async def test_downloads_open_and_copy_completed_output(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    media = tmp_path / "media" / "video.mp4"
    opened: list[Path] = []
    copied: list[str] = []

    async def fake_download(
        url: str,
        options: DownloadOptions,
        executable: str,
        *,
        progress_callback: ProgressCallback | None = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> DownloadResult:
        media.parent.mkdir(parents=True, exist_ok=True)
        media.write_text("media", encoding="utf-8")
        return DownloadResult(0, media, "")

    async def fake_open(path: Path) -> bool:
        opened.append(path)
        return True

    async def fake_copy(text: str) -> None:
        copied.append(text)

    monkeypatch.setattr("fetchy.app.download_media", fake_download)
    monkeypatch.setattr("fetchy.ui.screens.downloads.open_path", fake_open)
    monkeypatch.setattr("fetchy.ui.screens.downloads.write_clipboard_text", fake_copy)
    app = FetchyApp()

    async with app.run_test(size=(120, 50)) as pilot:
        await pilot.pause()
        app.start_download(
            FAKE_MEDIA,
            replace(FAKE_OPTIONS, destination=tmp_path / "media"),
        )
        await app.task_manager.wait_for_idle()
        await pilot.press("2")
        await pilot.pause()

        await pilot.click("#open-output-button")
        await pilot.pause()
        await pilot.click("#copy-path-button")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert opened == [media]
        assert copied == [str(media)]


async def test_settings_saves_metadata_and_subtitle_defaults(tmp_path: Path) -> None:
    app = FetchyApp()

    async with app.run_test(size=(100, 50)) as pilot:
        await pilot.press("4")
        await pilot.pause()
        app.screen.query_one("#settings-embed-metadata", Checkbox).value = False
        app.screen.query_one("#settings-embed-thumbnail", Checkbox).value = False
        app.screen.query_one("#settings-download-subtitles", Checkbox).value = True
        app.screen.query_one("#settings-subtitle-language", Input).value = "ru,en"

        save = app.screen.query_one("#save-settings", Button)
        save.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        loaded = load_settings(app.config_path)
        assert loaded.settings.embed_metadata is False
        assert loaded.settings.embed_thumbnail is False
        assert loaded.settings.download_subtitles is True
        assert loaded.settings.subtitle_language == "ru,en"


async def test_settings_reset_restores_defaults(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    save_settings(
        config,
        replace(
            default_settings(),
            filename_template="custom.%(ext)s",
            max_concurrent_downloads=5,
            download_subtitles=True,
            subtitle_language="ru",
        ),
    )
    app = FetchyApp(config_path=config)

    async with app.run_test(size=(100, 50)) as pilot:
        await pilot.press("4")
        await pilot.pause()

        reset = app.screen.query_one("#reset-settings", Button)
        reset.focus()
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)

        await pilot.click("#confirm-yes")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        loaded = load_settings(app.config_path)
        assert loaded.settings.filename_template == default_settings().filename_template
        assert loaded.settings.max_concurrent_downloads == (
            default_settings().max_concurrent_downloads
        )
        assert loaded.settings.download_subtitles is False
        assert loaded.settings.subtitle_language == "en"


async def test_download_form_passes_trim_times(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_inspection(
        url: str, executable: str, *, logger: logging.Logger | None = None, **_: object
    ) -> MediaInfo:
        return FAKE_MEDIA

    monkeypatch.setattr("fetchy.app.inspect_url", fake_inspection)
    app = FetchyApp()

    async with app.run_test(size=(100, 50)) as pilot:
        input_widget = app.screen.query_one("#url-input", Input)
        input_widget.value = FAKE_MEDIA.url
        input_widget.focus()
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        app.screen.query_one("#trim-start", Input).value = "00:30"
        app.screen.query_one("#trim-end", Input).value = "01:45"
        options = app.screen.query_one(DownloadSetup).build_options()

        assert options.download_sections == "00:00:30-00:01:45"
