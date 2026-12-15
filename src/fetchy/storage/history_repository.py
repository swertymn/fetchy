"""Persistence for terminal download tasks."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from fetchy.domain.enums import (
    AudioFormat,
    ExistingFilePolicy,
    MediaMode,
    TaskState,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.errors import StorageError
from fetchy.domain.models import (
    DownloadOptions,
    DownloadProgress,
    DownloadTask,
)
from fetchy.storage.database import Database

_OPTIONS_VERSION = 6
_SUPPORTED_OPTIONS_VERSIONS = {1, 2, 3, 4, 5, 6}
_TERMINAL_STATES = {
    TaskState.COMPLETED,
    TaskState.FAILED,
    TaskState.CANCELLED,
}


class HistoryRepository:
    """Stores finished tasks without ever touching downloaded media files."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def save_task(self, task: DownloadTask) -> None:
        if task.state not in _TERMINAL_STATES:
            raise StorageError("Only finished tasks can be saved to history.")
        progress = task.progress
        values = {
            "id": task.id,
            "url": task.url,
            "title": task.title,
            "media_mode": task.mode.value,
            "options_json": _encode_options(task.options),
            "state": task.state.value,
            "output_path": str(task.output_path) if task.output_path else None,
            "error_summary": task.error_summary,
            "error_suggestion": task.error_suggestion,
            "error_detail": task.error_detail,
            "duration_seconds": task.duration_seconds,
            "uploader": task.uploader,
            "downloaded_bytes": progress.downloaded_bytes if progress else None,
            "total_bytes": progress.total_bytes if progress else None,
            "total_is_estimate": (1 if progress is not None and progress.total_is_estimate else 0),
            "speed_bps": progress.speed_bytes_per_second if progress else None,
            "eta_seconds": progress.eta_seconds if progress else None,
            "created_at": task.created_at.isoformat(),
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "finished_at": task.finished_at.isoformat() if task.finished_at else None,
        }
        with self.database.connection() as connection:
            connection.execute(
                """
                INSERT INTO download_history (
                    id, url, title, media_mode, options_json, state, output_path,
                    error_summary, error_suggestion, error_detail,
                    duration_seconds, uploader,
                    downloaded_bytes, total_bytes,
                    total_is_estimate, speed_bps, eta_seconds,
                    created_at, started_at, finished_at
                ) VALUES (
                    :id, :url, :title, :media_mode, :options_json, :state,
                    :output_path, :error_summary, :error_suggestion, :error_detail,
                    :duration_seconds, :uploader,
                    :downloaded_bytes, :total_bytes, :total_is_estimate,
                    :speed_bps, :eta_seconds, :created_at, :started_at, :finished_at
                )
                ON CONFLICT(id) DO UPDATE SET
                    url = excluded.url,
                    title = excluded.title,
                    media_mode = excluded.media_mode,
                    options_json = excluded.options_json,
                    state = excluded.state,
                    output_path = excluded.output_path,
                    error_summary = excluded.error_summary,
                    error_suggestion = excluded.error_suggestion,
                    error_detail = excluded.error_detail,
                    duration_seconds = excluded.duration_seconds,
                    uploader = excluded.uploader,
                    downloaded_bytes = excluded.downloaded_bytes,
                    total_bytes = excluded.total_bytes,
                    total_is_estimate = excluded.total_is_estimate,
                    speed_bps = excluded.speed_bps,
                    eta_seconds = excluded.eta_seconds,
                    created_at = excluded.created_at,
                    started_at = excluded.started_at,
                    finished_at = excluded.finished_at
                """,
                values,
            )

    def list_tasks(self, limit: int = 200) -> list[DownloadTask]:
        with self.database.connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM download_history
                ORDER BY COALESCE(finished_at, created_at) DESC
                LIMIT ?
                """,
                (max(1, limit),),
            ).fetchall()

        tasks: list[DownloadTask] = []
        for row in rows:
            task = _row_to_task(row)
            if task is not None:
                tasks.append(task)
        return tasks

    def clear(self) -> int:
        with self.database.connection() as connection:
            cursor = connection.execute("DELETE FROM download_history")
            return cursor.rowcount

    def delete_task(self, task_id: str) -> int:
        with self.database.connection() as connection:
            cursor = connection.execute("DELETE FROM download_history WHERE id = ?", (task_id,))
            return cursor.rowcount


def _encode_options(options: DownloadOptions) -> str:
    payload = {
        "version": _OPTIONS_VERSION,
        "mode": options.mode.value,
        "destination": str(options.destination),
        "filename_template": options.filename_template,
        "video_quality": options.video_quality.value,
        "video_container": options.video_container.value,
        "audio_format": options.audio_format.value,
        "embed_metadata": options.embed_metadata,
        "embed_thumbnail": options.embed_thumbnail,
        "download_subtitles": options.download_subtitles,
        "subtitle_languages": options.subtitle_languages,
        "download_auto_subtitles": options.download_auto_subtitles,
        "existing_file_policy": options.existing_file_policy.value,
        "cookies_file": str(options.cookies_file) if options.cookies_file else "",
        "cookies_browser": options.cookies_browser or "",
        "format_id": options.format_id or "",
        "format_has_audio": options.format_has_audio,
        "audio_language": options.audio_language or "",
        "js_runtime": options.js_runtime or "",
        "remote_components": options.remote_components,
        "download_sections": options.download_sections or "",
    }
    return json.dumps(payload, ensure_ascii=False)


def _decode_options(raw: str) -> DownloadOptions | None:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict) or payload.get("version") not in _SUPPORTED_OPTIONS_VERSIONS:
        return None
    try:
        cookies_file = str(payload.get("cookies_file") or "")
        return DownloadOptions(
            mode=MediaMode(payload["mode"]),
            destination=Path(payload["destination"]),
            filename_template=str(payload["filename_template"]),
            video_quality=VideoQuality(payload["video_quality"]),
            video_container=VideoContainer(payload["video_container"]),
            audio_format=AudioFormat(payload["audio_format"]),
            embed_metadata=bool(payload["embed_metadata"]),
            embed_thumbnail=bool(payload["embed_thumbnail"]),
            download_subtitles=bool(payload["download_subtitles"]),
            subtitle_languages=str(payload["subtitle_languages"]),
            download_auto_subtitles=bool(payload.get("download_auto_subtitles", False)),
            existing_file_policy=ExistingFilePolicy(
                payload.get("existing_file_policy", ExistingFilePolicy.SKIP.value)
            ),
            cookies_file=Path(cookies_file) if cookies_file else None,
            cookies_browser=str(payload.get("cookies_browser") or "") or None,
            format_id=str(payload.get("format_id") or "") or None,
            format_has_audio=bool(payload.get("format_has_audio", True)),
            audio_language=str(payload.get("audio_language") or "") or None,
            js_runtime=str(payload.get("js_runtime") or "") or None,
            remote_components=bool(payload.get("remote_components", False)),
            download_sections=str(payload.get("download_sections") or "") or None,
        )
    except (KeyError, TypeError, ValueError):
        return None


def _row_to_task(row: sqlite3.Row) -> DownloadTask | None:
    options = _decode_options(row["options_json"])
    if options is None:
        return None
    try:
        state = TaskState(row["state"])
        mode = MediaMode(row["media_mode"])
        created_at = _parse_datetime(row["created_at"])
    except (ValueError, TypeError):
        return None
    if created_at is None:
        return None

    progress_values = (
        row["downloaded_bytes"],
        row["total_bytes"],
        row["speed_bps"],
        row["eta_seconds"],
    )
    progress = (
        DownloadProgress(
            downloaded_bytes=row["downloaded_bytes"],
            total_bytes=row["total_bytes"],
            total_is_estimate=bool(row["total_is_estimate"]),
            speed_bytes_per_second=row["speed_bps"],
            eta_seconds=row["eta_seconds"],
        )
        if any(value is not None for value in progress_values)
        else None
    )
    output_path = Path(row["output_path"]) if row["output_path"] else None
    return DownloadTask(
        id=row["id"],
        url=row["url"],
        title=row["title"],
        mode=mode,
        options=options,
        state=state,
        progress=progress,
        output_path=output_path,
        error_summary=row["error_summary"],
        error_suggestion=row["error_suggestion"],
        error_detail=row["error_detail"],
        duration_seconds=row["duration_seconds"],
        uploader=row["uploader"],
        created_at=created_at,
        started_at=_parse_datetime(row["started_at"]),
        finished_at=_parse_datetime(row["finished_at"]),
    )


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None
