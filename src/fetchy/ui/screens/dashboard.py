"""The Dashboard screen: the starting point for a download."""

from __future__ import annotations

from textual.app import ComposeResult

from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.widgets.empty_state import EmptyState


class DashboardScreen(FetchyScreen):
    """Entry screen. URL inspection and download setup arrive in later milestones."""

    NAV_ID = "dashboard"

    def compose_contents(self) -> ComposeResult:
        yield EmptyState(
            "Start a download",
            "Paste a YouTube link to inspect the video or audio before downloading.",
            "Download setup is not available in this build yet.",
        )
