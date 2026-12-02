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


class TaskState(StrEnum):
    """Lifecycle of a queued download task."""

    QUEUED = "queued"
    DOWNLOADING = "downloading"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ExistingFilePolicy(StrEnum):
    """What yt-dlp should do when an output file already exists."""

    SKIP = "skip"
    OVERWRITE = "overwrite"


class FFmpegOperation(StrEnum):
    """Local media operation performed by ffmpeg."""

    CONVERT = "convert"
    COMPRESS = "compress"
    EXTRACT_AUDIO = "extract_audio"


class FFmpegTarget(StrEnum):
    """Output container or audio format for a local ffmpeg operation."""

    MP4 = "mp4"
    MKV = "mkv"
    MOV = "mov"
    WEBM = "webm"
    AVI = "avi"
    TS = "ts"
    MP3 = "mp3"
    M4A = "m4a"
    AAC = "aac"
    OGG = "ogg"
    OPUS = "opus"
    FLAC = "flac"
    WAV = "wav"


class FFmpegQuality(StrEnum):
    """Compression level for video re-encoding."""

    HIGH = "high"
    BALANCED = "balanced"
    SMALL = "small"


class FFmpegEncoding(StrEnum):
    """Whether container conversion copies or re-encodes streams."""

    COPY = "copy"
    REENCODE = "reencode"


class FFmpegScale(StrEnum):
    """Output resolution for re-encoded video."""

    ORIGINAL = "original"
    UHD_2160 = "2160p"
    QHD_1440 = "1440p"
    FHD_1080 = "1080p"
    HD_720 = "720p"
    SD_480 = "480p"


class FFmpegAudioQuality(StrEnum):
    """Bitrate/quality preset for audio conversion."""

    HIGH = "high"
    BALANCED = "balanced"
    SMALL = "small"


class MediaJobState(StrEnum):
    """Lifecycle of a local ffmpeg job."""

    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
