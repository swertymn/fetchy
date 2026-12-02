"""Queue and lifecycle management for download tasks."""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from fetchy.domain.enums import TaskState
from fetchy.domain.errors import DownloadError
from fetchy.domain.models import (
    DownloadOptions,
    DownloadProgress,
    DownloadTask,
    MediaInfo,
)

TaskProgressCallback = Callable[[DownloadProgress], None]
TaskRunner = Callable[[DownloadTask, TaskProgressCallback], Awaitable[Path | None]]
TerminalCallback = Callable[[DownloadTask], Awaitable[None]]


class TaskManager:
    """Runs queued downloads with a bounded concurrency limit."""

    def __init__(
        self,
        *,
        max_concurrent: int,
        runner: TaskRunner,
        on_change: Callable[[], None] | None = None,
        on_terminal: TerminalCallback | None = None,
        task_id_factory: Callable[[], str] | None = None,
    ) -> None:
        self.max_concurrent = max(1, max_concurrent)
        self._runner = runner
        self._on_change = on_change
        self._on_terminal = on_terminal
        self._task_id_factory = task_id_factory or (lambda: uuid.uuid4().hex)
        self._tasks: dict[str, DownloadTask] = {}
        self._queue: deque[str] = deque()
        self._running: dict[str, asyncio.Task[None]] = {}
        self._shutting_down = False

    def tasks(self) -> tuple[DownloadTask, ...]:
        return tuple(self._tasks.values())

    def set_max_concurrent(self, value: int) -> None:
        self.max_concurrent = max(1, value)
        self._schedule()

    def get(self, task_id: str) -> DownloadTask | None:
        return self._tasks.get(task_id)

    def queued_position(self, task_id: str) -> int | None:
        """Return the zero-based queue position for a queued task."""
        try:
            return self._queue.index(task_id)
        except ValueError:
            return None

    def move_up(self, task_id: str) -> None:
        """Move a queued task one position earlier in the queue."""
        position = self.queued_position(task_id)
        if position is None:
            raise DownloadError(
                "Only queued tasks can be reordered.",
                suggestion="Wait until the task is queued or cancel it.",
            )
        if position == 0:
            return
        queue = list(self._queue)
        queue[position - 1], queue[position] = queue[position], queue[position - 1]
        self._queue = deque(queue)
        self._notify()

    def move_down(self, task_id: str) -> None:
        """Move a queued task one position later in the queue."""
        position = self.queued_position(task_id)
        if position is None:
            raise DownloadError(
                "Only queued tasks can be reordered.",
                suggestion="Wait until the task is queued or cancel it.",
            )
        if position >= len(self._queue) - 1:
            return
        queue = list(self._queue)
        queue[position + 1], queue[position] = queue[position], queue[position + 1]
        self._queue = deque(queue)
        self._notify()

    def add_task(self, media: MediaInfo, options: DownloadOptions) -> DownloadTask:
        return self._enqueue(
            media.url,
            media.title,
            options,
            duration_seconds=media.duration_seconds,
            uploader=media.uploader,
        )

    def retry(self, task_id: str, *, options: DownloadOptions | None = None) -> DownloadTask:
        previous = self._tasks.get(task_id)
        if previous is None:
            raise DownloadError("This task no longer exists.")
        if previous.state not in {TaskState.FAILED, TaskState.CANCELLED}:
            raise DownloadError(
                "Only failed or cancelled tasks can be retried.",
                suggestion="Wait for active tasks to finish.",
            )
        return self._enqueue(
            previous.url,
            previous.title,
            previous.options if options is None else options,
            duration_seconds=previous.duration_seconds,
            uploader=previous.uploader,
        )

    def _enqueue(
        self,
        url: str,
        title: str | None,
        options: DownloadOptions,
        *,
        duration_seconds: float | None = None,
        uploader: str | None = None,
    ) -> DownloadTask:
        if self._shutting_down:
            raise DownloadError(
                "Fetchy is shutting down.",
                suggestion="Start the download again after restarting Fetchy.",
            )
        task = DownloadTask(
            id=self._task_id_factory(),
            url=url,
            title=title,
            mode=options.mode,
            options=options,
            state=TaskState.QUEUED,
            duration_seconds=duration_seconds,
            uploader=uploader,
        )
        self._tasks[task.id] = task
        self._queue.append(task.id)
        self._notify()
        self._schedule()
        return task

    def remove(self, task_id: str) -> None:
        """Remove a finished task from the in-memory list; files are not touched."""
        task = self._tasks.get(task_id)
        if task is None:
            raise DownloadError("This task no longer exists.")
        if task.state not in {
            TaskState.COMPLETED,
            TaskState.FAILED,
            TaskState.CANCELLED,
        }:
            raise DownloadError(
                "Only finished tasks can be removed.",
                suggestion="Cancel the task first.",
            )
        del self._tasks[task_id]
        self._notify()

    async def cancel(self, task_id: str) -> None:
        task = self._tasks.get(task_id)
        if task is None:
            raise DownloadError("This task no longer exists.")
        if task.state is TaskState.QUEUED:
            with contextlib.suppress(ValueError):
                self._queue.remove(task_id)
            self._finish(task_id, TaskState.CANCELLED, notify=False)
            await self._persist_terminal(task_id)
            self._notify()
            return
        if task.state is TaskState.DOWNLOADING:
            running = self._running.get(task_id)
            if running is not None:
                running.cancel()
                await asyncio.gather(running, return_exceptions=True)
            return
        raise DownloadError("This task has already finished.")

    async def cancel_all(self) -> None:
        """Cancel every queued and active task, leaving the manager usable."""
        queued = list(self._queue)
        for task_id in queued:
            self._finish(task_id, TaskState.CANCELLED, notify=False)
        self._queue.clear()
        for task_id in queued:
            await self._persist_terminal(task_id)

        running = list(self._running.values())
        for task in running:
            task.cancel()
        if running:
            await asyncio.gather(*running, return_exceptions=True)
        self._notify()

    async def shutdown(self) -> None:
        """Cancel queued and active tasks, waiting for processes to stop."""
        self._shutting_down = True
        queued = list(self._queue)
        for task_id in queued:
            self._finish(task_id, TaskState.CANCELLED, notify=False)
        self._queue.clear()
        for task_id in queued:
            await self._persist_terminal(task_id)
        running = list(self._running.values())
        for task in running:
            task.cancel()
        if running:
            await asyncio.gather(*running, return_exceptions=True)
        self._notify()

    async def wait_for_idle(self) -> None:
        """Wait until the queue is empty and no task is running."""
        while self._running:
            await asyncio.gather(*list(self._running.values()), return_exceptions=True)

    def _schedule(self) -> None:
        while not self._shutting_down and len(self._running) < self.max_concurrent and self._queue:
            task_id = self._queue.popleft()
            task = self._tasks.get(task_id)
            if task is None or task.state is not TaskState.QUEUED:
                continue
            self._tasks[task_id] = replace(
                task,
                state=TaskState.DOWNLOADING,
                started_at=datetime.now(UTC),
                error_summary=None,
                error_suggestion=None,
            )
            self._notify()
            self._running[task_id] = asyncio.create_task(
                self._run(task_id), name=f"fetchy-download-{task_id}"
            )

    async def _run(self, task_id: str) -> None:
        task = self._tasks[task_id]
        try:
            output_path = await self._runner(
                task, lambda progress: self._progress(task_id, progress)
            )
        except asyncio.CancelledError:
            self._finish(task_id, TaskState.CANCELLED, notify=False)
            await self._persist_terminal(task_id)
            self._notify()
            raise
        except DownloadError as exc:
            self._finish(
                task_id,
                TaskState.FAILED,
                error_summary=exc.summary,
                error_suggestion=exc.suggestion,
                error_detail=exc.detail or None,
                notify=False,
            )
            await self._persist_terminal(task_id)
            self._notify()
        except Exception as exc:
            self._finish(
                task_id,
                TaskState.FAILED,
                error_summary=f"The download failed ({type(exc).__name__}).",
                error_suggestion="Check the destination folder and try again.",
                error_detail=str(exc)[:500] or None,
                notify=False,
            )
            await self._persist_terminal(task_id)
            self._notify()
        else:
            self._finish(
                task_id,
                TaskState.COMPLETED,
                output_path=output_path,
                notify=False,
            )
            await self._persist_terminal(task_id)
            self._notify()
        finally:
            self._running.pop(task_id, None)
            self._schedule()

    def _progress(self, task_id: str, progress: DownloadProgress) -> None:
        task = self._tasks.get(task_id)
        if task is None or task.state is not TaskState.DOWNLOADING:
            return
        self._tasks[task_id] = replace(task, progress=progress)
        self._notify()

    def _finish(
        self,
        task_id: str,
        state: TaskState,
        *,
        output_path: Path | None = None,
        error_summary: str | None = None,
        error_suggestion: str | None = None,
        error_detail: str | None = None,
        notify: bool = True,
    ) -> None:
        task = self._tasks.get(task_id)
        if task is None:
            return
        self._tasks[task_id] = replace(
            task,
            state=state,
            output_path=task.output_path if output_path is None else output_path,
            error_summary=error_summary,
            error_suggestion=error_suggestion,
            error_detail=error_detail,
            finished_at=datetime.now(UTC),
        )
        if notify:
            self._notify()

    async def _persist_terminal(self, task_id: str) -> None:
        callback = self._on_terminal
        task = self._tasks.get(task_id)
        if callback is None or task is None:
            return
        await callback(task)

    def _notify(self) -> None:
        if self._on_change is not None:
            self._on_change()
