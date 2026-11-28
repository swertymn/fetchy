"""Compact dependency status shown on the Dashboard."""

from __future__ import annotations

from rich.style import Style
from rich.text import Text
from textual.widgets import Static

from fetchy.domain.models import DependencyReport


class DependencySummary(Static):
    """A one-line summary of yt-dlp and ffmpeg availability."""

    def __init__(self) -> None:
        super().__init__(
            Text("Checking yt-dlp, ffmpeg, and JavaScript runtime...", style="dim"),
            id="dependency-summary",
            classes="dependency-summary",
        )

    def show_report(self, report: DependencyReport) -> None:
        theme = self.app.current_theme
        available = Style(color=theme.success or "green", bold=True)
        missing = Style(color=theme.error or "red", bold=True)

        text = Text()
        for index, status in enumerate(report.statuses):
            if index:
                text.append("    ", style="dim")
            text.append(f"{status.name} ", style="dim")
            if status.available:
                text.append(status.version or "available", style=available)
            else:
                text.append("not found", style=missing)

        if not report.all_available or (
            report.js_runtime is not None and not report.js_runtime.available
        ):
            text.append("    See About for setup.", style="dim")
        self.update(text)
