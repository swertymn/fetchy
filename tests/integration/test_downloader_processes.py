"""Integration tests for streaming downloads and failure handling."""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

import pytest

from fetchy.core.downloader import download_failure, download_media
from fetchy.core.options import build_download_options
from fetchy.domain.errors import DownloadError
from fetchy.domain.models import DownloadOptions, DownloadProgress

GOOD_TOOL = """
import sys
from pathlib import Path

args = sys.argv
output = Path(args[args.index("-o") + 1])
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text("fake media", encoding="utf-8")
print("fetchy-progress:downloading|500|1000|NA|100.5|5")
print("fetchy-progress:finished|1000|1000|NA|NA|NA")
print(f"fetchy-path:{output}")
"""

FAILING_TOOL = """
import sys
print("ERROR: No space left on device", file=sys.stderr)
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


def _options(destination: Path) -> DownloadOptions:
    return build_download_options(
        mode="video",
        destination=str(destination),
        filename_template="result.mp4",
        video_quality="worst",
        video_container="auto",
        audio_format="best",
        embed_metadata=False,
        embed_thumbnail=False,
        download_subtitles=False,
    )


async def test_download_streams_progress_and_final_path(tmp_path: Path) -> None:
    tool = _write_executable(tmp_path / "fake-yt-dlp", GOOD_TOOL)
    destination = tmp_path / "media"
    progress: list[DownloadProgress] = []

    result = await download_media(
        "https://www.youtube.com/watch?v=abc",
        _options(destination),
        str(tool),
        progress_callback=progress.append,
    )

    assert result.returncode == 0
    assert result.output_path == destination / "result.mp4"
    assert result.output_path.exists()
    assert [item.percent for item in progress] == [50.0, 100.0]
    assert progress[-1].status == "finished"


async def test_download_logs_the_command(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="fetchy.yt_dlp")
    tool = _write_executable(tmp_path / "fake-yt-dlp", GOOD_TOOL)

    await download_media(
        "https://www.youtube.com/watch?v=abc",
        _options(tmp_path / "media"),
        str(tool),
    )

    assert "download command" in caplog.text
    assert "download process exited" in caplog.text


async def test_download_reports_failure_output(tmp_path: Path) -> None:
    tool = _write_executable(tmp_path / "fake-yt-dlp", FAILING_TOOL)

    result = await download_media(
        "https://www.youtube.com/watch?v=abc",
        _options(tmp_path / "media"),
        str(tool),
    )

    assert result.returncode == 1
    assert result.output_path is None
    error = download_failure(result.stderr, result.returncode)
    assert "disk is full" in error.summary.lower()


async def test_cancelled_download_terminates_the_process(tmp_path: Path) -> None:
    tool = _write_executable(tmp_path / "fake-yt-dlp", SLEEPING_TOOL)
    task = asyncio.create_task(
        download_media(
            "https://www.youtube.com/watch?v=abc",
            _options(tmp_path / "media"),
            str(tool),
        )
    )
    await asyncio.sleep(0.2)

    started = asyncio.get_running_loop().time()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert asyncio.get_running_loop().time() - started < 4.0


@pytest.mark.parametrize(
    ("stderr", "expected"),
    [
        ("ERROR: ffmpeg not found", "ffmpeg"),
        (
            "WARNING: n challenge solving failed\nERROR: module mutagen was not found",
            "mutagen",
        ),
        (
            "WARNING: n challenge solving failed\n"
            "ERROR: Postprocessing: Supported filetypes for thumbnail embedding are: mp3",
            "thumbnail",
        ),
        (
            "WARNING: n challenge solving failed\nERROR: Requested format is not available",
            "rejected",
        ),
        ("ERROR: n challenge solving failed", "download failed"),
        ("ERROR: Permission denied", "write"),
        ("ERROR: Requested format is not available", "quality"),
        ("ERROR: Unable to download webpage", "connect"),
        (
            "ERROR: [download] Got error: The handshake operation timed out. "
            "Giving up after 2 retries",
            "video servers",
        ),
    ],
)
def test_download_failure_categories(stderr: str, expected: str) -> None:
    error: DownloadError = download_failure(stderr, 1)

    assert expected in error.summary.lower()
