"""Fetchy application entry point and root Textual app."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any, ClassVar

from textual.app import App
from textual.binding import Binding, BindingType
from textual.reactive import reactive
from textual.screen import Screen

from fetchy import installed_version
from fetchy.config.manager import load_settings
from fetchy.core.downloader import download_failure, download_media
from fetchy.core.ffmpeg_manager import FFmpegManager, MediaProgressCallback
from fetchy.core.ffmpeg_probe import probe_duration, resolve_ffprobe
from fetchy.core.ffmpeg_runner import ffmpeg_failure, run_ffmpeg
from fetchy.core.task_manager import TaskManager, TaskProgressCallback
from fetchy.core.url_inspector import inspect_url
from fetchy.domain.enums import ContentKind
from fetchy.domain.errors import (
    DownloadError,
    FFmpegError,
    InspectionError,
    StorageError,
)
from fetchy.domain.models import (
    AppSettings,
    DependencyReport,
    DependencyStatus,
    DownloadOptions,
    DownloadTask,
    FFmpegJob,
    FFmpegOptions,
    MediaInfo,
    PlaylistEntry,
    SettingsLoadResult,
)
from fetchy.services.debug_log import DebugLog
from fetchy.services.dependencies import detect_dependencies, ytdlp_supports_ejs
from fetchy.services.i18n import Translator
from fetchy.services.platform import AppPaths
from fetchy.services.updater import (
    StartupUpdateStatus,
    UpdateCheck,
    UpdateResult,
    check_latest_versions,
    is_newer_version,
    update_ytdlp,
)
from fetchy.storage.database import Database
from fetchy.storage.history_repository import HistoryRepository
from fetchy.ui.bindings import localize_bindings
from fetchy.ui.screens import (
    AboutScreen,
    DashboardScreen,
    DebugScreen,
    DownloadsScreen,
    FFmpegScreen,
    HelpScreen,
    HistoryScreen,
    SettingsScreen,
)
from fetchy.ui.themes import FETCHY_DARK, THEMES


class FetchyApp(App[None]):
    """Root application: wires the primary screens and global navigation."""

    TITLE = "Fetchy"
    SUB_TITLE = f"v{installed_version()}"
    CSS_PATH = "ui/styles/app.tcss"
    ENABLE_COMMAND_PALETTE = False
    tasks_snapshot: reactive[tuple[DownloadTask, ...]] = reactive((), init=False)
    ffmpeg_jobs_snapshot: reactive[tuple[FFmpegJob, ...]] = reactive((), init=False)
    SCREENS: ClassVar[dict[str, Callable[[], Screen[Any]]]] = {
        "dashboard": DashboardScreen,
        "downloads": DownloadsScreen,
        "history": HistoryScreen,
        "settings": SettingsScreen,
        "about": AboutScreen,
        "debug": DebugScreen,
        "ffmpeg": FFmpegScreen,
    }
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("f10", "quit", "Quit", key_display="F10", priority=True),
        Binding("1", "switch_screen('dashboard')", "Dashboard"),
        Binding("2", "switch_screen('downloads')", "Downloads"),
        Binding("3", "switch_screen('history')", "History"),
        Binding("4", "switch_screen('settings')", "Settings"),
        Binding("5", "switch_screen('about')", "About"),
        Binding("6", "switch_screen('debug')", "Debug"),
        Binding("7", "switch_screen('ffmpeg')", "FFmpeg"),
        Binding("question_mark", "show_help", "Help"),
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
        self.translator = Translator(self.settings.interface_language)
        self._bindings = localize_bindings(self._bindings, self.translator)
        self.debug_log = DebugLog(self.paths.log_file)
        self.debug_log.fetchy.info("configuration: %s", self.config_path)
        if self.settings_result.error:
            self.debug_log.fetchy.warning("configuration problem: %s", self.settings_result.error)
        for warning in self.settings_result.warnings:
            self.debug_log.fetchy.warning("configuration: %s", warning)
        self.dependency_report: DependencyReport | None = None
        self._dependency_lock = asyncio.Lock()
        self.latest_versions: UpdateCheck | None = None
        self.update_status = StartupUpdateStatus()
        self.fetchy_update_state: str | None = None
        self.fetchy_updated_version: str | None = None
        self.history_repository = HistoryRepository(Database(self.paths.history_db))
        self.task_manager = TaskManager(
            max_concurrent=self.settings.max_concurrent_downloads,
            runner=self._run_task_download,
            on_change=self._refresh_tasks,
            on_terminal=self._persist_task,
        )
        self.ffmpeg_manager = FFmpegManager(
            runner=self._run_ffmpeg_job,
            on_change=self._refresh_ffmpeg_jobs,
        )
        for theme in THEMES.values():
            self.register_theme(theme)
        self.theme = self.settings.theme if self.settings.theme in THEMES else FETCHY_DARK.name

    def on_mount(self) -> None:
        self.push_screen("dashboard")
        self.run_worker(
            self.ensure_dependency_report(), group="dependency-check", exit_on_error=False
        )
        self.run_worker(self._startup_updates(), group="startup-updates", exit_on_error=False)

    def _set_update_status(
        self,
        status: StartupUpdateStatus,
        *,
        report: DependencyReport | None = None,
    ) -> None:
        self.update_status = status
        for screen in self.screen_stack:
            if isinstance(screen, DashboardScreen):
                screen.show_update_status(status, report=report)

    def _notify_latest_versions(self, check: UpdateCheck, report: DependencyReport) -> None:
        self.latest_versions = check
        for screen in self.screen_stack:
            if isinstance(screen, AboutScreen):
                screen.apply_update_check(check, report)

    async def _startup_updates(self) -> None:
        """Check tool/app updates and fetch a newer yt-dlp at startup."""
        report = await self.ensure_dependency_report()
        current = report.yt_dlp.version if report.yt_dlp.available else None
        self._set_update_status(
            StartupUpdateStatus(phase="checking", yt_dlp_current=current, yt_dlp_previous=current)
        )
        try:
            check = await check_latest_versions(yt_dlp_available=report.yt_dlp.available)
        except Exception as exc:
            self.debug_log.fetchy.warning("startup update check failed: %s", exc)
            check = UpdateCheck(fetchy_error=str(exc), yt_dlp_error=str(exc))
        if check.fetchy_error:
            self.debug_log.fetchy.warning("Fetchy update check failed: %s", check.fetchy_error)
        if check.yt_dlp_error:
            self.debug_log.yt_dlp.warning("yt-dlp update check failed: %s", check.yt_dlp_error)

        update_available = (
            report.yt_dlp.available
            and report.yt_dlp.path is not None
            and current is not None
            and check.yt_dlp_latest is not None
            and is_newer_version(check.yt_dlp_latest, current)
        )
        if not update_available:
            self._notify_latest_versions(check, report)
            self._set_update_status(
                StartupUpdateStatus(
                    phase="done",
                    check=check,
                    yt_dlp_current=current,
                    yt_dlp_previous=current,
                ),
                report=report,
            )
            return

        self._set_update_status(
            StartupUpdateStatus(
                phase="updating",
                check=check,
                yt_dlp_current=current,
                yt_dlp_previous=current,
            ),
            report=report,
        )
        self.debug_log.fetchy.info("updating yt-dlp %s -> %s", current, check.yt_dlp_latest)
        try:
            result = await update_ytdlp(str(report.yt_dlp.path))
        except Exception as exc:
            result = UpdateResult(1, "yt-dlp could not be updated.", str(exc))
        self.debug_log.yt_dlp.info(
            "yt-dlp startup update result: %s | %s", result.summary, result.detail[-1000:]
        )
        refreshed = await self.refresh_dependency_report()
        self._notify_latest_versions(check, refreshed)
        self._set_update_status(
            StartupUpdateStatus(
                phase="done",
                check=check,
                yt_dlp_current=refreshed.yt_dlp.version,
                yt_dlp_previous=current,
                yt_dlp_result=result,
            ),
            report=refreshed,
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

    async def refresh_dependency_report(self) -> DependencyReport:
        """Re-run dependency detection after an external tool update."""
        async with self._dependency_lock:
            report = await detect_dependencies(self.settings)
            self._log_dependency_report(report)
            self.dependency_report = report
            return report

    def _log_dependency_report(self, report: DependencyReport) -> None:
        statuses = [(report.yt_dlp, self.debug_log.yt_dlp), (report.ffmpeg, self.debug_log.ffmpeg)]
        if report.js_runtime is not None:
            statuses.append((report.js_runtime, self.debug_log.fetchy))
        for status, logger in statuses:
            if status.available:
                logger.info(
                    "%s %s at %s",
                    status.name,
                    status.version or "(unknown version)",
                    status.path or "(unknown path)",
                )
            else:
                logger.warning("%s unavailable: %s", status.name, status.detail)

    def _js_command_options(self) -> tuple[str | None, bool]:
        """Return the detected JS runtime and whether remote EJS components may be used."""
        report = self.dependency_report
        if report is None or report.js_runtime is None or not report.js_runtime.available:
            return None, False
        if not ytdlp_supports_ejs(report.yt_dlp.version):
            return None, False
        runtime = report.js_runtime.name
        if runtime not in {"deno", "node", "quickjs", "bun"}:
            return None, False
        return runtime, True

    def _cookie_options(self) -> tuple[Path | None, str | None]:
        """Return the currently configured cookies source for every yt-dlp command."""
        if self.settings.cookies_file:
            try:
                return Path(self.settings.cookies_file).expanduser(), None
            except (OSError, RuntimeError):
                return None, None
        return None, self.settings.cookies_browser or None

    def prepare_download_options(self, options: DownloadOptions) -> DownloadOptions:
        """Attach current JS runtime/EJS and cookie choices to a task option snapshot."""
        runtime, remote_components = self._js_command_options()
        cookies_file, cookies_browser = self._cookie_options()
        if (
            options.js_runtime == runtime
            and options.remote_components == remote_components
            and options.cookies_file == cookies_file
            and options.cookies_browser == cookies_browser
        ):
            return options
        return replace(
            options,
            js_runtime=runtime,
            remote_components=remote_components,
            cookies_file=cookies_file,
            cookies_browser=cookies_browser,
        )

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
        runtime, remote_components = self._js_command_options()
        cookies_file, cookies_browser = self._cookie_options()
        return await inspect_url(
            url,
            str(yt_dlp.path),
            logger=self.debug_log.yt_dlp,
            js_runtime=runtime,
            remote_components=remote_components,
            cookies_file=cookies_file,
            cookies_browser=cookies_browser,
        )

    def start_download(self, media: MediaInfo, options: DownloadOptions) -> DownloadTask:
        """Queue a single-video download task."""
        if media.content_kind is ContentKind.PLAYLIST:
            raise DownloadError(
                "This is a playlist URL.",
                suggestion="Use the explicit playlist download action instead.",
            )
        options = self.prepare_download_options(options)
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
        self,
        media: MediaInfo,
        options: DownloadOptions,
        *,
        entries: Sequence[PlaylistEntry],
    ) -> list[DownloadTask]:
        """Queue the explicitly selected playlist entries."""
        if media.content_kind is not ContentKind.PLAYLIST:
            raise DownloadError("This is not a playlist URL.")
        if not entries:
            raise DownloadError(
                "Select at least one playlist item.",
                suggestion="Choose videos in the playlist list and try again.",
            )
        allowed_urls = {entry.url for entry in (media.playlist.entries if media.playlist else ())}
        selected = [entry for entry in entries if entry.url in allowed_urls]
        if len(selected) != len(entries):
            raise DownloadError("The playlist selection is no longer valid.")

        options = self.prepare_download_options(options)
        self.debug_log.fetchy.info(
            "playlist download requested: %s (%s selected of %s)",
            media.title or media.url,
            len(selected),
            len(allowed_urls),
        )
        tasks: list[DownloadTask] = []
        for entry in selected:
            tasks.append(
                self.task_manager.add_task(
                    MediaInfo(
                        url=entry.url,
                        content_kind=ContentKind.VIDEO,
                        title=entry.title,
                        duration_seconds=entry.duration_seconds,
                        uploader=entry.uploader,
                    ),
                    options,
                )
            )
        return tasks

    def _refresh_tasks(self) -> None:
        self.tasks_snapshot = self.task_manager.tasks()

    def _refresh_ffmpeg_jobs(self) -> None:
        self.ffmpeg_jobs_snapshot = self.ffmpeg_manager.jobs()

    def start_ffmpeg_job(self, options: FFmpegOptions) -> FFmpegJob:
        """Queue one local ffmpeg operation."""
        return self.start_ffmpeg_jobs([options])[0]

    def start_ffmpeg_jobs(self, options: Sequence[FFmpegOptions]) -> list[FFmpegJob]:
        """Queue local ffmpeg operations, one job per input file."""
        jobs: list[FFmpegJob] = []
        for option in options:
            self.debug_log.ffmpeg.info(
                "ffmpeg job requested: %s %s -> %s",
                option.operation.value,
                option.input_path,
                option.output_path,
            )
            jobs.append(self.ffmpeg_manager.add(option))
        return jobs

    async def cancel_ffmpeg_job(self, job_id: str) -> None:
        await self.ffmpeg_manager.cancel(job_id)

    def retry_ffmpeg_job(self, job_id: str) -> FFmpegJob:
        return self.ffmpeg_manager.retry(job_id)

    def clear_finished_ffmpeg_jobs(self) -> int:
        return self.ffmpeg_manager.clear_finished()

    async def _run_ffmpeg_job(
        self, job: FFmpegJob, progress_callback: MediaProgressCallback
    ) -> Path | None:
        report = await self.ensure_dependency_report()
        ffmpeg = report.ffmpeg
        if not ffmpeg.available or ffmpeg.path is None:
            raise FFmpegError(
                "ffmpeg is not available.",
                suggestion=ffmpeg.detail
                or "Install ffmpeg or set tools.ffmpeg_path in config.toml.",
            )
        options = job.options
        try:
            options.output_directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise FFmpegError(
                "Could not create the output folder.",
                suggestion="Choose a folder you can write to and try again.",
                detail=str(exc),
            ) from exc

        ffprobe = resolve_ffprobe(str(ffmpeg.path))
        duration = await probe_duration(
            ffprobe,
            options.input_path,
            logger=self.debug_log.ffmpeg,
        )
        self.debug_log.ffmpeg.info(
            "job %s: starting ffmpeg %s (duration=%s)",
            job.id,
            options.operation.value,
            duration if duration is not None else "unknown",
        )
        result = await run_ffmpeg(
            options,
            str(ffmpeg.path),
            duration_seconds=duration,
            progress_callback=progress_callback,
            logger=self.debug_log.ffmpeg,
        )
        if result.returncode != 0:
            error = ffmpeg_failure(result.stderr, result.returncode)
            self.debug_log.ffmpeg.error("job %s failed: %s", job.id, error.summary)
            if error.detail:
                self.debug_log.ffmpeg.warning("job %s detail: %s", job.id, error.detail)
            raise error
        if not result.output_path.is_file():
            raise FFmpegError(
                "The ffmpeg operation finished but the output file is missing.",
                suggestion="Check the output folder and the Debug tab for details.",
            )
        self.debug_log.ffmpeg.info("job %s completed: %s", job.id, result.output_path)
        return result.output_path

    def apply_settings(self, settings: AppSettings) -> None:
        """Apply saved settings immediately where possible."""
        self.settings = settings
        self.settings_result = SettingsLoadResult(path=self.config_path, settings=settings)
        self.translator = Translator(settings.interface_language)
        if settings.theme in THEMES:
            self.theme = settings.theme
        self.task_manager.set_max_concurrent(settings.max_concurrent_downloads)
        self.debug_log.fetchy.info("settings applied")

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

    def action_show_help(self) -> None:
        """Open the keyboard shortcut reference."""
        self.push_screen(HelpScreen(self.translator))

    async def action_quit(self) -> None:
        """Cancel queued/active downloads and ffmpeg jobs before leaving the app."""
        self.debug_log.fetchy.info("shutting down; cancelling download and ffmpeg tasks")
        await self.task_manager.shutdown()
        await self.ffmpeg_manager.shutdown()
        self.exit()


def main() -> None:
    """Run the Fetchy TUI."""
    FetchyApp().run()
