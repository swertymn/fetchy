"""Tests for local ffmpeg option validation."""

from __future__ import annotations

from pathlib import Path

import pytest

from fetchy.core.ffmpeg_options import build_ffmpeg_options, targets_for_operation
from fetchy.domain.enums import (
    FFmpegAudioQuality,
    FFmpegEncoding,
    FFmpegOperation,
    FFmpegScale,
    FFmpegTarget,
)
from fetchy.domain.errors import FFmpegError


def _input_file(tmp_path: Path) -> Path:
    source = tmp_path / "source.mkv"
    source.write_text("fake media", encoding="utf-8")
    return source


def test_valid_options_build_an_output_path(tmp_path: Path) -> None:
    source = _input_file(tmp_path)
    output = tmp_path / "out"

    options = build_ffmpeg_options(
        operation="convert",
        input_path=str(source),
        output_directory=str(output),
        output_name="compressed",
        target="mp4",
    )

    assert options.input_path == source
    assert options.output_directory == output
    assert options.output_path == output / "compressed.mp4"
    assert options.target is FFmpegTarget.MP4
    assert options.encoding is FFmpegEncoding.COPY


def test_convert_can_request_reencoding(tmp_path: Path) -> None:
    source = _input_file(tmp_path)

    options = build_ffmpeg_options(
        operation="convert",
        input_path=str(source),
        output_directory=str(tmp_path),
        output_name="compatible",
        target="webm",
        encoding="reencode",
    )

    assert options.encoding is FFmpegEncoding.REENCODE
    assert options.target is FFmpegTarget.WEBM


def test_compress_forces_reencoding(tmp_path: Path) -> None:
    source = _input_file(tmp_path)

    options = build_ffmpeg_options(
        operation="compress",
        input_path=str(source),
        output_directory=str(tmp_path),
        output_name="small",
        target="mkv",
        encoding="copy",
    )

    assert options.encoding is FFmpegEncoding.REENCODE


def test_trim_range_is_validated_and_stored(tmp_path: Path) -> None:
    source = _input_file(tmp_path)

    options = build_ffmpeg_options(
        operation="compress",
        input_path=str(source),
        output_directory=str(tmp_path),
        output_name="clip",
        target="mp4",
        trim_start="00:30",
        trim_end="01:45",
    )

    assert options.trim_start_seconds == 30.0
    assert options.trim_end_seconds == 105.0


def test_invalid_trim_range_is_rejected(tmp_path: Path) -> None:
    source = _input_file(tmp_path)

    with pytest.raises(FFmpegError, match="before the trim end"):
        build_ffmpeg_options(
            operation="compress",
            input_path=str(source),
            output_directory=str(tmp_path),
            output_name="clip",
            target="mp4",
            trim_start="00:45",
            trim_end="00:30",
        )


def test_scale_and_audio_quality_are_stored(tmp_path: Path) -> None:
    source = _input_file(tmp_path)

    video = build_ffmpeg_options(
        operation="compress",
        input_path=str(source),
        output_directory=str(tmp_path),
        output_name="video",
        target="mp4",
        scale="720p",
    )
    audio = build_ffmpeg_options(
        operation="extract_audio",
        input_path=str(source),
        output_directory=str(tmp_path),
        output_name="audio",
        target="mp3",
        audio_quality="small",
    )

    assert video.scale is FFmpegScale.HD_720
    assert audio.audio_quality is FFmpegAudioQuality.SMALL


def test_copy_conversion_forces_original_scale(tmp_path: Path) -> None:
    source = _input_file(tmp_path)

    options = build_ffmpeg_options(
        operation="convert",
        input_path=str(source),
        output_directory=str(tmp_path),
        output_name="copy",
        target="mp4",
        encoding="copy",
        scale="1080p",
    )

    assert options.scale is FFmpegScale.ORIGINAL


def test_default_output_name_uses_the_source_stem(tmp_path: Path) -> None:
    source = _input_file(tmp_path)

    options = build_ffmpeg_options(
        operation="extract_audio",
        input_path=str(source),
        output_directory=str(tmp_path),
        output_name="",
        target="mp3",
    )

    assert options.output_name == "source"
    assert options.output_path == tmp_path / "source.mp3"


def test_matching_extension_is_not_duplicated(tmp_path: Path) -> None:
    source = _input_file(tmp_path)

    options = build_ffmpeg_options(
        operation="convert",
        input_path=str(source),
        output_directory=str(tmp_path),
        output_name="clip.mkv",
        target="mkv",
    )

    assert options.output_path == tmp_path / "clip.mkv"


def test_relative_input_path_is_resolved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = _input_file(tmp_path)
    monkeypatch.chdir(tmp_path)

    options = build_ffmpeg_options(
        operation="compress",
        input_path="source.mkv",
        output_directory=str(tmp_path),
        output_name="result",
        target="mp4",
    )

    assert options.input_path == source


def test_missing_input_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(FFmpegError, match="does not exist"):
        build_ffmpeg_options(
            operation="convert",
            input_path=str(tmp_path / "missing.mkv"),
            output_directory=str(tmp_path),
            output_name="result",
            target="mp4",
        )


def test_directory_input_is_rejected(tmp_path: Path) -> None:
    folder = tmp_path / "folder"
    folder.mkdir()

    with pytest.raises(FFmpegError, match="not a regular file"):
        build_ffmpeg_options(
            operation="convert",
            input_path=str(folder),
            output_directory=str(tmp_path),
            output_name="result",
            target="mp4",
        )


def test_output_cannot_replace_the_source(tmp_path: Path) -> None:
    source = tmp_path / "source.mp4"
    source.write_text("fake media", encoding="utf-8")

    with pytest.raises(FFmpegError, match="replace the source"):
        build_ffmpeg_options(
            operation="convert",
            input_path=str(source),
            output_directory=str(tmp_path),
            output_name="source",
            target="mp4",
        )


def test_output_name_rejects_path_separators(tmp_path: Path) -> None:
    source = _input_file(tmp_path)

    with pytest.raises(FFmpegError, match="cannot contain folders"):
        build_ffmpeg_options(
            operation="convert",
            input_path=str(source),
            output_directory=str(tmp_path),
            output_name="../escape",
            target="mp4",
        )


def test_target_must_match_the_operation(tmp_path: Path) -> None:
    source = _input_file(tmp_path)

    with pytest.raises(FFmpegError, match="not available"):
        build_ffmpeg_options(
            operation="extract_audio",
            input_path=str(source),
            output_directory=str(tmp_path),
            output_name="result",
            target="mp4",
        )


def test_targets_for_operation() -> None:
    assert targets_for_operation(FFmpegOperation.CONVERT) == (
        FFmpegTarget.MP4,
        FFmpegTarget.MKV,
        FFmpegTarget.MOV,
        FFmpegTarget.WEBM,
        FFmpegTarget.AVI,
        FFmpegTarget.TS,
    )
    assert targets_for_operation(FFmpegOperation.COMPRESS) == (
        FFmpegTarget.MP4,
        FFmpegTarget.MKV,
        FFmpegTarget.MOV,
        FFmpegTarget.WEBM,
    )
    assert FFmpegTarget.MP3 in targets_for_operation(FFmpegOperation.EXTRACT_AUDIO)
    assert FFmpegTarget.MKV not in targets_for_operation(FFmpegOperation.EXTRACT_AUDIO)
