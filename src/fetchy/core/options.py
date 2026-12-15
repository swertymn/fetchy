"""Validation helpers for download setup choices."""

from __future__ import annotations

import re
from pathlib import Path

from fetchy.core.time_range import TimeRangeError, parse_time_range
from fetchy.domain.enums import (
    AudioFormat,
    ExistingFilePolicy,
    MediaMode,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.errors import DownloadError
from fetchy.domain.models import DownloadOptions

_SUBTITLE_LANGUAGES = re.compile(r"^[A-Za-z0-9_.*,-]+$")
_UNSAFE_FILENAME_CHARACTERS = frozenset("/\\\0\r\n")
_SUPPORTED_COOKIE_BROWSERS = frozenset(
    {"chrome", "chromium", "firefox", "brave", "edge", "opera", "safari", "vivaldi"}
)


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


def build_trim_section(start_raw: str, end_raw: str) -> str | None:
    """Validate optional start/end times and return a yt-dlp section spec."""
    try:
        time_range = parse_time_range(start_raw, end_raw)
    except TimeRangeError as exc:
        raise DownloadError(str(exc), suggestion=exc.suggestion) from exc
    return None if time_range is None else time_range.ytdlp_section()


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
    download_auto_subtitles: bool = False,
    existing_file_policy: str = ExistingFilePolicy.SKIP.value,
    cookies_file: str = "",
    cookies_browser: str = "",
    format_id: str = "",
    format_has_audio: bool = True,
    audio_language: str = "",
    trim_start: str = "",
    trim_end: str = "",
) -> DownloadOptions:
    """Validate raw form values and construct typed download options."""
    try:
        media_mode = MediaMode(mode)
        quality = VideoQuality(video_quality)
        container = VideoContainer(video_container)
        audio = AudioFormat(audio_format)
        file_policy = ExistingFilePolicy(existing_file_policy)
    except ValueError as exc:
        raise DownloadError(
            "The selected download option is not supported.",
            suggestion="Choose one of the available presets.",
            detail=str(exc),
        ) from exc

    subtitles_enabled = download_subtitles or download_auto_subtitles
    languages = validate_subtitle_languages(subtitle_languages) if subtitles_enabled else "en"
    cookies_path = _validated_cookies_file(cookies_file)
    browser = cookies_browser.strip() or None
    if browser is not None and browser not in _SUPPORTED_COOKIE_BROWSERS:
        raise DownloadError(
            "The selected browser for cookies is not supported.",
            suggestion="Choose one of the supported browsers in Settings.",
        )
    if cookies_path is not None and browser is not None:
        raise DownloadError(
            "Choose either a cookies file or browser cookies, not both.",
            suggestion="Disable one of the cookie sources in Settings.",
        )
    selected_format = format_id.strip() or None
    if selected_format is not None and not re.fullmatch(r"[A-Za-z0-9._-]+", selected_format):
        raise DownloadError("The selected format is not valid.")
    language = audio_language.strip() or None
    if language is not None and not re.fullmatch(r"[A-Za-z0-9-]+", language):
        raise DownloadError("The selected audio language is not valid.")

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
        download_auto_subtitles=download_auto_subtitles,
        existing_file_policy=file_policy,
        cookies_file=cookies_path,
        cookies_browser=browser,
        format_id=selected_format,
        format_has_audio=format_has_audio,
        audio_language=language,
        download_sections=build_trim_section(trim_start, trim_end),
    )


def _validated_cookies_file(raw: str) -> Path | None:
    value = raw.strip()
    if not value:
        return None
    if "\0" in value:
        raise DownloadError(
            "The cookies file path contains an invalid character.",
            suggestion="Choose another cookies file in Settings.",
        )
    try:
        path = Path(value).expanduser()
    except (OSError, RuntimeError) as exc:
        raise DownloadError(
            "The cookies file path could not be expanded.",
            suggestion="Choose another cookies file in Settings.",
            detail=str(exc),
        ) from exc
    if not path.is_absolute():
        raise DownloadError(
            "The cookies file path must be absolute.",
            suggestion="Choose the file in Settings or use a path starting with ~.",
        )
    if not path.is_file():
        raise DownloadError(
            "The cookies file does not exist.",
            suggestion="Choose an existing cookies file in Settings.",
        )
    return path
