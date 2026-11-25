"""Simple filename template editor with a list of available fields."""

from __future__ import annotations

import re

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Input, Label, ListItem, ListView, Static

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
_FIELD_TOKENS = tuple(_TOKEN_LABELS)
_PREVIEW_VALUES = {
    "title": "Sample video title",
    "uploader": "Sample Channel",
    "upload_date": "2026-11-25",
    "id": "abc123",
    "resolution": "1080p",
    "ext": "mp4",
}


class FilenameBuilder(Vertical):
    """Edit a flat filename template, with clickable field names above it."""

    def __init__(self, template: str, translator: Translator) -> None:
        super().__init__(id="filename-builder")
        self._translator = translator
        self._initial_template = template

    def compose(self) -> ComposeResult:
        t = self._translator.t
        yield Static(t("Available fields"), classes="field-label")
        yield Static(
            t("Select a field to add it to the template."),
            classes="muted",
        )
        yield ListView(
            *(ListItem(Label(f"{t(_TOKEN_LABELS[token])} — {token}")) for token in _FIELD_TOKENS),
            id="filename-fields",
        )
        yield Static(t("Filename template"), classes="field-label")
        yield Input(
            value=self._initial_template,
            id="filename-manual",
            compact=True,
        )
        yield Static("", id="filename-preview", classes="muted", markup=False)

    def on_mount(self) -> None:
        self._update_preview(self.value())

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.list_view.id != "filename-fields":
            return
        index = event.list_view.index
        if index is None or not 0 <= index < len(_FIELD_TOKENS):
            return
        token = _FIELD_TOKENS[index]
        input_widget = self.query_one("#filename-manual", Input)
        current = input_widget.value.rstrip()
        template = f"{current} {token}" if current else token
        input_widget.value = template
        input_widget.cursor_position = len(template)
        self._update_preview(template)

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "filename-manual":
            self._update_preview(event.value)

    def value(self) -> str:
        """Return the editable template string."""
        return self.query_one("#filename-manual", Input).value.strip()

    def set_template(self, template: str) -> None:
        self.query_one("#filename-manual", Input).value = template
        self._update_preview(template)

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
