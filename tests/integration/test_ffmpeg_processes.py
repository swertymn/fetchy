"""Integration tests for local ffmpeg execution."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

from fetchy.core.ffmpeg_runner import ffmpeg_failure, run_ffmpeg
from fetchy.domain.enums import FFmpegOperation, FFmpegTarget
from fetchy.domain.errors import FFmpegError
from fetchy.domain.models import FFmpegOptions, MediaProgress

GOOD_TOOL = """
import sys
from pathlib import Path

output = Path(sys.argv[-1])
output.parent.mkdir(parents=True, exist_ok=True)
print("out_time_us=5000000")
print("speed=1.50x")
print("progress=continue")
output.write_text("fake media", encoding="utf-8")
print("out_time_us=10000000")
print("progress=end")
"""

FAILING_TOOL = """
import sys
print("No space left on device", file=sys.stderr)
raise SystemExit(1)
"""

SLEEPING_TOOL = """
import time
time.sleep(30)
"""


def _write_executable(path: Path, body: str) -> Path:
    path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    path.chmod(0o755)
    return path


def _options(tmp_path: Path) -> FFmpegOptions:
    source = tmp_path / "source.mkv"
    source.write_text("fake media", encoding="utf-8")
    return FFmpegOptions(
        operation=FFmpegOperation.CONVERT,
        input_path=source,
        output_directory=tmp_path / "output",
        output_name="result",
        target=FFmpegTarget.MP4,
    )


async def test_ffmpeg_streams_progress_and_writes_the_output(tmp_path: Path) -> None:
    tool = _write_executable(tmp_path / "fake-ffmpeg", GOOD_TOOL)
    options = _options(tmp_path)
    progress: list[MediaProgress] = []

    result = await run_ffmpeg(
        options,
        str(tool),
        duration_seconds=10,
        progress_callback=progress.append,
    )

    assert result.returncode == 0
    assert result.output_path == options.output_path
    assert result.output_path.exists()
    assert [item.percent for item in progress] == [50.0, 100.0]
    assert progress[0].speed_ratio == 1.5


async def test_ffmpeg_reports_failure_output(tmp_path: Path) -> None:
    tool = _write_executable(tmp_path / "fake-ffmpeg", FAILING_TOOL)

    result = await run_ffmpeg(_options(tmp_path), str(tool))

    assert result.returncode == 1
    error = ffmpeg_failure(result.stderr, result.returncode)
    assert "disk is full" in error.summary.lower()


async def test_cancelled_ffmpeg_terminates_the_process(tmp_path: Path) -> None:
    tool = _write_executable(tmp_path / "fake-ffmpeg", SLEEPING_TOOL)
    task = asyncio.create_task(run_ffmpeg(_options(tmp_path), str(tool)))
    await asyncio.sleep(0.2)

    started = asyncio.get_running_loop().time()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert asyncio.get_running_loop().time() - started < 4.0


@pytest.mark.parametrize(
    ("stderr", "expected"),
    [
        ("File 'result.mp4' already exists", "already exists"),
        ("Permission denied", "cannot read"),
        ("Invalid data found when processing input", "valid media"),
        ("Stream map '0:a:0' matches no streams", "no usable audio"),
        ("Unknown encoder 'libx264'", "missing a required encoder"),
        (
            "Could not find tag for codec opus in stream #1, codec not currently supported",
            "cannot be used",
        ),
    ],
)
def test_ffmpeg_failure_categories(stderr: str, expected: str) -> None:
    error: FFmpegError = ffmpeg_failure(stderr, 1)

    assert expected in error.summary.lower()
