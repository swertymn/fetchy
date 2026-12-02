"""Tests for local ffmpeg argument construction."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fetchy.core.ffmpeg_command_builder import build_ffmpeg_command
from fetchy.domain.enums import (
    FFmpegAudioQuality,
    FFmpegEncoding,
    FFmpegOperation,
    FFmpegQuality,
    FFmpegScale,
    FFmpegTarget,
)
from fetchy.domain.models import FFmpegOptions


def _options(
    *,
    operation: FFmpegOperation = FFmpegOperation.CONVERT,
    target: FFmpegTarget = FFmpegTarget.MP4,
    quality: FFmpegQuality = FFmpegQuality.BALANCED,
    encoding: FFmpegEncoding = FFmpegEncoding.COPY,
    scale: FFmpegScale = FFmpegScale.ORIGINAL,
    audio_quality: FFmpegAudioQuality = FFmpegAudioQuality.BALANCED,
    trim_start_seconds: float | None = None,
    trim_end_seconds: float | None = None,
    overwrite: bool = False,
) -> FFmpegOptions:
    return FFmpegOptions(
        operation=operation,
        input_path=Path("/tmp/input.mkv"),
        output_directory=Path("/tmp/output"),
        output_name="result",
        target=target,
        quality=quality,
        encoding=encoding,
        scale=scale,
        audio_quality=audio_quality,
        trim_start_seconds=trim_start_seconds,
        trim_end_seconds=trim_end_seconds,
        overwrite=overwrite,
    )


def test_convert_remuxes_streams_into_mp4() -> None:
    arguments = build_ffmpeg_command("/usr/bin/ffmpeg", _options())

    assert arguments[0] == "/usr/bin/ffmpeg"
    assert "-hide_banner" in arguments
    assert "-progress" in arguments
    assert arguments[arguments.index("-progress") + 1] == "pipe:1"
    assert "-n" in arguments
    assert arguments[arguments.index("-i") + 1] == "/tmp/input.mkv"
    assert "-c" in arguments
    assert arguments[arguments.index("-c") + 1] == "copy"
    assert "-movflags" in arguments
    assert arguments[arguments.index("-movflags") + 1] == "+faststart"
    assert arguments[-1] == "/tmp/output/result.mp4"


def test_convert_to_mkv_does_not_force_faststart() -> None:
    arguments = build_ffmpeg_command("ffmpeg", _options(target=FFmpegTarget.MKV))

    assert "-movflags" not in arguments
    assert arguments[-1] == "/tmp/output/result.mkv"


def test_compress_reencodes_video_and_uses_selected_crf() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        _options(
            operation=FFmpegOperation.COMPRESS,
            quality=FFmpegQuality.SMALL,
        ),
    )

    assert arguments[arguments.index("-c:v") + 1] == "libx264"
    assert arguments[arguments.index("-crf") + 1] == "28"
    assert arguments[arguments.index("-c:a") + 1] == "aac"
    assert "-movflags" in arguments


def test_compress_to_mkv_copies_audio_and_omits_faststart() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        _options(operation=FFmpegOperation.COMPRESS, target=FFmpegTarget.MKV),
    )

    assert arguments[arguments.index("-c:a") + 1] == "copy"
    assert "-movflags" not in arguments
    assert arguments[-1] == "/tmp/output/result.mkv"


def test_compress_to_mov_uses_h264_and_faststart() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        _options(operation=FFmpegOperation.COMPRESS, target=FFmpegTarget.MOV),
    )

    assert arguments[arguments.index("-c:v") + 1] == "libx264"
    assert arguments[arguments.index("-movflags") + 1] == "+faststart"
    assert arguments[-1] == "/tmp/output/result.mov"


def test_compress_to_webm_uses_vp9_and_opus() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        _options(
            operation=FFmpegOperation.COMPRESS,
            target=FFmpegTarget.WEBM,
            quality=FFmpegQuality.BALANCED,
        ),
    )

    assert arguments[arguments.index("-c:v") + 1] == "libvpx-vp9"
    assert arguments[arguments.index("-crf") + 1] == "32"
    assert arguments[arguments.index("-c:a") + 1] == "libopus"
    assert "-movflags" not in arguments
    assert arguments[-1] == "/tmp/output/result.webm"


def test_convert_to_mov_uses_faststart() -> None:
    arguments = build_ffmpeg_command("ffmpeg", _options(target=FFmpegTarget.MOV))

    assert "-c" in arguments
    assert arguments[arguments.index("-c") + 1] == "copy"
    assert arguments[arguments.index("-movflags") + 1] == "+faststart"
    assert arguments[-1] == "/tmp/output/result.mov"


def test_convert_can_reencode_for_compatibility() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        _options(encoding=FFmpegEncoding.REENCODE),
    )

    assert arguments[arguments.index("-c:v") + 1] == "libx264"
    assert arguments[arguments.index("-c:a") + 1] == "aac"
    assert "-c" not in arguments
    assert arguments[arguments.index("-movflags") + 1] == "+faststart"


def test_convert_reencode_to_avi_uses_mpeg4_and_mp3() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        _options(target=FFmpegTarget.AVI, encoding=FFmpegEncoding.REENCODE),
    )

    assert arguments[arguments.index("-c:v") + 1] == "mpeg4"
    assert arguments[arguments.index("-q:v") + 1] == "5"
    assert arguments[arguments.index("-c:a") + 1] == "libmp3lame"
    assert arguments[arguments.index("-f") + 1] == "avi"
    assert arguments[-1] == "/tmp/output/result.avi"


def test_convert_reencode_to_ts_uses_h264_aac() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        _options(target=FFmpegTarget.TS, encoding=FFmpegEncoding.REENCODE),
    )

    assert arguments[arguments.index("-c:v") + 1] == "libx264"
    assert arguments[arguments.index("-c:a") + 1] == "aac"
    assert arguments[arguments.index("-f") + 1] == "mpegts"
    assert "-movflags" not in arguments


def test_extract_audio_uses_the_selected_codec() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        _options(operation=FFmpegOperation.EXTRACT_AUDIO, target=FFmpegTarget.MP3),
    )

    assert arguments[arguments.index("-map") + 1] == "0:a:0"
    assert "-vn" in arguments
    assert arguments[arguments.index("-c:a") + 1] == "libmp3lame"
    assert arguments[-1] == "/tmp/output/result.mp3"


def test_extract_audio_supports_aac_and_vorbis() -> None:
    aac = build_ffmpeg_command(
        "ffmpeg",
        _options(operation=FFmpegOperation.EXTRACT_AUDIO, target=FFmpegTarget.AAC),
    )
    ogg = build_ffmpeg_command(
        "ffmpeg",
        _options(operation=FFmpegOperation.EXTRACT_AUDIO, target=FFmpegTarget.OGG),
    )

    assert aac[aac.index("-c:a") + 1] == "aac"
    assert aac[-1] == "/tmp/output/result.aac"
    assert ogg[ogg.index("-c:a") + 1] == "libvorbis"
    assert ogg[-1] == "/tmp/output/result.ogg"


def test_overwrite_uses_force_flag() -> None:
    arguments = build_ffmpeg_command("ffmpeg", _options(overwrite=True))

    assert "-y" in arguments
    assert "-n" not in arguments


def test_quality_changes_only_the_crf_value() -> None:
    base = build_ffmpeg_command(
        "ffmpeg",
        _options(operation=FFmpegOperation.COMPRESS, quality=FFmpegQuality.HIGH),
    )
    replaced = build_ffmpeg_command(
        "ffmpeg",
        replace(
            _options(operation=FFmpegOperation.COMPRESS, quality=FFmpegQuality.HIGH),
            quality=FFmpegQuality.SMALL,
        ),
    )

    assert base[base.index("-crf") + 1] == "18"
    assert replaced[replaced.index("-crf") + 1] == "28"


def test_trim_is_applied_before_and_after_the_input() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        replace(_options(), trim_start_seconds=30.0, trim_end_seconds=90.0),
    )

    assert arguments.index("-ss") < arguments.index("-i")
    assert arguments[arguments.index("-ss") + 1] == "30.000"
    assert arguments.index("-t") > arguments.index("-i")
    assert arguments[arguments.index("-t") + 1] == "60.000"


def test_trim_start_without_end_has_no_duration() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        replace(_options(), trim_start_seconds=12.5),
    )

    assert arguments[arguments.index("-ss") + 1] == "12.500"
    assert "-t" not in arguments


def test_scale_sets_the_video_filter_height() -> None:
    arguments = build_ffmpeg_command(
        "ffmpeg",
        _options(operation=FFmpegOperation.COMPRESS, scale=FFmpegScale.HD_720),
    )

    assert arguments[arguments.index("-vf") + 1] == "scale=-2:720:flags=lanczos"


def test_audio_quality_changes_codec_parameters() -> None:
    mp3 = build_ffmpeg_command(
        "ffmpeg",
        _options(
            operation=FFmpegOperation.EXTRACT_AUDIO,
            target=FFmpegTarget.MP3,
            audio_quality=FFmpegAudioQuality.HIGH,
        ),
    )
    aac = build_ffmpeg_command(
        "ffmpeg",
        _options(
            operation=FFmpegOperation.EXTRACT_AUDIO,
            target=FFmpegTarget.AAC,
            audio_quality=FFmpegAudioQuality.SMALL,
        ),
    )
    opus = build_ffmpeg_command(
        "ffmpeg",
        _options(
            operation=FFmpegOperation.EXTRACT_AUDIO,
            target=FFmpegTarget.OPUS,
            audio_quality=FFmpegAudioQuality.HIGH,
        ),
    )

    assert mp3[mp3.index("-q:a") + 1] == "0"
    assert aac[aac.index("-b:a") + 1] == "128k"
    assert opus[opus.index("-b:a") + 1] == "192k"
