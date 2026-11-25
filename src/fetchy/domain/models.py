"""Typed domain models shared by the application layers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from fetchy.domain.enums import ContentKind


@dataclass(frozen=True, slots=True)
class PlaylistInfo:
    """Metadata about a playlist or multi-video URL."""

    id: str | None = None
    title: str | None = None
    entry_count: int | None = None


@dataclass(frozen=True, slots=True)
class MediaInfo:
    """Metadata fetched for a URL without downloading media."""

    url: str
    content_kind: ContentKind
    webpage_url: str | None = None
    title: str | None = None
    uploader: str | None = None
    duration_seconds: float | None = None
    upload_date: date | None = None
    thumbnail_url: str | None = None
    playlist: PlaylistInfo | None = None


@dataclass(frozen=True, slots=True)
class AppSettings:
    """Validated user preferences."""

    download_directory: Path
    max_concurrent_downloads: int
    filename_template: str
    video_quality: str
    video_container: str
    audio_format: str
    embed_metadata: bool
    embed_thumbnail: bool
    download_subtitles: bool
    yt_dlp_path: str | None = None
    ffmpeg_path: str | None = None


@dataclass(frozen=True, slots=True)
class SettingsLoadResult:
    """Outcome of reading the configuration file."""

    path: Path
    settings: AppSettings
    warnings: tuple[str, ...] = ()
    error: str | None = None


@dataclass(frozen=True, slots=True)
class DependencyStatus:
    """Availability and version of one external tool."""

    name: str
    available: bool
    path: Path | None = None
    version: str | None = None
    detail: str = ""


@dataclass(frozen=True, slots=True)
class DependencyReport:
    """Status of every external tool Fetchy needs."""

    yt_dlp: DependencyStatus
    ffmpeg: DependencyStatus

    @property
    def all_available(self) -> bool:
        return self.yt_dlp.available and self.ffmpeg.available
