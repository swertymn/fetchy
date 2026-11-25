"""The History screen."""

from __future__ import annotations

from textual.app import ComposeResult

from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.widgets.empty_state import EmptyState


class HistoryScreen(FetchyScreen):
    """Placeholder for persisted download history."""

    NAV_ID = "history"

    def compose_contents(self) -> ComposeResult:
        yield EmptyState(
            "No history yet",
            "Completed, failed, and cancelled downloads will be listed here.",
            "History is stored locally on this machine.",
        )
