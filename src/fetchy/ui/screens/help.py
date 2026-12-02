"""Keyboard shortcut reference dialog."""

from __future__ import annotations

from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from fetchy.services.i18n import Translator


class HelpScreen(ModalScreen[None]):
    """A readable reference for global and screen-specific keys."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "close", "Close", key_display="Esc"),
    ]

    def __init__(self, translator: Translator) -> None:
        super().__init__()
        self._translator = translator

    def compose(self) -> ComposeResult:
        t = self._translator.t
        with Vertical(id="help-dialog"):
            yield Static(t("Keyboard shortcuts"), id="help-title")
            yield Static(
                t(
                    "Global\n"
                    "  1-7          Dashboard, Downloads, History, Settings, About, Debug, FFmpeg\n"
                    "  Tab / Shift+Tab   Move focus between navigation and content\n"
                    "  Left / Right Move between navigation tabs\n"
                    "  ?            Show this help\n"
                    "  F10 / 0 / q  Quit\n\n"
                    "Dashboard\n"
                    "  Enter        Inspect the URL\n"
                    "  Esc          Back from media details\n\n"
                    "Downloads\n"
                    "  o            Open the completed output\n"
                    "  y / u        Copy output path / source URL\n"
                    "  c / r / d    Cancel, retry, or delete the selected task\n"
                    "  a            Cancel all downloads\n"
                    "  Ctrl+Up/Down Move a queued task up or down\n\n"
                    "History\n"
                    "  o / r        Open output or retry the selected record\n"
                    "  y / u        Copy output path / source URL\n"
                    "  e            Export history to CSV\n"
                    "  x            Clear history (records only)\n\n"
                    "FFmpeg\n"
                    "  Add files... Choose files, filter by extension, or add a folder\n"
                    "  Start job    Queue one job per selected file\n"
                    "  Trim         Optional start/end applied to every job"
                ),
                id="help-body",
                markup=False,
            )
            yield Button(t("Close"), id="help-close", variant="primary")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "help-close":
            self.dismiss(None)

    def action_close(self) -> None:
        self.dismiss(None)
