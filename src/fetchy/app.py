"""Fetchy application entry point and root Textual app."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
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
from fetchy.core.url_inspector import inspect_url
from fetchy.domain.enums import ContentKind, DownloadState
from fetchy.domain.errors import DownloadError, InspectionError
from fetchy.domain.models import (
    DependencyReport,
    DependencyStatus,
    DownloadOptions,
    DownloadProgress,
    DownloadSnapshot,
    MediaInfo,
)
from fetchy.services.debug_log import DebugLog
from fetchy.services.dependencies import detect_dependencies
from fetchy.services.platform import AppPaths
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
    download_snapshot: reactive[DownloadSnapshot | None] = reactive(None, init=False)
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
        self._download_active = False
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

    def start_download(self, media: MediaInfo, options: DownloadOptions) -> None:
        """Start the single active download shown on the Downloads screen."""
        if self._download_active:
            raise DownloadError(
                "A download is already running.",
                suggestion="Wait for it to finish before starting another one.",
            )
        if media.content_kind is ContentKind.PLAYLIST:
            raise DownloadError(
                "Playlist downloads are not available yet.",
                suggestion="Inspect a single video link to download it.",
            )

        self._download_active = True
        self.download_snapshot = DownloadSnapshot(
            state=DownloadState.STARTING,
            url=media.url,
            title=media.title,
            mode=options.mode,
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
        self.run_worker(
            self._run_download(media, options),
            group="download",
            exclusive=True,
            exit_on_error=False,
        )

    async def _run_download(self, media: MediaInfo, options: DownloadOptions) -> None:
        try:
            report = await self.ensure_dependency_report()
            yt_dlp = report.yt_dlp
            if not yt_dlp.available or yt_dlp.path is None:
                raise DownloadError(
                    "yt-dlp is not available.",
                    suggestion=yt_dlp.detail
                    or "Install yt-dlp or set tools.yt_dlp_path in config.toml.",
                )
            self.debug_log.ffmpeg.info(
                "ffmpeg required=%s available=%s version=%s",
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

            self._update_download(state=DownloadState.DOWNLOADING)
            result = await download_media(
                media.url,
                options,
                str(yt_dlp.path),
                progress_callback=self._on_download_progress,
                logger=self.debug_log.yt_dlp,
            )
            if result.returncode != 0:
                if "ffmpeg" in result.stderr.lower():
                    self.debug_log.ffmpeg.warning(
                        "yt-dlp reported ffmpeg output:\n%s", result.stderr
                    )
                raise download_failure(result.stderr, result.returncode)

            self._update_download(
                state=DownloadState.COMPLETED,
                output_path=result.output_path,
                error_summary=None,
                error_suggestion=None,
            )
            self.debug_log.fetchy.info(
                "download completed: %s", result.output_path or "(path unknown)"
            )
        except DownloadError as exc:
            self.debug_log.fetchy.error("download failed: %s", exc.summary)
            if exc.detail:
                self.debug_log.yt_dlp.warning("download detail: %s", exc.detail)
            self._update_download(
                state=DownloadState.FAILED,
                error_summary=exc.summary,
                error_suggestion=exc.suggestion,
            )
        except asyncio.CancelledError:
            self.debug_log.fetchy.warning("download cancelled")
            self._update_download(state=DownloadState.CANCELLED)
            raise
        except Exception as exc:
            self.log(f"Download failed: {type(exc).__name__}: {exc}")
            self.debug_log.fetchy.error(
                "unexpected download failure: %s: %s", type(exc).__name__, exc
            )
            self._update_download(
                state=DownloadState.FAILED,
                error_summary="The download failed.",
                error_suggestion="Check the destination folder and try again.",
            )
        finally:
            self._download_active = False

    def _on_download_progress(self, progress: DownloadProgress) -> None:
        self._update_download(progress=progress)

    def _update_download(
        self,
        *,
        state: DownloadState | None = None,
        progress: DownloadProgress | None = None,
        output_path: Path | None = None,
        error_summary: str | None = None,
        error_suggestion: str | None = None,
    ) -> None:
        current = self.download_snapshot
        if current is None:
            return
        self.download_snapshot = replace(
            current,
            state=current.state if state is None else state,
            progress=current.progress if progress is None else progress,
            output_path=current.output_path if output_path is None else output_path,
            error_summary=error_summary,
            error_suggestion=error_suggestion,
        )


def main() -> None:
    """Run the Fetchy TUI."""
    FetchyApp().run()
