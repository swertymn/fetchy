"""Domain enums."""

from __future__ import annotations

from enum import StrEnum


class ContentKind(StrEnum):
    """The kind of media a URL points to."""

    VIDEO = "video"
    PLAYLIST = "playlist"


class MediaMode(StrEnum):
    """Whether the user downloads video or audio."""

    VIDEO = "video"
    AUDIO = "audio"


class VideoQuality(StrEnum):
    """Video quality presets. The value is a maximum preferred height."""

    BEST = "best"
    UHD_2160 = "2160p"
    QHD_1440 = "1440p"
    FHD_1080 = "1080p"
    HD_720 = "720p"
    SD_480 = "480p"
    LOWEST = "worst"


class VideoContainer(StrEnum):
    """Preferred output container for video downloads."""

    MP4 = "mp4"
    MKV = "mkv"
    AUTO = "auto"


class AudioFormat(StrEnum):
    """Audio download/conversion presets."""

    BEST = "best"
    MP3 = "mp3"
    M4A = "m4a"
    OPUS = "opus"
    FLAC = "flac"
    WAV = "wav"


class DownloadState(StrEnum):
    """Lifecycle of the single download supported in this milestone."""

    STARTING = "starting"
    DOWNLOADING = "downloading"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
