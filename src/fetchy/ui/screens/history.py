"""History screen backed by the local SQLite repository."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import ClassVar

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Input, Select, Static

from fetchy.domain.enums import ContentKind, TaskState
from fetchy.domain.errors import ClipboardError, DownloadError, StorageError
from fetchy.domain.models import DownloadTask, MediaInfo
from fetchy.services.clipboard import write_clipboard_text
from fetchy.services.history_export import export_history_csv
from fetchy.services.platform import open_path
from fetchy.ui.formatting import format_bytes, format_download_state, format_duration
from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.screens.confirm import ConfirmScreen
from fetchy.ui.widgets.empty_state import EmptyState

_RETRYABLE = {TaskState.FAILED, TaskState.CANCELLED}
_STATE_FILTERS = (
    ("All records", "all"),
    ("Completed", TaskState.COMPLETED.value),
    ("Failed", TaskState.FAILED.value),
    ("Cancelled", TaskState.CANCELLED.value),
)
_CLEAR_MESSAGE = (
    "This removes saved history records only. Downloaded and partial media files are never deleted."
)


class HistoryScreen(FetchyScreen):
    """Shows persisted terminal downloads and safe follow-up actions."""

    NAV_ID = "history"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("o", "open_selected", "Open"),
        Binding("r", "retry_selected", "Retry"),
        Binding("y", "copy_path", "Copy path"),
        Binding("u", "copy_url", "Copy URL"),
        Binding("e", "export_history", "Export CSV"),
        Binding("x", "clear_history", "Clear history"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._records: tuple[DownloadTask, ...] = ()
        self._selected_id: str | None = None

    def compose_contents(self) -> ComposeResult:
        t = self.t
        yield Static(t("History"), classes="screen-title")
        yield Static("", id="history-stats", classes="muted", markup=False)
        with Horizontal(id="history-controls"):
            yield Input(
                placeholder=t("Search history"),
                id="history-search",
                compact=True,
            )
            yield Select(
                [(t(label), value) for label, value in _STATE_FILTERS],
                allow_blank=False,
                value="all",
                id="history-filter",
                compact=True,
            )
        yield Static("", id="history-status", classes="muted", markup=False)
        yield EmptyState(
            t("No history yet"),
            t("Completed, failed, and cancelled downloads will be listed here."),
            t("History is stored locally on this machine."),
            id="history-empty",
        )
        with Vertical(id="history-view"):
            yield DataTable(id="history-table", cursor_type="row")
            yield Static("", id="history-title", classes="media-title", markup=False)
            yield Static("", id="history-meta", classes="muted", markup=False)
            yield Static("", id="history-facts", classes="muted", markup=False)
            yield Static("", id="history-path", classes="muted", markup=False)
            yield Static("", id="history-error", classes="warning", markup=False)
            with Horizontal(id="history-actions"):
                yield Button(t("Open"), id="open-button")
                yield Button(t("Retry"), id="retry-button")
                yield Button(t("Copy path"), id="history-copy-path-button")
                yield Button(t("Copy URL"), id="history-copy-url-button")
                yield Button(t("Export CSV"), id="export-button")
                yield Button(t("Clear history"), id="clear-button", variant="error")
            yield Static(
                t("Clearing history removes records only. Media files are never deleted."),
                id="history-note",
                classes="muted",
            )

    def on_mount(self) -> None:
        table = self.query_one("#history-table", DataTable)
        table.add_column(self.t("Title"), key="title")
        table.add_column(self.t("Mode"), key="mode")
        table.add_column(self.t("Date"), key="date")
        table.add_column(self.t("State"), key="state")
        self._load_history()

    def on_screen_resume(self, event: events.ScreenResume) -> None:
        super().on_screen_resume(event)
        self._load_history()

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        value = event.row_key.value
        if value is not None:
            self._selected_id = value
            self._render_selected()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "history-search":
            self._render_records()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "history-filter":
            self._render_records()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        record = self._selected_record()
        if action == "open_selected":
            return self._open_target(record) is not None
        if action == "retry_selected":
            return record is not None and record.state in _RETRYABLE
        if action == "copy_path":
            return record is not None and record.output_path is not None
        if action == "copy_url":
            return record is not None
        if action == "export_history":
            return bool(self._records)
        if action == "clear_history":
            return bool(self._records)
        return True

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "open-button":
            await self.action_open_selected()
        elif event.button.id == "retry-button":
            self.action_retry_selected()
        elif event.button.id == "history-copy-path-button":
            self.action_copy_path()
        elif event.button.id == "history-copy-url-button":
            self.action_copy_url()
        elif event.button.id == "export-button":
            self.action_export_history()
        elif event.button.id == "clear-button":
            self.action_clear_history()

    async def action_open_selected(self) -> None:
        record = self._selected_record()
        target = self._open_target(record)
        if target is None:
            self.notify(self.t("The output file and its folder are no longer available."))
            return
        if not await open_path(target):
            self.notify(self.t("Could not open the path with the system file manager."))

    def action_copy_path(self) -> None:
        record = self._selected_record()
        if record is None or record.output_path is None:
            return
        self._copy_text(str(record.output_path), self.t("Path copied to the clipboard."))

    def action_copy_url(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        self._copy_text(record.url, self.t("URL copied to the clipboard."))

    def _copy_text(self, text: str, message: str) -> None:
        self.run_worker(
            self._copy_text_worker(text, message),
            group="copy-clipboard",
            exclusive=True,
            exit_on_error=False,
        )

    async def _copy_text_worker(self, text: str, message: str) -> None:
        try:
            await write_clipboard_text(text)
        except ClipboardError as exc:
            self.notify(exc.summary, severity="warning")
            return
        self.notify(message)

    def action_export_history(self) -> None:
        if not self._records:
            return
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = self.fetchy_app.paths.data_dir / f"history-export-{timestamp}.csv"
        self.run_worker(
            self._export_history(path),
            group="history-export",
            exclusive=True,
            exit_on_error=False,
        )

    async def _export_history(self, path: Path) -> None:
        try:
            count = await asyncio.to_thread(export_history_csv, list(self._records), path)
        except OSError as exc:
            self._set_status(
                self.t("Could not export history: {error}", error=str(exc)),
                error=True,
            )
            return
        self.fetchy_app.debug_log.fetchy.info("history exported: %s", path)
        self._set_status(self.t("Exported {count} records to {path}.", count=count, path=path))

    def action_retry_selected(self) -> None:
        record = self._selected_record()
        if record is None or record.state not in _RETRYABLE:
            return
        try:
            self.fetchy_app.task_manager.add_task(
                MediaInfo(
                    url=record.url,
                    content_kind=ContentKind.VIDEO,
                    title=record.title,
                    duration_seconds=record.duration_seconds,
                    uploader=record.uploader,
                ),
                self.fetchy_app.prepare_download_options(record.options),
            )
        except DownloadError as exc:
            self.notify(exc.summary, severity="warning")
            return
        self.app.switch_screen("downloads")

    def action_clear_history(self) -> None:
        if not self._records:
            return
        self.app.push_screen(
            ConfirmScreen(
                self.t("Clear history?"),
                self.t(_CLEAR_MESSAGE),
                confirm_label=self.t("Clear history"),
                translator=self.fetchy_app.translator,
            ),
            self._on_clear_confirmed,
        )

    def _on_clear_confirmed(self, confirmed: bool | None) -> None:
        if confirmed:
            self.run_worker(
                self._clear_history(),
                group="history-clear",
                exclusive=True,
                exit_on_error=False,
            )

    async def _clear_history(self) -> None:
        try:
            removed = await asyncio.to_thread(self.fetchy_app.history_repository.clear)
        except StorageError as exc:
            self._set_status(exc.summary, error=True)
            return
        self._records = ()
        self._selected_id = None
        self._render_records()
        self._set_status(
            self.t(
                "Cleared {count} history records. Media files were not deleted.",
                count=removed,
            )
        )

    def _load_history(self) -> None:
        self.run_worker(
            self._fetch_history(),
            group="history-load",
            exclusive=True,
            exit_on_error=False,
        )

    async def _fetch_history(self) -> None:
        self._set_status(self.t("Loading history..."))
        try:
            records = await asyncio.to_thread(self.fetchy_app.history_repository.list_tasks)
        except StorageError as exc:
            self._records = ()
            self._render_records()
            self._set_status(exc.summary, error=True)
            return
        except Exception as exc:
            self._records = ()
            self._render_records()
            self._set_status(
                self.t("Could not load history. See the Debug tab for details."),
                error=True,
            )
            self.fetchy_app.debug_log.fetchy.error(
                "history load failed: %s: %s", type(exc).__name__, exc
            )
            return
        self._records = tuple(records)
        self._render_records()

    def _render_records(self) -> None:
        empty = self.query_one("#history-empty", EmptyState)
        view = self.query_one("#history-view", Vertical)
        table = self.query_one("#history-table", DataTable)
        table.clear(columns=False)
        self._update_stats()

        if not self._records:
            empty.display = True
            view.display = False
            self._selected_id = None
            self._set_status(self.t("No history yet."))
            return

        empty.display = False
        view.display = True
        visible = self._visible_records()
        for record in visible:
            table.add_row(
                self._record_title(record),
                self.t(record.mode.value.capitalize()),
                self._record_date(record),
                self.t(format_download_state(record.state)),
                key=record.id,
            )

        record_ids = {record.id for record in visible}
        if self._selected_id not in record_ids:
            self._selected_id = visible[0].id if visible else None
            if visible:
                table.move_cursor(row=0)
        if visible:
            self._render_selected()
            if self.app.screen is self:
                table.focus()
        else:
            self._render_selected()
        if len(visible) == len(self._records):
            if len(self._records) == 1:
                self._set_status(self.t("1 saved record."))
            else:
                self._set_status(self.t("{count} saved records.", count=len(self._records)))
        else:
            self._set_status(
                self.t(
                    "Showing {visible} of {total} records.",
                    visible=len(visible),
                    total=len(self._records),
                )
            )

    def _visible_records(self) -> tuple[DownloadTask, ...]:
        query = self.query_one("#history-search", Input).value.strip().lower()
        filter_value = self.query_one("#history-filter", Select).value
        state = filter_value if isinstance(filter_value, str) else "all"
        visible: list[DownloadTask] = []
        for record in self._records:
            if state != "all" and record.state.value != state:
                continue
            haystack = " ".join(
                part.lower()
                for part in (
                    record.title or "",
                    record.url,
                    record.uploader or "",
                    str(record.output_path) if record.output_path is not None else "",
                )
                if part
            )
            if query and query not in haystack:
                continue
            visible.append(record)
        return tuple(visible)

    def _update_stats(self) -> None:
        total = len(self._records)
        completed = sum(1 for record in self._records if record.state is TaskState.COMPLETED)
        failed = sum(1 for record in self._records if record.state is TaskState.FAILED)
        cancelled = sum(1 for record in self._records if record.state is TaskState.CANCELLED)
        size = 0
        for record in self._records:
            if record.progress is None:
                continue
            size += record.progress.total_bytes or record.progress.downloaded_bytes or 0
        self.query_one("#history-stats", Static).update(
            self.t(
                "{total} records · {completed} completed · {failed} failed · "
                "{cancelled} cancelled · {size} total",
                total=total,
                completed=completed,
                failed=failed,
                cancelled=cancelled,
                size=format_bytes(size),
            )
        )

    def _render_selected(self) -> None:
        record = self._selected_record()
        if record is None:
            for widget_id in (
                "#history-title",
                "#history-meta",
                "#history-facts",
                "#history-path",
                "#history-error",
            ):
                self.query_one(widget_id, Static).update("")
            for button_id in (
                "#open-button",
                "#retry-button",
                "#history-copy-path-button",
                "#history-copy-url-button",
            ):
                self.query_one(button_id, Button).disabled = True
            self.query_one("#export-button", Button).disabled = not self._records
            self.query_one("#clear-button", Button).disabled = not self._records
            self.refresh_bindings()
            return
        theme = self.app.current_theme
        self.query_one("#history-title", Static).update(record.title or record.url)

        meta = Text()
        meta.append(self.t(record.mode.value.capitalize()), style="dim")
        meta.append("  |  ", style="dim")
        state_style = (
            Style(color=theme.success or "green", bold=True)
            if record.state is TaskState.COMPLETED
            else Style(color=theme.error or "red", bold=True)
            if record.state is TaskState.FAILED
            else Style(color=theme.warning or "yellow", bold=True)
        )
        meta.append(self.t(format_download_state(record.state)), style=state_style)
        meta.append(f"  |  {self._record_date(record)}", style="dim")
        self.query_one("#history-meta", Static).update(meta)

        facts: list[str] = []
        if record.mode.value == "video":
            facts.append(
                self.t(
                    "Quality: {quality} / {container}",
                    quality=record.options.video_quality.value,
                    container=record.options.video_container.value,
                )
            )
        else:
            facts.append(self.t("Audio: {format}", format=record.options.audio_format.value))
        if record.duration_seconds is not None:
            facts.append(
                self.t(
                    "Duration: {duration}",
                    duration=format_duration(record.duration_seconds),
                )
            )
        if record.uploader:
            facts.append(record.uploader)
        if record.progress is not None and record.progress.total_bytes is not None:
            facts.append(
                self.t(
                    "Size: {size}",
                    size=format_bytes(record.progress.total_bytes),
                )
            )
        if record.output_path is not None:
            facts.append(record.output_path.suffix.lstrip("."))
        facts_widget = self.query_one("#history-facts", Static)
        facts_widget.update("  |  ".join(facts))
        facts_widget.display = bool(facts)

        path = str(record.output_path) if record.output_path is not None else self.t("Unknown")
        self.query_one("#history-path", Static).update(self.t("Output: {path}", path=path))

        if record.state is TaskState.FAILED:
            error = record.error_summary or self.t("The download failed.")
            if record.error_detail:
                error += f"\n({record.error_detail[:240]})"
            if record.error_suggestion:
                error += f"\n{record.error_suggestion}"
        elif record.state is TaskState.CANCELLED:
            error = self.t("The download was cancelled.")
        else:
            error = ""
        error_widget = self.query_one("#history-error", Static)
        error_widget.update(error)
        error_widget.display = bool(error)

        self.query_one("#open-button", Button).disabled = self._open_target(record) is None
        self.query_one("#retry-button", Button).disabled = record.state not in _RETRYABLE
        self.query_one("#history-copy-path-button", Button).disabled = record.output_path is None
        self.query_one("#history-copy-url-button", Button).disabled = False
        self.query_one("#export-button", Button).disabled = not self._records
        self.query_one("#clear-button", Button).disabled = not self._records
        self.refresh_bindings()

    def _selected_record(self) -> DownloadTask | None:
        if self._selected_id is None:
            return None
        for record in self._visible_records():
            if record.id == self._selected_id:
                return record
        return None

    def _open_target(self, record: DownloadTask | None) -> Path | None:
        if record is None or record.output_path is None:
            return None
        if record.output_path.exists():
            return record.output_path
        if record.output_path.parent.exists():
            return record.output_path.parent
        return None

    def _record_title(self, record: DownloadTask) -> str:
        title = record.title or record.url
        return title if len(title) <= 40 else f"{title[:39]}…"

    def _record_date(self, record: DownloadTask) -> str:
        value: datetime = record.finished_at or record.created_at
        try:
            local = value.astimezone()
        except (OSError, ValueError):
            local = value
        return local.strftime("%Y-%m-%d %H:%M")

    def _set_status(self, message: str, *, error: bool = False) -> None:
        status = self.query_one("#history-status", Static)
        status.update(message)
        status.set_class(error, "inspect-error")
