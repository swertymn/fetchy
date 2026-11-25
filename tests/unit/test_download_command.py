"""Tests for download argument construction."""

from __future__ import annotations

from pathlib import Path

from fetchy.core.command_builder import build_download_command
from fetchy.domain.enums import AudioFormat, MediaMode, VideoContainer, VideoQuality
from fetchy.domain.models import DownloadOptions


def _options(
    *,
    mode: MediaMode = MediaMode.VIDEO,
    quality: VideoQuality = VideoQuality.FHD_1080,
    container: VideoContainer = VideoContainer.MP4,
    audio_format: AudioFormat = AudioFormat.BEST,
    embed_metadata: bool = True,
    embed_thumbnail: bool = True,
    subtitles: bool = False,
) -> DownloadOptions:
    return DownloadOptions(
        mode=mode,
        destination=Path("/tmp/fetchy-media"),
        filename_template="%(title)s [%(id)s].%(ext)s",
        video_quality=quality,
        video_container=container,
        audio_format=audio_format,
        embed_metadata=embed_metadata,
        embed_thumbnail=embed_thumbnail,
        download_subtitles=subtitles,
        subtitle_languages="en,de",
    )


def test_video_download_arguments() -> None:
    arguments = build_download_command(
        "/usr/bin/yt-dlp", "https://www.youtube.com/watch?v=abc", _options()
    )

    assert arguments[0] == "/usr/bin/yt-dlp"
    assert "--ignore-config" in arguments
    assert "--no-playlist" in arguments
    assert "--no-overwrites" in arguments
    assert "--newline" in arguments
    assert "--progress" in arguments
    assert "--progress-template" in arguments
    assert "--print" in arguments
    assert "--no-simulate" in arguments
    assert "--merge-output-format" in arguments
    assert arguments[arguments.index("--merge-output-format") + 1] == "mp4"
    assert "--embed-metadata" in arguments
    assert "--embed-thumbnail" in arguments

    format_selector = arguments[arguments.index("-f") + 1]
    assert "height<=1080" in format_selector
    sort = arguments[arguments.index("-S") + 1]
    assert "ext:mp4:m4a" in sort
    assert arguments[arguments.index("-o") + 1] == str(
        Path("/tmp/fetchy-media") / "%(title)s [%(id)s].%(ext)s"
    )
    assert arguments[-1] == "https://www.youtube.com/watch?v=abc"


def test_best_and_mkv_arguments() -> None:
    arguments = build_download_command(
        "yt-dlp",
        "https://www.youtube.com/watch?v=abc",
        _options(quality=VideoQuality.BEST, container=VideoContainer.MKV),
    )

    assert arguments[arguments.index("-f") + 1] == "bv*+ba/b"
    assert arguments[arguments.index("--merge-output-format") + 1] == "mkv"
    assert "ext:mp4:m4a" not in arguments


def test_auto_container_does_not_force_merge_format() -> None:
    arguments = build_download_command(
        "yt-dlp",
        "https://www.youtube.com/watch?v=abc",
        _options(container=VideoContainer.AUTO),
    )

    assert "--merge-output-format" not in arguments


def test_lowest_quality_uses_a_single_stream() -> None:
    arguments = build_download_command(
        "yt-dlp",
        "https://www.youtube.com/watch?v=abc",
        _options(quality=VideoQuality.LOWEST),
    )

    assert arguments[arguments.index("-f") + 1] == "w"


def test_best_audio_does_not_reencode() -> None:
    arguments = build_download_command(
        "yt-dlp",
        "https://www.youtube.com/watch?v=abc",
        _options(
            mode=MediaMode.AUDIO,
            audio_format=AudioFormat.BEST,
            embed_metadata=False,
            embed_thumbnail=False,
        ),
    )

    assert "-x" not in arguments
    assert "--audio-format" not in arguments


def test_audio_conversion_arguments() -> None:
    arguments = build_download_command(
        "yt-dlp",
        "https://www.youtube.com/watch?v=abc",
        _options(
            mode=MediaMode.AUDIO,
            audio_format=AudioFormat.MP3,
            embed_metadata=False,
            embed_thumbnail=False,
        ),
    )

    assert arguments[arguments.index("-f") + 1] == "ba/b"
    assert "-x" in arguments
    assert arguments[arguments.index("--audio-format") + 1] == "mp3"
    assert arguments[arguments.index("--audio-quality") + 1] == "0"


def test_subtitle_arguments() -> None:
    arguments = build_download_command(
        "yt-dlp",
        "https://www.youtube.com/watch?v=abc",
        _options(subtitles=True),
    )

    assert "--write-subs" in arguments
    assert arguments[arguments.index("--sub-langs") + 1] == "en,de"
