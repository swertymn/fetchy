"""Typed domain models shared by the application layers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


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
