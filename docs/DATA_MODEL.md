# Fetchy — Data Model and Persistence

**Status:** implemented at v1.0.3
**Scope:** domain types, download-option snapshots, SQLite schema, configuration model,
and the limits that affect stored data. Runtime flows are in
[`ARCHITECTURE.md`](ARCHITECTURE.md); user-facing settings are in
[`CONFIGURATION.md`](CONFIGURATION.md).

## 1. Design rules

- Domain data is represented by frozen `slots` dataclasses and `StrEnum` values.
- Optional values are `None`; unknown metadata is never replaced with fake zeroes.
- A download carries a **snapshot** of its options. Changing Settings does not mutate
  an existing task.
- SQLite stores terminal tasks only: `COMPLETED`, `FAILED`, `CANCELLED`.
- SQLite contains no media and no authentication material. It may contain a cookie
  file path or browser name because those are part of the download options.
- Timestamps are timezone-aware UTC `datetime` objects in memory and ISO-8601 strings
  on disk.
- Paths are `pathlib.Path` in memory and strings on disk.

## 2. Enums

`src/fetchy/domain/enums.py` defines:

| Enum | Values | Meaning |
|---|---|---|
| `ContentKind` | `video`, `playlist` | What inspection found |
| `MediaMode` | `video`, `audio` | What the user wants to download |
| `VideoQuality` | `best`, `2160p`, `1440p`, `1080p`, `720p`, `480p`, `worst` | Maximum preferred height, or best/worst |
| `VideoContainer` | `mp4`, `mkv`, `auto` | Preferred merge/output container |
| `AudioFormat` | `best`, `mp3`, `m4a`, `opus`, `flac`, `wav` | Audio extraction/conversion target |
| `TaskState` | `queued`, `downloading`, `completed`, `failed`, `cancelled` | Download lifecycle |
| `ExistingFilePolicy` | `skip`, `overwrite` | What yt-dlp should do with an existing output |

`VideoQuality` values are not guarantees. A preset means “prefer up to this height”;
the actual result depends on the source and yt-dlp sorting.

## 3. Domain models

`src/fetchy/domain/models.py` contains the following.

### `DownloadOptions`

Validated choices for one download.

