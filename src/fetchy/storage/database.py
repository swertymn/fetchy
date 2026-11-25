"""SQLite database bootstrap and schema versioning."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from fetchy.domain.errors import StorageError

SCHEMA_VERSION = 2

_SCHEMA = """
CREATE TABLE IF NOT EXISTS download_history (
    id TEXT PRIMARY KEY,
    url TEXT NOT NULL,
    title TEXT,
    media_mode TEXT NOT NULL,
    options_json TEXT NOT NULL,
    state TEXT NOT NULL,
    output_path TEXT,
    error_summary TEXT,
    error_suggestion TEXT,
    error_detail TEXT,
    duration_seconds REAL,
    uploader TEXT,
    downloaded_bytes INTEGER,
    total_bytes INTEGER,
    total_is_estimate INTEGER NOT NULL DEFAULT 0,
    speed_bps REAL,
    eta_seconds INTEGER,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_download_history_finished
    ON download_history (finished_at DESC);
"""


class Database:
    """Owns the SQLite file and applies schema migrations."""

    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection: sqlite3.Connection | None = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.path, timeout=5)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA busy_timeout = 5000")
            self._migrate(connection)
            yield connection
            connection.commit()
        except sqlite3.Error as exc:
            raise StorageError(
                "The local database could not be opened.",
                suggestion="Check permissions for the data directory and try again.",
                detail=str(exc),
            ) from exc
        finally:
            if connection is not None:
                connection.close()

    def _migrate(self, connection: sqlite3.Connection) -> None:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise StorageError(
                "The history database was created by a newer Fetchy version.",
                suggestion="Use a newer Fetchy or move the database file aside.",
            )
        if version == 0:
            connection.executescript(_SCHEMA)
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            connection.commit()
        elif version < SCHEMA_VERSION:
            connection.execute("ALTER TABLE download_history ADD COLUMN error_detail TEXT")
            connection.execute("ALTER TABLE download_history ADD COLUMN duration_seconds REAL")
            connection.execute("ALTER TABLE download_history ADD COLUMN uploader TEXT")
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            connection.commit()
