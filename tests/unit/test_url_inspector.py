"""Tests for metadata parsing and inspection errors, with a mocked runner."""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest

from fetchy.core.process_runner import ProcessResult
from fetchy.core.url_inspector import ProcessRunner, inspect_url, parse_media_info
from fetchy.core.urls import validate_url
from fetchy.domain.enums import ContentKind
from fetchy.domain.errors import InspectionError, InvalidUrlError

URL = "https://www.youtube.com/watch?v=abc123"


def _encoding_runner(
    payload: object | None,
    *,
    returncode: int = 0,
    stderr: bytes = b"",
    calls: list[list[str]] | None = None,
    stdout: bytes | None = None,
    timed_out: bool = False,
    stdout_truncated: bool = False,
) -> ProcessRunner:
    async def runner(
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult:
        if calls is not None:
            calls.append(list(arguments))
        encoded = stdout if stdout is not None else json.dumps(payload).encode()
        return ProcessResult(
            returncode=returncode,
            stdout=encoded,
            stderr=stderr,
            timed_out=timed_out,
            stdout_truncated=stdout_truncated,
        )

    return runner


async def test_inspects_with_configured_cookies() -> None:
    calls: list[list[str]] = []
    payload = {"_type": "video", "id": "abc123", "title": "Cookie video"}

    await inspect_url(
        URL,
        "/usr/bin/yt-dlp",
        runner=_encoding_runner(payload, calls=calls),
        cookies_browser="firefox",
    )

    assert calls
    assert calls[0][calls[0].index("--cookies-from-browser") + 1] == "firefox"

    calls.clear()
    await inspect_url(
        URL,
        "/usr/bin/yt-dlp",
        runner=_encoding_runner(payload, calls=calls),
        cookies_file=Path("/home/user/cookies.txt"),
    )

    assert calls
    assert calls[0][calls[0].index("--cookies") + 1] == "/home/user/cookies.txt"


async def test_inspects_video_metadata() -> None:
    calls: list[list[str]] = []
    payload = {
        "_type": "video",
        "id": "abc123",
        "title": "A test video",
        "uploader": "Test Channel",
        "duration": 212,
        "upload_date": "20240102",
        "thumbnail": "https://i.ytimg.com/vi/abc123/maxresdefault.jpg",
        "webpage_url": "https://www.youtube.com/watch?v=abc123",
    }

    media = await inspect_url(
        URL,
        "/usr/bin/yt-dlp",
        runner=_encoding_runner(payload, calls=calls),
    )

    assert calls
    assert calls[0][-1] == URL
    assert media.content_kind is ContentKind.VIDEO
    assert media.title == "A test video"
    assert media.uploader == "Test Channel"
    assert media.duration_seconds == 212.0
    assert media.upload_date == date(2024, 1, 2)
    assert media.thumbnail_url == payload["thumbnail"]
    assert media.webpage_url == URL
    assert media.playlist is None


async def test_inspects_playlist_metadata() -> None:
    payload = {
        "_type": "playlist",
        "id": "PL123",
        "title": "A test playlist",
        "uploader": "Test Channel",
        "playlist_count": 25,
        "webpage_url": "https://www.youtube.com/playlist?list=PL123",
        "entries": [
            {
                "id": "one",
                "title": "First entry",
                "url": "https://www.youtube.com/watch?v=one",
            },
            {
                "id": "two",
                "title": "Second entry",
                "url": "https://www.youtube.com/watch?v=two",
            },
        ],
    }

    media = await inspect_url(
        "https://www.youtube.com/playlist?list=PL123",
        "/usr/bin/yt-dlp",
        runner=_encoding_runner(payload),
    )

    assert media.content_kind is ContentKind.PLAYLIST
    assert media.title == "A test playlist"
    assert media.playlist is not None
    assert media.playlist.id == "PL123"
    assert media.playlist.entry_count == 25
    assert media.duration_seconds is None
    assert media.playlist.title == "A test playlist"
    assert [entry.url for entry in media.playlist.entries] == [
        "https://www.youtube.com/watch?v=one",
        "https://www.youtube.com/watch?v=two",
    ]
    assert media.playlist.entries[0].title == "First entry"


async def test_playlist_entry_count_falls_back_to_entries_length() -> None:
    payload = {
        "_type": "playlist",
        "title": "Mix",
        "entries": [
            {"id": "one", "url": "https://www.youtube.com/watch?v=one"},
            {"id": "two", "url": "https://www.youtube.com/watch?v=two"},
            {"id": "three", "url": "https://www.youtube.com/watch?v=three"},
        ],
    }

    media = await inspect_url(URL, "yt-dlp", runner=_encoding_runner(payload))

    assert media.playlist is not None
    assert media.playlist.entry_count == 3
    assert len(media.playlist.entries) == 3


async def test_missing_metadata_is_tolerated() -> None:
    payload = {"_type": "video", "id": "abc123"}

    media = await inspect_url(URL, "yt-dlp", runner=_encoding_runner(payload))

    assert media.content_kind is ContentKind.VIDEO
    assert media.title is None
    assert media.uploader is None
    assert media.duration_seconds is None
    assert media.upload_date is None
    assert media.thumbnail_url is None
    assert media.webpage_url is None
    assert media.formats == ()


async def test_formats_are_parsed() -> None:
    payload = {
        "_type": "video",
        "formats": [
            {
                "format_id": "137",
                "ext": "mp4",
                "height": 1080,
                "fps": 30,
                "vcodec": "avc1.640028",
                "acodec": "none",
                "filesize": 50_000_000,
            },
            {
                "format_id": "140",
                "ext": "m4a",
                "vcodec": "none",
                "acodec": "mp4a.40.2",
                "language": "en",
            },
            {"bad": "entry"},
        ],
    }

    media = await inspect_url(URL, "yt-dlp", runner=_encoding_runner(payload))

    assert len(media.formats) == 2
    video_format = media.formats[0]
    assert video_format.id == "137"
    assert video_format.height == 1080
    assert video_format.has_video
    assert not video_format.has_audio
    audio_format = media.formats[1]
    assert audio_format.language == "en"
    assert audio_format.has_audio
    assert not audio_format.has_video


def test_audio_languages_and_subtitles_are_parsed() -> None:
    payload = {
        "_type": "video",
        "formats": [
            {
                "format_id": "140",
                "ext": "m4a",
                "vcodec": "none",
                "acodec": "mp4a.40.2",
                "language": "ru",
                "format_note": "Russian, medium",
            },
            {
                "format_id": "233-8",
                "ext": "mp4",
                "vcodec": "none",
                "language": "ru",
                "format_note": "Русский - dubbed",
            },
            {
                "format_id": "140-12",
                "ext": "m4a",
                "vcodec": "none",
                "acodec": "mp4a.40.2",
                "language": "en",
                "format_note": "English original (default), medium",
            },
            {
                "format_id": "137",
                "ext": "mp4",
                "height": 1080,
                "vcodec": "avc1.640028",
                "acodec": "none",
            },
        ],
        "subtitles": {
            "en": [{"name": "English"}],
            "ru": [{"name": "Russian"}],
        },
        "automatic_captions": {
            "en": [{"name": "English"}],
            "en-orig": [{"name": "English (Original)"}],
            "ru": [],
        },
    }

    media = parse_media_info(payload, url=URL)

    assert [(item.code, item.name) for item in media.audio_languages] == [
        ("en", "English"),
        ("ru", "Русский"),
    ]
    assert [(item.code, item.name, item.automatic) for item in media.subtitle_languages] == [
        ("en", "English", False),
        ("ru", "Russian", False),
        ("en", "English", True),
        ("en-orig", "English (Original)", True),
        ("ru", None, True),
    ]


def test_thumbnail_falls_back_to_the_largest_thumbnail() -> None:
    payload = {
        "thumbnails": [
            {"url": "https://example.com/small.jpg"},
            {"url": "https://example.com/large.jpg"},
        ]
    }

    media = parse_media_info(payload, url=URL)

    assert media.thumbnail_url == "https://example.com/large.jpg"


def test_unexpected_field_types_are_ignored() -> None:
    payload = {
        "title": 42,
        "uploader": [],
        "duration": "long",
        "upload_date": "not-a-date",
        "thumbnail": "ftp://example.com/thumb.jpg",
        "thumbnails": "not-a-list",
        "webpage_url": "javascript:alert(1)",
    }

    media = parse_media_info(payload, url=URL)

    assert media.title is None
    assert media.uploader is None
    assert media.duration_seconds is None
    assert media.upload_date is None
    assert media.thumbnail_url is None
    assert media.webpage_url is None


async def test_invalid_url_is_rejected_before_running_ytdlp() -> None:
    calls: list[list[str]] = []

    with pytest.raises(InvalidUrlError):
        await inspect_url("ftp://example.com", "yt-dlp", runner=_encoding_runner(None, calls=calls))

    assert calls == []


async def test_missing_ytdlp_is_reported() -> None:
    async def missing_runner(
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult:
        raise FileNotFoundError("yt-dlp")

    with pytest.raises(InspectionError) as error:
        await inspect_url(URL, "yt-dlp", runner=missing_runner)

    assert "not available" in error.value.summary.lower()
    assert "yt-dlp" in error.value.suggestion


async def test_nonzero_exit_reports_private_video() -> None:
    runner = _encoding_runner(
        None,
        returncode=1,
        stderr=b"ERROR: [youtube] abc123: Private video. Sign in if you've been granted access\n",
    )

    with pytest.raises(InspectionError) as error:
        await inspect_url(URL, "yt-dlp", runner=runner)

    assert "private" in error.value.summary.lower()
    assert "signing in" in error.value.suggestion.lower()


@pytest.mark.parametrize(
    ("stderr", "expected"),
    [
        (b"ERROR: Sign in to confirm your age", "age-restricted"),
        (b"ERROR: Sign in to confirm you're not a bot", "sign-in check"),
        (b"ERROR: HTTP Error 429: Too Many Requests", "limiting"),
        (b"ERROR: This video is not available in your country", "region"),
        (b"ERROR: Unable to download webpage: timed out", "reach"),
        (b"ERROR: Unsupported URL: https://example.com", "not supported"),
    ],
)
async def test_stderr_categories(stderr: bytes, expected: str) -> None:
    runner = _encoding_runner(None, returncode=1, stderr=stderr)

    with pytest.raises(InspectionError) as error:
        await inspect_url(URL, "yt-dlp", runner=runner)

    assert expected in error.value.summary.lower()


async def test_timeout_is_reported() -> None:
    runner = _encoding_runner(None, timed_out=True)

    with pytest.raises(InspectionError) as error:
        await inspect_url(URL, "yt-dlp", runner=runner)

    assert "too long" in error.value.summary.lower()


async def test_truncated_output_is_reported() -> None:
    runner = _encoding_runner(None, stdout_truncated=True)

    with pytest.raises(InspectionError) as error:
        await inspect_url(URL, "yt-dlp", runner=runner)

    assert "too large" in error.value.summary.lower()


async def test_invalid_json_is_reported() -> None:
    runner = _encoding_runner(None, stdout=b"this is not json")

    with pytest.raises(InspectionError) as error:
        await inspect_url(URL, "yt-dlp", runner=runner)

    assert "understand" in error.value.summary.lower()


async def test_non_object_json_is_reported() -> None:
    runner = _encoding_runner(None, stdout=b"[1, 2, 3]")

    with pytest.raises(InspectionError) as error:
        await inspect_url(URL, "yt-dlp", runner=runner)

    assert "unexpected" in error.value.summary.lower()


def test_validate_url_is_still_used_by_inspector_helpers() -> None:
    with pytest.raises(InvalidUrlError):
        validate_url("")


async def test_inspection_command_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="fetchy.yt_dlp")

    await inspect_url(
        URL,
        "yt-dlp",
        runner=_encoding_runner({"_type": "video", "title": "Logged video"}),
    )

    assert "metadata command" in caplog.text
    assert "metadata fetched: Logged video" in caplog.text
