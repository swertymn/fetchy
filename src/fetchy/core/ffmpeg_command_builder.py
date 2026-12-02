"""Build ffmpeg argument lists in one place."""

from __future__ import annotations

from fetchy.core.ffmpeg_options import (
    H264_CRF_BY_QUALITY,
    MPEG4_QSCALE_BY_QUALITY,
    VP9_CRF_BY_QUALITY,
)
from fetchy.domain.enums import (
    FFmpegAudioQuality,
    FFmpegEncoding,
    FFmpegOperation,
    FFmpegScale,
    FFmpegTarget,
)
from fetchy.domain.models import FFmpegOptions

_FASTSTART_TARGETS = {FFmpegTarget.MP4, FFmpegTarget.MOV}
_SCALE_FILTER = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
_SCALE_HEIGHTS = {
    FFmpegScale.UHD_2160: 2160,
    FFmpegScale.QHD_1440: 1440,
    FFmpegScale.FHD_1080: 1080,
    FFmpegScale.HD_720: 720,
    FFmpegScale.SD_480: 480,
}
_MP3_QUALITY = {
    FFmpegAudioQuality.HIGH: "0",
    FFmpegAudioQuality.BALANCED: "2",
    FFmpegAudioQuality.SMALL: "5",
}
_AAC_BITRATE = {
    FFmpegAudioQuality.HIGH: "256k",
    FFmpegAudioQuality.BALANCED: "192k",
    FFmpegAudioQuality.SMALL: "128k",
}
_VORBIS_QUALITY = {
    FFmpegAudioQuality.HIGH: "7",
    FFmpegAudioQuality.BALANCED: "5",
    FFmpegAudioQuality.SMALL: "3",
}
_OPUS_BITRATE = {
    FFmpegAudioQuality.HIGH: "192k",
    FFmpegAudioQuality.BALANCED: "160k",
    FFmpegAudioQuality.SMALL: "96k",
}


def build_ffmpeg_command(executable: str, options: FFmpegOptions) -> list[str]:
    """Build a local ffmpeg invocation as an argument list."""
    arguments = [
        executable,
        "-hide_banner",
        "-nostdin",
        "-nostats",
        "-loglevel",
        "error",
        "-progress",
        "pipe:1",
        "-y" if options.overwrite else "-n",
    ]
    if options.trim_start_seconds is not None:
        arguments.extend(["-ss", f"{options.trim_start_seconds:.3f}"])
    arguments.extend(["-i", str(options.input_path)])
    if options.trim_end_seconds is not None:
        duration = options.trim_end_seconds - (options.trim_start_seconds or 0.0)
        arguments.extend(["-t", f"{max(0.0, duration):.3f}"])

    if options.operation is FFmpegOperation.EXTRACT_AUDIO:
        arguments.extend(["-map", "0:a:0", "-map_metadata", "0", "-vn"])
        arguments.extend(_audio_arguments(options.target, options.audio_quality))
    else:
        arguments.extend(["-map", "0:v:0", "-map", "0:a?", "-map_metadata", "0"])
        if options.operation is FFmpegOperation.CONVERT and options.encoding is FFmpegEncoding.COPY:
            arguments.extend(["-c", "copy"])
        else:
            arguments.extend(_compression_arguments(options))
        if options.target in _FASTSTART_TARGETS:
            arguments.extend(["-movflags", "+faststart"])

    arguments.append(str(options.output_path))
    return arguments


def _video_filter(options: FFmpegOptions) -> str:
    height = _SCALE_HEIGHTS.get(options.scale)
    if height is None:
        return _SCALE_FILTER
    return f"scale=-2:{height}:flags=lanczos"


def _audio_arguments(target: FFmpegTarget, quality: FFmpegAudioQuality) -> list[str]:
    if target is FFmpegTarget.MP3:
        return ["-c:a", "libmp3lame", "-q:a", _MP3_QUALITY[quality]]
    if target in {FFmpegTarget.M4A, FFmpegTarget.AAC}:
        return ["-c:a", "aac", "-b:a", _AAC_BITRATE[quality]]
    if target is FFmpegTarget.OGG:
        return ["-c:a", "libvorbis", "-q:a", _VORBIS_QUALITY[quality]]
    if target is FFmpegTarget.OPUS:
        return ["-c:a", "libopus", "-b:a", _OPUS_BITRATE[quality]]
    if target is FFmpegTarget.FLAC:
        return ["-c:a", "flac"]
    return ["-c:a", "pcm_s16le"]


def _compression_arguments(options: FFmpegOptions) -> list[str]:
    if options.target is FFmpegTarget.WEBM:
        return [
            "-vf",
            _video_filter(options),
            "-c:v",
            "libvpx-vp9",
            "-b:v",
            "0",
            "-crf",
            VP9_CRF_BY_QUALITY[options.quality],
            "-row-mt",
            "1",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "libopus",
            "-b:a",
            "128k",
        ]

    if options.target is FFmpegTarget.AVI:
        return [
            "-vf",
            _video_filter(options),
            "-c:v",
            "mpeg4",
            "-q:v",
            MPEG4_QSCALE_BY_QUALITY[options.quality],
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "libmp3lame",
            "-q:a",
            "2",
            "-f",
            "avi",
        ]

    video_arguments = [
        "-vf",
        _video_filter(options),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        H264_CRF_BY_QUALITY[options.quality],
        "-pix_fmt",
        "yuv420p",
    ]
    if options.target in _FASTSTART_TARGETS or options.target is FFmpegTarget.TS:
        format_arguments = ["-f", "mpegts"] if options.target is FFmpegTarget.TS else []
        return [*video_arguments, "-c:a", "aac", "-b:a", "192k", *format_arguments]
    if options.target is FFmpegTarget.MKV:
        return [*video_arguments, "-c:a", "copy"]
    raise ValueError(f"unsupported compression target: {options.target.value}")
