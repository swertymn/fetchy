# Fetchy — Architecture

**Status:** implemented architecture at v1.2.0, including the FFmpeg tools and language menus
**Scope:** how the running application is composed, how data moves between layers, and
where future changes belong. Product intent lives in [`PROJECT.md`](../PROJECT.md);
models and persistence are detailed in [`DATA_MODEL.md`](DATA_MODEL.md).

## 1. System boundary

Fetchy is an orchestration and presentation layer around external executables:

```text
┌────────────────────────── Fetchy (Python, Textual) ──────────────────────────┐
│                                                                              │
│  UI screens/widgets                                                          │
│        │ user intent                                                         │
│        ▼                                                                     │
│  FetchyApp (composition root)                                                │
│    ├── URL inspection ──► url_inspector ──► process_runner ──► yt-dlp        │
│    ├── task queue ──────► TaskManager ────► downloader ─────► yt-dlp        │
│    ├── local media ─────► FFmpegManager ──► ffmpeg / ffprobe                 │
│    ├── history ─────────► HistoryRepository ──► SQLite                       │
│    ├── settings ────────► config.manager ──► TOML                            │
│    └── diagnostics ─────► dependencies / DebugLog / updater                  │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
                     │                    │                    │
                     ▼                    ▼                    ▼
                  yt-dlp               ffmpeg              GitHub API
              (metadata, media)   (merge/convert)   (latest yt-dlp version)
```

- **Python** never parses media streams or performs downloads itself.
- **yt-dlp** is invoked as a subprocess for inspection and downloads.
- **ffmpeg** is invoked by yt-dlp when merging, conversion, or embedding requires it,
  and directly by the FFmpeg tools for local container conversion, compression, and
  audio extraction.
- Fetchy checks ffmpeg availability before starting download options or local jobs that
  need it.
- Fetchy's own outbound HTTP calls are the GitHub release checks for Fetchy and yt-dlp
  (at startup and on About), the yt-dlp update command, downloading the release
  installer for a confirmed Fetchy self-update, and downloading the inspected thumbnail
  URL for terminals with Kitty graphics preview support. Metadata and media traffic
  belongs to yt-dlp.

## 2. Architectural rules

1. UI must not build yt-dlp arguments.
2. All yt-dlp argument construction lives in `core/command_builder.py`.
3. Subprocesses are started with `asyncio.create_subprocess_exec` and argument lists.
   No shell strings, no `shell=True`.
4. UI and subprocess work must not block the Textual event loop.
5. Every download is a `DownloadTask` with a stable ID and a snapshot of
   `DownloadOptions`.
6. Progress is truthful: unavailable values stay `None`.
7. Persistence stays behind repositories; screens do not issue SQL.
8. No downloaded media is deleted or overwritten silently. The default existing-file
   policy is `skip`.
9. Domain models do not import Textual, subprocess, or storage code.
10. External tool versions and JS runtime choices are detected, never assumed.
11. Local ffmpeg argument construction lives only in `core/ffmpeg_command_builder.py`.
12. Local ffmpeg jobs never modify the source file and refuse existing outputs unless
    overwrite was explicitly selected.

## 3. Package map

