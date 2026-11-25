"""The Downloads screen."""

from __future__ import annotations

from textual.app import ComposeResult

from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.widgets.empty_state import EmptyState


class DownloadsScreen(FetchyScreen):
    """Placeholder for queued and active download tasks."""

    NAV_ID = "downloads"

    def compose_contents(self) -> ComposeResult:
        yield EmptyState(
            "No downloads yet",
            "Downloads you start will appear here with progress, speed, and status.",
            "Nothing is downloading right now.",
        )
