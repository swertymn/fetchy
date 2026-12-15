"""Tests for SQLite history persistence and schema handling."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fetchy.domain.enums import (
    AudioFormat,
    MediaMode,
    TaskState,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.errors import StorageError
from fetchy.domain.models import DownloadOptions, DownloadProgress, DownloadTask
from fetchy.storage.database import SCHEMA_VERSION, Database
from fetchy.storage.history_repository import HistoryRepository


def _options(destination: Path) -> DownloadOptions:
    return DownloadOptions(
        mode=MediaMode.VIDEO,
        destination=destination,
        filename_template="%(title)s [%(id)s].%(ext)s",
        video_quality=VideoQuality.FHD_1080,
        video_container=VideoContainer.MP4,
        audio_format=AudioFormat.BEST,
        embed_metadata=True,
        embed_thumbnail=False,
        download_subtitles=True,
        subtitle_languages="en,de",
        download_auto_subtitles=True,
        js_runtime="node",
        remote_components=True,
        download_sections="00:00:30-00:01:00",
    )


def _task(
    task_id: str,
    *,
    state: TaskState = TaskState.COMPLETED,
    finished_at: datetime | None = None,
    destination: Path = Path("/tmp/fetchy-history"),
    output_path: Path | None = None,
) -> DownloadTask:
    return DownloadTask(
        id=task_id,
        url=f"https://www.youtube.com/watch?v={task_id}",
        title=f"Video {task_id}",
        mode=MediaMode.VIDEO,
        options=_options(destination),
        state=state,
        progress=DownloadProgress(
            downloaded_bytes=1000,
            total_bytes=2000,
            speed_bytes_per_second=123.5,
            eta_seconds=4,
        ),
        output_path=output_path,
        error_summary="Failed" if state is TaskState.FAILED else None,
        error_suggestion="Try again" if state is TaskState.FAILED else None,
        created_at=datetime(2026, 1, 1, 10, 0, tzinfo=UTC),
        started_at=datetime(2026, 1, 1, 10, 1, tzinfo=UTC),
        finished_at=finished_at or datetime(2026, 1, 1, 10, 2, tzinfo=UTC),
    )


def test_schema_is_created_with_current_version(tmp_path: Path) -> None:
    database = Database(tmp_path / "history.sqlite3")

    with database.connection() as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        table = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='download_history'"
        ).fetchone()

    assert version == SCHEMA_VERSION
    assert table is not None


def test_version_one_database_is_migrated(tmp_path: Path) -> None:
    path = tmp_path / "history.sqlite3"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE download_history (
            id TEXT PRIMARY KEY,
            url TEXT NOT NULL,
            title TEXT,
            media_mode TEXT NOT NULL,
            options_json TEXT NOT NULL,
            state TEXT NOT NULL,
            output_path TEXT,
            error_summary TEXT,
            error_suggestion TEXT,
            downloaded_bytes INTEGER,
            total_bytes INTEGER,
            total_is_estimate INTEGER NOT NULL DEFAULT 0,
            speed_bps REAL,
            eta_seconds INTEGER,
            created_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT
        );
        PRAGMA user_version = 1;
        """
    )
    options = {
        "version": 1,
        "mode": "video",
        "destination": "/tmp",
        "filename_template": "%(title)s.%(ext)s",
        "video_quality": "best",
        "video_container": "mp4",
        "audio_format": "best",
        "embed_metadata": True,
        "embed_thumbnail": True,
        "download_subtitles": False,
        "subtitle_languages": "en",
    }
    connection.execute(
        """
        INSERT INTO download_history (
            id, url, title, media_mode, options_json, state,
            created_at, finished_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "old",
            "https://www.youtube.com/watch?v=old",
            "Old task",
            "video",
            json.dumps(options),
            "completed",
            datetime(2026, 1, 1, tzinfo=UTC).isoformat(),
            datetime(2026, 1, 1, tzinfo=UTC).isoformat(),
        ),
    )
    connection.commit()
    connection.close()

    repository = HistoryRepository(Database(path))
    records = repository.list_tasks()

    assert [record.id for record in records] == ["old"]
    assert records[0].error_detail is None
    assert records[0].duration_seconds is None
    with repository.database.connection() as migrated:
        assert migrated.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION


def test_newer_schema_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "future.sqlite3"
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA user_version = 99")
    connection.commit()
    connection.close()

    repository = HistoryRepository(Database(path))

    with pytest.raises(StorageError):
        repository.list_tasks()


def test_task_round_trip_and_persistence_across_instances(tmp_path: Path) -> None:
    path = tmp_path / "history.sqlite3"
    output = tmp_path / "video.mp4"
    finished = datetime(2026, 2, 3, 12, 0, tzinfo=UTC)
    task = _task("abc", finished_at=finished, output_path=output)

    repository = HistoryRepository(Database(path))
    repository.save_task(task)

    loaded = HistoryRepository(Database(path)).list_tasks()

    assert len(loaded) == 1
    record = loaded[0]
    assert record.id == task.id
    assert record.url == task.url
    assert record.title == task.title
    assert record.mode is MediaMode.VIDEO
    assert record.state is TaskState.COMPLETED
    assert record.options == task.options
    assert record.output_path == output
    assert record.progress == task.progress
    assert record.created_at == task.created_at
    assert record.started_at == task.started_at
    assert record.finished_at == task.finished_at


def test_history_is_ordered_by_finish_time(tmp_path: Path) -> None:
    repository = HistoryRepository(Database(tmp_path / "history.sqlite3"))
    older = _task("older", finished_at=datetime(2026, 1, 1, tzinfo=UTC))
    newer = _task("newer", finished_at=datetime(2026, 2, 1, tzinfo=UTC))

    repository.save_task(older)
    repository.save_task(newer)

    assert [task.id for task in repository.list_tasks()] == ["newer", "older"]


def test_clear_removes_records_but_not_files(tmp_path: Path) -> None:
    media = tmp_path / "video.mp4"
    media.write_text("media", encoding="utf-8")
    repository = HistoryRepository(Database(tmp_path / "history.sqlite3"))
    repository.save_task(_task("abc", output_path=media))

    removed = repository.clear()

    assert removed == 1
    assert repository.list_tasks() == []
    assert media.exists()
    assert media.read_text(encoding="utf-8") == "media"


def test_delete_task_removes_one_record(tmp_path: Path) -> None:
    repository = HistoryRepository(Database(tmp_path / "history.sqlite3"))
    repository.save_task(_task("first"))
    repository.save_task(_task("second"))

    removed = repository.delete_task("first")

    assert removed == 1
    assert [task.id for task in repository.list_tasks()] == ["second"]


def test_non_terminal_tasks_are_not_saved(tmp_path: Path) -> None:
    repository = HistoryRepository(Database(tmp_path / "history.sqlite3"))

    with pytest.raises(StorageError):
        repository.save_task(_task("queued", state=TaskState.QUEUED))


def test_corrupt_options_are_skipped(tmp_path: Path) -> None:
    path = tmp_path / "history.sqlite3"
    repository = HistoryRepository(Database(path))
    repository.save_task(_task("abc"))

    with repository.database.connection() as connection:
        connection.execute("UPDATE download_history SET options_json = 'not-json' WHERE id = 'abc'")

    assert repository.list_tasks() == []


def test_version_four_options_decode_without_download_sections(tmp_path: Path) -> None:
    path = tmp_path / "history.sqlite3"
    repository = HistoryRepository(Database(path))
    repository.save_task(_task("abc"))
    legacy = {
        "version": 4,
        "mode": "video",
        "destination": "/tmp/fetchy-history",
        "filename_template": "%(title)s [%(id)s].%(ext)s",
        "video_quality": "1080p",
        "video_container": "mp4",
        "audio_format": "best",
        "embed_metadata": True,
        "embed_thumbnail": False,
        "download_subtitles": True,
        "subtitle_languages": "en,de",
        "existing_file_policy": "skip",
        "cookies_file": "",
        "cookies_browser": "",
        "format_id": "",
        "format_has_audio": True,
        "audio_language": "",
        "js_runtime": "node",
        "remote_components": True,
    }
    with repository.database.connection() as connection:
        connection.execute(
            "UPDATE download_history SET options_json = ? WHERE id = ?",
            (json.dumps(legacy), "abc"),
        )

    loaded = repository.list_tasks()

    assert len(loaded) == 1
    assert loaded[0].options.download_sections is None
    assert loaded[0].options.download_auto_subtitles is False


def test_failed_task_error_details_round_trip(tmp_path: Path) -> None:
    repository = HistoryRepository(Database(tmp_path / "history.sqlite3"))
    task = _task("failed", state=TaskState.FAILED)
    repository.save_task(task)

    loaded = repository.list_tasks()[0]

    assert loaded.state is TaskState.FAILED
    assert loaded.error_summary == "Failed"
    assert loaded.error_suggestion == "Try again"
