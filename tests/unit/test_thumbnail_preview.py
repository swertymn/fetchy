"""Tests for thumbnail downloading and Kitty graphics protocol helpers."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from fetchy.core.process_runner import ProcessResult
from fetchy.services.thumbnail_preview import (
    PLACEHOLDER_CHAR,
    PNG_SIGNATURE,
    build_kitty_delete_sequence,
    build_kitty_placeholder_rows,
    build_kitty_transmit_sequence,
    fetch_thumbnail_png,
    supports_kitty_graphics,
)

PNG = PNG_SIGNATURE + b"\x00" * 32


@pytest.mark.parametrize(
    ("environment", "expected"),
    [
        ({"KITTY_WINDOW_ID": "1"}, True),
        ({"TERM": "xterm-kitty"}, True),
        ({"TERM_PROGRAM": "ghostty"}, True),
        ({"TERM": "xterm-256color"}, False),
        ({"WEZTERM_PANE": "2"}, False),
        ({"TERM": "xterm-256color", "FETCHY_KITTY_IMAGE": "1"}, True),
        ({"KITTY_WINDOW_ID": "1", "FETCHY_KITTY_IMAGE": "0"}, False),
        ({"KITTY_WINDOW_ID": "1", "NO_COLOR": "1"}, False),
    ],
)
def test_kitty_graphics_detection(environment: dict[str, str], expected: bool) -> None:
    assert supports_kitty_graphics(environment, stream_is_tty=True) is expected


def test_kitty_graphics_requires_a_tty() -> None:
    assert not supports_kitty_graphics({"KITTY_WINDOW_ID": "1"}, stream_is_tty=False)


def test_placeholder_rows_match_kitty_example() -> None:
    rows = build_kitty_placeholder_rows(16, columns=2, rows=2)

    assert rows == (
        PLACEHOLDER_CHAR + "\u0305\u0305" + PLACEHOLDER_CHAR + "\u0305\u030d",
        PLACEHOLDER_CHAR + "\u030d\u0305" + PLACEHOLDER_CHAR + "\u030d\u030d",
    )


def test_placeholder_rows_validate_grid_and_image_id() -> None:
    with pytest.raises(ValueError, match="image_id"):
        build_kitty_placeholder_rows(0, columns=2, rows=2)
    with pytest.raises(ValueError, match="positive"):
        build_kitty_placeholder_rows(16, columns=0, rows=2)
    with pytest.raises(ValueError, match="diacritic"):
        build_kitty_placeholder_rows(16, columns=999, rows=2)


def test_transmit_sequence_is_chunked_and_uses_virtual_placement() -> None:
    png = PNG_SIGNATURE + b"\x00" * 5000

    sequence = build_kitty_transmit_sequence(
        png,
        image_id=16,
        columns=36,
        rows=10,
    )

    assert sequence.startswith("\x1b_Ga=T,f=100,t=d,q=2,U=1,i=16,c=36,r=10,m=1;")
    assert sequence.endswith("\x1b\\")
    chunks = sequence.split("\x1b\\")[:-1]
    assert len(chunks) >= 2
    assert chunks[0].startswith("\x1b_Ga=T,")
    assert chunks[1].startswith("\x1b_Gm=")
    assert chunks[-1].startswith("\x1b_Gm=0;")


def test_transmit_sequence_rejects_non_png() -> None:
    with pytest.raises(ValueError, match="PNG"):
        build_kitty_transmit_sequence(
            b"not a png",
            image_id=16,
            columns=36,
            rows=10,
        )


def test_delete_sequence() -> None:
    assert build_kitty_delete_sequence(16) == "\x1b_Ga=d,d=I,i=16,q=2\x1b\\"
    with pytest.raises(ValueError, match="image_id"):
        build_kitty_delete_sequence(256)


async def test_fetch_thumbnail_passes_through_png(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_download(url: str, *, timeout: float, max_bytes: int) -> bytes:
        assert url == "https://example.com/thumb.png"
        return PNG

    monkeypatch.setattr(
        "fetchy.services.thumbnail_preview._download_thumbnail",
        fake_download,
    )

    result = await fetch_thumbnail_png(
        "https://example.com/thumb.png",
        ffmpeg_executable=None,
    )

    assert result == PNG


async def test_fetch_thumbnail_converts_jpeg_with_ffmpeg(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[list[str]] = []

    def fake_download(url: str, *, timeout: float, max_bytes: int) -> bytes:
        return b"\xff\xd8\xff\xe0jpeg"

    async def fake_run(
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult:
        calls.append(list(arguments))
        return ProcessResult(0, PNG, b"", timed_out=False)

    monkeypatch.setattr(
        "fetchy.services.thumbnail_preview._download_thumbnail",
        fake_download,
    )
    monkeypatch.setattr("fetchy.services.thumbnail_preview.run_process", fake_run)

    result = await fetch_thumbnail_png(
        "https://example.com/thumb.jpg",
        ffmpeg_executable="/usr/bin/ffmpeg",
        max_width=480,
    )

    assert result == PNG
    assert calls
    assert calls[0][0] == "/usr/bin/ffmpeg"
    assert "scale=480:-2:flags=lanczos" in calls[0]
    assert "png" in calls[0]


async def test_fetch_thumbnail_returns_none_on_network_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_download(url: str, *, timeout: float, max_bytes: int) -> bytes:
        raise OSError("offline")

    monkeypatch.setattr(
        "fetchy.services.thumbnail_preview._download_thumbnail",
        failing_download,
    )

    assert (
        await fetch_thumbnail_png("https://example.com/thumb.jpg", ffmpeg_executable=None) is None
    )


async def test_fetch_thumbnail_requires_ffmpeg_for_non_png(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_download(url: str, *, timeout: float, max_bytes: int) -> bytes:
        return b"\xff\xd8\xff\xe0jpeg"

    monkeypatch.setattr(
        "fetchy.services.thumbnail_preview._download_thumbnail",
        fake_download,
    )

    assert (
        await fetch_thumbnail_png("https://example.com/thumb.jpg", ffmpeg_executable=None) is None
    )


async def test_fetch_thumbnail_rejects_non_http_url() -> None:
    assert await fetch_thumbnail_png("file:///tmp/thumb.jpg", ffmpeg_executable=None) is None