```text
src/fetchy/
├── __init__.py             version source and installed_version()
├── __main__.py             python -m fetchy entry point
├── app.py                  composition root, screens, workers, task wiring
├── domain/
│   ├── enums.py            ContentKind, MediaMode, TaskState, presets
│   ├── errors.py           expected, user-facing error types
│   └── models.py           dataclasses shared across layers
├── core/
│   ├── urls.py             HTTP(S) URL validation
│   ├── options.py          download-form validation → DownloadOptions
│   ├── time_range.py       shared mm:ss/hh:mm:ss parsing and formatting
│   ├── command_builder.py  the only yt-dlp argument builder
│   ├── process_runner.py   bounded async subprocess capture
│   ├── progress_parser.py  yt-dlp progress/path machine protocol
│   ├── url_inspector.py    metadata-only inspection and JSON parsing
│   ├── downloader.py       streaming download, cancellation, error mapping
│   ├── process_control.py  process-group termination with escalation
│   ├── task_manager.py     queue, concurrency, lifecycle, retry
│   ├── ffmpeg_options.py   local ffmpeg form validation → FFmpegOptions
│   ├── ffmpeg_command_builder.py  the only local ffmpeg argument builder
│   ├── ffmpeg_progress.py  ffmpeg -progress parser
│   ├── ffmpeg_probe.py     optional ffprobe duration probe
│   ├── ffmpeg_files.py     extension filters and folder scanning for the picker
│   ├── ffmpeg_runner.py    streaming local ffmpeg execution and error mapping
│   └── ffmpeg_manager.py   local job queue, cancellation, retry
├── config/
│   ├── defaults.py         defaults and allowed values
│   └── manager.py          TOML load, validation, atomic save
├── storage/
│   ├── database.py         SQLite bootstrap and schema migrations
│   └── history_repository.py  terminal-task persistence and decoding
├── services/
│   ├── dependencies.py     yt-dlp/ffmpeg/JS runtime probing and EJS gating
│   ├── debug_log.py        rotating file log + 500-entry memory buffer
│   ├── redaction.py        secret/signed-URL redaction for logs
│   ├── clipboard.py        wl-paste/xclip/xsel clipboard read/write
│   ├── history_export.py   CSV export for terminal history records
│   ├── i18n.py             English-keyed English/Russian translation
│   ├── platform.py         XDG paths and open-with-system handler
│   ├── thumbnail_preview.py  thumbnail fetch/PNG conversion + Kitty protocol helpers
│   └── updater.py          GitHub release checks, startup yt-dlp update, Fetchy self-update
└── ui/
    ├── themes.py           ten Textual themes
    ├── bindings.py         localized binding descriptions
    ├── formatting.py       duration/bytes/state formatting
    ├── styles/app.tcss     layout and responsive rules
    ├── screens/            Dashboard, Downloads, FFmpeg, History, Settings, About, Debug, FilePicker, Help
    └── widgets/            header, navigation, media summary, thumbnail preview, forms, bars, states
```

### Layer responsibilities

| Layer | Owns | Must not own |
|---|---|---|
| `domain` | Typed data, enums, safe errors | Textual, SQL, subprocess, filesystem side effects |
| `core` | Validation, yt-dlp and ffmpeg commands, processes, task/job lifecycle | Screen widgets, TOML/SQL persistence |
| `config` | Defaults, TOML parsing, validation, atomic writes | UI state or download execution |
| `storage` | Schema, migrations, SQL, row ↔ model mapping | yt-dlp flags or UI code |
| `services` | External environment and cross-cutting helpers | Task orchestration or screen layout |
| `ui` | Rendering, focus, key bindings, user feedback | Shell commands, raw flags, direct SQL |
| `app.py` | Wiring, dependency cache, workers, global reactive state | Deep feature logic that belongs in a service |

## 4. Runtime composition

`FetchyApp` is the composition root. On construction it:

1. Resolves XDG paths through `AppPaths.from_environment()`.
2. Loads and validates `config.toml` into `AppSettings` and a `SettingsLoadResult`.
3. Creates a `Translator` and localizes global bindings.
4. Opens `DebugLog` at `$XDG_CACHE_HOME/fetchy/fetchy.log`.
5. Creates `Database` + `HistoryRepository` for `history.sqlite3`.
6. Creates `TaskManager` with the configured concurrency limit and callbacks:
   - `on_change` refreshes the reactive `tasks_snapshot`;
   - `on_terminal` persists the terminal task to history.
7. Creates `FFmpegManager` for local media jobs, updating the reactive
   `ffmpeg_jobs_snapshot` on every change. Jobs are in-memory only.
8. Registers all themes and selects the configured theme, falling back to Fetchy Dark.
9. On mount, pushes the Dashboard screen, starts a dependency-check worker, and starts
   the background startup update worker (release checks for Fetchy and yt-dlp, then an
   automatic yt-dlp update when a newer version is available).

Named screens are installed and cached by Textual. Switching tabs suspends the
previous screen rather than discarding its state; this is why an inspected link remains
available on the Dashboard after visiting another tab.

## 5. Primary flows

### 5.1 Startup and dependency detection

```text
FetchyApp.start
  → load config (safe defaults on error)
  → mount Dashboard
  → worker: detect_dependencies()
       ├── yt-dlp --version
       ├── ffmpeg -version
       └── first supported JS runtime --version
  → cache DependencyReport
  → worker: check_latest_versions()
       ├── GitHub API: Fetchy releases/latest
       └── GitHub API: yt-dlp releases/latest
  → if newer yt-dlp: update_ytdlp() + refresh DependencyReport
  → Dashboard update notice, About update controls
```

