"""Integration tests for the centralized process runner."""

from __future__ import annotations

import sys
import time

import pytest

from fetchy.core.process_runner import run_process


async def test_captures_stdout_stderr_and_exit_code() -> None:
    result = await run_process(
        [
            sys.executable,
            "-c",
            "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)",
        ]
    )

    assert result.returncode == 3
    assert result.stdout == b"out\n"
    assert result.stderr == b"err\n"
    assert not result.timed_out
    assert not result.stdout_truncated


async def test_large_output_is_truncated_in_memory() -> None:
    result = await run_process(
        [sys.executable, "-c", "print('x' * 100000)"],
        max_output_bytes=128,
    )

    assert result.returncode == 0
    assert len(result.stdout) == 128
    assert result.stdout_truncated


async def test_timeout_kills_the_process() -> None:
    started = time.monotonic()

    result = await run_process(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        timeout=0.2,
    )

    assert result.timed_out
    assert time.monotonic() - started < 3


async def test_empty_arguments_are_rejected() -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        await run_process([])


async def test_nul_arguments_are_rejected() -> None:
    with pytest.raises(ValueError, match="without NUL"):
        await run_process([sys.executable, "bad\0argument"])
