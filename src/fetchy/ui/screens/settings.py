"""The Settings screen."""

from __future__ import annotations

from textual.app import ComposeResult

from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.widgets.empty_state import EmptyState


class SettingsScreen(FetchyScreen):
    """Placeholder for editable user preferences."""

    NAV_ID = "settings"

    def compose_contents(self) -> ComposeResult:
        config_path = self.fetchy_app.settings_result.path
        yield EmptyState(
            "Settings are not editable yet",
            f"Fetchy reads defaults and optional settings from:\n{config_path}",
            "Editing settings arrives in a later milestone.",
        )