Detection is asynchronous and guarded by an `asyncio.Lock`. The report is cached for
the session and can be refreshed after a yt-dlp update. A failed detector still produces
a report with unavailable statuses instead of crashing the UI. Update checks and the
startup yt-dlp update run in background workers; network errors are logged and shown as
a compact notice without blocking the UI.

### 5.2 URL inspection

```text
Dashboard input
  → validate_url()                  # http/https, no whitespace, userinfo, or bad port
  → FetchyApp.inspect_media()
       → ensure_dependency_report()
       → _js_command_options()      # runtime + EJS support
       → inspect_url()
            → build_inspect_command()   # JS/EJS + configured cookies
            → run_process(timeout=20 s, max=2 MB)
            → parse_media_info(json)
  → MediaInfo
  → MediaSummaryView + DownloadSetup + optional PlaylistSelection
```

Inspection never downloads media. It uses `--dump-single-json --flat-playlist
--skip-download`, passes the configured cookies file or browser, and keeps only the
fields Fetchy displays. Missing metadata is allowed.

When the inspected media has a thumbnail URL and the running terminal supports Kitty
graphics Unicode placeholders (Kitty, Ghostty, or an explicit
`FETCHY_KITTY_IMAGE=1` override), `KittyThumbnailPreview` loads the thumbnail in a
worker without blocking the UI. It downloads the image with bounded size/time, converts
non-PNG data to PNG through ffmpeg when available, sends the PNG with a virtual Kitty
placement (`a=T,U=1`), and renders placeholder cells so the terminal tracks the image
while Textual scrolls and redraws. Unsupported terminals, missing ffmpeg for non-PNG
thumbnails, download errors, and headless runs leave only the thumbnail URL text. The
widget deletes its image from terminal storage on replacement and unmount.
For single videos, `parse_media_info` also extracts the available audio-language tracks
from format metadata and the manual (`subtitles`) and automatic (`automatic_captions`)
subtitle language maps. `DownloadSetup` turns those typed lists into menus: the audio
language choice becomes a yt-dlp format filter such as `ba[language=ru]`, and a manual
or automatic subtitle choice becomes `--write-subs` or `--write-auto-subs` with
`--sub-langs`. Unavailable controls are hidden or disabled instead of accepting free
text. Flat playlist inspection does not load per-item tracks, so playlist subtitle
selection falls back to the Settings language default.

### 5.3 Single download

```text
DownloadSetup.build_options()
  → validate_destination/template/subtitles/cookies/auto-subtitles
  → DownloadOptions
  → FetchyApp.prepare_download_options()   # snapshot JS choices
  → TaskManager.add_task()
       → DownloadTask(QUEUED), stable UUID hex ID
       → _schedule() starts up to max_concurrent tasks
  → TaskManager._run()
       → FetchyApp._run_task_download()
            → check yt-dlp / ffmpeg availability
            → create destination directory
            → downloader.download_media()
                 → build_download_command()
                 → asyncio subprocess with new session/process group
                 → parse progress-template lines
                 → parse final path print line
            → DownloadResult
       → COMPLETED / FAILED / CANCELLED
       → on_terminal → HistoryRepository.save_task()
```

The UI updates through `TaskManager.on_change`, which replaces
`FetchyApp.tasks_snapshot`; screens watch this reactive value. No screen polls the task
manager directly for progress.

### 5.4 Playlist download

A playlist is never downloaded implicitly.

```text
inspection reports ContentKind.PLAYLIST with PlaylistInfo.entries
  → PlaylistSelection starts with nothing selected
  → user searches/toggles/selects all/clears
  → start_playlist_download(media, options, entries)
       → reject entries not present in the inspected playlist
       → create one single-video DownloadTask per selected entry
       → each task uses --no-playlist
```

Each entry has its own ID, progress, cancellation, retry, and history record. The
playlist itself is not a task.

### 5.5 Download-time trimming

The download form accepts optional start and end times (`mm:ss` or `hh:mm:ss`). They are
validated and normalized into a section such as `00:00:30-00:01:45`, then passed to
yt-dlp as `--download-sections *<start>-<end>`. An empty end becomes `inf`. Trimming sets
`requires_ffmpeg`, so the task fails before starting when ffmpeg is unavailable. The
section is part of the option snapshot and is stored in history (options JSON v6).

### 5.6 Local ffmpeg jobs

