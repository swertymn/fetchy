"""Centralized asynchronous subprocess execution with bounded output."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

DEFAULT_MAX_OUTPUT_BYTES = 1_000_000
_READ_CHUNK_SIZE = 64 * 1024


@dataclass(frozen=True, slots=True)
class ProcessResult:
    """Captured result of a finished or timed-out process."""

    returncode: int
    stdout: bytes
    stderr: bytes
    timed_out: bool = False
    stdout_truncated: bool = False
    stderr_truncated: bool = False


async def run_process(
    arguments: Sequence[str],
    *,
    timeout: float | None = None,
    max_output_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
) -> ProcessResult:
    """Run an executable directly, never through a shell, with bounded output."""
    args = list(arguments)
    if not args:
        raise ValueError("arguments must not be empty")
    if any(not isinstance(argument, str) or "\0" in argument for argument in args):
        raise ValueError("every argument must be a string without NUL characters")
    if not args[0]:
        raise ValueError("the executable path must not be empty")
    if max_output_bytes < 1:
        raise ValueError("max_output_bytes must be positive")

    process = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout_stream = process.stdout
    stderr_stream = process.stderr
    if stdout_stream is None or stderr_stream is None:
        process.kill()
        await process.wait()
        raise RuntimeError("subprocess pipes were not created")

    stdout_task = asyncio.create_task(
        _read_limited(stdout_stream, max_output_bytes),
        name="fetchy-process-stdout",
    )
    stderr_task = asyncio.create_task(
        _read_limited(stderr_stream, max_output_bytes),
        name="fetchy-process-stderr",
    )

    timed_out = False
    try:
        try:
            await asyncio.wait_for(process.wait(), timeout=timeout)
        except TimeoutError:
            timed_out = True
            process.kill()
            await process.wait()
    except asyncio.CancelledError:
        if process.returncode is None:
            process.kill()
            await process.wait()
        stdout_task.cancel()
        stderr_task.cancel()
        await asyncio.gather(stdout_task, stderr_task, return_exceptions=True)
        raise

    stdout, stdout_truncated = await stdout_task
    stderr, stderr_truncated = await stderr_task
    returncode = process.returncode if process.returncode is not None else -1
    return ProcessResult(
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
        timed_out=timed_out,
        stdout_truncated=stdout_truncated,
        stderr_truncated=stderr_truncated,
    )


async def _read_limited(stream: asyncio.StreamReader, max_bytes: int) -> tuple[bytes, bool]:
    """Read a stream fully while retaining at most ``max_bytes`` in memory."""
    retained = bytearray()
    truncated = False
    while chunk := await stream.read(_READ_CHUNK_SIZE):
        remaining = max_bytes - len(retained)
        if remaining > 0:
            retained.extend(chunk[:remaining])
        if len(chunk) > remaining:
            truncated = True
    return bytes(retained), truncated
