"""Build external command arguments in one place."""

from __future__ import annotations

from pathlib import Path

from fetchy.core.progress_parser import PATH_TEMPLATE, PROGRESS_TEMPLATE
from fetchy.domain.enums import (
    AudioFormat,
    ExistingFilePolicy,
    MediaMode,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.models import DownloadOptions

INSPECT_TIMEOUT_SECONDS = 20.0
MAX_METADATA_BYTES = 2_000_000

_VIDEO_HEIGHTS = {
    VideoQuality.UHD_2160: 2160,
    VideoQuality.QHD_1440: 1440,
    VideoQuality.FHD_1080: 1080,
    VideoQuality.HD_720: 720,
    VideoQuality.SD_480: 480,
}
_SUPPORTED_JS_RUNTIMES = frozenset({"deno", "node", "quickjs", "bun"})


def _js_arguments(js_runtime: str | None, remote_components: bool) -> list[str]:
    arguments: list[str] = []
    if js_runtime in _SUPPORTED_JS_RUNTIMES and js_runtime != "deno":
        arguments.extend(["--js-runtimes", js_runtime])
    if remote_components:
        arguments.extend(["--remote-components", "ejs:github"])
    return arguments


def _cookie_arguments(
    cookies_file: Path | None,
    cookies_browser: str | None,
) -> list[str]:
    if cookies_file is not None:
        return ["--cookies", str(cookies_file)]
    if cookies_browser is not None:
        return ["--cookies-from-browser", cookies_browser]
    return []


def build_inspect_command(
    executable: str,
    url: str,
    *,
    js_runtime: str | None = None,
    remote_components: bool = False,
    cookies_file: Path | None = None,
    cookies_browser: str | None = None,
) -> list[str]:
    """Build a metadata-only yt-dlp invocation as an argument list."""
    arguments = [
        executable,
        "--ignore-config",
        *_js_arguments(js_runtime, remote_components),
        *_cookie_arguments(cookies_file, cookies_browser),
        "--dump-single-json",
        "--flat-playlist",
        "--skip-download",
        "--no-warnings",
        "--socket-timeout",
        "15",
        url,
    ]
    return arguments


def build_download_command(executable: str, url: str, options: DownloadOptions) -> list[str]:
    """Build a single-media download invocation as an argument list."""
    output_template = options.destination / options.filename_template
    arguments = [
        executable,
        "--ignore-config",
        *_js_arguments(options.js_runtime, options.remote_components),
        "--no-playlist",
        "--socket-timeout",
        "10",
        "--retries",
        "2",
        "--fragment-retries",
        "2",
        "--newline",
        "--progress",
        "--progress-delta",
        "0.5",
        "--color",
        "never",
        "--progress-template",
        PROGRESS_TEMPLATE,
        "--print",
        PATH_TEMPLATE,
        "--no-simulate",
        "-o",
        str(output_template),
    ]

    if options.existing_file_policy is ExistingFilePolicy.OVERWRITE:
        arguments.append("--force-overwrites")
    else:
        arguments.append("--no-overwrites")

    arguments.extend(_cookie_arguments(options.cookies_file, options.cookies_browser))

    if options.download_sections is not None:
        arguments.extend(["--download-sections", f"*{options.download_sections}"])

    if options.mode is MediaMode.VIDEO:
        arguments.extend(_video_arguments(options))
    else:
        arguments.extend(_audio_arguments(options))

    if options.embed_metadata:
        arguments.append("--embed-metadata")
    if options.embed_thumbnail:
        arguments.append("--embed-thumbnail")
    if options.download_subtitles:
        arguments.append("--write-subs")
    if options.download_auto_subtitles:
        arguments.append("--write-auto-subs")
    if options.download_subtitles or options.download_auto_subtitles:
        arguments.extend(["--sub-langs", options.subtitle_languages])

    arguments.append(url)
    return arguments


def _video_arguments(options: DownloadOptions) -> list[str]:
    quality = options.video_quality
    language = options.audio_language
    if options.format_id is not None:
        if options.format_has_audio:
            selector = options.format_id
        elif language is not None:
            selector = (
                f"{options.format_id}+ba[language={language}]/"
                f"{options.format_id}+ba/{options.format_id}"
            )
        else:
            selector = f"{options.format_id}+ba/{options.format_id}"
    elif quality is VideoQuality.BEST:
        selector = f"bv*+ba[language={language}]/bv*+ba/b" if language is not None else "bv*+ba/b"
    elif quality is VideoQuality.LOWEST:
        selector = f"w[language={language}]/w" if language is not None else "w"
    else:
        height = _VIDEO_HEIGHTS[quality]
        video = f"bv*[height<={height}]"
        if language is not None:
            selector = (
                f"{video}+ba[language={language}]/{video}+ba/b[height<={height}]/"
                f"b[height<={height}]"
            )
        else:
            selector = f"{video}+ba/b[height<={height}]/b[height<={height}]"

    sort = "res,fps"
    arguments = ["-f", selector, "-S", sort]
    if options.video_container is VideoContainer.MP4:
        arguments[3] = f"{sort},ext:mp4:m4a"
        arguments.extend(["--merge-output-format", "mp4"])
    elif options.video_container is VideoContainer.MKV:
        arguments.extend(["--merge-output-format", "mkv"])
    return arguments


def _audio_arguments(options: DownloadOptions) -> list[str]:
    if options.format_id is not None:
        selector = options.format_id
        if options.audio_language is not None:
            selector = f"{selector}[language={options.audio_language}]/{selector}"
    elif options.audio_language is not None:
        selector = f"ba[language={options.audio_language}]/ba/b"
    else:
        selector = "ba/b"
    arguments = ["-f", selector]
    if options.audio_format is not AudioFormat.BEST:
        arguments.extend(
            [
                "-x",
                "--audio-format",
                options.audio_format.value,
                "--audio-quality",
                "0",
            ]
        )
    return arguments
