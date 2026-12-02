"""Run local ffmpeg jobs with streaming progress and safe cancellation."""

from __future__ import annotations

import asyncio
import logging
import os
import re
import shlex
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from fetchy.core.ffmpeg_command_builder import build_ffmpeg_command
from fetchy.core.ffmpeg_progress import FFmpegProgressParser
from fetchy.core.process_control import terminate_process_group
from fetchy.domain.errors import FFmpegError
from fetchy.domain.models import FFmpegOptions, MediaProgress

MAX_STDERR_BYTES = 64 * 1024
_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")

ProgressCallback = Callable[[MediaProgress], None]


@dataclass(frozen=True, slots=True)
class FFmpegResult:
    """Outcome of a finished ffmpeg process."""

    returncode: int
    output_path: Path
    stderr: str


async def run_ffmpeg(
    options: FFmpegOptions,
    executable: str,
    *,
    duration_seconds: float | None = None,
    progress_callback: ProgressCallback | None = None,
    max_stderr_bytes: int = MAX_STDERR_BYTES,
    logger: logging.Logger | None = None,
) -> FFmpegResult:
    """Run ffmpeg, stream progress, and return the expected output path."""
    log = logger or logging.getLogger("fetchy.ffmpeg")
    arguments = build_ffmpeg_command(executable, options)
    log.info("ffmpeg command: %s", shlex.join(arguments))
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
        raise RuntimeError("ffmpeg subprocess pipes were not created")

    stdout_task = asyncio.create_task(
        _read_progress(stdout_stream, duration_seconds, progress_callback),
        name="fetchy-ffmpeg-stdout",
    )
    stderr_task = asyncio.create_task(
        _read_stderr(stderr_stream, max_stderr_bytes),
        name="fetchy-ffmpeg-stderr",
    )

    try:
        await process.wait()
    except asyncio.CancelledError:
        log.warning("ffmpeg job cancelled; terminating ffmpeg")
        await terminate_process_group(process)
        stdout_task.cancel()
        stderr_task.cancel()
        await asyncio.gather(stdout_task, stderr_task, return_exceptions=True)
        raise

    await stdout_task
    stderr = await stderr_task
    stderr_text = stderr.decode("utf-8", errors="replace").strip()
    log.info(
        "ffmpeg process exited with code %s; output=%s",
        process.returncode,
        options.output_path,
    )
    if stderr_text:
        log.warning("ffmpeg stderr:\n%s", stderr_text)
    return FFmpegResult(
        returncode=process.returncode if process.returncode is not None else -1,
        output_path=options.output_path,
        stderr=stderr_text,
    )


async def _read_progress(
    stream: asyncio.StreamReader,
    duration_seconds: float | None,
    progress_callback: ProgressCallback | None,
) -> None:
    parser = FFmpegProgressParser(duration_seconds)
    while line := await stream.readline():
        progress = parser.feed(line.decode("utf-8", errors="replace"))
        if progress is not None and progress_callback is not None:
            progress_callback(progress)


async def _read_stderr(stream: asyncio.StreamReader, max_bytes: int) -> bytes:
    retained = bytearray()
    while chunk := await stream.read(8192):
        retained.extend(chunk)
        if len(retained) > max_bytes:
            del retained[: len(retained) - max_bytes]
    return bytes(retained)


def ffmpeg_failure(stderr: str, returncode: int) -> FFmpegError:
    """Translate ffmpeg stderr into a safe, actionable error."""
    text = _clean_output(stderr)
    lowered = text.lower()
    detail = _last_line(text)

    if "already exists" in lowered or "file exists" in lowered:
        return FFmpegError(
            "The output file already exists.",
            suggestion="Enable overwrite or choose another output name.",
            detail=detail,
        )
    if "no space left on device" in lowered:
        return FFmpegError(
            "The destination disk is full.",
            suggestion="Free some space or choose another output folder.",
            detail=detail,
        )
    if "permission denied" in lowered:
        return FFmpegError(
            "Fetchy cannot read the input or write the output.",
            suggestion="Check file and folder permissions and try again.",
            detail=detail,
        )
    if "no such file or directory" in lowered:
        return FFmpegError(
            "The input file could not be read.",
            suggestion="Check that the file still exists and is readable.",
            detail=detail,
        )
    if "invalid data found when processing input" in lowered:
        return FFmpegError(
            "This file is not a valid media file.",
            suggestion="Choose a video or audio file that ffmpeg can read.",
            detail=detail,
        )
    if "matches no streams" in lowered or "does not contain any stream" in lowered:
        return FFmpegError(
            "The input has no usable audio or video track.",
            suggestion="Choose a file that contains the track type you need.",
            detail=detail,
        )
    if "unknown encoder" in lowered or "encoder not found" in lowered:
        return FFmpegError(
            "This ffmpeg build is missing a required encoder.",
            suggestion="Install a full ffmpeg build or choose another output format.",
            detail=detail,
        )
    if (
        "could not find tag for codec" in lowered
        or "not currently supported in container" in lowered
        or "codec not supported" in lowered
    ):
        return FFmpegError(
            "The source streams cannot be used in the selected container.",
            suggestion="Use Compress video to re-encode, or choose the MKV container.",
            detail=detail,
        )

    return FFmpegError(
        "The ffmpeg operation failed.",
        suggestion="Check the input file and the Debug tab for details.",
        detail=detail or f"ffmpeg exited with code {returncode}.",
    )


def _clean_output(output: str) -> str:
    text = _ANSI_ESCAPE.sub("", output).replace("\r", "")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)[-4000:]


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1][:1000] if lines else ""