| Field | Type | Default | Notes |
|---|---|---|---|
| `mode` | `MediaMode` | required | Video or audio |
| `destination` | `Path` | required | Absolute directory |
| `filename_template` | `str` | required | Flat filename; no `/`, `\`, NUL, or line breaks |
| `video_quality` | `VideoQuality` | required | Used in video mode |
| `video_container` | `VideoContainer` | required | Used in video mode |
| `audio_format` | `AudioFormat` | required | Used in audio mode |
| `embed_metadata` | `bool` | required | `--embed-metadata` |
| `embed_thumbnail` | `bool` | required | `--embed-thumbnail` |
| `download_subtitles` | `bool` | required | `--write-subs --sub-langs ...` |
| `subtitle_languages` | `str` | `"en"` | Comma-separated language patterns |
| `existing_file_policy` | `ExistingFilePolicy` | `skip` | Safe default |
| `cookies_file` | `Path \| None` | `None` | Absolute path if used |
| `cookies_browser` | `str \| None` | `None` | Browser name if used |
| `format_id` | `str \| None` | `None` | Exact format chosen from inspected formats |
| `format_has_audio` | `bool` | `True` | Whether the exact format already includes audio |
| `audio_language` | `str \| None` | `None` | Preferred audio language |
| `js_runtime` | `str \| None` | `None` | `deno`, `node`, `quickjs`, or `bun` |
| `remote_components` | `bool` | `False` | Whether `--remote-components ejs:github` is used |

`requires_ffmpeg` is a computed property:

- video: true unless quality is `worst` and no metadata/thumbnail embedding;
- audio: true for any format other than `best`, or with metadata/thumbnail embedding.

### `DownloadProgress`

Frozen snapshot of truthful progress fields:

| Field | Type | Meaning |
|---|---|---|
| `status` | `str \| None` | yt-dlp status (`downloading`, `finished`, …) |
| `downloaded_bytes` | `int \| None` | Bytes downloaded |
| `total_bytes` | `int \| None` | Exact or estimated total, normalized |
| `total_is_estimate` | `bool` | True when the total came from an estimate |
| `speed_bytes_per_second` | `float \| None` | Current speed |
| `eta_seconds` | `int \| None` | Remaining seconds |

`percent` returns `None` unless both downloaded and total bytes are present and total
is positive. It is clamped to 0–100.

### `DownloadTask`

One queued, active, or completed download.

| Field | Type | Notes |
|---|---|---|
| `id` | `str` | UUID hex, stable for this attempt |
| `url` | `str` | Validated HTTP(S) URL |
| `title` | `str \| None` | From inspection |
| `mode` | `MediaMode` | Mirrors `options.mode` |
| `options` | `DownloadOptions` | Immutable snapshot |
| `state` | `TaskState` | Lifecycle |
| `progress` | `DownloadProgress \| None` | Latest progress |
| `output_path` | `Path \| None` | Final path reported by yt-dlp |
| `error_summary` | `str \| None` | Safe short explanation |
| `error_suggestion` | `str \| None` | Actionable next step |
| `error_detail` | `str \| None` | Sanitized original error line |
| `duration_seconds` | `float \| None` | Media duration |
| `uploader` | `str \| None` | Channel/uploader |
| `created_at` | `datetime` | UTC, set at enqueue |
| `started_at` | `datetime \| None` | Set by scheduler |
| `finished_at` | `datetime \| None` | Set on terminal transition |

### `MediaInfo`

Result of metadata inspection.

| Field | Type | Notes |
|---|---|---|
| `url` | `str` | Original validated URL |
| `content_kind` | `ContentKind` | Video or playlist |
| `webpage_url` | `str \| None` | Canonical page URL when reported |
| `title` | `str \| None` | |
| `uploader` | `str \| None` | Uploader or channel |
| `duration_seconds` | `float \| None` | |
| `upload_date` | `date \| None` | Parsed from `YYYYMMDD` |
| `thumbnail_url` | `str \| None` | HTTP(S) only |
| `playlist` | `PlaylistInfo \| None` | Playlist metadata and entries |
| `formats` | `tuple[MediaFormat, ...]` | Empty when not reported |

### `MediaFormat`

| Field | Type | Notes |
|---|---|---|
| `id` | `str` | yt-dlp format ID |
| `ext` | `str` | Container extension |
| `height`, `width` | `int \| None` | Pixels |
| `fps` | `float \| None` | |
| `vcodec`, `acodec` | `str \| None` | `"none"` means absent |
| `filesize` | `int \| None` | Bytes when reported |
| `format_note` | `str \| None` | |
| `language` | `str \| None` | Audio language when reported |

`has_video` and `has_audio` treat `None` and `"none"` as absent.

### Playlist types

- `PlaylistEntry`: `url`, `title`, `id`, `duration_seconds`, `uploader`.
- `PlaylistInfo`: `id`, `title`, `entry_count`, `entries`.

Entries without an HTTP(S) URL are dropped during inspection. `entry_count` may be
larger than the number of visible entries if yt-dlp reported an unavailable count or
flattening returned fewer items.

### `AppSettings`

The validated configuration in memory. See [`CONFIGURATION.md`](CONFIGURATION.md) for
the TOML mapping. Notable points:

- `video_quality`, `video_container`, and `audio_format` are strings (the allowed
  values match the corresponding enums).
- `existing_file_policy` is an enum.
- `yt_dlp_path` and `ffmpeg_path` are `None` for auto-detection.
- `cookies_file` and `cookies_browser` are mutually exclusive in practice; the file
  wins during load with a warning.
- Metadata defaults are `embed_metadata`, `embed_thumbnail`, and `download_subtitles`.
  They are loaded from `[metadata]` TOML and used to prefill the download form; the
  current Settings screen does not edit them.
- There is no subtitle-language field in `AppSettings`; the download form starts at
  `en` and accepts per-download codes.

### `SettingsLoadResult`

`path`, validated `settings`, a tuple of `warnings`, and an optional fatal `error`.
Fatal errors fall back to defaults. Warnings keep usable values and are shown on About.

### Dependency types

- `DependencyStatus`: `name`, `available`, `path`, `version`, `detail`.
- `DependencyReport`: `yt_dlp`, `ffmpeg`, optional `js_runtime`.
  - `all_available` means yt-dlp **and** ffmpeg; JS is optional.
  - `statuses` returns the displayable tuple in order.

## 4. Task lifecycle and mutations

The in-memory task manager owns active state:

```text
QUEUED → DOWNLOADING → COMPLETED
                     → FAILED
                     → CANCELLED
