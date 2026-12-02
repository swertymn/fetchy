"""Validation helpers for local ffmpeg operations."""

from __future__ import annotations

from pathlib import Path

from fetchy.core.options import validate_destination
from fetchy.core.time_range import TimeRangeError, parse_time_range
from fetchy.domain.enums import (
    FFmpegAudioQuality,
    FFmpegEncoding,
    FFmpegOperation,
    FFmpegQuality,
    FFmpegScale,
    FFmpegTarget,
)
from fetchy.domain.errors import FFmpegError
from fetchy.domain.models import FFmpegOptions

H264_CRF_BY_QUALITY = {
    FFmpegQuality.HIGH: "18",
    FFmpegQuality.BALANCED: "23",
    FFmpegQuality.SMALL: "28",
}
VP9_CRF_BY_QUALITY = {
    FFmpegQuality.HIGH: "24",
    FFmpegQuality.BALANCED: "32",
    FFmpegQuality.SMALL: "40",
}
MPEG4_QSCALE_BY_QUALITY = {
    FFmpegQuality.HIGH: "2",
    FFmpegQuality.BALANCED: "5",
    FFmpegQuality.SMALL: "8",
}
VIDEO_TARGETS = (
    FFmpegTarget.MP4,
    FFmpegTarget.MKV,
    FFmpegTarget.MOV,
    FFmpegTarget.WEBM,
    FFmpegTarget.AVI,
    FFmpegTarget.TS,
)
COMPRESS_TARGETS = (
    FFmpegTarget.MP4,
    FFmpegTarget.MKV,
    FFmpegTarget.MOV,
    FFmpegTarget.WEBM,
)
AUDIO_TARGETS = (
    FFmpegTarget.MP3,
    FFmpegTarget.M4A,
    FFmpegTarget.AAC,
    FFmpegTarget.OGG,
    FFmpegTarget.OPUS,
    FFmpegTarget.FLAC,
    FFmpegTarget.WAV,
)
_TARGETS_BY_OPERATION = {
    FFmpegOperation.CONVERT: VIDEO_TARGETS,
    FFmpegOperation.COMPRESS: COMPRESS_TARGETS,
    FFmpegOperation.EXTRACT_AUDIO: AUDIO_TARGETS,
}
_UNSAFE_FILENAME_CHARACTERS = frozenset("/\\\0\r\n")


def targets_for_operation(operation: FFmpegOperation) -> tuple[FFmpegTarget, ...]:
    """Return the output formats offered for an operation."""
    return _TARGETS_BY_OPERATION[operation]


def build_ffmpeg_options(
    *,
    operation: str,
    input_path: str,
    output_directory: str,
    output_name: str,
    target: str,
    quality: str = FFmpegQuality.BALANCED.value,
    encoding: str = FFmpegEncoding.COPY.value,
    scale: str = FFmpegScale.ORIGINAL.value,
    audio_quality: str = FFmpegAudioQuality.BALANCED.value,
    trim_start: str = "",
    trim_end: str = "",
    overwrite: bool = False,
) -> FFmpegOptions:
    """Validate raw form values and construct typed ffmpeg options."""
    try:
        selected_operation = FFmpegOperation(operation)
        selected_target = FFmpegTarget(target)
        selected_quality = FFmpegQuality(quality)
        selected_encoding = FFmpegEncoding(encoding)
        selected_scale = FFmpegScale(scale)
        selected_audio_quality = FFmpegAudioQuality(audio_quality)
    except ValueError as exc:
        raise FFmpegError(
            "The selected ffmpeg option is not supported.",
            suggestion="Choose one of the available operations and formats.",
            detail=str(exc),
        ) from exc

    if selected_operation is FFmpegOperation.COMPRESS:
        selected_encoding = FFmpegEncoding.REENCODE
    elif selected_operation is FFmpegOperation.EXTRACT_AUDIO:
        selected_encoding = FFmpegEncoding.COPY
    if selected_operation is FFmpegOperation.EXTRACT_AUDIO or (
        selected_operation is FFmpegOperation.CONVERT and selected_encoding is FFmpegEncoding.COPY
    ):
        selected_scale = FFmpegScale.ORIGINAL

    try:
        time_range = parse_time_range(trim_start, trim_end)
    except TimeRangeError as exc:
        raise FFmpegError(str(exc), suggestion=exc.suggestion) from exc

    if selected_target not in targets_for_operation(selected_operation):
        raise FFmpegError(
            "This output format is not available for the selected operation.",
            suggestion="Choose a format from the list and try again.",
        )

    source = _validated_input_file(input_path)
    directory = validate_destination(output_directory)
    name = _validated_output_name(output_name or source.stem, selected_target)
    output = directory / f"{name}.{selected_target.value}"
    if output.resolve() == source.resolve():
        raise FFmpegError(
            "The output would replace the source file.",
            suggestion="Choose another output folder or name; the source is never modified.",
        )

    return FFmpegOptions(
        operation=selected_operation,
        input_path=source,
        output_directory=directory,
        output_name=name,
        target=selected_target,
        quality=selected_quality,
        encoding=selected_encoding,
        scale=selected_scale,
        audio_quality=selected_audio_quality,
        trim_start_seconds=None if time_range is None else time_range.start_seconds,
        trim_end_seconds=None if time_range is None else time_range.end_seconds,
        overwrite=overwrite,
    )


def _validated_input_file(raw: str) -> Path:
    value = raw.strip()
    if not value:
        raise FFmpegError(
            "Choose an input file.",
            suggestion="Enter the path to an existing video or audio file.",
        )
    if "\0" in value:
        raise FFmpegError(
            "The input path contains an invalid character.",
            suggestion="Enter a normal filesystem path.",
        )
    try:
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = path.resolve()
    except (OSError, RuntimeError) as exc:
        raise FFmpegError(
            "The input path could not be expanded.",
            suggestion="Enter a path to an existing media file.",
            detail=str(exc),
        ) from exc
    if not path.exists():
        raise FFmpegError(
            "The input file does not exist.",
            suggestion="Check the path and choose an existing media file.",
        )
    if not path.is_file():
        raise FFmpegError(
            "The input path is not a regular file.",
            suggestion="Choose a video or audio file, not a folder.",
        )
    return path


def _validated_output_name(raw: str, target: FFmpegTarget) -> str:
    value = raw.strip()
    suffix = f".{target.value}"
    if value.lower().endswith(suffix):
        value = value[: -len(suffix)].rstrip()
    if not value:
        raise FFmpegError(
            "Enter an output name.",
            suggestion="Use a name without folders, for example video-compressed.",
        )
    if any(character in _UNSAFE_FILENAME_CHARACTERS for character in value):
        raise FFmpegError(
            "The output name cannot contain folders or line breaks.",
            suggestion="Use a flat name; the extension is added automatically.",
        )
    return value
