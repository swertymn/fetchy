"""Export download history to a portable CSV file."""

from __future__ import annotations

import csv
from collections.abc import Sequence
from pathlib import Path

from fetchy.domain.models import DownloadTask

HEADERS = (
    "title",
    "url",
    "mode",
    "state",
    "quality",
    "size_bytes",
    "output_path",
    "created_at",
    "finished_at",
    "error_summary",
)


def export_history_csv(tasks: Sequence[DownloadTask], destination: Path) -> int:
    """Write terminal history records to ``destination`` and return the row count."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADERS)
        writer.writeheader()
        for task in tasks:
            writer.writerow(_row(task))
    return len(tasks)


def _row(task: DownloadTask) -> dict[str, object]:
    if task.mode.value == "video":
        quality = f"{task.options.video_quality.value}/{task.options.video_container.value}"
    else:
        quality = task.options.audio_format.value
    size = None
    if task.progress is not None:
        size = task.progress.total_bytes or task.progress.downloaded_bytes
    return {
        "title": task.title or "",
        "url": task.url,
        "mode": task.mode.value,
        "state": task.state.value,
        "quality": quality,
        "size_bytes": size if size is not None else "",
        "output_path": str(task.output_path) if task.output_path is not None else "",
        "created_at": task.created_at.isoformat(),
        "finished_at": task.finished_at.isoformat() if task.finished_at else "",
        "error_summary": task.error_summary or "",
    }