```text
FFmpeg screen
  → FilePickerScreen (path, folder selector, extension filter, recursive scan)
       → collect_files()             # bounded, sorted, filtered
  → one or more selected input files
  → build_ffmpeg_options() per file   # target, encoding, quality, output
  → FetchyApp.start_ffmpeg_jobs()
       → FFmpegManager.add() per file # QUEUED, stable UUID
       → _schedule()                  # one job at a time
  → FetchyApp._run_ffmpeg_job()
       → ensure_dependency_report()
       → resolve_ffprobe() → probe_duration()
       → ffmpeg_runner.run_ffmpeg()
            → build_ffmpeg_command()
            → asyncio subprocess with new session/process group
            → parse -progress pipe:1 blocks
       → COMPLETED / FAILED / CANCELLED
```

The picker filters by extension and can include subfolders. With multiple files, each
source keeps its own output name; the shared operation, format, quality, encoding,
resolution, audio quality, trim range, and overwrite choice apply to every job.

The three operations are separate sub-tabs on the screen. Every operation accepts an
optional trim range; re-encoded video also accepts a resolution, and the audio converter
accepts a quality preset. The screen shows a live output preview with the derived path
or batch pattern, container, codecs, compression level, resolution, audio quality, trim
range, source size, and collision state. Execution behavior:

| Operation | Command behavior |
|---|---|
| Convert, copy | `-c copy` remux into MP4/MKV/MOV/WebM/AVI/MPEG-TS; MP4/MOV add `+faststart` |
| Convert, re-encode | H.264/AAC (MP4/MOV/TS), H.264/copied audio (MKV), VP9/Opus (WebM), MPEG-4/MP3 (AVI) |
| Compress video | H.264 + AAC for MP4/MOV, H.264 + copied audio for MKV, VP9 + Opus for WebM |
| Audio converter | MP3, M4A, AAC, OGG, Opus, FLAC, or WAV encoder with a quality preset |

Trimming uses `-ss` before the input and `-t` after it (`end - start`). Stream copy cuts
near the nearest keyframe; re-encoding is more precise. Scaling uses
`scale=-2:<height>:flags=lanczos` for selected heights, or an even-dimension guard for
the original size.

The source is only read. The output path is derived from the chosen folder and flat
name; `-n` refuses collisions unless overwrite is selected. Jobs update the reactive
`ffmpeg_jobs_snapshot`; they are never persisted to history. ffprobe is optional: without
it, ffmpeg's processed time is still shown but percentage is omitted.

### 5.7 Retry

Only `FAILED` and `CANCELLED` tasks can be retried. Retry creates a **new task with a
new ID** and the previous option snapshot (with current JS choices re-applied). The old
attempt remains in the list and history. This avoids ambiguous history and makes each
attempt independently cancellable.

### 5.8 History

- Only terminal states are persisted: `COMPLETED`, `FAILED`, `CANCELLED`.
- Saving uses upsert by task ID, so repeated terminal callbacks are idempotent.
- History is loaded on screen mount and on screen resume.
- Loading, clearing, deleting, and saving run through `asyncio.to_thread`; SQL never
  runs on the event loop.
- Deleting a task from Downloads removes its in-memory task and its history row.
- Clearing history removes rows only. Media files are never touched.
- A database created by a newer schema is rejected rather than modified.

### 5.9 Settings

```text
SettingsScreen form
  → local validation
  → save_settings() in a worker thread
       → temp file in the same directory
       → flush + fsync
       → os.replace()
  → FetchyApp.apply_settings()
       → update theme immediately
       → update concurrency limit
       → store translator/settings for future screens
```

Language changes do not rebuild every mounted label; they are practical after a
restart. The Settings screen edits interface, destination, concurrency,
quality/container/audio, existing-file policy, metadata/subtitle defaults, filename
template, cookies, and tool paths. **Reset to defaults** populates the form with
`default_settings()` after confirmation and saves normally; history and media are not
touched.

### 5.10 Updates and maintenance

At startup, Fetchy checks the latest Fetchy and yt-dlp releases concurrently. The
Dashboard displays the check result and, when yt-dlp is outdated, shows progress while
Fetchy automatically runs the update. When the resolved yt-dlp executable lives in a
pipx virtual environment, Fetchy runs `pipx upgrade yt-dlp`; otherwise it runs
`yt-dlp --update`. After the update, the dependency report is refreshed and the
Dashboard shows the old and new versions or the failure summary.

