"""Playlist entry selection with search and bulk actions."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Input, SelectionList, Static
from textual.widgets.selection_list import Selection

from fetchy.domain.models import PlaylistEntry
from fetchy.services.i18n import Translator
from fetchy.ui.formatting import format_duration


class PlaylistSelection(Vertical):
    """Choose which playlist entries become download tasks."""

    def __init__(self, translator: Translator) -> None:
        super().__init__(id="playlist-selection")
        self._translator = translator
        self._entries: tuple[PlaylistEntry, ...] = ()
        self._visible_indices: tuple[int, ...] = ()
        self._selected: set[int] = set()
        self._building = False

    def compose(self) -> ComposeResult:
        t = self._translator.t
        yield Static(t("Playlist"), classes="section-title")
        yield Input(
            placeholder=t("Search playlist"),
            id="playlist-search",
            compact=True,
        )
        yield SelectionList[int](id="playlist-list")
        with Horizontal(id="playlist-bulk-actions"):
            yield Button(t("Select all"), id="playlist-select-all")
            yield Button(t("Clear selection"), id="playlist-clear")
        yield Static("", id="playlist-selected-count", classes="muted", markup=False)
        with Horizontal(id="playlist-start-actions"):
            yield Button(
                t("Download selected"),
                id="start-playlist-button",
                variant="primary",
                disabled=True,
            )

    def set_entries(self, entries: tuple[PlaylistEntry, ...]) -> None:
        self._entries = entries
        self._selected.clear()
        self.query_one("#playlist-search", Input).value = ""
        self._rebuild()
        self.display = bool(entries)

    def selected_entries(self) -> tuple[PlaylistEntry, ...]:
        return tuple(entry for index, entry in enumerate(self._entries) if index in self._selected)

    def selected_count(self) -> int:
        return len(self._selected)

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "playlist-search":
            self._rebuild()

    def on_selection_list_selected_changed(self, event: SelectionList.SelectedChanged[int]) -> None:
        if not self._building:
            self._sync_selected()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "playlist-select-all":
            self.query_one("#playlist-list", SelectionList).select_all()
            self._sync_selected()
        elif event.button.id == "playlist-clear":
            self._selected.clear()
            self._rebuild()

    def _rebuild(self) -> None:
        t = self._translator.t
        query = self.query_one("#playlist-search", Input).value.strip().lower()
        visible: list[int] = []
        selections: list[Selection[int]] = []
        for index, entry in enumerate(self._entries):
            haystack = f"{entry.title or ''} {entry.uploader or ''}".lower()
            if query and query not in haystack:
                continue
            visible.append(index)
            title = entry.title or entry.url
            details = " · ".join(
                part
                for part in (
                    format_duration(entry.duration_seconds),
                    entry.uploader,
                )
                if part and part != t("Unknown")
            )
            prompt = f"{title}  ({details})" if details else title
            selections.append(
                Selection(
                    prompt,
                    index,
                    initial_state=index in self._selected,
                )
            )

        self._building = True
        try:
            selection_list = self.query_one("#playlist-list", SelectionList)
            selection_list.clear_options()
            if selections:
                selection_list.add_options(selections)
        finally:
            self._building = False
        self._visible_indices = tuple(visible)
        self._update_count()

    def _sync_selected(self) -> None:
        selection_list = self.query_one("#playlist-list", SelectionList)
        chosen = set(selection_list.selected)
        for index in self._visible_indices:
            if index in chosen:
                self._selected.add(index)
            else:
                self._selected.discard(index)
        self._update_count()

    def _update_count(self) -> None:
        count = len(self._selected)
        total = len(self._entries)
        self.query_one("#playlist-selected-count", Static).update(
            self._translator.t(
                "Selected {count} of {total} items.",
                count=count,
                total=total,
            )
        )
        button = self.query_one("#start-playlist-button", Button)
        button.disabled = count == 0
        label = self._translator.t("Download selected")
        button.label = f"{label} ({count})" if count else label
