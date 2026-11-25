"""The Downloads screen: state and truthful progress for the active download."""

from __future__ import annotations

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Static

from fetchy.domain.enums import DownloadState
from fetchy.domain.models import DownloadSnapshot
from fetchy.ui.formatting import (
    format_bytes,
    format_download_state,
    format_eta,
    format_speed,
)
from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.widgets.empty_state import EmptyState

_BAR_WIDTH = 30


class DownloadsScreen(FetchyScreen):
    """Shows the single active/completed download for this milestone."""

    NAV_ID = "downloads"

    def compose_contents(self) -> ComposeResult:
        yield Static("Downloads", classes="screen-title")
        yield EmptyState(
            "No downloads yet",
            "Downloads you start will appear here with progress, speed, and status.",
            "Nothing is downloading right now.",
            id="download-empty",
        )
        with Vertical(id="download-details"):
            yield Static("", id="download-title", classes="media-title", markup=False)
            yield Static("", id="download-meta", classes="muted", markup=False)
            yield Static("", id="download-bar", markup=False)
            yield Static("", id="download-stats", classes="muted", markup=False)
            yield Static("", id="download-path", classes="muted", markup=False)
            yield Static("", id="download-error", classes="warning", markup=False)
            yield Static("", id="download-note", classes="muted", markup=False)

    def on_mount(self) -> None:
        self.watch(
            self.fetchy_app,
            "download_snapshot",
            self._on_snapshot_changed,
            init=False,
        )
        self._render_snapshot(self.fetchy_app.download_snapshot)

    def on_screen_resume(self, event: events.ScreenResume) -> None:
        super().on_screen_resume(event)
        self._render_snapshot(self.fetchy_app.download_snapshot)

    def _on_snapshot_changed(
        self, old: DownloadSnapshot | None, new: DownloadSnapshot | None
    ) -> None:
        self._render_snapshot(new)

    def _render_snapshot(self, snapshot: DownloadSnapshot | None) -> None:
        empty = self.query_one("#download-empty", EmptyState)
        details = self.query_one("#download-details", Vertical)
        if snapshot is None:
            empty.display = True
            details.display = False
            return

        empty.display = False
        details.display = True

        title = snapshot.title or snapshot.url
        self.query_one("#download-title", Static).update(title)

        theme = self.app.current_theme
        state_styles = {
            DownloadState.COMPLETED: Style(color=theme.success or "green", bold=True),
            DownloadState.FAILED: Style(color=theme.error or "red", bold=True),
            DownloadState.CANCELLED: Style(color=theme.warning or "yellow", bold=True),
            DownloadState.DOWNLOADING: Style(color=theme.primary, bold=True),
            DownloadState.STARTING: Style(color=theme.primary, bold=True),
        }
        meta = Text()
        if snapshot.mode is not None:
            meta.append(snapshot.mode.value.capitalize(), style="dim")
            meta.append("  |  ", style="dim")
        meta.append(
            format_download_state(snapshot.state),
            style=state_styles[snapshot.state],
        )
        self.query_one("#download-meta", Static).update(meta)

        progress = snapshot.progress
        percent = progress.percent if progress is not None else None
        if percent is not None:
            filled = round(percent / 100 * _BAR_WIDTH)
            suffix = " (estimated)" if progress is not None and progress.total_is_estimate else ""
            bar = f"[{'#' * filled}{'-' * (_BAR_WIDTH - filled)}] {percent:5.1f}%{suffix}"
        elif snapshot.state in {DownloadState.STARTING, DownloadState.DOWNLOADING}:
            bar = "Waiting for progress..."
        else:
            bar = ""
        bar_widget = self.query_one("#download-bar", Static)
        bar_widget.update(bar)
        bar_widget.display = bool(bar)

        stats_parts: list[str] = []
        if progress is not None:
            if progress.downloaded_bytes is not None:
                downloaded = f"Downloaded {format_bytes(progress.downloaded_bytes)}"
                if progress.total_bytes is not None:
                    total_label = "~" if progress.total_is_estimate else ""
                    downloaded += f" of {total_label}{format_bytes(progress.total_bytes)}"
                stats_parts.append(downloaded)
            if progress.speed_bytes_per_second is not None:
                stats_parts.append(f"Speed {format_speed(progress.speed_bytes_per_second)}")
            if progress.eta_seconds is not None:
                stats_parts.append(f"ETA {format_eta(progress.eta_seconds)}")
        stats_widget = self.query_one("#download-stats", Static)
        stats_widget.update("  |  ".join(stats_parts))
        stats_widget.display = bool(stats_parts)

        if snapshot.state is DownloadState.COMPLETED:
            if snapshot.output_path is not None:
                path_text = f"Saved to: {snapshot.output_path}"
            else:
                path_text = "The output path could not be determined."
        else:
            path_text = ""
        path_widget = self.query_one("#download-path", Static)
        path_widget.update(path_text)
        path_widget.display = bool(path_text)

        if snapshot.state is DownloadState.FAILED:
            error_text = snapshot.error_summary or "The download failed."
            if snapshot.error_suggestion:
                error_text += f"\n{snapshot.error_suggestion}"
        else:
            error_text = ""
        error_widget = self.query_one("#download-error", Static)
        error_widget.update(error_text)
        error_widget.display = bool(error_text)

        if snapshot.state in {DownloadState.STARTING, DownloadState.DOWNLOADING}:
            note = "Keep Fetchy open; quitting stops the download."
        else:
            note = ""
        note_widget = self.query_one("#download-note", Static)
        note_widget.update(note)
        note_widget.display = bool(note)