About can run **Check for updates** again, and offers confirmed **Update yt-dlp** and
**Update Fetchy** actions. Fetchy self-update downloads the stable `fetchy.sh` installer
from the latest GitHub release into a temporary directory, verifies that it is a POSIX
shell script of bounded size, and runs `sh fetchy.sh update --yes` through the process
runner with captured output. The installed files are replaced by the installer; the
running process keeps the old code until restart, so About shows a restart message.
Fetchy never updates ffmpeg, system packages, or system JavaScript runtimes
automatically.

### 5.11 Shutdown

`action_quit` calls `TaskManager.shutdown()` and `FFmpegManager.shutdown()`:

1. Mark each manager as shutting down.
2. Mark queued tasks/jobs cancelled and persist download tasks.
3. Cancel active asyncio download and ffmpeg tasks.
4. Cancellation sends `SIGTERM` to the process group, waits up to 3 seconds, then sends
   `SIGKILL` on POSIX.
5. Wait for all process/read tasks to finish.
6. Close the debug log and exit.

No detached downloads are left running.

## 6. Task state machine

Actual states are defined in `domain/enums.py`:

```text
                 add_task
                    │
                    ▼
                 QUEUED ───────── cancel ────────► CANCELLED
                    │                                  ▲
                    │ scheduler                        │ cancel active
                    ▼                                  │
               DOWNLOADING ───── cancel ───────────────┘
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
      COMPLETED            FAILED
```

Rules:

- Retry is allowed only from `FAILED` or `CANCELLED` and creates a new `QUEUED` task.
- Remove/delete is allowed only for terminal states.
- Invalid requests raise `DownloadError` with a user-facing message.
- In-memory tasks are not restored on restart; only history survives.
- `started_at` is set by the scheduler, `finished_at` by the first terminal transition.

Local ffmpeg jobs use a separate in-memory state machine:

```text
QUEUED → RUNNING → COMPLETED
                 → FAILED
                 → CANCELLED
QUEUED → CANCELLED
```

Retry is allowed only from `FAILED` or `CANCELLED` and creates a new job with a new ID.
Finished jobs can be cleared from the session list. They never reach SQLite history.

## 7. Async and concurrency model

| Work | Execution |
|---|---|
| URL inspection | Textual worker → `asyncio` subprocess with 20 s timeout |
| Downloads | `TaskManager` asyncio tasks, bounded by `max_concurrent_downloads` |
| Local ffmpeg jobs | `FFmpegManager` asyncio tasks, one at a time |
| ffprobe duration | async subprocess with 20 s timeout; failures leave progress unknown |
| Progress updates | `DownloadProgress` callbacks → reactive task snapshot |
| Dependency probes | concurrent `asyncio.gather` with 5 s per probe |
| Clipboard | worker → bounded subprocess (2 s, 64 KiB) for read and write |
| History load/save/clear/delete | `asyncio.to_thread` around synchronous SQLite |
| History CSV export | `asyncio.to_thread` around file write |
| Settings save | `asyncio.to_thread` around atomic TOML write |
| yt-dlp release check | `asyncio.to_thread` around `urllib` with 10 s timeout |
| yt-dlp update | worker → `run_process` with 120 s timeout |

The default concurrency is 2 and the allowed range is 1–8. A download process is
started in a new session on POSIX so cancellation can terminate yt-dlp and its
children.

## 8. Command protocol

`core/command_builder.py` is the only place that knows yt-dlp flags.

### Inspection

```text
yt-dlp
  --ignore-config
  [JS/EJS arguments]
  --dump-single-json --flat-playlist --skip-download --no-warnings
  --socket-timeout 15
  URL
```

`run_process` enforces a 20-second timeout and a 2 MB output cap. Truncated output is
reported as an inspection error.

### Download

```text
yt-dlp
  --ignore-config
  [JS/EJS arguments]
  --no-playlist
  --newline --progress --progress-delta 0.5 --color never
  --progress-template download:fetchy-progress:...
  --print after_move:fetchy-path:%(filepath)s
  --no-simulate
  -o <destination>/<filename-template>
  (--no-overwrites | --force-overwrites)
  [cookies]
  [--download-sections *start-end]
  [format/quality/container or audio conversion]
  [embed metadata/thumbnail/subtitles]
  URL
```

`--ignore-config` is intentional: user yt-dlp configuration must not silently change
Fetchy behavior. Options that Fetchy supports are passed explicitly.

