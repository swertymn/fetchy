"""Thumbnail fetching and Kitty graphics protocol helpers for terminal previews."""

from __future__ import annotations

import asyncio
import base64
import os
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from fetchy.core.process_runner import run_process

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PLACEHOLDER_CHAR = "\U0010eeee"

# First entries of kitty's rowcolumn-diacritics.txt (Unicode combining marks
# used to encode placeholder row/column numbers). The preview grid is far
# smaller than this table.
_ROWCOLUMN_DIACRITICS: tuple[int, ...] = (
    0x0305,
    0x030D,
    0x030E,
    0x0310,
    0x0312,
    0x033D,
    0x033E,
    0x033F,
    0x0346,
    0x034A,
    0x034B,
    0x034C,
    0x0350,
    0x0351,
    0x0352,
    0x0357,
    0x035B,
    0x0363,
    0x0364,
    0x0365,
    0x0366,
    0x0367,
    0x0368,
    0x0369,
    0x036A,
    0x036B,
    0x036C,
    0x036D,
    0x036E,
    0x036F,
    0x0483,
    0x0484,
    0x0485,
    0x0486,
    0x0487,
    0x0592,
    0x0593,
    0x0594,
    0x0595,
    0x0597,
    0x0598,
    0x0599,
    0x059C,
    0x059D,
    0x059E,
    0x059F,
    0x05A0,
    0x05A1,
    0x05A8,
    0x05A9,
    0x05AB,
    0x05AC,
    0x05AF,
    0x05C4,
    0x0610,
    0x0611,
    0x0612,
    0x0613,
    0x0614,
    0x0615,
    0x0616,
    0x0617,
    0x0657,
    0x0658,
)


def _stream_is_tty() -> bool:
    for stream in (sys.__stderr__, sys.__stdout__):
        try:
            if stream is not None and stream.isatty():
                return True
        except (AttributeError, OSError, ValueError):
            continue
    return False


def supports_kitty_graphics(
    environ: Mapping[str, str] | None = None,
    *,
    stream_is_tty: bool | None = None,
) -> bool:
    """Whether the current terminal likely supports Kitty graphics placeholders."""
    env = os.environ if environ is None else environ
    if stream_is_tty is None:
        stream_is_tty = _stream_is_tty()
    if not stream_is_tty:
        return False
    if env.get("NO_COLOR") is not None:
        return False

    override = env.get("FETCHY_KITTY_IMAGE")
    if override is not None:
        return override.strip().lower() not in {"0", "false", "no", "off"}

    if env.get("KITTY_WINDOW_ID"):
        return True
    term = env.get("TERM", "").lower()
    if "kitty" in term or "ghostty" in term:
        return True
    program = env.get("TERM_PROGRAM", "").lower()
    if program in {"kitty", "ghostty"}:
        return True
    return bool(env.get("GHOSTTY_RESOURCES_DIR"))


def _validate_http_url(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
        raise ValueError("thumbnail URL must be HTTP(S)")


def _download_thumbnail(url: str, *, timeout: float, max_bytes: int) -> bytes:
    _validate_http_url(url)
    request = Request(url, headers={"User-Agent": "Fetchy"})
    data = bytearray()
    with urlopen(request, timeout=timeout) as response:
        while chunk := response.read(64 * 1024):
            if len(data) + len(chunk) > max_bytes:
                raise ValueError("thumbnail is too large")
            data.extend(chunk)
    if not data:
        raise ValueError("thumbnail is empty")
    return bytes(data)


def _ffmpeg_png_command(ffmpeg_executable: str, source: Path, max_width: int) -> list[str]:
    return [
        ffmpeg_executable,
        "-v",
        "error",
        "-y",
        "-i",
        str(source),
        "-vf",
        f"scale={max_width}:-2:flags=lanczos",
        "-frames:v",
        "1",
        "-an",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "pipe:1",
    ]


async def _convert_thumbnail_to_png(
    data: bytes,
    ffmpeg_executable: str,
    *,
    max_width: int,
) -> bytes | None:
    with tempfile.TemporaryDirectory(prefix="fetchy-thumbnail-") as directory:
        source = Path(directory) / "thumbnail.img"
        await asyncio.to_thread(source.write_bytes, data)
        try:
            result = await run_process(
                _ffmpeg_png_command(ffmpeg_executable, source, max_width),
                timeout=15.0,
                max_output_bytes=8_000_000,
            )
        except (OSError, ValueError):
            return None
    if result.timed_out or result.returncode != 0 or result.stdout_truncated:
        return None
    if not result.stdout.startswith(PNG_SIGNATURE):
        return None
    return result.stdout


async def fetch_thumbnail_png(
    url: str,
    *,
    ffmpeg_executable: str | None,
    timeout: float = 10.0,
    max_bytes: int = 8_000_000,
    max_width: int = 480,
) -> bytes | None:
    """Download a thumbnail and return PNG bytes, converting via ffmpeg if needed."""
    try:
        _validate_http_url(url)
        data = await asyncio.to_thread(
            _download_thumbnail,
            url,
            timeout=timeout,
            max_bytes=max_bytes,
        )
    except Exception:
        return None
    if data.startswith(PNG_SIGNATURE):
        return data
    if not ffmpeg_executable:
        return None
    return await _convert_thumbnail_to_png(
        data,
        ffmpeg_executable,
        max_width=max_width,
    )


def build_kitty_delete_sequence(image_id: int) -> str:
    """Delete a previously transmitted image and its placements."""
    _validate_image_id(image_id)
    return f"\x1b_Ga=d,d=I,i={image_id},q=2\x1b\\"


def build_kitty_transmit_sequence(
    png: bytes,
    *,
    image_id: int,
    columns: int,
    rows: int,
) -> str:
    """Transmit a PNG and create a virtual Kitty placement for placeholders."""
    _validate_image_id(image_id)
    if columns < 1 or rows < 1:
        raise ValueError("columns and rows must be positive")
    if not png.startswith(PNG_SIGNATURE):
        raise ValueError("Kitty preview requires PNG data")

    encoded = base64.b64encode(png).decode("ascii")
    chunks = [encoded[index : index + 4096] for index in range(0, len(encoded), 4096)]
    parts: list[str] = []
    for index, chunk in enumerate(chunks):
        more = 1 if index < len(chunks) - 1 else 0
        if index == 0:
            control = f"a=T,f=100,t=d,q=2,U=1,i={image_id},c={columns},r={rows},m={more}"
        else:
            control = f"m={more}"
        parts.append(f"\x1b_G{control};{chunk}\x1b\\")
    return "".join(parts)


def build_kitty_placeholder_rows(
    image_id: int,
    *,
    columns: int,
    rows: int,
) -> tuple[str, ...]:
    """Build placeholder text rows for a virtual Kitty image placement."""
    _validate_image_id(image_id)
    if columns < 1 or rows < 1:
        raise ValueError("columns and rows must be positive")
    if columns > len(_ROWCOLUMN_DIACRITICS) or rows > len(_ROWCOLUMN_DIACRITICS):
        raise ValueError("placeholder grid exceeds the diacritic table")

    row_marks = [chr(_ROWCOLUMN_DIACRITICS[index]) for index in range(rows)]
    column_marks = [chr(_ROWCOLUMN_DIACRITICS[index]) for index in range(columns)]
    return tuple(
        "".join(PLACEHOLDER_CHAR + row_mark + column_mark for column_mark in column_marks)
        for row_mark in row_marks
    )


def _validate_image_id(image_id: int) -> None:
    if not 1 <= image_id <= 255:
        raise ValueError("image_id must be between 1 and 255")
