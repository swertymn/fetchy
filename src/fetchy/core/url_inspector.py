"""Metadata-only URL inspection through yt-dlp."""

from __future__ import annotations

import json
import logging
import re
import shlex
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit

from fetchy.core.command_builder import (
    INSPECT_TIMEOUT_SECONDS,
    MAX_METADATA_BYTES,
    build_inspect_command,
)
from fetchy.core.process_runner import ProcessResult, run_process
from fetchy.core.urls import validate_url
from fetchy.domain.enums import ContentKind
from fetchy.domain.errors import InspectionError
from fetchy.domain.models import (
    MediaFormat,
    MediaInfo,
    MediaLanguage,
    PlaylistEntry,
    PlaylistInfo,
)

_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_YTDLP_SUGGESTION = "Install yt-dlp or set tools.yt_dlp_path in config.toml."


class ProcessRunner(Protocol):
    """Callable shape that runs an argument list and captures bounded output."""

    async def __call__(
        self,
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult: ...


async def inspect_url(
    url: str,
    executable: str,
    *,
    runner: ProcessRunner | None = None,
    timeout: float = INSPECT_TIMEOUT_SECONDS,
    logger: logging.Logger | None = None,
    js_runtime: str | None = None,
    remote_components: bool = False,
    cookies_file: Path | None = None,
    cookies_browser: str | None = None,
) -> MediaInfo:
    """Fetch metadata for a URL without downloading media."""
    log = logger or logging.getLogger("fetchy.yt_dlp")
    validated_url = validate_url(url)
    if not executable.strip():
        raise InspectionError("yt-dlp is not available.", suggestion=_YTDLP_SUGGESTION)

    arguments = build_inspect_command(
        executable,
        validated_url,
        js_runtime=js_runtime,
        remote_components=remote_components,
        cookies_file=cookies_file,
        cookies_browser=cookies_browser,
    )
    log.info("metadata command: %s", shlex.join(arguments))
    actual_runner = run_process if runner is None else runner
    try:
        result = await actual_runner(
            arguments,
            timeout=timeout,
            max_output_bytes=MAX_METADATA_BYTES,
        )
    except FileNotFoundError as exc:
        log.error("yt-dlp executable not found: %s", exc)
        raise InspectionError(
            "yt-dlp is not available.",
            suggestion=_YTDLP_SUGGESTION,
            detail=str(exc),
        ) from exc
    except OSError as exc:
        log.error("could not start yt-dlp: %s", exc)
        raise InspectionError(
            "Could not start yt-dlp.",
            suggestion="Check the configured yt-dlp path and try again.",
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        log.error("invalid yt-dlp command: %s", exc)
        raise InspectionError(
            "The yt-dlp command could not be started.",
            suggestion="Check the configured yt-dlp path and try again.",
            detail=str(exc),
        ) from exc

    if result.timed_out:
        log.warning("metadata command timed out after %s seconds", timeout)
        raise InspectionError(
            "Reading video information took too long.",
            suggestion="Check your connection and try again.",
        )
    if result.stdout_truncated:
        log.warning("metadata output exceeded the size limit")
        raise InspectionError(
            "The information for this URL is too large to inspect.",
            suggestion="Try a single video or a smaller playlist.",
        )
    if result.returncode != 0:
        error = _error_from_output(result.stderr, result.returncode)
        log.warning(
            "metadata command failed with code %s: %s",
            result.returncode,
            error.detail or error.summary,
        )
        raise error

    if not result.stdout.strip():
        log.warning("metadata command returned no output")
        raise InspectionError(
            "yt-dlp returned no information.",
            suggestion="Check that the link opens in a browser and try again.",
        )

    try:
        payload = json.loads(result.stdout.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        log.warning("metadata output was not valid JSON: %s", exc)
        raise InspectionError(
            "Could not understand the information returned by yt-dlp.",
            suggestion="Make sure yt-dlp is up to date and try again.",
            detail=str(exc),
        ) from exc

    if not isinstance(payload, dict):
        log.warning("metadata output was not a JSON object")
        raise InspectionError(
            "yt-dlp returned an unexpected response.",
            suggestion="Make sure yt-dlp is up to date and try again.",
        )

    media = parse_media_info(payload, url=validated_url)
    log.info("metadata fetched: %s", media.title or validated_url)
    return media


def parse_media_info(payload: Mapping[str, Any], *, url: str) -> MediaInfo:
    """Convert a yt-dlp JSON object into a typed MediaInfo, tolerating missing fields."""
    entries = payload.get("entries")
    is_playlist = payload.get("_type") in {"playlist", "multi_video"} or isinstance(entries, list)
    title = _text(payload.get("title"))
    uploader = _text(payload.get("uploader")) or _text(payload.get("channel"))
    webpage_url = _http_url(payload.get("webpage_url")) or _http_url(payload.get("original_url"))
    thumbnail_url = _thumbnail_url(payload)

    if is_playlist:
        entry_count = _non_negative_int(payload.get("playlist_count"))
        parsed_entries: list[PlaylistEntry] = []
        if isinstance(entries, list):
            if entry_count is None:
                entry_count = len(entries)
            for item in entries:
                if not isinstance(item, dict):
                    continue
                entry_url = _http_url(item.get("url")) or _http_url(item.get("webpage_url"))
                if entry_url is None:
                    continue
                parsed_entries.append(
                    PlaylistEntry(
                        url=entry_url,
                        title=_text(item.get("title")),
                        id=_text(item.get("id")),
                        duration_seconds=_duration(item.get("duration")),
                        uploader=_text(item.get("uploader")) or _text(item.get("channel")),
                    )
                )
        return MediaInfo(
            url=url,
            content_kind=ContentKind.PLAYLIST,
            webpage_url=webpage_url,
            title=title,
            uploader=uploader,
            thumbnail_url=thumbnail_url,
            playlist=PlaylistInfo(
                id=_text(payload.get("id")),
                title=title,
                entry_count=entry_count,
                entries=tuple(parsed_entries),
            ),
        )

    formats = _formats(payload.get("formats"))
    return MediaInfo(
        url=url,
        content_kind=ContentKind.VIDEO,
        webpage_url=webpage_url,
        title=title,
        uploader=uploader,
        duration_seconds=_duration(payload.get("duration")),
        upload_date=_upload_date(payload.get("upload_date")),
        thumbnail_url=thumbnail_url,
        formats=formats,
        audio_languages=_audio_languages(formats),
        subtitle_languages=_subtitle_languages(payload),
    )


def _error_from_output(stderr: bytes, returncode: int) -> InspectionError:
    text = _clean_output(stderr)
    lowered = text.lower()

    categories: tuple[tuple[tuple[str, ...], str, str], ...] = (
        (
            ("sign in to confirm your age", "age-restricted", "age restricted"),
            "This video is age-restricted.",
            "Fetchy does not support signing in yet; try a video without an age restriction.",
        ),
        (
            ("private video", "this video is private"),
            "This video is private.",
            "Try a public video; Fetchy does not support signing in yet.",
        ),
        (
            ("confirm you're not a bot", "confirm you are not a bot"),
            "YouTube is asking for a sign-in check.",
            "Select browser cookies or a cookies file in Settings, then try again.",
        ),
        (
            ("http error 429", "too many requests"),
            "YouTube is temporarily limiting requests.",
            "Wait a few minutes and try again.",
        ),
        (
            ("members-only", "members only", "join this channel"),
            "This video is available to channel members only.",
            "Try a publicly available video.",
        ),
        (
            ("not available in your country", "geo restricted", "geo-restricted"),
            "This video is not available in your region.",
            "Try a different video or network.",
        ),
        (
            ("playlist does not exist", "playlist is unavailable"),
            "This playlist is unavailable.",
            "Check the link or try another playlist.",
        ),
        (
            ("video unavailable", "this video is unavailable", "has been removed"),
            "This video is unavailable.",
            "Check the link or try another video.",
        ),
        (
            ("unsupported url", "is not a valid url"),
            "This URL is not supported.",
            "Paste a YouTube video or playlist link.",
        ),
        (
            (
                "unable to download webpage",
                "getaddrinfo",
                "failed to resolve",
                "name or service not known",
                "temporary failure in name resolution",
                "connection refused",
                "connection reset",
                "timed out",
            ),
            "Could not reach YouTube.",
            "Check your internet connection and try again.",
        ),
    )

    for keywords, summary, suggestion in categories:
        if any(keyword in lowered for keyword in keywords):
            return InspectionError(summary, suggestion=suggestion, detail=text)

    return InspectionError(
        "Could not read information for this URL.",
        suggestion="Check that the link opens in a browser and that yt-dlp is up to date.",
        detail=text or f"yt-dlp exited with code {returncode}.",
    )


def _clean_output(output: bytes) -> str:
    text = _ANSI_ESCAPE.sub("", output.decode("utf-8", errors="replace"))
    lines = [line.strip() for line in text.replace("\r", "").splitlines() if line.strip()]
    if not lines:
        return ""
    return lines[-1][:1000]


def _text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def _http_url(value: Any) -> str | None:
    text = _text(value)
    if text is None:
        return None
    try:
        parts = urlsplit(text)
    except ValueError:
        return None
    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
        return None
    return text


def _duration(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    seconds = float(value)
    return seconds if seconds >= 0 else None


def _upload_date(value: Any) -> date | None:
    text = _text(value)
    if text is None:
        return None
    try:
        return datetime.strptime(text, "%Y%m%d").date()
    except ValueError:
        return None


def _non_negative_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _thumbnail_url(payload: Mapping[str, Any]) -> str | None:
    thumbnail = _http_url(payload.get("thumbnail"))
    if thumbnail is not None:
        return thumbnail

    thumbnails = payload.get("thumbnails")
    if not isinstance(thumbnails, list):
        return None
    for item in reversed(thumbnails):
        if isinstance(item, dict):
            url = _http_url(item.get("url"))
            if url is not None:
                return url
    return None


def _formats(value: Any) -> tuple[MediaFormat, ...]:
    if not isinstance(value, list):
        return ()
    formats: list[MediaFormat] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        format_id = _text(item.get("format_id")) or _text(item.get("id"))
        ext = _text(item.get("ext"))
        if format_id is None or ext is None:
            continue
        formats.append(
            MediaFormat(
                id=format_id,
                ext=ext,
                height=_non_negative_int(item.get("height")),
                width=_non_negative_int(item.get("width")),
                fps=_duration(item.get("fps")),
                vcodec=_text(item.get("vcodec")),
                acodec=_text(item.get("acodec")),
                filesize=_non_negative_int(item.get("filesize"))
                or _non_negative_int(item.get("filesize_approx")),
                format_note=_text(item.get("format_note")),
                language=_text(item.get("language")),
            )
        )
    return tuple(formats)


def _audio_languages(formats: tuple[MediaFormat, ...]) -> tuple[MediaLanguage, ...]:
    names: dict[str, tuple[int, str]] = {}
    for media_format in formats:
        language = media_format.language
        if language is None or not (media_format.has_audio or not media_format.has_video):
            continue
        note = media_format.format_note
        candidate = _language_name_from_note(note, language)
        if candidate is None:
            continue
        if candidate.casefold() == language.casefold():
            priority = 2
        elif note is not None and " - " in note:
            priority = 0
        else:
            priority = 1
        current = names.get(language)
        if current is None or priority < current[0]:
            names[language] = (priority, candidate)
    return tuple(
        MediaLanguage(code=code, name=name if name.casefold() != code.casefold() else None)
        for code, (_, name) in sorted(names.items(), key=lambda item: item[0].casefold())
    )


def _language_name_from_note(note: str | None, language: str) -> str | None:
    if note is None:
        return language
    text = note.strip()
    text = text.split(" - ", 1)[0].strip() if " - " in text else text.split(",", 1)[0].strip()
    text = re.sub(r"\s*\([^)]*\)", "", text).strip()
    text = re.sub(r"\s+original$", "", text, flags=re.IGNORECASE).strip()
    if not text or text.casefold() == language.casefold():
        return language
    return text


def _subtitle_languages(payload: Mapping[str, Any]) -> tuple[MediaLanguage, ...]:
    tracks: list[MediaLanguage] = []
    for automatic, key in ((False, "subtitles"), (True, "automatic_captions")):
        mapping = payload.get(key)
        if not isinstance(mapping, dict):
            continue
        for code_value, entries in mapping.items():
            code = _text(code_value)
            if code is None:
                continue
            name = _subtitle_name(entries)
            tracks.append(MediaLanguage(code=code, name=name, automatic=automatic))
    return tuple(tracks)


def _subtitle_name(entries: Any) -> str | None:
    if not isinstance(entries, list):
        return None
    for entry in entries:
        if isinstance(entry, dict):
            name = _text(entry.get("name"))
            if name is not None:
                return name
    return None
