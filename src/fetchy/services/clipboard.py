"""Read the system clipboard through common Linux clipboard tools."""

from __future__ import annotations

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


def resolve_clipboard_command(
    environment: Mapping[str, str] | None = None,
) -> tuple[str, ...]:
    """Pick an available clipboard command for the current display server."""
    env = os.environ if environment is None else environment
    candidates = list(_CANDIDATES)
    if not env.get("WAYLAND_DISPLAY"):
        candidates = [candidate for candidate in candidates if candidate[0] != "wl-paste"]
    if not env.get("DISPLAY"):
        candidates = [
            candidate for candidate in candidates if candidate[0] not in {"xclip", "xsel"}
        ]
    if not candidates:
        candidates = list(_CANDIDATES)

    for executable, arguments in candidates:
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
