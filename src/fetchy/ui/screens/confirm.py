"""Small modal confirmation dialog."""

from __future__ import annotations

from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from fetchy.services.i18n import Translator


class ConfirmScreen(ModalScreen[bool]):
    """A blocking yes/no dialog with an explicit cancel path."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "cancel", "Cancel", key_display="Esc"),
    ]

    def __init__(
        self,
        title: str,
        message: str,
        *,
        confirm_label: str = "Confirm",
        translator: Translator | None = None,
    ) -> None:
        super().__init__()
        self._title = title
        self._message = message
        self._confirm_label = confirm_label
        self._translator = translator

    def compose(self) -> ComposeResult:
        cancel_label = self._translator.t("Cancel") if self._translator is not None else "Cancel"
        with Vertical(id="confirm-dialog"):
            yield Static(self._title, id="confirm-title", markup=False)
            yield Static(self._message, id="confirm-message", markup=False)
            with Horizontal(id="confirm-actions"):
                yield Button(cancel_label, id="confirm-cancel")
                yield Button(
                    self._confirm_label,
                    id="confirm-yes",
                    variant="error",
                )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "confirm-yes")

    def action_cancel(self) -> None:
        self.dismiss(False)