### Progress protocol

Machine-readable prefixes avoid fragile human wording:

```text
fetchy-progress:status|downloaded|total|estimate|speed|eta
fetchy-path:/absolute/final/path.ext
```

Unavailable values are normalized (`na`, `none`, empty) to `None`. Byte totals may be
an estimate and are labeled as such in the UI.

### Local ffmpeg command

`core/ffmpeg_command_builder.py` is the only module that builds local ffmpeg arguments:

```text
ffmpeg
  -hide_banner -nostdin -nostats -loglevel error
  -progress pipe:1
  (-n | -y)
  [-ss <trim start>]
  -i <input>
  [-t <trim duration>]
  (-map 0:v:0 -map 0:a? -map_metadata 0 -c copy | compression arguments)
  [(-map 0:a:0 -vn -c:a <encoder>)]
  [(-movflags +faststart)]
  <output>
```

Re-encoded video uses `scale=-2:<height>:flags=lanczos` or an even-dimension guard.
Audio conversion selects MP3/AAC/Vorbis/Opus quality parameters from the preset.
`ffmpeg -progress pipe:1` emits `key=value` blocks. Fetchy reads `out_time_us`/`out_time`,
`speed`, and `progress`; it never parses human-readable progress lines. stderr is
retained up to 64 KiB and mapped to a user-facing `FFmpegError`.

## 9. JavaScript runtime and EJS policy

YouTube may require a JavaScript runtime and yt-dlp's external challenge scripts.

- Detection order: Deno, Node, QuickJS (`qjs`), Bun.
- Minimum versions enforced by Fetchy: Deno 2.3+, Node 22+. QuickJS and Bun versions are
  not gated.
- A too-old runtime is not selected automatically; the diagnostic explains why.
- EJS remote components are enabled only when **both**:
  - a supported runtime is available; and
  - the detected yt-dlp is `>= 2025.11.12`.
- `--remote-components ejs:github` downloads matching challenge scripts into yt-dlp's
  own cache; network access to GitHub is required.
- `--js-runtimes <name>` is added only for non-Deno runtimes because Deno is yt-dlp's
  default.
- The runtime name and remote-components choice are snapshotted into
  `DownloadOptions`, persisted in history, and re-applied on retry.
- JS support is optional for the application to start. Without it, YouTube downloads
  may fail with a diagnostic suggestion.

## 10. Configuration, storage, and files

| Purpose | Default path | Owner |
|---|---|---|
| Config | `~/.config/fetchy/config.toml` | `config.manager` |
| History | `~/.local/share/fetchy/history.sqlite3` | `HistoryRepository` |
| Cache/logs | `~/.cache/fetchy/` | `DebugLog` |
| Installed environment | `~/.local/share/fetchy/venv` | installer |
| Launcher | `~/.local/bin/fetchy` | installer |
| Desktop entry | `~/.local/share/applications/fetchy.desktop` | installer |

All paths respect `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, and `XDG_CACHE_HOME` when those
variables contain absolute paths. The config file is optional. History and logs are
created on demand. Details are in [`DATA_MODEL.md`](DATA_MODEL.md) and
[`CONFIGURATION.md`](CONFIGURATION.md).

## 11. UI composition

Every primary screen inherits `FetchyScreen`, which provides:

- `AppHeader` with version;
- `Navigation` tabs;
- a shared `#content` container;
- `ActiveDownloadBar` on every tab except Downloads;
- localized `Footer` key hints;
- a “Terminal too small” overlay below 50 × 12;
- a `narrow` class below 70 columns.

Screen responsibilities:

| Screen | Main widgets | Actions |
|---|---|---|
| Dashboard | URL input, Paste/Inspect, dependency summary, startup update notice, media summary with optional Kitty thumbnail preview, download setup, playlist selection | inspect, paste, back, start single/playlist |
| Downloads | DataTable, details panel, progress bar, action buttons | open, copy path/URL, reorder queue, cancel, retry, delete, cancel all |
| FFmpeg | operation sub-tabs, file picker and batch input list, output form, preview, job table | add files, remove/clear, start, cancel, retry, clear finished |
| History | search/filter controls, summary stats, DataTable, details panel, export/copy actions | open, retry, copy path/URL, export CSV, clear history |
| Settings | Select/Input controls, metadata toggles, filename builder | validate and atomically save, reset defaults |
| About | version/paths, dependency report, Fetchy and yt-dlp update controls | re-check, check latest, update yt-dlp, update Fetchy |
| Debug | RichLog of in-memory entries | live log viewing |
| Help | modal keyboard reference | close |

