"""Fetchy application entry point and root Textual app."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any, ClassVar

from textual.app import App
from textual.binding import Binding, BindingType
from textual.reactive import reactive
from textual.screen import Screen
from textual.theme import Theme

from fetchy import installed_version
from fetchy.config.manager import load_settings
from fetchy.core.downloader import download_failure, download_media
from fetchy.core.task_manager import TaskManager, TaskProgressCallback
from fetchy.core.url_inspector import inspect_url
from fetchy.domain.enums import ContentKind
from fetchy.domain.errors import (
    DownloadError,
    InspectionError,
    StorageError,
)
from fetchy.domain.models import (
    DependencyReport,
    DependencyStatus,
    DownloadOptions,
    DownloadTask,
    MediaInfo,
)
from fetchy.services.debug_log import DebugLog
from fetchy.services.dependencies import detect_dependencies
from fetchy.services.platform import AppPaths
from fetchy.storage.database import Database
from fetchy.storage.history_repository import HistoryRepository
from fetchy.ui.screens import (
    AboutScreen,
    DashboardScreen,
    DebugScreen,
    DownloadsScreen,
    HistoryScreen,
    SettingsScreen,
)

FETCHY_THEME = Theme(
    name="fetchy",
    primary="#7aa2f7",
    secondary="#5b6b8c",
    accent="#73daca",
    warning="#e0af68",
    error="#f7768e",
    success="#9ece6a",
    foreground="#c8d0e0",
    background="#0f1117",
    surface="#151923",
    panel="#1c2230",
    boost="#2a3245",
    dark=True,
)


class FetchyApp(App[None]):
    """Root application: wires the primary screens and global navigation."""

    TITLE = "Fetchy"
    SUB_TITLE = f"v{installed_version()}"
    CSS_PATH = "ui/styles/app.tcss"
    ENABLE_COMMAND_PALETTE = False
    tasks_snapshot: reactive[tuple[DownloadTask, ...]] = reactive((), init=False)
    SCREENS: ClassVar[dict[str, Callable[[], Screen[Any]]]] = {
        "dashboard": DashboardScreen,
        "downloads": DownloadsScreen,
        "history": HistoryScreen,
        "settings": SettingsScreen,
        "about": AboutScreen,
        "debug": DebugScreen,
    }
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("f10", "quit", "Quit", key_display="F10", priority=True),
        Binding("1", "switch_screen('dashboard')", "Dashboard"),
        Binding("2", "switch_screen('downloads')", "Downloads"),
        Binding("3", "switch_screen('history')", "History"),
        Binding("4", "switch_screen('settings')", "Settings"),
        Binding("5", "switch_screen('about')", "About"),
        Binding("6", "switch_screen('debug')", "Debug"),
        Binding("0", "quit", "Quit", show=False, priority=True),
        Binding("q", "quit", "Quit", show=False, priority=True),
        Binding("ctrl+q", "quit", "Quit", show=False, priority=True),
        Binding("ctrl+c", "quit", "Quit", show=False, priority=True),
    ]

    def __init__(self, config_path: Path | None = None) -> None:
        super().__init__()
        self.paths = AppPaths.from_environment()
        self.config_path = config_path or self.paths.config_file
        self.settings_result = load_settings(self.config_path)
        self.settings = self.settings_result.settings
        self.debug_log = DebugLog(self.paths.log_file)
        self.debug_log.fetchy.info("configuration: %s", self.config_path)
        if self.settings_result.error:
            self.debug_log.fetchy.warning("configuration problem: %s", self.settings_result.error)
        for warning in self.settings_result.warnings:
            self.debug_log.fetchy.warning("configuration: %s", warning)
        self.dependency_report: DependencyReport | None = None
        self._dependency_lock = asyncio.Lock()
        self.history_repository = HistoryRepository(Database(self.paths.history_db))
        self.task_manager = TaskManager(
            max_concurrent=self.settings.max_concurrent_downloads,
            runner=self._run_task_download,
            on_change=self._refresh_tasks,
            on_terminal=self._persist_task,
        )
        self.register_theme(FETCHY_THEME)
        self.theme = FETCHY_THEME.name

    def on_mount(self) -> None:
        self.push_screen("dashboard")
        self.run_worker(
            self.ensure_dependency_report(), group="dependency-check", exit_on_error=False
        )

    async def ensure_dependency_report(self) -> DependencyReport:
        """Detect external tools once and share the cached result with screens."""
        async with self._dependency_lock:
            report = self.dependency_report
            if report is None:
                try:
                    report = await detect_dependencies(self.settings)
                except Exception as exc:
                    self.log(f"Dependency detection failed: {type(exc).__name__}: {exc}")
                    self.debug_log.fetchy.error(
                        "dependency detection failed: %s: %s",
                        type(exc).__name__,
                        exc,
                    )
                    detail = "Dependency check failed."
                    report = DependencyReport(
                        yt_dlp=DependencyStatus(name="yt-dlp", available=False, detail=detail),
                        ffmpeg=DependencyStatus(name="ffmpeg", available=False, detail=detail),
                    )
                self._log_dependency_report(report)
                self.dependency_report = report
            return report

    def _log_dependency_report(self, report: DependencyReport) -> None:
        for status, logger in (
            (report.yt_dlp, self.debug_log.yt_dlp),
            (report.ffmpeg, self.debug_log.ffmpeg),
        ):
            if status.available:
                logger.info(
                    "%s %s at %s",
                    status.name,
                    status.version or "(unknown version)",
                    status.path or "(unknown path)",
                )
            else:
                logger.warning("%s unavailable: %s", status.name, status.detail)

    def on_unmount(self) -> None:
        self.debug_log.close()

    async def inspect_media(self, url: str) -> MediaInfo:
        """Inspect a URL through the detected yt-dlp executable."""
        report = await self.ensure_dependency_report()
        yt_dlp = report.yt_dlp
        if not yt_dlp.available or yt_dlp.path is None:
            raise InspectionError(
                "yt-dlp is not available.",
                suggestion=yt_dlp.detail
                or "Install yt-dlp or set tools.yt_dlp_path in config.toml.",
            )
        return await inspect_url(
            url,
            str(yt_dlp.path),
            logger=self.debug_log.yt_dlp,
        )

    def start_download(self, media: MediaInfo, options: DownloadOptions) -> DownloadTask:
        """Queue a single-video download task."""
        if media.content_kind is ContentKind.PLAYLIST:
            raise DownloadError(
                "This is a playlist URL.",
                suggestion="Use the explicit playlist download action instead.",
            )
        self.debug_log.fetchy.info("download requested: %s", media.title or media.url)
        self.debug_log.yt_dlp.info(
            "mode=%s quality=%s container=%s audio=%s destination=%s",
            options.mode.value,
            options.video_quality.value,
            options.video_container.value,
            options.audio_format.value,
            options.destination,
        )
        return self.task_manager.add_task(media, options)

    def start_playlist_download(
        self, media: MediaInfo, options: DownloadOptions, *, confirmed: bool
    ) -> list[DownloadTask]:
        """Queue every playlist entry only after an explicit confirmation."""
        if media.content_kind is not ContentKind.PLAYLIST:
            raise DownloadError("This is not a playlist URL.")
        if not confirmed:
            raise DownloadError(
                "Confirm that you want to download every playlist item first.",
                suggestion="Tick the playlist confirmation box.",
            )
        entries = media.playlist.entries if media.playlist is not None else ()
        if not entries:
            raise DownloadError(
                "Playlist entries are not available.",
                suggestion="Inspect the playlist again or use a direct video link.",
            )

        self.debug_log.fetchy.info(
            "playlist download requested: %s (%s items)",
            media.title or media.url,
            len(entries),
        )
        tasks: list[DownloadTask] = []
        for entry in entries:
            tasks.append(
                self.task_manager.add_task(
                    MediaInfo(
                        url=entry.url,
                        content_kind=ContentKind.VIDEO,
                        title=entry.title,
                    ),
                    options,
                )
            )
        return tasks

    def _refresh_tasks(self) -> None:
        self.tasks_snapshot = self.task_manager.tasks()

    async def _persist_task(self, task: DownloadTask) -> None:
        try:
            await asyncio.to_thread(self.history_repository.save_task, task)
            self.debug_log.fetchy.info("history saved: task %s", task.id)
        except StorageError as exc:
            self.debug_log.fetchy.error(
                "could not save task %s to history: %s", task.id, exc.summary
            )

    async def remove_task(self, task_id: str) -> None:
        """Remove a finished task from the list and from history; files stay."""
        self.task_manager.remove(task_id)
        try:
            await asyncio.to_thread(self.history_repository.delete_task, task_id)
        except StorageError as exc:
            self.debug_log.fetchy.error(
                "could not delete task %s from history: %s", task_id, exc.summary
            )
            raise DownloadError(
                "The task was removed, but its history entry could not be deleted.",
                suggestion="Clear history from the History screen and try again.",
            ) from exc

    async def _run_task_download(
        self, task: DownloadTask, progress_callback: TaskProgressCallback
    ) -> Path | None:
        report = await self.ensure_dependency_report()
        yt_dlp = report.yt_dlp
        if not yt_dlp.available or yt_dlp.path is None:
            raise DownloadError(
                "yt-dlp is not available.",
                suggestion=yt_dlp.detail
                or "Install yt-dlp or set tools.yt_dlp_path in config.toml.",
            )
        options = task.options
        self.debug_log.ffmpeg.info(
            "task %s: ffmpeg required=%s available=%s version=%s",
            task.id,
            options.requires_ffmpeg,
            report.ffmpeg.available,
            report.ffmpeg.version or "unknown",
        )
        if options.requires_ffmpeg and not report.ffmpeg.available:
            raise DownloadError(
                "ffmpeg is required for these download options.",
                suggestion=report.ffmpeg.detail
                or "Install ffmpeg or set tools.ffmpeg_path in config.toml.",
            )

        try:
            options.destination.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise DownloadError(
                "Could not create the download folder.",
                suggestion="Choose a folder you can write to and try again.",
                detail=str(exc),
            ) from exc

        self.debug_log.fetchy.info("task %s: starting download", task.id)
        result = await download_media(
            task.url,
            options,
            str(yt_dlp.path),
            progress_callback=progress_callback,
            logger=self.debug_log.yt_dlp,
        )
        if result.returncode != 0:
            if "ffmpeg" in result.stderr.lower():
                self.debug_log.ffmpeg.warning(
                    "task %s: yt-dlp reported ffmpeg output:\n%s",
                    task.id,
                    result.stderr,
                )
            error = download_failure(result.stderr, result.returncode)
            self.debug_log.fetchy.error("task %s failed: %s", task.id, error.summary)
            if error.detail:
                self.debug_log.yt_dlp.warning("task %s detail: %s", task.id, error.detail)
            raise error

        self.debug_log.fetchy.info(
            "task %s completed: %s", task.id, result.output_path or "(path unknown)"
        )
        return result.output_path

    async def action_quit(self) -> None:
        """Cancel queued/active downloads before leaving the app."""
        self.debug_log.fetchy.info("shutting down; cancelling download tasks")
        await self.task_manager.shutdown()
        self.exit()


def main() -> None:
    """Run the Fetchy TUI."""
    FetchyApp().run()
