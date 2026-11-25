"""The About and diagnostics screen."""

from __future__ import annotations

import platform

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Static

from fetchy import installed_version
from fetchy.domain.models import DependencyReport
from fetchy.ui.screens.base import FetchyScreen


class AboutScreen(FetchyScreen):
    """Build information, dependency diagnostics, and application paths."""

    NAV_ID = "about"

    def compose_contents(self) -> ComposeResult:
        app = self.fetchy_app
        result = app.settings_result

        yield Static("About Fetchy", classes="screen-title")

        with Horizontal(classes="info-row"):
            yield Static("Version", classes="info-label")
            yield Static(installed_version(), classes="info-value", id="about-version")

        with Horizontal(classes="info-row"):
            yield Static("Python", classes="info-label")
            yield Static(platform.python_version(), classes="info-value")

        with Horizontal(classes="info-row"):
            yield Static("Created by", classes="info-label")
            yield Static("swertykk", classes="info-value", id="about-author")

        yield Static("Diagnostics", classes="section-title")
        yield Static(
            "Checking yt-dlp and ffmpeg...",
            classes="muted",
            id="about-dependencies",
        )

        yield Static("Locations", classes="section-title")
        with Horizontal(classes="info-row"):
            yield Static("Config", classes="info-label")
            yield Static(
                str(result.path), classes="info-value", id="about-config-path", markup=False
            )
        with Horizontal(classes="info-row"):
            yield Static("Data", classes="info-label")
            yield Static(str(app.paths.data_dir), classes="info-value", markup=False)
        with Horizontal(classes="info-row"):
            yield Static("History DB", classes="info-label")
            yield Static(str(app.paths.history_db), classes="info-value", markup=False)
        with Horizontal(classes="info-row"):
            yield Static("Cache", classes="info-label")
            yield Static(str(app.paths.cache_dir), classes="info-value", markup=False)
        with Horizontal(classes="info-row"):
            yield Static("Log file", classes="info-label")
            yield Static(str(app.paths.log_file), classes="info-value", markup=False)

        problem = result.error
        if problem is None and result.warnings:
            problem = "\n".join(result.warnings)
        if problem:
            yield Static(
                f"Configuration warning: {problem}",
                classes="warning",
                id="about-config-warning",
                markup=False,
            )

    def on_mount(self) -> None:
        self._refresh_dependencies()

    def on_screen_resume(self, event: events.ScreenResume) -> None:
        super().on_screen_resume(event)
        self._refresh_dependencies()

    def _refresh_dependencies(self) -> None:
        self.run_worker(
            self._load_dependencies(),
            group=f"dependencies-{self.NAV_ID}",
            exit_on_error=False,
        )

    async def _load_dependencies(self) -> None:
        report = await self.fetchy_app.ensure_dependency_report()
        self.query_one("#about-dependencies", Static).update(self._format_dependencies(report))

    def _format_dependencies(self, report: DependencyReport) -> Text:
        theme = self.app.current_theme
        available = Style(color=theme.success or "green", bold=True)
        missing = Style(color=theme.error or "red", bold=True)

        text = Text()
        for index, status in enumerate((report.yt_dlp, report.ffmpeg)):
            if index:
                text.append("\n")
            text.append(status.name, style="bold")
            text.append("  ")
            if status.available:
                text.append("available", style=available)
                if status.version:
                    text.append(f" ({status.version})", style="dim")
                if status.path:
                    text.append(f"\n  {status.path}", style="dim")
            else:
                text.append("not found", style=missing)
                if status.detail:
                    text.append(f"\n  {status.detail}", style="dim")
        return text
