"""Validation helpers for download setup choices."""

from __future__ import annotations

import re
from pathlib import Path

from fetchy.domain.enums import (
    AudioFormat,
    MediaMode,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.errors import DownloadError
from fetchy.domain.models import DownloadOptions

_SUBTITLE_LANGUAGES = re.compile(r"^[A-Za-z0-9_.*,-]+$")
_UNSAFE_FILENAME_CHARACTERS = frozenset("/\\\0\r\n")


def validate_destination(raw: str) -> Path:
    """Return an absolute destination directory or a user-facing error."""
    value = raw.strip()
    if not value:
        raise DownloadError(
            "Choose a download folder.",
            suggestion="Enter a path such as ~/Downloads/Fetchy.",
        )
    if "\0" in value:
        raise DownloadError(
            "The download folder contains an invalid character.",
            suggestion="Enter a normal filesystem path.",
        )
    try:
        destination = Path(value).expanduser()
    except (OSError, RuntimeError) as exc:
        raise DownloadError(
            "The download folder could not be expanded.",
            suggestion="Enter a path such as ~/Downloads/Fetchy.",
            detail=str(exc),
        ) from exc
    if not destination.is_absolute():
        raise DownloadError(
            "The download folder must be an absolute path.",
            suggestion="Use a path such as ~/Downloads/Fetchy.",
        )
    return destination


def validate_filename_template(raw: str) -> str:
    """Validate a flat yt-dlp filename template without path traversal."""
    value = raw.strip()
    if not value:
        raise DownloadError(
            "Enter a filename template.",
            suggestion="Use %(title)s [%(id)s].%(ext)s.",
        )
    if any(character in _UNSAFE_FILENAME_CHARACTERS for character in value):
        raise DownloadError(
            "The filename template cannot contain folders or line breaks.",
            suggestion="Use a flat template such as %(title)s [%(id)s].%(ext)s.",
        )
    return value


def validate_subtitle_languages(raw: str) -> str:
    """Validate comma-separated yt-dlp subtitle language patterns."""
    value = raw.replace(" ", "")
    if not value:
        raise DownloadError(
            "Enter at least one subtitle language.",
            suggestion="Use a language code such as en, or a list like en,de.",
        )
    if _SUBTITLE_LANGUAGES.fullmatch(value) is None:
        raise DownloadError(
            "Subtitle languages contain unsupported characters.",
            suggestion="Use language codes separated by commas, such as en,de.",
        )
    return value


def build_download_options(
    *,
    mode: str,
    destination: str,
    filename_template: str,
    video_quality: str,
    video_container: str,
    audio_format: str,
    embed_metadata: bool,
    embed_thumbnail: bool,
    download_subtitles: bool,
    subtitle_languages: str = "en",
) -> DownloadOptions:
    """Validate raw form values and construct typed download options."""
    try:
        media_mode = MediaMode(mode)
        quality = VideoQuality(video_quality)
        container = VideoContainer(video_container)
        audio = AudioFormat(audio_format)
    except ValueError as exc:
        raise DownloadError(
            "The selected download option is not supported.",
            suggestion="Choose one of the available presets.",
            detail=str(exc),
        ) from exc

    languages = validate_subtitle_languages(subtitle_languages) if download_subtitles else "en"
    return DownloadOptions(
        mode=media_mode,
        destination=validate_destination(destination),
        filename_template=validate_filename_template(filename_template),
        video_quality=quality,
        video_container=container,
        audio_format=audio,
        embed_metadata=embed_metadata,
        embed_thumbnail=embed_thumbnail,
        download_subtitles=download_subtitles,
        subtitle_languages=languages,
    )
