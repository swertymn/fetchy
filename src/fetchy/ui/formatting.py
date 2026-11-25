"""Formatting helpers for media metadata and downloads."""

from __future__ import annotations

from datetime import date

from fetchy.domain.enums import ContentKind, DownloadState
from fetchy.domain.models import MediaInfo

_STATE_LABELS = {
    DownloadState.STARTING: "Starting",
    DownloadState.DOWNLOADING: "Downloading",
    DownloadState.COMPLETED: "Completed",
    DownloadState.FAILED: "Failed",
    DownloadState.CANCELLED: "Cancelled",
}


def format_duration(seconds: float | None) -> str:
    """Format a duration without inventing precision that is not available."""
    if seconds is None:
        return "Unknown"
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def format_upload_date(value: date | None) -> str:
    return value.isoformat() if value is not None else "Unknown"


def format_content_kind(media: MediaInfo) -> str:
    if media.content_kind is ContentKind.PLAYLIST:
        count = media.playlist.entry_count if media.playlist else None
        if count is None:
            return "Playlist"
        item_word = "item" if count == 1 else "items"
        return f"Playlist ({count} {item_word})"
    return "Video"


def format_download_state(state: DownloadState) -> str:
    return _STATE_LABELS[state]


def format_bytes(value: int | None) -> str:
    if value is None:
        return "Unknown"
    size = float(max(0, value))
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{value} B"


def format_speed(value: float | None) -> str:
    if value is None:
        return "Unknown"
    return f"{format_bytes(int(value))}/s"


def format_eta(seconds: int | None) -> str:
    if seconds is None:
        return "Unknown"
    total = max(0, seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"
