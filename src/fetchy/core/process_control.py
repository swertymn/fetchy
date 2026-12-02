"""Shared process-group termination for cancellable external tools."""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal

TERMINATION_GRACE_SECONDS = 3.0


async def terminate_process_group(process: asyncio.subprocess.Process) -> None:
    """Terminate a subprocess and its children, escalating after a short grace period."""
    if process.returncode is not None:
        return
    if os.name == "posix":
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(os.getpgid(process.pid), signal.SIGTERM)
        try:
            await asyncio.wait_for(process.wait(), timeout=TERMINATION_GRACE_SECONDS)
            return
        except TimeoutError:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            await process.wait()
    else:
        process.terminate()
        try:
            await asyncio.wait_for(process.wait(), timeout=TERMINATION_GRACE_SECONDS)
        except TimeoutError:
            process.kill()
            await process.wait()
