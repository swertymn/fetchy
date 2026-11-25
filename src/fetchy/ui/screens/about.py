"""The About and diagnostics screen."""

from __future__ import annotations

import platform

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Static

from fetchy import installed_version
from fetchy.ui.screens.base import FetchyScreen


class AboutScreen(FetchyScreen):
    """Build information and, later, dependency diagnostics."""

    NAV_ID = "about"

    def compose_contents(self) -> ComposeResult:
        yield Static("About Fetchy", classes="screen-title")

        with Horizontal(classes="info-row"):
            yield Static("Version", classes="info-label")
            yield Static(installed_version(), classes="info-value", id="about-version")

        with Horizontal(classes="info-row"):
            yield Static("Python", classes="info-label")
            yield Static(platform.python_version(), classes="info-value")

        yield Static("Diagnostics", classes="section-title")
        yield Static(
            "yt-dlp and ffmpeg detection, executable paths, and log locations "
            "will be shown here once diagnostics are implemented.",
            classes="muted",
        )
