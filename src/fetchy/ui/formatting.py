"""Formatting helpers for media metadata."""

from __future__ import annotations

from datetime import date

from fetchy.domain.enums import ContentKind
from fetchy.domain.models import MediaInfo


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
