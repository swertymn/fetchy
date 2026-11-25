"""The Settings screen."""

from __future__ import annotations

from textual.app import ComposeResult

from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.widgets.empty_state import EmptyState


class SettingsScreen(FetchyScreen):
    """Placeholder for user preferences."""

    NAV_ID = "settings"

    def compose_contents(self) -> ComposeResult:
        yield EmptyState(
            "Settings are not available yet",
            "Defaults for quality, audio format, destination, and tools will be configured here.",
            "This build does not read or write a configuration file yet.",
        )
