"""Tests for clipboard command selection and reading."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from fetchy.core.process_runner import ProcessResult
from fetchy.domain.errors import ClipboardError
from fetchy.services.clipboard import (
    ClipboardRunner,
    read_clipboard_text,
    resolve_clipboard_command,
    resolve_clipboard_write_command,
    write_clipboard_text,
)


def _runner(
    *,
    returncode: int = 0,
    stdout: bytes = b"",
    timed_out: bool = False,
    stdout_truncated: bool = False,
) -> ClipboardRunner:
    async def runner(
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult:
        return ProcessResult(
            returncode=returncode,
            stdout=stdout,
            stderr=b"",
            timed_out=timed_out,
            stdout_truncated=stdout_truncated,
        )

    return runner


def test_wayland_clipboard_command_is_preferred(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "fetchy.services.clipboard.shutil.which",
        lambda name: f"/usr/bin/{name}" if name == "wl-paste" else None,
    )

    command = resolve_clipboard_command({"WAYLAND_DISPLAY": "wayland-1", "DISPLAY": ":0"})

    assert command == ("/usr/bin/wl-paste", "--no-newline")


def test_x11_command_is_used_without_wayland(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "fetchy.services.clipboard.shutil.which",
        lambda name: f"/usr/bin/{name}" if name == "xclip" else None,
    )

    command = resolve_clipboard_command({"DISPLAY": ":0"})

    assert command == ("/usr/bin/xclip", "-selection", "clipboard", "-o")


def test_missing_clipboard_tools_are_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("fetchy.services.clipboard.shutil.which", lambda name: None)

    with pytest.raises(ClipboardError) as error:
        resolve_clipboard_command({"WAYLAND_DISPLAY": "wayland-1"})

    assert "No clipboard tool" in error.value.summary


async def test_clipboard_text_is_trimmed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "fetchy.services.clipboard.resolve_clipboard_command",
        lambda: ("/usr/bin/wl-paste", "--no-newline"),
    )

    text = await read_clipboard_text(runner=_runner(stdout=b"  https://example.com/video\n"))

    assert text == "https://example.com/video"


async def test_empty_clipboard_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "fetchy.services.clipboard.resolve_clipboard_command",
        lambda: ("/usr/bin/wl-paste", "--no-newline"),
    )

    with pytest.raises(ClipboardError) as error:
        await read_clipboard_text(runner=_runner(stdout=b"  \n"))

    assert "empty" in error.value.summary.lower()


async def test_clipboard_failure_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "fetchy.services.clipboard.resolve_clipboard_command",
        lambda: ("/usr/bin/wl-paste", "--no-newline"),
    )

    with pytest.raises(ClipboardError) as error:
        await read_clipboard_text(runner=_runner(returncode=1))

    assert "Could not read" in error.value.summary


async def test_clipboard_timeout_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "fetchy.services.clipboard.resolve_clipboard_command",
        lambda: ("/usr/bin/wl-paste", "--no-newline"),
    )

    with pytest.raises(ClipboardError) as error:
        await read_clipboard_text(runner=_runner(timed_out=True))

    assert "too long" in error.value.summary.lower()


async def test_large_clipboard_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "fetchy.services.clipboard.resolve_clipboard_command",
        lambda: ("/usr/bin/wl-paste", "--no-newline"),
    )

    with pytest.raises(ClipboardError) as error:
        await read_clipboard_text(runner=_runner(stdout_truncated=True))

    assert "too large" in error.value.summary.lower()


def test_wayland_write_command_is_preferred(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "fetchy.services.clipboard.shutil.which",
        lambda name: f"/usr/bin/{name}" if name == "wl-copy" else None,
    )

    command = resolve_clipboard_write_command({"WAYLAND_DISPLAY": "wayland-1", "DISPLAY": ":0"})

    assert command == ("/usr/bin/wl-copy",)


def test_x11_write_command_is_used_without_wayland(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "fetchy.services.clipboard.shutil.which",
        lambda name: f"/usr/bin/{name}" if name == "xclip" else None,
    )

    command = resolve_clipboard_write_command({"DISPLAY": ":0"})

    assert command == ("/usr/bin/xclip", "-selection", "clipboard")


async def test_clipboard_text_can_be_written(monkeypatch: pytest.MonkeyPatch) -> None:
    written: list[tuple[tuple[str, ...], bytes]] = []

    async def writer(arguments: Sequence[str], payload: bytes, *, timeout: float) -> None:
        written.append((tuple(arguments), payload))

    monkeypatch.setattr(
        "fetchy.services.clipboard.resolve_clipboard_write_command",
        lambda: ("/usr/bin/wl-copy",),
    )
    await write_clipboard_text("https://example.com/video", writer=writer)

    assert written == [(("/usr/bin/wl-copy",), b"https://example.com/video")]


async def test_empty_clipboard_text_is_not_written() -> None:
    with pytest.raises(ClipboardError):
        await write_clipboard_text("")


async def test_clipboard_write_failure_is_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def failing_writer(arguments: Sequence[str], payload: bytes, *, timeout: float) -> None:
        raise ClipboardError("Could not write to the clipboard.")

    with pytest.raises(ClipboardError):
        await write_clipboard_text("text", writer=failing_writer)
