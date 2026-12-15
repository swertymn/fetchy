"""Tests for download argument construction."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fetchy.core.command_builder import build_download_command
from fetchy.domain.enums import (
    AudioFormat,
    ExistingFilePolicy,
    MediaMode,
    VideoContainer,
    VideoQuality,
)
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
    assert "--socket-timeout" in arguments
    assert arguments[arguments.index("--socket-timeout") + 1] == "10"
    assert arguments[arguments.index("--retries") + 1] == "2"
    assert arguments[arguments.index("--fragment-retries") + 1] == "2"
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
    assert "--write-auto-subs" not in arguments
    assert arguments[arguments.index("--sub-langs") + 1] == "en,de"


def test_auto_subtitle_arguments() -> None:
    options = replace(_options(), download_subtitles=False, download_auto_subtitles=True)

    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", options)

    assert "--write-auto-subs" in arguments
    assert "--write-subs" not in arguments
    assert arguments[arguments.index("--sub-langs") + 1] == "en,de"


def test_overwrite_and_cookie_arguments(tmp_path: Path) -> None:
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("cookie", encoding="utf-8")
    options = replace(
        _options(),
        existing_file_policy=ExistingFilePolicy.OVERWRITE,
        cookies_file=cookies,
    )

    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", options)

    assert "--force-overwrites" in arguments
    assert "--no-overwrites" not in arguments
    assert "--cookies" in arguments
    assert arguments[arguments.index("--cookies") + 1] == str(cookies)


def test_browser_cookie_arguments() -> None:
    options = replace(_options(), cookies_browser="firefox")

    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", options)

    assert "--cookies-from-browser" in arguments
    assert arguments[arguments.index("--cookies-from-browser") + 1] == "firefox"
    assert "--cookies" not in arguments


def test_specific_video_format_arguments() -> None:
    options = replace(_options(), format_id="137", format_has_audio=False)

    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", options)

    assert arguments[arguments.index("-f") + 1] == "137+ba/137"


def test_audio_language_arguments() -> None:
    options = replace(
        _options(
            mode=MediaMode.AUDIO,
            audio_format=AudioFormat.BEST,
            embed_metadata=False,
            embed_thumbnail=False,
        ),
        audio_language="de",
    )

    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", options)

    assert arguments[arguments.index("-f") + 1] == "ba[language=de]/ba/b"
    assert "-S" not in arguments


def test_audio_language_prefers_requested_track_in_video_mode() -> None:
    options = replace(_options(quality=VideoQuality.BEST), audio_language="de")

    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", options)

    assert arguments[arguments.index("-f") + 1] == "bv*+ba[language=de]/bv*+ba/b"


def test_audio_language_applies_to_specific_video_and_height_formats() -> None:
    specific = replace(_options(), format_id="137", format_has_audio=False, audio_language="de")
    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", specific)

    assert arguments[arguments.index("-f") + 1] == "137+ba[language=de]/137+ba/137"

    limited = replace(_options(), video_quality=VideoQuality.FHD_1080, audio_language="de")
    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", limited)

    assert "height<=1080]+ba[language=de]/" in arguments[arguments.index("-f") + 1]


def test_specific_audio_format_arguments() -> None:
    options = replace(
        _options(
            mode=MediaMode.AUDIO,
            audio_format=AudioFormat.BEST,
            embed_metadata=False,
            embed_thumbnail=False,
        ),
        format_id="140",
    )

    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", options)

    assert arguments[arguments.index("-f") + 1] == "140"


def test_js_runtime_and_remote_ejs_arguments() -> None:
    options = replace(_options(), js_runtime="node", remote_components=True)

    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", options)

    assert arguments[arguments.index("--js-runtimes") + 1] == "node"
    assert arguments[arguments.index("--remote-components") + 1] == "ejs:github"


def test_download_sections_argument() -> None:
    options = replace(_options(), download_sections="00:00:30-00:01:45")

    arguments = build_download_command("yt-dlp", "https://www.youtube.com/watch?v=abc", options)

    assert "--download-sections" in arguments
    assert arguments[arguments.index("--download-sections") + 1] == "*00:00:30-00:01:45"
