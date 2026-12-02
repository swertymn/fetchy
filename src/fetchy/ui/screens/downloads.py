"""Downloads screen: queued and active tasks with cancel/retry actions."""

from __future__ import annotations

from typing import ClassVar

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Static

from fetchy.domain.enums import MediaMode, TaskState
from fetchy.domain.errors import ClipboardError, DownloadError
from fetchy.domain.models import DownloadTask
from fetchy.services.clipboard import write_clipboard_text
from fetchy.services.platform import open_path
from fetchy.ui.formatting import (
    format_bytes,
    format_download_state,
    format_duration,
    format_eta,
    format_speed,
)
from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.screens.confirm import ConfirmScreen
from fetchy.ui.widgets.empty_state import EmptyState

_BAR_WIDTH = 30
_ACTIVE_STATES = {TaskState.QUEUED, TaskState.DOWNLOADING}
_RETRYABLE_STATES = {TaskState.FAILED, TaskState.CANCELLED}
_REMOVABLE_STATES = {TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED}
_CANCEL_ALL_MESSAGE = (
    "This stops {count} active or queued download(s). Partial files, if any, are kept."
)
_ACTIVE_NOTE = (
    "Quitting Fetchy cancels active and queued downloads. Deleting a task removes "
    "it from this list and history; files are kept."
)
_IDLE_NOTE = "Deleting a task removes it from this list and history; files are kept."


