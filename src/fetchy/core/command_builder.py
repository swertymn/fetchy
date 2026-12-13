"""Build external command arguments in one place."""

from __future__ import annotations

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


def build_inspect_command(
    executable: str,
    url: str,
    *,
    js_runtime: str | None = None,
    remote_components: bool = False,
) -> list[str]:
    """Build a metadata-only yt-dlp invocation as an argument list."""
    arguments = [
        executable,
        "--ignore-config",
        *_js_arguments(js_runtime, remote_components),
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

    if options.cookies_file is not None:
        arguments.extend(["--cookies", str(options.cookies_file)])
    elif options.cookies_browser is not None:
        arguments.extend(["--cookies-from-browser", options.cookies_browser])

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
        arguments.extend(["--write-subs", "--sub-langs", options.subtitle_languages])

    arguments.append(url)
    return arguments


def _video_arguments(options: DownloadOptions) -> list[str]:
    quality = options.video_quality
    if options.format_id is not None:
        selector = (
            options.format_id
            if options.format_has_audio
            else f"{options.format_id}+ba/{options.format_id}"
        )
    elif quality is VideoQuality.BEST:
        selector = "bv*+ba/b"
    elif quality is VideoQuality.LOWEST:
        selector = "w"
    else:
        height = _VIDEO_HEIGHTS[quality]
        selector = f"bv*[height<={height}]+ba/b[height<={height}]/b[height<={height}]"

    sort = "res,fps"
    arguments = ["-f", selector, "-S", sort]
    if options.video_container is VideoContainer.MP4:
        arguments[3] = f"{sort},ext:mp4:m4a"
        arguments.extend(["--merge-output-format", "mp4"])
    elif options.video_container is VideoContainer.MKV:
        arguments.extend(["--merge-output-format", "mkv"])
    return arguments


def _audio_arguments(options: DownloadOptions) -> list[str]:
    selector = options.format_id or "ba/b"
    arguments = ["-f", selector]
    if options.audio_language is not None:
        arguments.extend(["-S", f"lang:{options.audio_language},abr"])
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
