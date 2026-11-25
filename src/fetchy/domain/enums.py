"""Domain enums."""

from __future__ import annotations

from enum import StrEnum


class ContentKind(StrEnum):
    """The kind of media a URL points to."""

    VIDEO = "video"
    PLAYLIST = "playlist"
