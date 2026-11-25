"""Fetchy application entry point and root Textual app."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from textual.app import App, ComposeResult
from textual.widgets import Footer, Header, Static

from fetchy import __version__


def _installed_version() -> str:
    """Return the installed package version, or the source version when not installed."""
    try:
        return version("fetchy")
    except PackageNotFoundError:
        return __version__


class FetchyApp(App[None]):
    """Root application. Screens arrive in later milestones."""

    TITLE = "Fetchy"
    SUB_TITLE = f"v{_installed_version()}"

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(
            "Fetchy is ready.\n\n"
            "A keyboard-first YouTube downloader built on yt-dlp.\n"
            "Screens and download workflow arrive in the next milestones.",
            id="welcome",
        )
        yield Footer()


def main() -> None:
    """Run the Fetchy TUI."""
    FetchyApp().run()
