"""Debug screen with live yt-dlp and ffmpeg diagnostic logs."""

from __future__ import annotations

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.widgets import RichLog, Static

from fetchy.ui.screens.base import FetchyScreen


class DebugScreen(FetchyScreen):
    """Shows recent in-memory logs; the full log file is on disk."""

    NAV_ID = "debug"

    def __init__(self) -> None:
        super().__init__()
        self._last_sequence = 0

    def compose_contents(self) -> ComposeResult:
        debug_log = self.fetchy_app.debug_log
        yield Static(self.t("Debug"), classes="screen-title")
        yield Static(
            self.t("Log file: {path}", path=debug_log.path),
            id="debug-path",
            classes="muted",
            markup=False,
        )
        if debug_log.error:
            yield Static(
                debug_log.error,
                id="debug-error",
                classes="warning",
                markup=False,
            )
        yield Static("", id="debug-status", classes="muted", markup=False)
        yield RichLog(
            id="debug-log",
            wrap=True,
            highlight=False,
            markup=False,
            max_lines=2000,
            min_width=20,
        )

    def on_mount(self) -> None:
        self.refresh_logs()
        self.set_interval(1.0, self._refresh_if_active)

    def on_screen_resume(self, event: events.ScreenResume) -> None:
        super().on_screen_resume(event)
        self.refresh_logs()
        self.query_one("#debug-log", RichLog).focus()

    def _refresh_if_active(self) -> None:
        if self.app.screen is self:
            self.refresh_logs()

    def refresh_logs(self) -> None:
        """Append new in-memory log entries to the visible log."""
        debug_log = self.fetchy_app.debug_log
        entries = debug_log.entries()
        status = self.query_one("#debug-status", Static)
        if not entries:
            status.update(self.t("No log entries yet."))
            return

        first = entries[0]
        last = entries[-1]
        if (
            self._last_sequence == 0
            or last.sequence < self._last_sequence
            or first.sequence > self._last_sequence + 1
        ):
            self.query_one("#debug-log", RichLog).clear()
            self._last_sequence = 0

        new_entries = [entry for entry in entries if entry.sequence > self._last_sequence]
        rich_log = self.query_one("#debug-log", RichLog)
        theme = self.app.current_theme
        source_styles = {
            "yt-dlp": Style(color=theme.success or "green", bold=True),
            "ffmpeg": Style(color=theme.accent or "cyan", bold=True),
            "fetchy": Style(color=theme.primary, bold=True),
        }
        for entry in new_entries:
            line = Text(f"{entry.time} ", style="dim")
            line.append(
                f"{entry.source:<7}",
                style=source_styles.get(entry.source, Style(bold=True)),
            )
            line.append(" ")
            if entry.level in {"ERROR", "CRITICAL"}:
                message_style = Style(color=theme.error or "red")
            elif entry.level == "WARNING":
                message_style = Style(color=theme.warning or "yellow")
            else:
                message_style = Style()
            line.append(entry.message, style=message_style)
            rich_log.write(line)
            self._last_sequence = entry.sequence

        status.update(
            self.t(
                "Showing {count} recent entries (updates every second).",
                count=len(entries),
            )
        )
