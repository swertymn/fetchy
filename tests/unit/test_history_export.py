"""Tests for CSV history export."""

from __future__ import annotations

import csv
from datetime import UTC, datetime
from pathlib import Path

from fetchy.domain.enums import (
    AudioFormat,
    MediaMode,
    TaskState,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.models import DownloadOptions, DownloadProgress, DownloadTask
from fetchy.services.history_export import export_history_csv


def _task(tmp_path: Path) -> DownloadTask:
    return DownloadTask(
        id="abc",
        url="https://www.youtube.com/watch?v=abc",
        title='A "quoted" title',
        mode=MediaMode.VIDEO,
        options=DownloadOptions(
            mode=MediaMode.VIDEO,
            destination=tmp_path / "media",
            filename_template="%(title)s.%(ext)s",
            video_quality=VideoQuality.FHD_1080,
            video_container=VideoContainer.MP4,
            audio_format=AudioFormat.BEST,
            embed_metadata=False,
            embed_thumbnail=False,
            download_subtitles=False,
        ),
        state=TaskState.COMPLETED,
        progress=DownloadProgress(total_bytes=1234),
        output_path=tmp_path / "media" / "video.mp4",
        created_at=datetime(2026, 1, 1, 10, 0, tzinfo=UTC),
        finished_at=datetime(2026, 1, 1, 10, 2, tzinfo=UTC),
    )


def test_export_history_writes_expected_columns(tmp_path: Path) -> None:
    destination = tmp_path / "export.csv"

    count = export_history_csv([_task(tmp_path)], destination)

    assert count == 1
    with destination.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["title"] == 'A "quoted" title'
    assert rows[0]["quality"] == "1080p/mp4"
    assert rows[0]["size_bytes"] == "1234"
    assert rows[0]["state"] == "completed"
    assert rows[0]["output_path"].endswith("video.mp4")


def test_export_history_creates_parent_directories(tmp_path: Path) -> None:
    destination = tmp_path / "nested" / "export.csv"

    export_history_csv([], destination)

    assert destination.exists()
