"""Queue and lifecycle management for local ffmpeg jobs."""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from fetchy.domain.enums import MediaJobState
from fetchy.domain.errors import FFmpegError
from fetchy.domain.models import FFmpegJob, FFmpegOptions, MediaProgress

MediaProgressCallback = Callable[[MediaProgress], None]
MediaRunner = Callable[[FFmpegJob, MediaProgressCallback], Awaitable[Path | None]]


class FFmpegManager:
    """Runs local ffmpeg jobs with a bounded concurrency limit."""

    def __init__(
        self,
        *,
        runner: MediaRunner,
        on_change: Callable[[], None] | None = None,
        max_concurrent: int = 1,
        job_id_factory: Callable[[], str] | None = None,
    ) -> None:
        self.max_concurrent = max(1, max_concurrent)
        self._runner = runner
        self._on_change = on_change
        self._job_id_factory = job_id_factory or (lambda: uuid.uuid4().hex)
        self._jobs: dict[str, FFmpegJob] = {}
        self._queue: deque[str] = deque()
        self._running: dict[str, asyncio.Task[None]] = {}
        self._shutting_down = False

    def jobs(self) -> tuple[FFmpegJob, ...]:
        return tuple(self._jobs.values())

    def get(self, job_id: str) -> FFmpegJob | None:
        return self._jobs.get(job_id)

    def add(self, options: FFmpegOptions) -> FFmpegJob:
        return self._enqueue(options)

    def retry(self, job_id: str) -> FFmpegJob:
        previous = self._jobs.get(job_id)
        if previous is None:
            raise FFmpegError("This ffmpeg job no longer exists.")
        if previous.state not in {MediaJobState.FAILED, MediaJobState.CANCELLED}:
            raise FFmpegError(
                "Only failed or cancelled ffmpeg jobs can be retried.",
                suggestion="Wait for the active job to finish.",
            )
        return self._enqueue(previous.options)

    def clear_finished(self) -> int:
        finished = {MediaJobState.COMPLETED, MediaJobState.FAILED, MediaJobState.CANCELLED}
        removable = [job_id for job_id, job in self._jobs.items() if job.state in finished]
        for job_id in removable:
            del self._jobs[job_id]
        if removable:
            self._notify()
        return len(removable)

    def _enqueue(self, options: FFmpegOptions) -> FFmpegJob:
        if self._shutting_down:
            raise FFmpegError(
                "Fetchy is shutting down.",
                suggestion="Start the ffmpeg job again after restarting Fetchy.",
            )
        job = FFmpegJob(
            id=self._job_id_factory(),
            options=options,
            state=MediaJobState.QUEUED,
        )
        self._jobs[job.id] = job
        self._queue.append(job.id)
        self._notify()
        self._schedule()
        return job

    async def cancel(self, job_id: str) -> None:
        job = self._jobs.get(job_id)
        if job is None:
            raise FFmpegError("This ffmpeg job no longer exists.")
        if job.state is MediaJobState.QUEUED:
            with contextlib.suppress(ValueError):
                self._queue.remove(job_id)
            self._finish(job_id, MediaJobState.CANCELLED, notify=False)
            self._notify()
            return
        if job.state is MediaJobState.RUNNING:
            running = self._running.get(job_id)
            if running is not None:
                running.cancel()
                await asyncio.gather(running, return_exceptions=True)
            return
        raise FFmpegError("This ffmpeg job has already finished.")

    async def shutdown(self) -> None:
        """Cancel queued and active ffmpeg jobs, waiting for processes to stop."""
        self._shutting_down = True
        queued = list(self._queue)
        for job_id in queued:
            self._finish(job_id, MediaJobState.CANCELLED, notify=False)
        self._queue.clear()
        running = list(self._running.values())
        for task in running:
            task.cancel()
        if running:
            await asyncio.gather(*running, return_exceptions=True)
        self._notify()

    async def wait_for_idle(self) -> None:
        """Wait until the queue is empty and no job is running."""
        while self._running:
            await asyncio.gather(*list(self._running.values()), return_exceptions=True)

    def _schedule(self) -> None:
        while not self._shutting_down and len(self._running) < self.max_concurrent and self._queue:
            job_id = self._queue.popleft()
            job = self._jobs.get(job_id)
            if job is None or job.state is not MediaJobState.QUEUED:
                continue
            self._jobs[job_id] = replace(
                job,
                state=MediaJobState.RUNNING,
                started_at=datetime.now(UTC),
                error_summary=None,
                error_suggestion=None,
                error_detail=None,
            )
            self._notify()
            self._running[job_id] = asyncio.create_task(
                self._run(job_id), name=f"fetchy-ffmpeg-{job_id}"
            )

    async def _run(self, job_id: str) -> None:
        job = self._jobs[job_id]
        try:
            output_path = await self._runner(job, lambda progress: self._progress(job_id, progress))
        except asyncio.CancelledError:
            self._finish(job_id, MediaJobState.CANCELLED, notify=False)
            self._notify()
            raise
        except FFmpegError as exc:
            self._finish(
                job_id,
                MediaJobState.FAILED,
                error_summary=exc.summary,
                error_suggestion=exc.suggestion,
                error_detail=exc.detail or None,
                notify=False,
            )
            self._notify()
        except Exception as exc:
            self._finish(
                job_id,
                MediaJobState.FAILED,
                error_summary=f"The ffmpeg operation failed ({type(exc).__name__}).",
                error_suggestion="Check the input file and try again.",
                error_detail=str(exc)[:500] or None,
                notify=False,
            )
            self._notify()
        else:
            self._finish(
                job_id,
                MediaJobState.COMPLETED,
                output_path=output_path or job.options.output_path,
                notify=False,
            )
            self._notify()
        finally:
            self._running.pop(job_id, None)
            self._schedule()

    def _progress(self, job_id: str, progress: MediaProgress) -> None:
        job = self._jobs.get(job_id)
        if job is None or job.state is not MediaJobState.RUNNING:
            return
        self._jobs[job_id] = replace(job, progress=progress)
        self._notify()

    def _finish(
        self,
        job_id: str,
        state: MediaJobState,
        *,
        output_path: Path | None = None,
        error_summary: str | None = None,
        error_suggestion: str | None = None,
        error_detail: str | None = None,
        notify: bool = True,
    ) -> None:
        job = self._jobs.get(job_id)
        if job is None:
            return
        self._jobs[job_id] = replace(
            job,
            state=state,
            output_path=job.output_path if output_path is None else output_path,
            error_summary=error_summary,
            error_suggestion=error_suggestion,
            error_detail=error_detail,
            finished_at=datetime.now(UTC),
        )
        if notify:
            self._notify()

    def _notify(self) -> None:
        if self._on_change is not None:
            self._on_change()
