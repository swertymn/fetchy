"""Modal file picker with extension filtering and multi-selection."""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, Select, SelectionList, Static
from textual.widgets.selection_list import Selection

from fetchy.core.ffmpeg_files import MAX_FILES, collect_files, parse_extension_filter
from fetchy.services.i18n import Translator


class FilePickerScreen(ModalScreen[tuple[Path, ...] | None]):
    """Choose one or more files from a directory, optionally filtered by extension."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "cancel", "Cancel", key_display="Esc"),
    ]

    def __init__(
        self,
        start_directory: Path,
        translator: Translator,
        *,
        extensions: str = "",
    ) -> None:
        super().__init__()
        self._start_directory = start_directory
        self._translator = translator
        self._extensions = extensions
        self._files: tuple[Path, ...] = ()
        self._selected_paths: set[str] = set()
        self._building = False

    def compose(self) -> ComposeResult:
        t = self._translator.t
        with Vertical(id="file-picker-dialog"):
            yield Static(t("Choose files"), id="file-picker-title")
            with Horizontal(id="file-picker-path-row"):
                yield Input(
                    value=str(self._start_directory),
                    id="picker-path",
                    compact=True,
                )
                yield Button(t("Go"), id="picker-go")
                yield Button(t("Up"), id="picker-up")
            yield Static(t("Folders"), classes="field-label")
            yield Select(
                [],
                prompt=t("Open a subfolder"),
                allow_blank=True,
                id="picker-folders",
                compact=True,
            )
            yield Static(
                t("Extension filter (empty = all files)"),
                classes="field-label",
            )
            yield Input(
                value=self._extensions,
                placeholder="mp4, mkv",
                id="picker-extensions",
                compact=True,
            )
            yield Checkbox(t("Include subfolders"), id="picker-recursive")
            yield Static("", id="picker-status", classes="muted", markup=False)
            yield SelectionList[str](id="picker-files")
            with Horizontal(id="picker-actions"):
                yield Button(t("Select all"), id="picker-select-all")
                yield Button(t("Clear selection"), id="picker-clear")
                yield Button(t("Add selected"), id="picker-add", variant="primary")
                yield Button(t("Add all matching"), id="picker-add-all")
                yield Button(t("Cancel"), id="picker-cancel")

    def on_mount(self) -> None:
        self._refresh()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id in {"picker-path", "picker-extensions"}:
            self._refresh(clear_selection=True)

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "picker-extensions":
            self._refresh(clear_selection=True)

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "picker-recursive":
            self._refresh(clear_selection=True)

    def on_select_changed(self, event: Select.Changed) -> None:
        if self._building or event.select.id != "picker-folders":
            return
        if isinstance(event.value, str) and event.value:
            self._navigate(Path(event.value))

    def on_selection_list_selected_changed(self, event: SelectionList.SelectedChanged[str]) -> None:
        if self._building:
            return
        self._selected_paths = set(event.selection_list.selected)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "picker-go":
            self._refresh(clear_selection=True)
        elif event.button.id == "picker-up":
            self._navigate(self._directory().parent)
        elif event.button.id == "picker-select-all":
            self.query_one("#picker-files", SelectionList).select_all()
            self._sync_selected()
        elif event.button.id == "picker-clear":
            self.query_one("#picker-files", SelectionList).deselect_all()
            self._sync_selected()
        elif event.button.id == "picker-add":
            self._add_selected()
        elif event.button.id == "picker-add-all":
            self._add_all()
        elif event.button.id == "picker-cancel":
            self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)

    def _navigate(self, directory: Path) -> None:
        target = directory.expanduser()
        if not target.is_dir():
            self._set_status(self._translator.t("This folder does not exist."), error=True)
            return
        self.query_one("#picker-path", Input).value = str(target)
        self._selected_paths.clear()
        self._refresh()

    def _directory(self) -> Path:
        value = self.query_one("#picker-path", Input).value.strip()
        path = Path(value).expanduser() if value else Path.home()
        if path.is_file():
            return path.parent
        return path

    def _refresh(self, *, clear_selection: bool = False) -> None:
        if clear_selection:
            self._selected_paths.clear()
        directory = self._directory()
        if not directory.is_dir():
            self._set_status(self._translator.t("This folder does not exist."), error=True)
            return
        self.query_one("#picker-path", Input).value = str(directory)
        extensions = parse_extension_filter(self.query_one("#picker-extensions", Input).value)
        recursive = self.query_one("#picker-recursive", Checkbox).value
        self._files = tuple(collect_files(directory, extensions, recursive=recursive))
        self._rebuild_files(directory)
        self._rebuild_folders(directory)
        status = self._translator.t("{count} files found.", count=len(self._files))
        if len(self._files) >= MAX_FILES:
            status += " " + self._translator.t("Showing the first {count} files.", count=MAX_FILES)
        self._set_status(status, error=False)

    def _rebuild_files(self, directory: Path) -> None:
        selections = [
            Selection(
                self._prompt_for(path, directory),
                str(path),
                initial_state=str(path) in self._selected_paths,
            )
            for path in self._files
        ]
        selection_list = self.query_one("#picker-files", SelectionList)
        self._building = True
        try:
            selection_list.clear_options()
            if selections:
                selection_list.add_options(selections)
        finally:
            self._building = False

    def _rebuild_folders(self, directory: Path) -> None:
        try:
            folders = sorted(
                (path for path in directory.iterdir() if path.is_dir()),
                key=lambda path: path.name.casefold(),
            )
        except OSError:
            folders = []
        options = [(path.name, str(path)) for path in folders]
        select = self.query_one("#picker-folders", Select)
        self._building = True
        try:
            select.set_options(options)
            select.clear()
        finally:
            self._building = False

    def _prompt_for(self, path: Path, directory: Path) -> str:
        with suppress(ValueError):
            return str(path.relative_to(directory))
        return path.name

    def _sync_selected(self) -> None:
        self._selected_paths = set(self.query_one("#picker-files", SelectionList).selected)

    def _add_selected(self) -> None:
        if not self._selected_paths:
            self._set_status(
                self._translator.t("Select at least one file."),
                error=True,
            )
            return
        self.dismiss(tuple(Path(value) for value in sorted(self._selected_paths)))

    def _add_all(self) -> None:
        if not self._files:
            self._set_status(
                self._translator.t("No files match the current filter."),
                error=True,
            )
            return
        self.dismiss(self._files)

    def _set_status(self, message: str, *, error: bool) -> None:
        status = self.query_one("#picker-status", Static)
        status.update(message)
        status.set_class(error, "inspect-error")