QUEUED → CANCELLED
```

- Only terminal tasks can be saved to history.
- Only terminal tasks can be removed from the list.
- Retry is allowed from `FAILED` and `CANCELLED`; it creates a new task with a new ID.
- The old attempt remains, preserving an unambiguous history.
- Shutdown cancels queued and active tasks and persists the queued cancellations.
- A restart does not restore in-memory tasks; History is the durable record.

## 5. Download-option JSON

History stores an option snapshot in `download_history.options_json`. The current
serialization version is **4**. Supported decode versions are 1–4.

Current v4 payload:

```json
{
  "version": 4,
  "mode": "video",
  "destination": "/home/user/Downloads/Fetchy",
  "filename_template": "%(title)s [%(id)s].%(ext)s",
  "video_quality": "1080p",
  "video_container": "mp4",
  "audio_format": "best",
  "embed_metadata": true,
  "embed_thumbnail": true,
  "download_subtitles": false,
  "subtitle_languages": "en",
  "existing_file_policy": "skip",
  "cookies_file": "",
  "cookies_browser": "",
  "format_id": "",
  "format_has_audio": true,
  "audio_language": "",
  "js_runtime": "deno",
  "remote_components": true
}
```

Decoding rules:

- Invalid JSON, an unknown version, a missing required key, or an invalid enum value
  makes the row undecodable; the repository skips it instead of crashing the History
  screen.
- Empty strings decode to `None` for cookies, format ID, audio language, and JS runtime.
- `version` 4 added `js_runtime` and `remote_components`; older versions decode with
  defaults when the remaining keys exist.
- The options snapshot includes cookie paths/browser names, never cookie contents.

## 6. SQLite schema

`Database` creates `$XDG_DATA_HOME/fetchy/history.sqlite3` on first use.
`SCHEMA_VERSION = 2`.

```sql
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
```

### Migrations

| `PRAGMA user_version` | Action |
|---|---|
| 0 | Create the current schema, set version 2 |
| 1 | Add `error_detail`, `duration_seconds`, `uploader`; set version 2 |
| 2 | No change |
| >2 | Raise `StorageError`; never modify a newer database |

Each repository operation opens a connection with `timeout=5`, sets
`PRAGMA busy_timeout = 5000`, migrates, executes, commits, and closes. There is no
connection pool or WAL mode; operations are short and run in worker threads.

### Repository behavior

- `save_task(task)`: requires a terminal state; upserts by `id`.
- `list_tasks(limit=200)`: newest first by `COALESCE(finished_at, created_at)`;
  the History screen uses the default.
- `clear()`: deletes all rows and returns the row count.
- `delete_task(id)`: deletes one row and returns the row count.
- Downloaded media is never deleted by any repository method.

## 7. Runtime data limits

These values are part of the implementation and bound memory/disk growth:

| Limit | Value | Location |
|---|---|---|
| Metadata inspection timeout | 20 s | `command_builder.INSPECT_TIMEOUT_SECONDS` |
| Metadata output cap | 2,000,000 bytes | `command_builder.MAX_METADATA_BYTES` |
| Dependency probe timeout | 5 s each | `dependencies.PROBE_TIMEOUT_SECONDS` |
| Download stderr retained | 64 KiB (last bytes) | `downloader.MAX_STDERR_BYTES` |
| Subprocess capture default | 1,000,000 bytes per stream | `process_runner` |
| Clipboard read timeout | 2 s | `clipboard.CLIPBOARD_TIMEOUT_SECONDS` |
| Clipboard output cap | 64 KiB | `clipboard.MAX_CLIPBOARD_BYTES` |
| Release-check timeout | 10 s | `updater.fetch_latest_version` |
| yt-dlp update timeout | 120 s | `updater.update_ytdlp` |
| Debug memory entries | 500 | `debug_log.MAX_ENTRIES` |
| Debug log file size | 1,000,000 bytes × 3 backups | `debug_log.MAX_FILE_BYTES` |
| History list default | 200 records | `HistoryRepository.list_tasks` |
| Concurrent downloads | 1–8, default 2 | `config/defaults.py` |
| Log file mode | `0600` | `DebugLog` |

## 8. Serialization rules and compatibility

- ISO-8601 timestamps are stored without assuming local time; in-memory values use
  `datetime.now(UTC)`.
- `total_is_estimate` is stored as `0`/`1`.
- `media_mode` duplicates `options.mode` for indexing/display; both must agree when
  encoded.
- Progress is stored only for terminal tasks, as the last progress snapshot.
- History rows are not migrated to new option versions automatically. New writes use
  v4; old supported versions are decoded on read.
- Unknown TOML keys are ignored on load and are not preserved on save. Unknown options
  keys are not expected; version gates protect the format.
- Database and option schemas are internal, not a public API.

## 9. Where to change data

When adding a field:

1. Add it to the dataclass with a safe default where appropriate.
2. Update construction sites (options builder, inspection parser, task manager).
3. Update history encoding/decoding and bump the options version.
4. For SQLite, add a migration and update `SCHEMA_VERSION`.
5. Update this document and the tests that cover round trips and old versions.
