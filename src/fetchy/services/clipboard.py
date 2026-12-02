"""Read and write the system clipboard through common Linux tools."""

from __future__ import annotations

import asyncio
import os
import shutil
from collections.abc import Mapping, Sequence
from typing import Protocol

from fetchy.core.process_runner import ProcessResult, run_process
from fetchy.domain.errors import ClipboardError

MAX_CLIPBOARD_BYTES = 64 * 1024
CLIPBOARD_TIMEOUT_SECONDS = 2.0

_CANDIDATES = (
    ("wl-paste", ("--no-newline",)),
    ("xclip", ("-selection", "clipboard", "-o")),
    ("xsel", ("--clipboard", "--output")),
)
_WRITE_CANDIDATES = (
    ("wl-copy", ()),
    ("xclip", ("-selection", "clipboard")),
    ("xsel", ("--clipboard", "--input")),
)
_SUGGESTION = "Use Ctrl+Shift+V to paste, or install wl-clipboard, xclip, or xsel."


class ClipboardRunner(Protocol):
    """Callable shape used to run a clipboard command."""

    async def __call__(
        self,
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult: ...


class ClipboardTextWriter(Protocol):
    """Callable shape used to write clipboard text."""

    async def __call__(
        self,
        arguments: Sequence[str],
        payload: bytes,
        *,
        timeout: float,
    ) -> None: ...


def resolve_clipboard_command(
    environment: Mapping[str, str] | None = None,
) -> tuple[str, ...]:
    """Pick an available clipboard command for the current display server."""
    return _resolve_command(_CANDIDATES, environment)


def resolve_clipboard_write_command(
    environment: Mapping[str, str] | None = None,
) -> tuple[str, ...]:
    """Pick an available clipboard write command for the current display server."""
    return _resolve_command(_WRITE_CANDIDATES, environment)


def _resolve_command(
    candidates: tuple[tuple[str, tuple[str, ...]], ...],
    environment: Mapping[str, str] | None,
) -> tuple[str, ...]:
    env = os.environ if environment is None else environment
    available = list(candidates)
    if not env.get("WAYLAND_DISPLAY"):
        available = [candidate for candidate in available if candidate[0] != "wl-copy"]
        available = [candidate for candidate in available if candidate[0] != "wl-paste"]
    if not env.get("DISPLAY"):
        available = [candidate for candidate in available if candidate[0] not in {"xclip", "xsel"}]
    if not available:
        available = list(candidates)

    for executable, arguments in available:
        path = shutil.which(executable)
        if path is not None:
            return (path, *arguments)

    raise ClipboardError("No clipboard tool is available.", suggestion=_SUGGESTION)


async def read_clipboard_text(
    *,
    runner: ClipboardRunner | None = None,
    timeout: float = CLIPBOARD_TIMEOUT_SECONDS,
) -> str:
    """Read clipboard text on explicit user request, without logging its contents."""
    command = resolve_clipboard_command()
    actual_runner = run_process if runner is None else runner

    try:
        result = await actual_runner(
            command,
            timeout=timeout,
            max_output_bytes=MAX_CLIPBOARD_BYTES,
        )
    except (OSError, ValueError) as exc:
        raise ClipboardError(
            "Could not start the clipboard tool.",
            suggestion=_SUGGESTION,
            detail=str(exc),
        ) from exc

    if result.timed_out:
        raise ClipboardError(
            "Reading the clipboard took too long.",
            suggestion=_SUGGESTION,
        )
    if result.stdout_truncated:
        raise ClipboardError(
            "The clipboard contents are too large.",
            suggestion="Copy only the link you want to inspect.",
        )
    if result.returncode != 0:
        raise ClipboardError(
            "Could not read the clipboard.",
            suggestion=_SUGGESTION,
        )

    text = result.stdout.decode("utf-8", errors="replace").strip()
    if not text:
        raise ClipboardError(
            "The clipboard is empty.",
            suggestion="Copy a link first.",
        )
    return text


async def write_clipboard_text(
    text: str,
    *,
    writer: ClipboardTextWriter | None = None,
    timeout: float = CLIPBOARD_TIMEOUT_SECONDS,
) -> None:
    """Write text to the clipboard on explicit user request, without logging it."""
    if not text:
        raise ClipboardError("There is nothing to copy.")
    payload = text.encode("utf-8")
    if len(payload) > MAX_CLIPBOARD_BYTES:
        raise ClipboardError("The text is too large to copy to the clipboard.")
    command = resolve_clipboard_write_command()
    actual_writer = _write_with_process if writer is None else writer
    try:
        await actual_writer(command, payload, timeout=timeout)
    except ClipboardError:
        raise
    except (OSError, ValueError) as exc:
        raise ClipboardError(
            "Could not start the clipboard tool.",
            suggestion=_SUGGESTION,
            detail=str(exc),
        ) from exc


async def _write_with_process(
    arguments: Sequence[str],
    payload: bytes,
    *,
    timeout: float,
) -> None:
    process = await asyncio.create_subprocess_exec(
        *arguments,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        _, stderr = await asyncio.wait_for(process.communicate(payload), timeout=timeout)
    except TimeoutError as exc:
        process.kill()
        await process.wait()
        raise ClipboardError(
            "Copying to the clipboard took too long.",
            suggestion=_SUGGESTION,
        ) from exc
    if process.returncode != 0:
        detail = stderr.decode("utf-8", errors="replace").strip()[:500]
        raise ClipboardError(
            "Could not write to the clipboard.",
            suggestion=_SUGGESTION,
            detail=detail,
        )
