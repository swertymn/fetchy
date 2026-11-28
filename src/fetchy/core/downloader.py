"""Execute a yt-dlp download with streaming progress and safe cleanup."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import re
import shlex
import signal
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from fetchy.core.command_builder import build_download_command
from fetchy.core.progress_parser import parse_output_path, parse_progress_line
from fetchy.domain.errors import DownloadError
from fetchy.domain.models import DownloadOptions, DownloadProgress

MAX_STDERR_BYTES = 64 * 1024
_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")

ProgressCallback = Callable[[DownloadProgress], None]


@dataclass(frozen=True, slots=True)
class DownloadResult:
    """Outcome of a finished download process."""

    returncode: int
    output_path: Path | None
    stderr: str


async def download_media(
    url: str,
    options: DownloadOptions,
    executable: str,
    *,
    progress_callback: ProgressCallback | None = None,
    max_stderr_bytes: int = MAX_STDERR_BYTES,
    logger: logging.Logger | None = None,
) -> DownloadResult:
    """Run yt-dlp, stream progress, and return the final path when known."""
    log = logger or logging.getLogger("fetchy.yt_dlp")
    arguments = build_download_command(executable, url, options)
    log.info("download command: %s", shlex.join(arguments))
    if os.name == "posix":
        process = await asyncio.create_subprocess_exec(
            *arguments,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            limit=1024 * 1024,
            start_new_session=True,
        )
    else:
        process = await asyncio.create_subprocess_exec(
            *arguments,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            limit=1024 * 1024,
        )

    stdout_stream = process.stdout
    stderr_stream = process.stderr
    if stdout_stream is None or stderr_stream is None:
        process.kill()
        await process.wait()
        raise RuntimeError("download subprocess pipes were not created")

    stdout_task = asyncio.create_task(
        _read_stdout(stdout_stream, progress_callback),
        name="fetchy-download-stdout",
    )
    stderr_task = asyncio.create_task(
        _read_stderr(stderr_stream, max_stderr_bytes),
        name="fetchy-download-stderr",
    )

    try:
        await process.wait()
    except asyncio.CancelledError:
        log.warning("download cancelled; terminating yt-dlp")
        await _terminate_process_group(process)
        stdout_task.cancel()
        stderr_task.cancel()
        await asyncio.gather(stdout_task, stderr_task, return_exceptions=True)
        raise

    output_path = await stdout_task
    stderr = await stderr_task
    stderr_text = stderr.decode("utf-8", errors="replace").strip()
    log.info(
        "download process exited with code %s; output=%s",
        process.returncode,
        output_path or "unknown",
    )
    if stderr_text:
        log.debug("download stderr:\n%s", stderr_text)
    return DownloadResult(
        returncode=process.returncode if process.returncode is not None else -1,
        output_path=output_path,
        stderr=stderr_text,
    )


async def _read_stdout(
    stream: asyncio.StreamReader,
    progress_callback: ProgressCallback | None,
) -> Path | None:
    output_path: Path | None = None
    while line := await stream.readline():
        text = line.decode("utf-8", errors="replace")
        progress = parse_progress_line(text)
        if progress is not None:
            if progress_callback is not None:
                progress_callback(progress)
            continue
        parsed_path = parse_output_path(text)
        if parsed_path is not None:
            output_path = parsed_path
    return output_path


async def _read_stderr(stream: asyncio.StreamReader, max_bytes: int) -> bytes:
    retained = bytearray()
    while chunk := await stream.read(8192):
        retained.extend(chunk)
        if len(retained) > max_bytes:
            del retained[: len(retained) - max_bytes]
    return bytes(retained)


async def _terminate_process_group(process: asyncio.subprocess.Process) -> None:
    if process.returncode is not None:
        return
    if os.name == "posix":
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(os.getpgid(process.pid), signal.SIGTERM)
        try:
            await asyncio.wait_for(process.wait(), timeout=3.0)
            return
        except TimeoutError:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            await process.wait()
    else:
        process.terminate()
        try:
            await asyncio.wait_for(process.wait(), timeout=3.0)
        except TimeoutError:
            process.kill()
            await process.wait()


def download_failure(stderr: str, returncode: int) -> DownloadError:
    """Translate yt-dlp stderr into a safe, actionable download error."""
    text = _clean_output(stderr)
    lowered = text.lower()
    detail = _last_line(text)

    if "ffmpeg" in lowered and any(
        phrase in lowered for phrase in ("not found", "not installed", "not available")
    ):
        return DownloadError(
            "ffmpeg is required but was not found.",
            suggestion="Install ffmpeg or set tools.ffmpeg_path in config.toml.",
            detail=detail,
        )
    if "mutagen" in lowered and "not found" in lowered:
        return DownloadError(
            "Metadata embedding requires the mutagen module.",
            suggestion=(
                "Install mutagen for the Python environment that provides yt-dlp, "
                "or disable Embed metadata."
            ),
            detail=detail,
        )
    if "supported filetypes for thumbnail embedding" in lowered:
        return DownloadError(
            "Thumbnail embedding is not supported for this output format.",
            suggestion=(
                "Disable Embed thumbnail, or choose MP3/M4A/FLAC for audio or MP4/MKV for video."
            ),
            detail=detail,
        )
    if "no space left on device" in lowered:
        return DownloadError(
            "The destination disk is full.",
            suggestion="Free some space or choose another download folder.",
            detail=detail,
        )
    if "permission denied" in lowered:
        return DownloadError(
            "Fetchy cannot write to the destination.",
            suggestion="Choose a folder you can write to and try again.",
            detail=detail,
        )
    if "private video" in lowered or "sign in" in lowered:
        return DownloadError(
            "This video requires access that Fetchy does not support yet.",
            suggestion="Try a public video; signing in is not available.",
            detail=detail,
        )
    if any(
        phrase in lowered
        for phrase in (
            "unable to download webpage",
            "getaddrinfo",
            "failed to resolve",
            "connection refused",
            "connection reset",
            "timed out",
        )
    ):
        return DownloadError(
            "Could not connect to YouTube.",
            suggestion="Check your internet connection and try again.",
            detail=detail,
        )
    if (
        "n challenge" in lowered or "challenge solver" in lowered
    ) and "requested format is not available" in lowered:
        return DownloadError(
            "YouTube rejected the download request.",
            suggestion=(
                "Update yt-dlp and install Deno >=2.3; Fetchy enables EJS downloads "
                "automatically when supported. Fetchy cannot bypass YouTube checks."
            ),
            detail=detail,
        )
    if "requested format is not available" in lowered:
        return DownloadError(
            "The selected quality is not available for this video.",
            suggestion="Choose another quality preset and try again.",
            detail=detail,
        )

    return DownloadError(
        "The download failed.",
        suggestion="Check the destination folder and that yt-dlp is up to date.",
        detail=detail or f"yt-dlp exited with code {returncode}.",
    )


def _clean_output(output: str) -> str:
    text = _ANSI_ESCAPE.sub("", output).replace("\r", "")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)[-4000:]


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1][:1000] if lines else ""
