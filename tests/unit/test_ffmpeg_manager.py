"""Tests for the local ffmpeg job manager."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path

import pytest

from fetchy.core.ffmpeg_manager import FFmpegManager, MediaProgressCallback
from fetchy.domain.enums import FFmpegOperation, FFmpegTarget, MediaJobState
from fetchy.domain.errors import FFmpegError
from fetchy.domain.models import FFmpegJob, FFmpegOptions, MediaProgress


def _options() -> FFmpegOptions:
    return FFmpegOptions(
        operation=FFmpegOperation.CONVERT,
        input_path=Path("/tmp/input.mkv"),
        output_directory=Path("/tmp/output"),
        output_name="result",
        target=FFmpegTarget.MP4,
    )


def _ids(*values: str) -> Callable[[], str]:
    iterator = iter(values)
    return lambda: next(iterator)


def _state(manager: FFmpegManager, job_id: str) -> MediaJobState:
    job = manager.get(job_id)
    assert job is not None
    return job.state


async def test_jobs_run_with_a_bounded_concurrency_limit() -> None:
    started: list[str] = []
    release = asyncio.Event()

    async def runner(job: FFmpegJob, progress: MediaProgressCallback) -> Path:
        started.append(job.id)
        await release.wait()
        return job.options.output_path

    manager = FFmpegManager(
        runner=runner,
        job_id_factory=_ids("a", "b"),
        max_concurrent=1,
    )

    first = manager.add(_options())
    second = manager.add(_options())
    await asyncio.sleep(0)

    assert started == ["a"]
    assert _state(manager, first.id) is MediaJobState.RUNNING
    assert _state(manager, second.id) is MediaJobState.QUEUED

    release.set()
    await manager.wait_for_idle()

    assert started == ["a", "b"]
    assert all(job.state is MediaJobState.COMPLETED for job in manager.jobs())


async def test_progress_is_attached_to_the_job() -> None:
    progress = MediaProgress(processed_seconds=5, total_seconds=10)

    async def runner(job: FFmpegJob, report: MediaProgressCallback) -> Path:
        report(progress)
        return job.options.output_path

    manager = FFmpegManager(runner=runner, job_id_factory=_ids("a"))
    job = manager.add(_options())
    await manager.wait_for_idle()

    finished = manager.get(job.id)
    assert finished is not None
    assert finished.state is MediaJobState.COMPLETED
    assert finished.progress == progress
    assert finished.output_path == _options().output_path


async def test_failed_job_can_be_retried_with_a_new_id() -> None:
    attempts = 0

    async def runner(job: FFmpegJob, progress: MediaProgressCallback) -> Path:
        nonlocal attempts
        attempts += 1
        if job.id == "a":
            raise FFmpegError("Conversion failed.", suggestion="Try again.")
        return job.options.output_path

    manager = FFmpegManager(runner=runner, job_id_factory=_ids("a", "b"))
    first = manager.add(_options())
    await manager.wait_for_idle()

    assert _state(manager, first.id) is MediaJobState.FAILED
    retried = manager.retry(first.id)
    await manager.wait_for_idle()

    assert retried.id != first.id
    assert _state(manager, first.id) is MediaJobState.FAILED
    assert _state(manager, retried.id) is MediaJobState.COMPLETED
    assert attempts == 2


async def test_cancel_queued_job_keeps_the_running_one() -> None:
    release = asyncio.Event()

    async def runner(job: FFmpegJob, progress: MediaProgressCallback) -> Path:
        await release.wait()
        return job.options.output_path

    manager = FFmpegManager(
        runner=runner,
        job_id_factory=_ids("a", "b"),
        max_concurrent=1,
    )
    first = manager.add(_options())
    second = manager.add(_options())
    await asyncio.sleep(0)

    await manager.cancel(second.id)

    assert _state(manager, second.id) is MediaJobState.CANCELLED
    assert _state(manager, first.id) is MediaJobState.RUNNING

    release.set()
    await manager.wait_for_idle()
    assert _state(manager, first.id) is MediaJobState.COMPLETED


async def test_cancel_running_job() -> None:
    async def runner(job: FFmpegJob, progress: MediaProgressCallback) -> Path:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    manager = FFmpegManager(runner=runner, job_id_factory=_ids("a"))
    job = manager.add(_options())
    await asyncio.sleep(0)

    await manager.cancel(job.id)

    assert _state(manager, job.id) is MediaJobState.CANCELLED
    await manager.wait_for_idle()


async def test_clear_finished_removes_only_terminal_jobs() -> None:
    release = asyncio.Event()

    async def runner(job: FFmpegJob, progress: MediaProgressCallback) -> Path:
        await release.wait()
        return job.options.output_path

    manager = FFmpegManager(
        runner=runner,
        job_id_factory=_ids("a", "b"),
        max_concurrent=1,
    )
    first = manager.add(_options())
    second = manager.add(_options())
    await asyncio.sleep(0)
    await manager.cancel(second.id)

    release.set()
    await manager.wait_for_idle()

    removed = manager.clear_finished()

    assert removed == 2
    assert manager.jobs() == ()
    assert manager.get(first.id) is None


async def test_shutdown_cancels_everything_and_rejects_new_jobs() -> None:
    async def runner(job: FFmpegJob, progress: MediaProgressCallback) -> Path:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    manager = FFmpegManager(
        runner=runner,
        job_id_factory=_ids("a", "b"),
        max_concurrent=1,
    )
    jobs = [manager.add(_options()) for _ in range(2)]
    await asyncio.sleep(0)

    await manager.shutdown()

    assert all(_state(manager, job.id) is MediaJobState.CANCELLED for job in jobs)
    with pytest.raises(FFmpegError):
        manager.add(_options())
