"""UI tests for loading, opening, retrying, and clearing history."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from pathlib import Path

import pytest
from textual.widgets import DataTable, Static

from fetchy.app import FetchyApp
from fetchy.core.downloader import DownloadResult, ProgressCallback
from fetchy.domain.enums import (
    AudioFormat,
    MediaMode,
    TaskState,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.models import (
    AppSettings,
    DependencyReport,
    DependencyStatus,
    DownloadOptions,
    DownloadTask,
)
from fetchy.ui.screens.confirm import ConfirmScreen
from fetchy.ui.screens.downloads import DownloadsScreen
from fetchy.ui.screens.history import HistoryScreen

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


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    monkeypatch.setenv("LC_ALL", "en_US.UTF-8")

    async def fake_detect(settings: AppSettings, *, timeout: float = 5.0) -> DependencyReport:
        return FAKE_REPORT

    monkeypatch.setattr("fetchy.app.detect_dependencies", fake_detect)


def _options(destination: Path) -> DownloadOptions:
    return DownloadOptions(
        mode=MediaMode.VIDEO,
        destination=destination,
        filename_template="%(title)s.%(ext)s",
        video_quality=VideoQuality.LOWEST,
        video_container=VideoContainer.AUTO,
        audio_format=AudioFormat.BEST,
        embed_metadata=False,
        embed_thumbnail=False,
        download_subtitles=False,
    )


def _task(
    task_id: str,
    *,
    state: TaskState,
    destination: Path,
    output_path: Path | None = None,
    title: str = "Test video",
) -> DownloadTask:
    return DownloadTask(
        id=task_id,
        url=f"https://www.youtube.com/watch?v={task_id}",
        title=title,
        mode=MediaMode.VIDEO,
        options=_options(destination),
        state=state,
        output_path=output_path,
        error_summary="The download failed." if state is TaskState.FAILED else None,
        error_suggestion="Try again." if state is TaskState.FAILED else None,
        created_at=datetime(2026, 1, 1, 10, 0, tzinfo=UTC),
        finished_at=datetime(2026, 1, 1, 10, 2, tzinfo=UTC),
    )


async def test_history_screen_loads_saved_tasks(tmp_path: Path) -> None:
    app = FetchyApp()
    await asyncio.to_thread(
        app.history_repository.save_task,
        _task("abc", state=TaskState.COMPLETED, destination=tmp_path / "media"),
    )

    async with app.run_test(size=(100, 40)) as pilot:
        await pilot.press("3")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert isinstance(app.screen, HistoryScreen)
        table = app.screen.query_one("#history-table", DataTable)
        assert table.row_count == 1
        title = app.screen.query_one("#history-title", Static)
        assert str(title.render()) == "Test video"
        status = app.screen.query_one("#history-status", Static)
        assert "1 saved record" in str(status.render())


async def test_history_screen_shows_empty_state() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.press("3")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert app.screen.query_one("#history-empty").display


async def test_open_history_output_with_system_handler(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "video.mp4"
    media.write_text("media", encoding="utf-8")
    opened: list[Path] = []

    async def fake_open(path: Path) -> bool:
        opened.append(path)
        return True

    monkeypatch.setattr("fetchy.ui.screens.history.open_path", fake_open)
    app = FetchyApp()
    await asyncio.to_thread(
        app.history_repository.save_task,
        _task(
            "abc",
            state=TaskState.COMPLETED,
            destination=tmp_path / "media",
            output_path=media,
        ),
    )

    async with app.run_test(size=(100, 40)) as pilot:
        await pilot.press("3")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        await pilot.click("#open-button")
        await pilot.pause()

        assert opened == [media]


async def test_retry_failed_history_item(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_download(
        url: str,
        options: DownloadOptions,
        executable: str,
        *,
        progress_callback: ProgressCallback | None = None,
        max_stderr_bytes: int = 65536,
        logger: logging.Logger | None = None,
    ) -> DownloadResult:
        return DownloadResult(0, tmp_path / "media" / "retried.mp4", "")

    monkeypatch.setattr("fetchy.app.download_media", fake_download)
    app = FetchyApp()
    await asyncio.to_thread(
        app.history_repository.save_task,
        _task("failed", state=TaskState.FAILED, destination=tmp_path / "media"),
    )

    async with app.run_test(size=(100, 40)) as pilot:
        await pilot.press("3")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        await pilot.click("#retry-button")
        await pilot.pause()
        await app.task_manager.wait_for_idle()
        await pilot.pause()

        assert isinstance(app.screen, DownloadsScreen)
        assert app.tasks_snapshot
        assert app.tasks_snapshot[0].state is TaskState.COMPLETED


async def test_clear_history_requires_confirmation_and_keeps_files(
    tmp_path: Path,
) -> None:
    media = tmp_path / "video.mp4"
    media.write_text("media", encoding="utf-8")
    app = FetchyApp()
    await asyncio.to_thread(
        app.history_repository.save_task,
        _task(
            "abc",
            state=TaskState.COMPLETED,
            destination=tmp_path / "media",
            output_path=media,
        ),
    )

    async with app.run_test(size=(100, 40)) as pilot:
        await pilot.press("3")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        await pilot.click("#clear-button")
        await pilot.pause()

        assert isinstance(app.screen, ConfirmScreen)
        await pilot.click("#confirm-yes")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert isinstance(app.screen, HistoryScreen)
        assert app.screen.query_one("#history-empty").display
        assert await asyncio.to_thread(app.history_repository.list_tasks) == []
        assert media.exists()
