"""Shared application shell for Fetchy's primary screens."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from textual import events
from textual.app import ComposeResult
from textual.containers import Container
from textual.screen import Screen
from textual.widgets import Footer, Static

from fetchy.ui.bindings import localize_bindings
from fetchy.ui.widgets.active_download import ActiveDownloadBar
from fetchy.ui.widgets.header import AppHeader
from fetchy.ui.widgets.navigation import Navigation

if TYPE_CHECKING:
    from fetchy.app import FetchyApp

MIN_WIDTH = 50
MIN_HEIGHT = 12
NARROW_WIDTH = 70


class FetchyScreen(Screen[None]):
    """Primary screen with the shared header, navigation, content area, and footer."""

    NAV_ID = ""

    @property
    def fetchy_app(self) -> FetchyApp:
        """The running Fetchy application."""
        return cast("FetchyApp", self.app)

    def compose(self) -> ComposeResult:
        self._bindings = localize_bindings(self._bindings, self.fetchy_app.translator)
        yield AppHeader()
        yield Navigation(
            active=self.NAV_ID,
            translator=self.fetchy_app.translator,
        )
        with Container(id="content"):
            yield from self.compose_contents()
        if self.NAV_ID != "downloads":
            yield ActiveDownloadBar(self.fetchy_app.translator)
        yield Footer()
        yield Static(
            self.t(
                "Terminal too small\n\nResize to at least {width} x {height}.",
                width=MIN_WIDTH,
                height=MIN_HEIGHT,
            ),
            id="terminal-too-small",
            markup=False,
        )

    def t(self, text: str, **values: object) -> str:
        """Translate interface text using the application language."""
        return self.fetchy_app.translator.t(text, **values)

    def compose_contents(self) -> ComposeResult:
        """Yield the screen-specific content. Subclasses must override this method."""
        raise NotImplementedError

    def on_screen_resume(self, event: events.ScreenResume) -> None:
        """Sync the navigation state when a cached screen becomes current again."""
        self.query_one(Navigation).sync_active(self.NAV_ID)

    def on_resize(self, event: events.Resize) -> None:
        self.set_class(
            event.size.width < MIN_WIDTH or event.size.height < MIN_HEIGHT,
            "too-small",
        )
        self.set_class(event.size.width < NARROW_WIDTH, "narrow")
