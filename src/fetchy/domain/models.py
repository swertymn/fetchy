"""Typed domain models shared by the application layers."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

from fetchy.domain.enums import (
    AudioFormat,
    ContentKind,
    ExistingFilePolicy,
    FFmpegAudioQuality,
    FFmpegEncoding,
    FFmpegOperation,
    FFmpegQuality,
    FFmpegScale,
    FFmpegTarget,
    MediaJobState,
    MediaMode,
    TaskState,
    VideoContainer,
    VideoQuality,
)


@dataclass(frozen=True, slots=True)
class DownloadOptions:
    """Validated choices for one download."""

    mode: MediaMode
    destination: Path
    filename_template: str
    video_quality: VideoQuality
    video_container: VideoContainer
    audio_format: AudioFormat
    embed_metadata: bool
    embed_thumbnail: bool
    download_subtitles: bool
    subtitle_languages: str = "en"
    download_auto_subtitles: bool = False
    existing_file_policy: ExistingFilePolicy = ExistingFilePolicy.SKIP
    cookies_file: Path | None = None
    cookies_browser: str | None = None
    format_id: str | None = None
    format_has_audio: bool = True
    audio_language: str | None = None
    js_runtime: str | None = None
    remote_components: bool = False
    download_sections: str | None = None

    @property
    def requires_ffmpeg(self) -> bool:
        """Whether these options are expected to invoke ffmpeg."""
        if self.download_sections is not None:
            return True
        if self.mode is MediaMode.VIDEO:
            return (
                self.video_quality is not VideoQuality.LOWEST
                or self.embed_metadata
                or self.embed_thumbnail
            )
        return (
            self.audio_format is not AudioFormat.BEST or self.embed_metadata or self.embed_thumbnail
        )


@dataclass(frozen=True, slots=True)
class DownloadProgress:
    """Truthful progress fields parsed from yt-dlp; unknown values stay None."""

    status: str | None = None
    downloaded_bytes: int | None = None
    total_bytes: int | None = None
    total_is_estimate: bool = False
    speed_bytes_per_second: float | None = None
    eta_seconds: int | None = None

    @property
    def percent(self) -> float | None:
        if self.downloaded_bytes is None or self.total_bytes is None:
            return None
        if self.total_bytes <= 0:
            return None
        return min(100.0, max(0.0, self.downloaded_bytes / self.total_bytes * 100.0))


@dataclass(frozen=True, slots=True)
class DownloadTask:
    """One queued or active download with a stable identity and options snapshot."""

    id: str
    url: str
    title: str | None
    mode: MediaMode
    options: DownloadOptions
    state: TaskState
    progress: DownloadProgress | None = None
    output_path: Path | None = None
    error_summary: str | None = None
    error_suggestion: str | None = None
    error_detail: str | None = None
    duration_seconds: float | None = None
    uploader: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None
    finished_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class MediaProgress:
    """Truthful progress for a local ffmpeg job."""

    processed_seconds: float | None = None
    total_seconds: float | None = None
    speed_ratio: float | None = None

    @property
    def percent(self) -> float | None:
        if self.processed_seconds is None or self.total_seconds is None:
            return None
        if self.total_seconds <= 0:
            return None
        return min(100.0, max(0.0, self.processed_seconds / self.total_seconds * 100.0))


@dataclass(frozen=True, slots=True)
class FFmpegOptions:
    """Validated choices for one local ffmpeg operation."""

    operation: FFmpegOperation
    input_path: Path
    output_directory: Path
    output_name: str
    target: FFmpegTarget
    quality: FFmpegQuality = FFmpegQuality.BALANCED
    encoding: FFmpegEncoding = FFmpegEncoding.COPY
    scale: FFmpegScale = FFmpegScale.ORIGINAL
    audio_quality: FFmpegAudioQuality = FFmpegAudioQuality.BALANCED
    trim_start_seconds: float | None = None
    trim_end_seconds: float | None = None
    overwrite: bool = False

    @property
    def output_path(self) -> Path:
        return self.output_directory / f"{self.output_name}.{self.target.value}"


@dataclass(frozen=True, slots=True)
class FFmpegJob:
    """One queued or active local ffmpeg operation."""

    id: str
    options: FFmpegOptions
    state: MediaJobState
    progress: MediaProgress | None = None
    output_path: Path | None = None
    error_summary: str | None = None
    error_suggestion: str | None = None
    error_detail: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None
    finished_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class PlaylistEntry:
    """One entry from a flattened playlist inspection."""

    url: str
    title: str | None = None
    id: str | None = None
    duration_seconds: float | None = None
    uploader: str | None = None


@dataclass(frozen=True, slots=True)
class PlaylistInfo:
    """Metadata about a playlist or multi-video URL."""

    id: str | None = None
    title: str | None = None
    entry_count: int | None = None
    entries: tuple[PlaylistEntry, ...] = ()


@dataclass(frozen=True, slots=True)
class MediaFormat:
    """One downloadable format reported by yt-dlp."""

    id: str
    ext: str
    height: int | None = None
    width: int | None = None
    fps: float | None = None
    vcodec: str | None = None
    acodec: str | None = None
    filesize: int | None = None
    format_note: str | None = None
    language: str | None = None

    @property
    def has_video(self) -> bool:
        return self.vcodec not in (None, "none")

    @property
    def has_audio(self) -> bool:
        return self.acodec not in (None, "none")


@dataclass(frozen=True, slots=True)
class MediaLanguage:
    """Audio or subtitle language track reported by yt-dlp."""

    code: str
    name: str | None = None
    automatic: bool = False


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
    formats: tuple[MediaFormat, ...] = ()
    audio_languages: tuple[MediaLanguage, ...] = ()
    subtitle_languages: tuple[MediaLanguage, ...] = ()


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
    subtitle_language: str = "en"
    yt_dlp_path: str | None = None
    ffmpeg_path: str | None = None
    interface_language: str = "auto"
    theme: str = "fetchy"
    existing_file_policy: ExistingFilePolicy = ExistingFilePolicy.SKIP
    cookies_file: str | None = None
    cookies_browser: str | None = None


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
    js_runtime: DependencyStatus | None = None

    @property
    def all_available(self) -> bool:
        return self.yt_dlp.available and self.ffmpeg.available

    @property
    def statuses(self) -> tuple[DependencyStatus, ...]:
        if self.js_runtime is None:
            return (self.yt_dlp, self.ffmpeg)
        return (self.yt_dlp, self.ffmpeg, self.js_runtime)