The Dashboard uses a `ContentSwitcher` between the URL form and the inspected-media
view. Playlist mode hides the single-video start button and shows the selection widget.

`HelpScreen` is a modal bound to `?`. `FilePickerScreen` is a modal used by the FFmpeg
screen. Both dismiss with Escape and do not change the active primary screen.

## 12. Internationalization and themes

- Translation uses English phrases as keys (`Translator.t("Downloads")`) and an
  English/Russian dictionary. Unknown keys fall back to English.
- `auto` checks `LC_ALL`, then `LC_MESSAGES`, then `LANG`; only `ru*` selects Russian,
  everything else selects English.
- Global and screen bindings are localized at composition time.
- Ten built-in Textual themes are registered: Fetchy Dark/Light, Nord, Dracula, Gruvbox,
  Solarized Dark/Light, Catppuccin Mocha, Tokyo Night, and Monokai.
- A theme variable disables Textual's reversed button text on focus.
- Theme changes apply immediately; language changes are practical after restart.

## 13. Error model

Expected errors derive from `FetchyError`:

- `ConfigError`
- `InspectionError` / `InvalidUrlError`
- `ClipboardError`
- `DownloadError`
- `FFmpegError`
- `StorageError`

Each exposes a safe `summary`, an optional `suggestion`, and optional `detail`.
`detail` is shown in a shortened form where useful and written to logs in full. Raw
tracebacks are not shown as normal UI messages. Unexpected exceptions are caught at
worker boundaries, logged with their type, and converted to a generic actionable error.

## 14. Logging and redaction

`DebugLog` owns a private logger tree (`yt-dlp`, `ffmpeg`, `fetchy`) with two handlers:

- a rotating file handler: 1 MB per file, 3 backups, mode `0600`;
- a memory handler: last 500 entries for the Debug screen.

Every message passes through `redact_secrets()` before being stored. It removes URL
userinfo, common signed-query parameters (`token`, `sig`, `signature`, `expire`,
`auth`, `key`, `password`, `secret`, `hdnts`, `lsig`), and authorization/cookie header
values. ANSI escapes are stripped.

Command lines are logged. Cookie **paths** and browser names may appear there; cookie
contents and authentication tokens are never read by Fetchy's logger. Local ffmpeg
command lines include input and output paths, which is intentional diagnostic context.

## 15. Extension points

| Change | Where to start | Required companions |
|---|---|---|
| New yt-dlp flag/preset | `core/command_builder.py` | enum/options, unit tests, docs |
| New local ffmpeg operation/format | `core/ffmpeg_command_builder.py` | enums, `ffmpeg_options`, screen, tests, docs |
| New download option | `DownloadOptions`, `core/options.py` | form, history JSON version, tests |
| New setting | `config/defaults.py`, `domain/models.py`, `config/manager.py` | Settings UI or docs, config docs, tests |
| New screen | `ui/screens/`, `app.SCREENS`, `Navigation` | bindings, translations, layout, smoke test |
| New translated text | call `t(...)` with English key | `_RU` entry, i18n test when important |
| New external tool | `services/dependencies.py` | About/summary display, installer guidance, tests |
| New persistence field | `storage/database.py` migration | `HistoryRepository` mapping, data model docs |
| New theme | `ui/themes.py` | allowed values, configuration docs, test if behavior changes |
| New installer behavior | `scripts/fetchy.sh` | installer integration tests, docs, rebuilt release |

## 16. Invariants to preserve

- The UI event loop never waits on a download, metadata probe, ffmpeg job, or SQLite
  call.
- A task’s options are a snapshot; later settings changes do not mutate queued or
  historical tasks (except explicitly re-prepared JS choices on retry).
- Local ffmpeg jobs only read the source file; the output is a new file and collisions
  are refused unless overwrite is explicit.
- FFmpeg jobs are session-only and never become history records.
- Cancellation always terminates the process group and records `CANCELLED`.
- History and logs are diagnostic records, not media stores.
- No media file is deleted by history actions, uninstall, or task deletion.
- Missing optional tools produce guidance, not a crash.
- Existing-file behavior is safe by default.
- Every user-visible action has a keyboard path and a visible hint where appropriate.
