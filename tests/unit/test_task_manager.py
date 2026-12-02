"""Tests for the download task manager lifecycle and concurrency."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path

import pytest

from fetchy.core.task_manager import TaskManager, TaskProgressCallback
from fetchy.domain.enums import (
    AudioFormat,
    ContentKind,
    MediaMode,
    TaskState,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.errors import DownloadError
from fetchy.domain.models import (
    DownloadOptions,
    DownloadProgress,
    DownloadTask,
    MediaInfo,
)

MEDIA = MediaInfo(
    url="https://www.youtube.com/watch?v=abc",
    content_kind=ContentKind.VIDEO,
    title="Test video",
)


def _options() -> DownloadOptions:
    return DownloadOptions(
        mode=MediaMode.VIDEO,
        destination=Path("/tmp/fetchy-tests"),
        filename_template="%(title)s.%(ext)s",
        video_quality=VideoQuality.LOWEST,
        video_container=VideoContainer.AUTO,
        audio_format=AudioFormat.BEST,
        embed_metadata=False,
        embed_thumbnail=False,
        download_subtitles=False,
    )


def _ids(*values: str) -> Callable[[], str]:
    iterator = iter(values)
    return lambda: next(iterator)


def _state(manager: TaskManager, task_id: str) -> TaskState:
    task = manager.get(task_id)
    assert task is not None
    return task.state


async def test_queue_honors_concurrency_limit() -> None:
    started: list[str] = []
    release = asyncio.Event()

    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        started.append(task.id)
        await release.wait()
        return Path("/tmp") / f"{task.id}.mp4"

    manager = TaskManager(
        max_concurrent=2,
        runner=runner,
        task_id_factory=_ids("a", "b", "c"),
    )

    first = manager.add_task(MEDIA, _options())
    second = manager.add_task(MEDIA, _options())
    third = manager.add_task(MEDIA, _options())
    await asyncio.sleep(0)

    assert started == ["a", "b"]
    assert _state(manager, first.id) is TaskState.DOWNLOADING
    assert _state(manager, second.id) is TaskState.DOWNLOADING
    assert _state(manager, third.id) is TaskState.QUEUED

    release.set()
    await manager.wait_for_idle()

    assert started == ["a", "b", "c"]
    assert all(task.state is TaskState.COMPLETED for task in manager.tasks())


async def test_progress_is_attached_to_the_task() -> None:
    progress = DownloadProgress(downloaded_bytes=50, total_bytes=100)

    async def runner(task: DownloadTask, report: TaskProgressCallback) -> Path:
        report(progress)
        return Path("/tmp/video.mp4")

    manager = TaskManager(max_concurrent=1, runner=runner, task_id_factory=_ids("a"))
    task = manager.add_task(MEDIA, _options())
    await manager.wait_for_idle()

    finished = manager.get(task.id)
    assert finished is not None
    assert finished.state is TaskState.COMPLETED
    assert finished.progress == progress
    assert finished.output_path == Path("/tmp/video.mp4")


async def test_failed_task_can_be_retried_as_a_new_task() -> None:
    attempts = 0

    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        nonlocal attempts
        attempts += 1
        if task.id == "a":
            raise DownloadError("The download failed.", suggestion="Try again.")
        return Path("/tmp/retried.mp4")

    manager = TaskManager(
        max_concurrent=1,
        runner=runner,
        task_id_factory=_ids("a", "b"),
    )
    first = manager.add_task(MEDIA, _options())
    await manager.wait_for_idle()

    assert _state(manager, first.id) is TaskState.FAILED
    retried = manager.retry(first.id)
    await manager.wait_for_idle()

    assert retried.id != first.id
    assert _state(manager, first.id) is TaskState.FAILED
    assert _state(manager, retried.id) is TaskState.COMPLETED
    assert attempts == 2


async def test_cancel_queued_task_does_not_stop_running_task() -> None:
    release = asyncio.Event()

    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        await release.wait()
        return Path("/tmp/video.mp4")

    manager = TaskManager(
        max_concurrent=1,
        runner=runner,
        task_id_factory=_ids("a", "b"),
    )
    first = manager.add_task(MEDIA, _options())
    second = manager.add_task(MEDIA, _options())
    await asyncio.sleep(0)

    await manager.cancel(second.id)

    assert _state(manager, second.id) is TaskState.CANCELLED
    assert _state(manager, first.id) is TaskState.DOWNLOADING

    release.set()
    await manager.wait_for_idle()
    assert _state(manager, first.id) is TaskState.COMPLETED


async def test_cancel_running_task() -> None:
    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    manager = TaskManager(max_concurrent=1, runner=runner, task_id_factory=_ids("a"))
    task = manager.add_task(MEDIA, _options())
    await asyncio.sleep(0)

    await manager.cancel(task.id)

    assert _state(manager, task.id) is TaskState.CANCELLED
    await manager.wait_for_idle()


async def test_shutdown_cancels_everything() -> None:
    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    manager = TaskManager(
        max_concurrent=1,
        runner=runner,
        task_id_factory=_ids("a", "b", "c"),
    )
    tasks = [manager.add_task(MEDIA, _options()) for _ in range(3)]
    await asyncio.sleep(0)

    await manager.shutdown()

    assert all(_state(manager, task.id) is TaskState.CANCELLED for task in tasks)
    with pytest.raises(DownloadError):
        manager.add_task(MEDIA, _options())


async def test_cancel_all_clears_queue_and_manager_remains_usable() -> None:
    blocked = asyncio.Event()

    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        if task.id in {"a", "b"}:
            await blocked.wait()
        return Path("/tmp/video.mp4")

    manager = TaskManager(
        max_concurrent=1,
        runner=runner,
        task_id_factory=_ids("a", "b", "c"),
    )
    first = manager.add_task(MEDIA, _options())
    second = manager.add_task(MEDIA, _options())
    await asyncio.sleep(0)
    assert _state(manager, first.id) is TaskState.DOWNLOADING
    assert _state(manager, second.id) is TaskState.QUEUED

    await manager.cancel_all()

    assert _state(manager, first.id) is TaskState.CANCELLED
    assert _state(manager, second.id) is TaskState.CANCELLED

    third = manager.add_task(MEDIA, _options())
    await manager.wait_for_idle()
    assert _state(manager, third.id) is TaskState.COMPLETED


async def test_terminal_callback_receives_completed_and_cancelled_tasks() -> None:
    release = asyncio.Event()
    seen: list[tuple[str, TaskState]] = []

    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        await release.wait()
        return Path("/tmp/video.mp4")

    async def on_terminal(task: DownloadTask) -> None:
        seen.append((task.id, task.state))

    manager = TaskManager(
        max_concurrent=1,
        runner=runner,
        on_terminal=on_terminal,
        task_id_factory=_ids("a", "b"),
    )
    first = manager.add_task(MEDIA, _options())
    second = manager.add_task(MEDIA, _options())
    await asyncio.sleep(0)

    await manager.cancel(second.id)
    release.set()
    await manager.wait_for_idle()

    assert (second.id, TaskState.CANCELLED) in seen
    assert (first.id, TaskState.COMPLETED) in seen


async def test_remove_finished_task_does_not_affect_active_tasks() -> None:
    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        return Path("/tmp/video.mp4")

    manager = TaskManager(
        max_concurrent=1,
        runner=runner,
        task_id_factory=_ids("a", "b"),
    )
    first = manager.add_task(MEDIA, _options())
    second = manager.add_task(MEDIA, _options())
    await manager.wait_for_idle()

    manager.remove(first.id)

    assert manager.get(first.id) is None
    assert manager.get(second.id) is not None


async def test_remove_rejects_unfinished_task() -> None:
    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    manager = TaskManager(max_concurrent=1, runner=runner, task_id_factory=_ids("a"))
    task = manager.add_task(MEDIA, _options())
    await asyncio.sleep(0)

    with pytest.raises(DownloadError):
        manager.remove(task.id)

    await manager.cancel(task.id)


async def test_retry_rejects_active_task() -> None:
    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    manager = TaskManager(max_concurrent=1, runner=runner, task_id_factory=_ids("a"))
    task = manager.add_task(MEDIA, _options())
    await asyncio.sleep(0)

    with pytest.raises(DownloadError):
        manager.retry(task.id)

    await manager.cancel(task.id)


async def test_queued_tasks_can_be_reordered() -> None:
    started: list[str] = []
    release = asyncio.Event()

    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        started.append(task.id)
        await release.wait()
        return Path("/tmp") / f"{task.id}.mp4"

    manager = TaskManager(
        max_concurrent=1,
        runner=runner,
        task_id_factory=_ids("a", "b", "c"),
    )
    first = manager.add_task(MEDIA, _options())
    second = manager.add_task(MEDIA, _options())
    third = manager.add_task(MEDIA, _options())
    await asyncio.sleep(0)

    assert manager.queued_position(second.id) == 0
    assert manager.queued_position(third.id) == 1
    manager.move_up(third.id)
    assert manager.queued_position(third.id) == 0
    manager.move_down(third.id)
    assert manager.queued_position(third.id) == 1

    release.set()
    await manager.wait_for_idle()

    assert started == [first.id, second.id, third.id]


async def test_active_task_cannot_be_reordered() -> None:
    async def runner(task: DownloadTask, progress: TaskProgressCallback) -> Path:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    manager = TaskManager(max_concurrent=1, runner=runner, task_id_factory=_ids("a"))
    task = manager.add_task(MEDIA, _options())
    await asyncio.sleep(0)

    with pytest.raises(DownloadError):
        manager.move_up(task.id)

    await manager.cancel(task.id)
