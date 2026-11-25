"""Fetchy application entry point and root Textual app."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, ClassVar

from textual.app import App
from textual.binding import Binding, BindingType
from textual.screen import Screen
from textual.theme import Theme

from fetchy import installed_version
from fetchy.ui.screens import (
    AboutScreen,
    DashboardScreen,
    DownloadsScreen,
    HistoryScreen,
    SettingsScreen,
)

FETCHY_THEME = Theme(
    name="fetchy",
    primary="#7aa2f7",
    secondary="#5b6b8c",
    accent="#73daca",
    warning="#e0af68",
    error="#f7768e",
    success="#9ece6a",
    foreground="#c8d0e0",
    background="#0f1117",
    surface="#151923",
    panel="#1c2230",
    boost="#2a3245",
    dark=True,
)


class FetchyApp(App[None]):
    """Root application: wires the primary screens and global navigation."""

    TITLE = "Fetchy"
    SUB_TITLE = f"v{installed_version()}"
    CSS_PATH = "ui/styles/app.tcss"
    ENABLE_COMMAND_PALETTE = False
    SCREENS: ClassVar[dict[str, Callable[[], Screen[Any]]]] = {
        "dashboard": DashboardScreen,
        "downloads": DownloadsScreen,
        "history": HistoryScreen,
        "settings": SettingsScreen,
        "about": AboutScreen,
    }
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("f10", "quit", "Quit", key_display="F10", priority=True),
        Binding("1", "switch_screen('dashboard')", "Dashboard"),
        Binding("2", "switch_screen('downloads')", "Downloads"),
        Binding("3", "switch_screen('history')", "History"),
        Binding("4", "switch_screen('settings')", "Settings"),
        Binding("5", "switch_screen('about')", "About"),
        Binding("0", "quit", "Quit", show=False, priority=True),
        Binding("q", "quit", "Quit", show=False, priority=True),
        Binding("ctrl+q", "quit", "Quit", show=False, priority=True),
        Binding("ctrl+c", "quit", "Quit", show=False, priority=True),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.register_theme(FETCHY_THEME)
        self.theme = FETCHY_THEME.name

    def on_mount(self) -> None:
        self.push_screen("dashboard")


def main() -> None:
    """Run the Fetchy TUI."""
    FetchyApp().run()
