"""Primary navigation between Fetchy's screens."""

from __future__ import annotations

from textual.widgets import Tab, Tabs

from fetchy.services.i18n import Translator

NAV_ITEMS: tuple[tuple[str, str], ...] = (
    ("dashboard", "Dashboard"),
    ("downloads", "Downloads"),
    ("history", "History"),
    ("settings", "Settings"),
    ("about", "About"),
    ("debug", "Debug"),
    ("ffmpeg", "FFmpeg"),
)


class Navigation(Tabs):
    """A row of tabs that switches between primary screens."""

    def __init__(self, active: str, translator: Translator) -> None:
        super().__init__(
            *(Tab(translator.t(label), id=screen_id) for screen_id, label in NAV_ITEMS),
            active=active,
            id="navigation",
        )
        self._active_screen = active

    def on_tabs_tab_activated(self, event: Tabs.TabActivated) -> None:
        screen_id = event.tab.id
        if screen_id is None or screen_id == self._active_screen:
            return
        self._active_screen = screen_id
        self.app.switch_screen(screen_id)

    def sync_active(self, screen_id: str) -> None:
        """Show the given screen as selected without triggering navigation."""
        if self._active_screen == screen_id and self.active == screen_id:
            return
        self._active_screen = screen_id
        self.active = screen_id
