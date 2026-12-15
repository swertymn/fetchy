"""Tests for download option validation."""

from __future__ import annotations

from pathlib import Path

import pytest

from fetchy.core.options import build_download_options
from fetchy.domain.enums import (
    AudioFormat,
    ExistingFilePolicy,
    MediaMode,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.errors import DownloadError
from fetchy.domain.models import DownloadOptions


def _build(**overrides: object) -> DownloadOptions:
    values: dict[str, object] = {
        "mode": "video",
        "destination": "~/Downloads/Fetchy",
        "filename_template": "%(title)s [%(id)s].%(ext)s",
        "video_quality": "1080p",
        "video_container": "mp4",
        "audio_format": "best",
        "embed_metadata": True,
        "embed_thumbnail": True,
        "download_subtitles": False,
    }
    values.update(overrides)
    return build_download_options(**values)  # type: ignore[arg-type]


def test_valid_video_options() -> None:
    options = _build()

    assert options.mode is MediaMode.VIDEO
    assert options.destination == Path.home() / "Downloads" / "Fetchy"
    assert options.video_quality is VideoQuality.FHD_1080
    assert options.video_container is VideoContainer.MP4
    assert options.audio_format is AudioFormat.BEST
    assert options.requires_ffmpeg


def test_audio_best_without_extras_does_not_require_ffmpeg() -> None:
    options = _build(
        mode="audio",
        audio_format="best",
        embed_metadata=False,
        embed_thumbnail=False,
    )

    assert not options.requires_ffmpeg


def test_lowest_video_without_extras_does_not_require_ffmpeg() -> None:
    options = _build(
        video_quality="worst",
        embed_metadata=False,
        embed_thumbnail=False,
    )

    assert not options.requires_ffmpeg


def test_lowest_video_with_metadata_requires_ffmpeg() -> None:
    options = _build(video_quality="worst")

    assert options.requires_ffmpeg


def test_audio_conversion_requires_ffmpeg() -> None:
    options = _build(
        mode="audio",
        audio_format="mp3",
        embed_metadata=False,
        embed_thumbnail=False,
    )

    assert options.requires_ffmpeg


def test_subtitle_language_spaces_are_removed() -> None:
    options = _build(download_subtitles=True, subtitle_languages="en, de, fr")

    assert options.subtitle_languages == "en,de,fr"


def test_auto_subtitles_validate_selected_languages() -> None:
    options = _build(
        download_subtitles=False,
        download_auto_subtitles=True,
        subtitle_languages="en, de",
    )

    assert options.download_subtitles is False
    assert options.download_auto_subtitles is True
    assert options.subtitle_languages == "en,de"


def test_trim_times_are_normalized() -> None:
    options = _build(trim_start="00:30", trim_end="1:02:03")

    assert options.download_sections == "00:00:30-01:02:03"
    assert options.requires_ffmpeg


def test_trim_start_only_uses_an_open_end() -> None:
    options = _build(trim_start="90:00")

    assert options.download_sections == "01:30:00-inf"


def test_trim_end_only_starts_at_zero() -> None:
    options = _build(trim_end="00:45")

    assert options.download_sections == "00:00:00-00:00:45"


@pytest.mark.parametrize(
    ("trim_start", "trim_end"),
    [
        ("30", ""),
        ("00:99", ""),
        ("00:30:99", ""),
        ("00:30", "00:20"),
        ("00:30", "00:30"),
        ("not-a-time", ""),
    ],
)
def test_invalid_trim_times_are_rejected(trim_start: str, trim_end: str) -> None:
    with pytest.raises(DownloadError):
        _build(trim_start=trim_start, trim_end=trim_end)


def test_file_policy_and_cookies_are_validated(tmp_path: Path) -> None:
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")

    options = _build(
        existing_file_policy="overwrite",
        cookies_file=str(cookies),
    )

    assert options.existing_file_policy is ExistingFilePolicy.OVERWRITE
    assert options.cookies_file == cookies
    assert options.cookies_browser is None


def test_missing_cookies_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(DownloadError):
        _build(cookies_file=str(tmp_path / "missing.txt"))


def test_cookie_file_and_browser_are_mutually_exclusive(tmp_path: Path) -> None:
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("cookie", encoding="utf-8")

    with pytest.raises(DownloadError):
        _build(cookies_file=str(cookies), cookies_browser="firefox")


@pytest.mark.parametrize(
    "overrides",
    [
        {"destination": "relative/path"},
        {"destination": ""},
        {"filename_template": "subdir/%(title)s.%(ext)s"},
        {"filename_template": ""},
        {"download_subtitles": True, "subtitle_languages": "en; rm -rf /"},
        {
            "download_subtitles": False,
            "download_auto_subtitles": True,
            "subtitle_languages": "en; rm -rf /",
        },
        {"mode": "unknown"},
    ],
)
def test_invalid_options_are_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(DownloadError):
        _build(**overrides)
