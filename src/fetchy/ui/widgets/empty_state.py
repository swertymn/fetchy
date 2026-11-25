"""A calm placeholder for screens that do not have content yet."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Static


class EmptyState(Vertical):
    """A short, honest explanation of why a screen is empty."""

    def __init__(self, title: str, message: str, hint: str = "", *, id: str | None = None) -> None:
        super().__init__(id=id, classes="empty-state")
        self._title = title
        self._message = message
        self._hint = hint

    def compose(self) -> ComposeResult:
        yield Static(self._title, classes="empty-state-title", markup=False)
        yield Static(self._message, classes="empty-state-message", markup=False)
        if self._hint:
            yield Static(self._hint, classes="empty-state-hint", markup=False)
