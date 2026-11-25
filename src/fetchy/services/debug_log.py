"""Diagnostic logging to a file and an in-memory buffer for the Debug screen."""

from __future__ import annotations

import contextlib
import logging
import re
import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fetchy.services.redaction import redact_secrets

MAX_ENTRIES = 500
MAX_FILE_BYTES = 1_000_000
_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")


@dataclass(frozen=True, slots=True)
class LogEntry:
    """One line shown on the Debug screen."""

    sequence: int
    time: str
    source: str
    level: str
    message: str


class DebugLog:
    """Owns a private logger tree with file and memory handlers."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.error: str | None = None
        self._entries: deque[LogEntry] = deque(maxlen=MAX_ENTRIES)
        self._lock = threading.Lock()
        self._sequence = 0

        self._logger = logging.getLogger(f"fetchy.debug.{id(self)}")
        self._logger.setLevel(logging.DEBUG)
        self._logger.propagate = False

        self._memory_handler = _MemoryHandler(self)
        self._logger.addHandler(self._memory_handler)

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                path,
                maxBytes=MAX_FILE_BYTES,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setFormatter(_FileFormatter())
            self._logger.addHandler(file_handler)
            with contextlib.suppress(OSError):
                path.chmod(0o600)
        except OSError as exc:
            self.error = f"Could not write the log file: {exc.strerror or exc}"

        self.yt_dlp = self._logger.getChild("yt-dlp")
        self.ffmpeg = self._logger.getChild("ffmpeg")
        self.fetchy = self._logger.getChild("fetchy")
        self.fetchy.info("Fetchy logging started (log file: %s)", path)

    def entries(self) -> list[LogEntry]:
        """Return a snapshot of the in-memory log."""
        with self._lock:
            return list(self._entries)

    def close(self) -> None:
        """Flush and remove handlers."""
        for handler in list(self._logger.handlers):
            self._logger.removeHandler(handler)
            handler.close()

    def _append(self, level: str, source: str, message: str) -> None:
        with self._lock:
            self._sequence += 1
            self._entries.append(
                LogEntry(
                    sequence=self._sequence,
                    time=datetime.now().strftime("%H:%M:%S"),
                    source=source,
                    level=level,
                    message=message,
                )
            )


class _MemoryHandler(logging.Handler):
    def __init__(self, debug_log: DebugLog) -> None:
        super().__init__()
        self._debug_log = debug_log

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = record.getMessage()
        except Exception:
            message = str(record.msg)
        message = redact_secrets(message)
        message = _ANSI_ESCAPE.sub("", message).replace("\r", "")
        source = record.name.rsplit(".", 1)[-1]
        lines = [line.rstrip() for line in message.splitlines() if line.strip()]
        for line in lines or [""]:
            self._debug_log._append(record.levelname, source, line[:4000])


class _FileFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        source = record.name.rsplit(".", 1)[-1]
        timestamp = self.formatTime(record, "%Y-%m-%d %H:%M:%S")
        try:
            message = record.getMessage()
        except Exception:
            message = str(record.msg)
        return f"{timestamp} {record.levelname:<7} {source:<7} {redact_secrets(message)}"
