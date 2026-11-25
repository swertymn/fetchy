"""Visual yt-dlp filename template builder."""

from __future__ import annotations

import re

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Input, Label, ListItem, ListView, Select, Static

from fetchy.core.options import validate_filename_template
from fetchy.domain.errors import DownloadError
from fetchy.services.i18n import Translator

_TOKEN = re.compile(r"%\(([^)]+)\)s")
_TOKEN_LABELS = {
    "%(title)s": "Video title",
    "%(uploader)s": "Channel / author",
    "%(upload_date)s": "Upload date",
    "%(id)s": "Video ID",
    "%(resolution)s": "Resolution",
    "%(ext)s": "File extension",
}
_PREVIEW_VALUES = {
    "title": "Sample video title",
    "uploader": "Sample Channel",
    "upload_date": "2026-11-25",
    "id": "abc123",
    "resolution": "1080p",
    "ext": "mp4",
}


class FilenameBuilder(Vertical):
    """Build a flat filename template from named fields."""

    def __init__(self, template: str, translator: Translator) -> None:
        super().__init__(id="filename-builder")
        self._translator = translator
        self._initial_template = template
        self._tokens = _TOKEN.findall(template)
        self._selected_index = 0
        self._updating_manual = False

    def compose(self) -> ComposeResult:
        t = self._translator.t
        yield Static(t("Add field"), classes="field-label")
        with Horizontal(id="filename-add-row"):
            yield Select(
                [(t(_TOKEN_LABELS[token]), token) for token in _TOKEN_LABELS],
                allow_blank=False,
                value="%(title)s",
                id="filename-field-select",
                compact=True,
            )
            yield Button(t("Add"), id="filename-add")

        yield ListView(id="filename-tokens")
        with Horizontal(id="filename-order-actions"):
            yield Button(t("Move up"), id="filename-up")
            yield Button(t("Move down"), id="filename-down")
            yield Button(t("Remove"), id="filename-remove")

        yield Static(t("Manual template"), classes="field-label")
        yield Input(
            value=self._initial_template,
            id="filename-manual",
            compact=True,
        )
        yield Static("", id="filename-preview", classes="muted", markup=False)

    def on_mount(self) -> None:
        self._refresh_tokens()
        self._update_preview(self.value())

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "filename-add":
            select = self.query_one("#filename-field-select", Select)
            token = select.value
            if isinstance(token, str):
                self._tokens.append(token)
                self._apply_tokens()
        elif event.button.id == "filename-up":
            self._move(-1)
        elif event.button.id == "filename-down":
            self._move(1)
        elif (
            event.button.id == "filename-remove"
            and self._tokens
            and 0 <= self._selected_index < len(self._tokens)
        ):
            del self._tokens[self._selected_index]
            self._selected_index = max(0, self._selected_index - 1)
            self._apply_tokens()

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if event.list_view.id == "filename-tokens" and event.list_view.index is not None:
            self._selected_index = event.list_view.index

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id != "filename-manual" or self._updating_manual:
            return
        self._tokens = _TOKEN.findall(event.value)
        self._refresh_tokens()
        self._update_preview(event.value)

    def value(self) -> str:
        """Return the manually editable template string."""
        return self.query_one("#filename-manual", Input).value.strip()

    def set_template(self, template: str) -> None:
        self._updating_manual = True
        try:
            self.query_one("#filename-manual", Input).value = template
        finally:
            self._updating_manual = False
        self._tokens = _TOKEN.findall(template)
        self._refresh_tokens()
        self._update_preview(template)

    def _move(self, direction: int) -> None:
        if not self._tokens:
            return
        target = self._selected_index + direction
        if not 0 <= target < len(self._tokens):
            return
        self._tokens[self._selected_index], self._tokens[target] = (
            self._tokens[target],
            self._tokens[self._selected_index],
        )
        self._selected_index = target
        self._apply_tokens()

    def _apply_tokens(self) -> None:
        template = " ".join(self._tokens)
        self._updating_manual = True
        try:
            self.query_one("#filename-manual", Input).value = template
        finally:
            self._updating_manual = False
        self._refresh_tokens()
        self._select_index()
        self._update_preview(template)

    def _refresh_tokens(self) -> None:
        t = self._translator.t
        list_view = self.query_one("#filename-tokens", ListView)
        list_view.clear()
        for token in self._tokens:
            label = _TOKEN_LABELS.get(token, token)
            list_view.append(ListItem(Label(t(label))))
        self._select_index()

    def _select_index(self) -> None:
        list_view = self.query_one("#filename-tokens", ListView)
        if self._tokens:
            index = min(self._selected_index, len(self._tokens) - 1)
            list_view.index = index
            self._selected_index = index
        else:
            self._selected_index = 0

    def _update_preview(self, template: str) -> None:
        t = self._translator.t
        status = self.query_one("#filename-preview", Static)
        try:
            validate_filename_template(template)
        except DownloadError as exc:
            status.update(exc.summary)
            status.set_class(True, "inspect-error")
            return
        if not template:
            status.update(t("Enter a filename template."))
            status.set_class(True, "inspect-error")
            return
        preview = _TOKEN.sub(
            lambda match: _PREVIEW_VALUES.get(match.group(1), match.group(0)),
            template,
        )
        status.update(t("Preview: {name}", name=preview))
        status.set_class(False, "inspect-error")