class DownloadsScreen(FetchyScreen):
    """Shows queued, active, and finished download tasks."""

    NAV_ID = "downloads"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("o", "open_output", "Open"),
        Binding("y", "copy_path", "Copy path"),
        Binding("u", "copy_url", "Copy URL"),
        Binding("c", "cancel_task", "Cancel"),
        Binding("r", "retry_task", "Retry"),
        Binding("d", "delete_task", "Delete"),
        Binding("a", "cancel_all", "Cancel all"),
        Binding("ctrl+up", "move_task_up", "Move up", show=False),
        Binding("ctrl+down", "move_task_down", "Move down", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._selected_task_id: str | None = None
        self._known_task_ids: set[str] = set()

    def compose_contents(self) -> ComposeResult:
        t = self.t
        yield Static(t("Downloads"), classes="screen-title")
        yield EmptyState(
            t("No downloads yet"),
            t("Downloads you start will appear here with progress, speed, and status."),
            t("Nothing is downloading right now."),
            id="tasks-empty",
        )
        with Vertical(id="task-view"):
            yield DataTable(id="task-table", cursor_type="row")
            yield Static("", id="task-title", classes="media-title", markup=False)
            yield Static("", id="task-meta", classes="muted", markup=False)
            yield Static("", id="task-facts", classes="muted", markup=False)
            yield Static("", id="task-bar", markup=False)
            yield Static("", id="task-stats", classes="muted", markup=False)
            yield Static("", id="task-result", classes="muted", markup=False)
            yield Static("", id="task-error", classes="warning", markup=False)
            with Horizontal(id="task-actions"):
                yield Button(t("Open"), id="open-output-button")
                yield Button(t("Copy path"), id="copy-path-button")
                yield Button(t("Copy URL"), id="copy-url-button")
                yield Button(t("Cancel"), id="cancel-button")
                yield Button(t("Retry"), id="retry-button")
                yield Button(t("Delete"), id="delete-button")
            with Horizontal(id="task-queue-actions"):
                yield Button(t("Move up"), id="move-up-button")
                yield Button(t("Move down"), id="move-down-button")
            with Horizontal(id="task-bulk-actions"):
                yield Button(
                    t("Cancel all downloads"),
                    id="cancel-all-button",
                    variant="warning",
                )
            yield Static(
                "",
                id="task-note",
                classes="muted",
            )

    def on_mount(self) -> None:
        table = self.query_one("#task-table", DataTable)
        table.add_column(self.t("Title"), key="title")
        table.add_column(self.t("State"), key="state")
        table.add_column(self.t("Progress"), key="progress")
        table.add_column(self.t("Speed"), key="speed")
        table.add_column(self.t("Queue"), key="queue")
        self.watch(
            self.fetchy_app,
            "tasks_snapshot",
            self._on_tasks_changed,
            init=False,
        )
        self._render_tasks(self.fetchy_app.tasks_snapshot)

    def on_screen_resume(self, event: events.ScreenResume) -> None:
        super().on_screen_resume(event)
        self._render_tasks(self.fetchy_app.tasks_snapshot)
        if self.fetchy_app.tasks_snapshot:
            self.query_one("#task-table", DataTable).focus()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        task = self._selected_task()
        if action == "cancel_task":
            return task is not None and task.state in _ACTIVE_STATES
        if action == "retry_task":
            return task is not None and task.state in _RETRYABLE_STATES
        if action == "delete_task":
            return task is not None and task.state in _REMOVABLE_STATES
        if action == "cancel_all":
            return any(task.state in _ACTIVE_STATES for task in self.fetchy_app.tasks_snapshot)
        if action == "open_output":
            return (
                task is not None
                and task.state is TaskState.COMPLETED
                and task.output_path is not None
                and task.output_path.exists()
            )
        if action == "copy_path":
            return task is not None and task.output_path is not None
        if action == "copy_url":
            return task is not None
        if action == "move_task_up":
            position = (
                None if task is None else self.fetchy_app.task_manager.queued_position(task.id)
            )
            return position is not None and position > 0
        if action == "move_task_down":
            position = (
                None if task is None else self.fetchy_app.task_manager.queued_position(task.id)
            )
            queued = [
                candidate
                for candidate in self.fetchy_app.tasks_snapshot
                if candidate.state is TaskState.QUEUED
            ]
            return position is not None and position < len(queued) - 1
        return True

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        value = event.row_key.value
        if value is not None:
            self._selected_task_id = value
            self._render_selected_task()

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "open-output-button":
            await self.action_open_output()
        elif event.button.id == "copy-path-button":
            self.action_copy_path()
        elif event.button.id == "copy-url-button":
            self.action_copy_url()
        elif event.button.id == "cancel-button":
            await self.action_cancel_task()
        elif event.button.id == "retry-button":
            self.action_retry_task()
        elif event.button.id == "delete-button":
            self.action_delete_task()
        elif event.button.id == "move-up-button":
            self.action_move_task_up()
        elif event.button.id == "move-down-button":
            self.action_move_task_down()
        elif event.button.id == "cancel-all-button":
            self.action_cancel_all()

    async def action_open_output(self) -> None:
        task = self._selected_task()
        if (
            task is None
            or task.state is not TaskState.COMPLETED
            or task.output_path is None
            or not task.output_path.exists()
        ):
            return
        if not await open_path(task.output_path):
            self.notify(self.t("Could not open the path with the system file manager."))

    def action_copy_path(self) -> None:
        task = self._selected_task()
        if task is None or task.output_path is None:
            return
        self._copy_text(str(task.output_path), self.t("Path copied to the clipboard."))

    def action_copy_url(self) -> None:
        task = self._selected_task()
        if task is None:
            return
        self._copy_text(task.url, self.t("URL copied to the clipboard."))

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

    def action_move_task_up(self) -> None:
        task = self._selected_task()
        if task is None:
            return
        try:
            self.fetchy_app.task_manager.move_up(task.id)
        except DownloadError as exc:
            self.notify(exc.summary, severity="warning")
            return
        self._render_tasks(self.fetchy_app.tasks_snapshot)

    def action_move_task_down(self) -> None:
        task = self._selected_task()
        if task is None:
            return
        try:
            self.fetchy_app.task_manager.move_down(task.id)
        except DownloadError as exc:
            self.notify(exc.summary, severity="warning")
            return
        self._render_tasks(self.fetchy_app.tasks_snapshot)

    async def action_cancel_task(self) -> None:
        task = self._selected_task()
        if task is None or task.state not in _ACTIVE_STATES:
            return
        try:
            await self.fetchy_app.task_manager.cancel(task.id)
        except DownloadError as exc:
            self.notify(exc.summary, severity="warning")

    def action_retry_task(self) -> None:
        task = self._selected_task()
        if task is None or task.state not in _RETRYABLE_STATES:
            return
        try:
            retried = self.fetchy_app.task_manager.retry(
                task.id,
                options=self.fetchy_app.prepare_download_options(task.options),
            )
        except DownloadError as exc:
            self.notify(exc.summary, severity="warning")
            return
        self._selected_task_id = retried.id
        self._render_tasks(self.fetchy_app.tasks_snapshot)
        table = self.query_one("#task-table", DataTable)
        table.move_cursor(row=table.get_row_index(retried.id))

    def action_delete_task(self) -> None:
        task = self._selected_task()
        if task is None or task.state not in _REMOVABLE_STATES:
            return
        self.run_worker(
            self._delete_task(task.id),
            group="delete-task",
            exclusive=True,
            exit_on_error=False,
        )

    async def _delete_task(self, task_id: str) -> None:
        try:
            await self.fetchy_app.remove_task(task_id)
        except DownloadError as exc:
            self.notify(exc.summary, severity="warning")
            return
        self._selected_task_id = None
        self._render_tasks(self.fetchy_app.tasks_snapshot)

    def action_cancel_all(self) -> None:
        active = [task for task in self.fetchy_app.tasks_snapshot if task.state in _ACTIVE_STATES]
        if not active:
            return
        self.app.push_screen(
            ConfirmScreen(
                self.t("Cancel all downloads?"),
                self.t(_CANCEL_ALL_MESSAGE, count=len(active)),
                confirm_label=self.t("Cancel all"),
                translator=self.fetchy_app.translator,
            ),
            self._on_cancel_all_confirmed,
        )

    def _on_cancel_all_confirmed(self, confirmed: bool | None) -> None:
        if confirmed:
            self.run_worker(
                self._cancel_all_tasks(),
                group="cancel-all",
                exclusive=True,
                exit_on_error=False,
            )

    async def _cancel_all_tasks(self) -> None:
        await self.fetchy_app.task_manager.cancel_all()

    def _on_tasks_changed(
        self, old: tuple[DownloadTask, ...], new: tuple[DownloadTask, ...]
    ) -> None:
        self._render_tasks(new)

    def _selected_task(self) -> DownloadTask | None:
        if self._selected_task_id is None:
            return None
        for task in self.fetchy_app.tasks_snapshot:
            if task.id == self._selected_task_id:
                return task
        return None

    def _render_tasks(self, tasks: tuple[DownloadTask, ...]) -> None:
        empty = self.query_one("#tasks-empty", EmptyState)
        view = self.query_one("#task-view", Vertical)
        table = self.query_one("#task-table", DataTable)

        task_ids = {task.id for task in tasks}
        for removed_id in self._known_task_ids - task_ids:
            table.remove_row(removed_id)
            self._known_task_ids.discard(removed_id)

        if not tasks:
            empty.display = True
            view.display = False
            self._selected_task_id = None
            return

        empty.display = False
        view.display = True
        for task in tasks:
            if task.id not in self._known_task_ids:
                table.add_row(
                    self._task_title(task),
                    self.t(format_download_state(task.state)),
                    self._task_progress(task),
                    self._task_speed(task),
                    self._task_queue(task),
                    key=task.id,
                )
                self._known_task_ids.add(task.id)
            else:
                table.update_cell(task.id, "title", self._task_title(task))
                table.update_cell(task.id, "state", self.t(format_download_state(task.state)))
                table.update_cell(task.id, "progress", self._task_progress(task))
                table.update_cell(task.id, "speed", self._task_speed(task))
                table.update_cell(task.id, "queue", self._task_queue(task))

        task_ids = {task.id for task in tasks}
        if self._selected_task_id not in task_ids:
            self._selected_task_id = tasks[0].id
            table.move_cursor(row=0)
        note = self.query_one("#task-note", Static)
        if any(task.state in _ACTIVE_STATES for task in tasks):
            note.update(self.t(_ACTIVE_NOTE))
        else:
            note.update(self.t(_IDLE_NOTE))
        note.display = True
        self._render_selected_task()

    def _render_selected_task(self) -> None:
        task = self._selected_task()
        if task is None:
            return
        self.query_one("#task-title", Static).update(task.title or task.url)

        meta = Text()
        meta.append(self.t(task.mode.value.capitalize()), style="dim")
        meta.append("  |  ", style="dim")
        meta.append(
            self.t(format_download_state(task.state)),
            style=self._state_style(task.state),
        )
        self.query_one("#task-meta", Static).update(meta)

        facts: list[str] = []
        if task.mode is MediaMode.VIDEO:
            facts.append(
                self.t(
                    "Quality: {quality} / {container}",
                    quality=task.options.video_quality.value,
                    container=task.options.video_container.value,
                )
            )
        else:
            facts.append(self.t("Audio: {format}", format=task.options.audio_format.value))
        if task.duration_seconds is not None:
            facts.append(
                self.t(
                    "Duration: {duration}",
                    duration=self._format_duration(task.duration_seconds),
                )
            )
        if task.uploader:
            facts.append(task.uploader)
        if task.progress is not None and task.progress.total_bytes is not None:
            facts.append(
                self.t(
                    "Size: {size}",
                    size=format_bytes(task.progress.total_bytes),
                )
            )
        if task.output_path is not None:
            facts.append(task.output_path.suffix.lstrip("."))
        facts_widget = self.query_one("#task-facts", Static)
        facts_widget.update("  |  ".join(facts))
        facts_widget.display = bool(facts)

        progress = task.progress
        percent = progress.percent if progress is not None else None
        if percent is not None:
            filled = round(percent / 100 * _BAR_WIDTH)
            suffix = (
                self.t(" (estimated)")
                if progress is not None and progress.total_is_estimate
                else ""
            )
            bar = f"[{'#' * filled}{'-' * (_BAR_WIDTH - filled)}] {percent:5.1f}%{suffix}"
        elif task.state is TaskState.DOWNLOADING:
            bar = self.t("Waiting for progress...")
        else:
            bar = ""
        bar_widget = self.query_one("#task-bar", Static)
        bar_widget.update(bar)
        bar_widget.display = bool(bar)

        stats: list[str] = []
        if progress is not None:
            if progress.downloaded_bytes is not None:
                downloaded = self.t(
                    "Downloaded {size}", size=format_bytes(progress.downloaded_bytes)
                )
                if progress.total_bytes is not None:
                    total_label = "~" if progress.total_is_estimate else ""
                    downloaded += " " + self.t(
                        "of {size}",
                        size=f"{total_label}{format_bytes(progress.total_bytes)}",
                    )
                stats.append(downloaded)
            if progress.speed_bytes_per_second is not None:
                stats.append(
                    self.t(
                        "Speed {speed}",
                        speed=format_speed(progress.speed_bytes_per_second),
                    )
                )
            if progress.eta_seconds is not None:
                stats.append(self.t("ETA {eta}", eta=format_eta(progress.eta_seconds)))
        stats_widget = self.query_one("#task-stats", Static)
        stats_widget.update("  |  ".join(stats))
        stats_widget.display = bool(stats)

        if task.state is TaskState.COMPLETED:
            result = (
                self.t("Saved to: {path}", path=task.output_path)
                if task.output_path is not None
                else self.t("The output path could not be determined.")
            )
        elif task.state is TaskState.QUEUED:
            result = self.t("Waiting for a free download slot.")
        elif task.state is TaskState.CANCELLED:
            result = self.t("Cancelled.")
        else:
            result = ""
        result_widget = self.query_one("#task-result", Static)
        result_widget.update(result)
        result_widget.display = bool(result)

        if task.state is TaskState.FAILED:
            error = task.error_summary or "The download failed."
            if task.error_detail:
                error += f"\n({task.error_detail[:240]})"
            if task.error_suggestion:
                error += f"\n{task.error_suggestion}"
        else:
            error = ""
        error_widget = self.query_one("#task-error", Static)
        error_widget.update(error)
        error_widget.display = bool(error)

        self.query_one("#cancel-button", Button).disabled = task.state not in _ACTIVE_STATES
        self.query_one("#retry-button", Button).disabled = task.state not in _RETRYABLE_STATES
        self.query_one("#delete-button", Button).disabled = task.state not in _REMOVABLE_STATES
        self.query_one("#open-output-button", Button).disabled = (
            task.state is not TaskState.COMPLETED
            or task.output_path is None
            or not task.output_path.exists()
        )
        self.query_one("#copy-path-button", Button).disabled = task.output_path is None
        self.query_one("#copy-url-button", Button).disabled = False
        position = self.fetchy_app.task_manager.queued_position(task.id)
        queue_length = sum(
            1 for candidate in self.fetchy_app.tasks_snapshot if candidate.state is TaskState.QUEUED
        )
        self.query_one("#move-up-button", Button).disabled = position in (None, 0)
        self.query_one("#move-down-button", Button).disabled = (
            position is None or position >= queue_length - 1
        )
        self.query_one("#cancel-all-button", Button).disabled = not any(
            candidate.state in _ACTIVE_STATES for candidate in self.fetchy_app.tasks_snapshot
        )
        self.refresh_bindings()

    def _state_style(self, state: TaskState) -> Style:
        theme = self.app.current_theme
        if state is TaskState.COMPLETED:
            return Style(color=theme.success or "green", bold=True)
        if state is TaskState.FAILED:
            return Style(color=theme.error or "red", bold=True)
        if state is TaskState.CANCELLED:
            return Style(color=theme.warning or "yellow", bold=True)
        if state is TaskState.QUEUED:
            return Style(color=theme.warning or "yellow", bold=True)
        return Style(color=theme.primary, bold=True)

    def _task_title(self, task: DownloadTask) -> str:
        title = task.title or task.url
        return title if len(title) <= 40 else f"{title[:39]}…"

    def _task_progress(self, task: DownloadTask) -> str:
        percent = task.progress.percent if task.progress is not None else None
        if percent is not None:
            return f"{percent:.0f}%"
        if task.state is TaskState.DOWNLOADING:
            return "..."
        return ""

    def _task_speed(self, task: DownloadTask) -> str:
        if task.progress is None or task.progress.speed_bytes_per_second is None:
            return ""
        return format_speed(task.progress.speed_bytes_per_second)

    def _task_queue(self, task: DownloadTask) -> str:
        position = self.fetchy_app.task_manager.queued_position(task.id)
        return "" if position is None else str(position + 1)

    def _format_duration(self, seconds: float) -> str:
        return format_duration(seconds)
