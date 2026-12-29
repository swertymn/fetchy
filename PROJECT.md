# Fetchy — Project Definition

## 1. Product summary

**Fetchy** is a modern, keyboard-first TUI for downloading YouTube videos and audio with `yt-dlp`.

Its purpose is to make the common download workflow approachable: paste a URL, inspect the content, choose a simple quality/format preset, select a destination when needed, and start the download. Users should not need to understand yt-dlp's large command-line option set.

Fetchy is an interface and task manager around yt-dlp, not a replacement downloader engine.

The implemented system at v1.2.0 is documented in [`docs/INDEX.md`](docs/INDEX.md).
This file remains the product and scope source of truth; architecture and data details
live in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and
[`docs/DATA_MODEL.md`](docs/DATA_MODEL.md).

## 2. Product goals

1. Make common YouTube downloads easy and predictable.
2. Provide a clean, modern terminal interface with clear navigation.
3. Offer video and audio workflows with understandable choices.
4. Manage multiple download tasks and show honest progress.
5. Preserve settings and a useful download history.
6. Keep the codebase modular, testable, and friendly to incremental agent-driven development.
7. Work especially well on Linux while avoiding unnecessary Linux-only assumptions in core code.

## 3. Non-goals for the initial release

- General support for every site supported by yt-dlp. Initial product scope is YouTube.
- Browser extension or browser automation.
- Built-in media player or media library.
- A full video-editing or transcoding workbench. Fetchy provides focused local ffmpeg
  utilities: container conversion, video compression, audio extraction, and
  download-time trimming.
- Account management, cloud sync, telemetry, or user analytics.
- Bundling yt-dlp or ffmpeg into the first release.
- A graphical desktop application.
- A complete visual replacement for every advanced yt-dlp option.

Advanced options may be added later, but the default workflow must remain simple.

## 4. Target user experience

The core flow:

1. User opens Fetchy.
2. User pastes a YouTube URL.
3. Fetchy inspects it and displays title, channel/uploader, duration, thumbnail when feasible, and whether it is a video or playlist.
4. User chooses **Video** or **Audio**.
5. Fetchy presents understandable presets rather than raw format selectors.
6. User confirms destination and starts the task.
7. The Downloads screen displays state, progress, speed, ETA when available, and output path.
8. The completed item appears in History.

The user should be able to complete a normal download without visiting Settings.

## 5. UX principles

- Modern, restrained, readable TUI. Use spacing and hierarchy instead of filling every area with borders.
- Keyboard-first, with visible hints for important actions.
- Minimal steps for common tasks.
- Defaults over configuration fatigue.
- Progressive disclosure: common options first, advanced options only when requested.
- Clear status language and useful error messages.
- Do not present unavailable metadata as if it were known.
- Make potentially broad actions, especially playlist downloads, explicit and confirmable.

## 6. Initial feature set

### Dashboard
- URL input.
- Inspect URL action.
- Video/audio mode choice in the download setup.
- Dependency status indicator.
- Terminal thumbnail preview using the Kitty graphics protocol when supported.

### URL inspection
- Fetch metadata without downloading.
- Display title, uploader/channel, duration, upload date if available, and content type.
- In terminals supporting Kitty graphics Unicode placeholders, load and render the
  thumbnail image inline; fall back to the thumbnail URL text when unsupported or
  unavailable.
- Detect playlists and show the number of entries when available.
- A playlist URL opens an explicit, searchable entry list with nothing selected. It
  never starts a whole-playlist download implicitly.
- Queue each selected playlist entry as a separate single-video task, preserving
  per-item progress, cancellation, retry, and history.
- Handle unavailable/private/age-restricted/region-restricted content with a useful error. Authentication support is not part of the initial baseline.

### Video download
- Presets: Best available, 2160p, 1440p, 1080p, 720p, 480p, and lower/automatic where appropriate.
- Container preference: MP4 or MKV/automatic. Explain that the final container depends on available streams and ffmpeg capabilities.
- Prefer a sensible compatibility-oriented default without falsely promising that every source can provide a specific codec/container.
- Merge separate audio/video streams through ffmpeg when required.

### Audio download
- Presets: Best available audio, MP3, M4A, Opus, FLAC, and WAV where supported by yt-dlp/ffmpeg.
- Explain that conversion to a lossless format does not restore quality absent from the source.
- Best available audio should avoid unnecessary lossy re-encoding when possible.
- Embed metadata and thumbnail when supported and selected.

### Optional metadata and extras
- Embed thumbnail/cover where supported.
- Embed metadata where supported.
- Download subtitles: off by default. Inspection reports available manual and
  automatic caption tracks; the download form presents them in a menu and disables it
  when no subtitles are reported. Settings still provides the default language
  preference.
- Download-time trimming: optional start and end times are passed to yt-dlp as a
  download section. Trimming requires ffmpeg.
- Playlist downloads: explicit per-entry selection; range selection is deferred.
- Output filename template: configurable in Settings with a safe default.

### Downloads
- Queue and active task list.
- Multiple concurrent downloads with a conservative configurable limit.
- Reorder queued downloads (move up/down).
- Progress, speed, ETA when available, status, and destination.
- Cancel task.
- Retry failed task.
- Open completed output where supported by the platform; Downloads shows the saved path.
- Copy the output path or source URL to the system clipboard.
- Do not promise pause/resume unless the underlying process and yt-dlp behavior can support it reliably. Initial release may offer cancel and retry only.

### History
- Persist completed, failed, and cancelled task records.
- Show title, media type, date, status, and output path.
- Search by title, URL, uploader, or path and filter by state.
- Show summary counts and combined size.
- Export history to CSV.
- Open output file/directory where supported.
- Copy output path or source URL to the clipboard.
- Retry a failed or cancelled task when enough request data is stored.
- Do not automatically remove downloaded files when clearing history.

### Settings
- Default download directory.
- Default video quality and container preference.
- Default audio format.
- Embed metadata, embed thumbnail, download subtitles, and default subtitle language.
- Maximum concurrent downloads.
- Filename template with a visual builder.
- Existing-file policy: skip (default) or explicit overwrite.
- Interface language: automatic from the system locale, English, or Russian.
- Theme selection: `fetchy`, `fetchy-light`, `nord`, `dracula`, `gruvbox`,
  `solarized-dark`, `solarized-light`, `catppuccin-mocha`, `tokyo-night`, `monokai`.
- Cookies from a file or a browser; the sources are mutually exclusive.
- yt-dlp and ffmpeg executable paths (auto-detect by default).
- Reset preferences to built-in defaults without touching history or media.

Settings are edited in-app and saved atomically to TOML. Language changes apply after
restart; theme changes apply immediately.

### Keyboard help
- A `?` reference lists global and screen-specific shortcuts without leaving the app.

### Playlists
- Show title, duration, and channel for every available entry.
- Start with no entries selected.
- Search, toggle, select all, and clear selection.
- Show the selected count and queue only selected entries as separate tasks.
- Never download a whole playlist implicitly.

### Format selection
- Generate quality choices from the formats actually reported by yt-dlp.
- Collapse variants to one concise option per resolution, with an FPS suffix such as
  `1080p60`.
- Do not show resolutions the source does not offer.
- Offer an audio-language menu in both video and audio modes when the source exposes
  audio tracks, with names reported by yt-dlp when available.
- Keep **Best available** and **Lowest available** as simple defaults.

### Downloads and history details
- Show title, quality or audio format, duration, size, format, uploader, and state in
  Downloads and History cards.
- Show the current task in a bottom bar on every tab except Downloads.
- Show a short error explanation plus the original error line; keep full detail in logs.
- Store the additional card fields in history with a schema migration.

### FFmpeg tools
- A dedicated **FFmpeg** tab with operation sub-tabs for converting, compressing, and
  audio conversion.
- **Convert container:** remux or re-encode the first video stream and all audio streams
  into MP4, MKV, MOV, WebM, AVI, or MPEG-TS. Copying is fast and lossless; re-encoding
  converts the codecs for compatibility.
- **Compress video:** re-encode into MP4, MKV, MOV, or WebM at a high, balanced, or
  small-file quality. MP4/MOV use H.264 + AAC, MKV uses H.264 + copied audio, and WebM
  uses VP9 + Opus.
- **Audio converter:** extract or convert the first audio track to MP3, M4A, AAC, OGG,
  Opus, FLAC, or WAV, with high, balanced, or small-file quality.
- **Local trimming:** optional start/end times apply to any operation. Copy mode cuts
  near the nearest keyframe; re-encoding produces a more precise cut.
- **Resolution:** re-encoded video can keep its original resolution or scale to 2160p,
  1440p, 1080p, 720p, or 480p.
- Add one or more files through a picker. The picker supports extension filtering,
  multi-selection, recursive folder scanning, and adding all matching files at once.
- Each selected file becomes a separate queued job; with multiple files, output names
  follow each source name and the shared output folder.
- Choose the output folder and a flat output name; the source files are never modified.
- A live **Output preview** shows the resulting path or batch pattern, container,
  codecs, compression level, resolution, audio quality, trim range, source size, and
  whether existing outputs will be replaced.
- Existing outputs are refused by default; overwriting requires an explicit checkbox.
- Jobs are queued one at a time, show progress from ffmpeg's machine-readable output,
  and can be cancelled or retried. Jobs are session-only and are not added to History.
- ffprobe is used for duration and percentage when available; without it, progress
  stays truthful and percentage is omitted.

### Updates and maintenance
- At startup, check for newer Fetchy and yt-dlp releases in the background without
  blocking the UI.
- When a newer yt-dlp release is available, fetch the update automatically (using
  `pipx upgrade yt-dlp` for pipx-managed installations, otherwise `yt-dlp --update`)
  and show the progress and result on the Dashboard.
- Show available Fetchy updates on the Dashboard and check updates again on request
  from About.
- Offer a manual Fetchy self-update on About after explicit confirmation: download the
  latest release installer from GitHub and run its `update --yes` command. Restart
  Fetchy to use the updated version.
- Report update results and errors in the UI and Debug log.
- Never update ffmpeg, system packages, or system JavaScript runtimes automatically.

### Distribution
- Provide a Linux installer that detects Arch, Debian/Ubuntu/Mint, Fedora, openSUSE,
  and Alpine families.
- Check Python 3.12+, pipx, ffmpeg, yt-dlp, and a JavaScript runtime; install system
  packages only with consent.
- Install and upgrade yt-dlp through pipx and install Deno automatically when no
  supported JavaScript runtime is available.
- Create an isolated virtual environment, launcher, and desktop entry.
- Provide an uninstaller that never removes downloaded media.
- Support dry-run mode for auditing changes.

### About / diagnostics
- Fetchy version.
- Python version.
- yt-dlp version.
- ffmpeg version and availability.
- JavaScript runtime (Deno/Node/QuickJS/Bun) and version when available.
- Dependency troubleshooting guidance.
- Update checks, manual yt-dlp update, and manual Fetchy self-update.

## 7. Technical decisions

| Area | Decision |
|---|---|
| Language | Python 3.12+ |
| TUI | Textual |
| Styling | Textual CSS (TCSS) |
| Download engine | External `yt-dlp` executable |
| Media processing | External `ffmpeg` executable |
| Configuration | TOML |
| Persistence | SQLite |
| Async orchestration | asyncio and Textual workers/messages |
| Tests | pytest |
| Type checking | mypy or pyright, choose one and configure it |
| Formatting/linting | Ruff |
| Packaging | `pyproject.toml`, installable package and console entry point |
| Interface language | Lightweight English-keyed dictionaries with locale auto-detection |
| Themes | Ten built-in Textual themes, including light and dark palettes |
| Playlists | Per-entry tasks after explicit selection |
| Local media tools | Direct ffmpeg invocation with a separate centralized argument builder; in-memory jobs |
| Distribution | Bash installer/uninstaller with distro detection and dry-run |
| Platform priority | Linux-first, portable core |

### Why invoke yt-dlp as a subprocess?

Using the executable keeps Fetchy's download engine isolated, makes it easier to use the installed yt-dlp version, and avoids coupling the application to internal Python APIs. Build arguments centrally and invoke with `asyncio.create_subprocess_exec`, never through a shell.

### Dependency behavior

- Detect yt-dlp and ffmpeg at startup and in diagnostics.
- Detect Deno, Node, QuickJS, or Bun for YouTube JavaScript challenge solving.
- Explain missing dependencies and provide installation guidance.
- Do not silently install or replace system tools such as ffmpeg or system packages.
- At startup, check Fetchy and yt-dlp releases in the background and automatically
  update yt-dlp when a newer version is available; show the result on the Dashboard.
- Fetchy self-updates only from About after explicit confirmation, using the latest
  release installer and requiring a restart.
- The guided installer may install missing system packages only after explicit consent.
- Pass `--remote-components ejs:github` only when the detected yt-dlp supports it.
- Allow custom executable paths.
- Report detected versions.

## 8. Architecture

Implemented package layout in the 1.2.0 line (including the FFmpeg tools; see
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for responsibilities and flows):

```text
fetchy/
├── pyproject.toml
├── README.md
├── AGENTS.md
├── PROJECT.md
├── ROADMAP.md
├── docs/
│   ├── INDEX.md
│   ├── SPECIFICATION.md
│   ├── ARCHITECTURE.md
│   ├── DATA_MODEL.md
│   ├── DEVELOPMENT.md
│   ├── TESTING.md
│   ├── INSTALLER.md
│   ├── RELEASING.md
│   ├── SECURITY.md
│   ├── DECISIONS.md
│   ├── CONFIGURATION.md
│   ├── TROUBLESHOOTING.md
│   ├── CHANGELOG.md
│   └── RELEASE_NOTES.md
├── src/
│   └── fetchy/
│       ├── __init__.py
│       ├── __main__.py
│       ├── app.py
│       ├── domain/
│       │   ├── models.py
│       │   ├── enums.py
│       │   └── errors.py
│       ├── core/
│       │   ├── urls.py
│       │   ├── url_inspector.py
│       │   ├── options.py
│       │   ├── command_builder.py
│       │   ├── process_runner.py
│       │   ├── process_control.py
│       │   ├── downloader.py
│       │   ├── task_manager.py
│       │   ├── progress_parser.py
│       │   ├── ffmpeg_options.py
│       │   ├── ffmpeg_command_builder.py
│       │   ├── ffmpeg_progress.py
│       │   ├── ffmpeg_probe.py
│       │   ├── ffmpeg_runner.py
│       │   └── ffmpeg_manager.py
│       ├── config/
│       │   ├── manager.py
│       │   └── defaults.py
│       ├── storage/
│       │   ├── database.py
│       │   └── history_repository.py
│       ├── services/
│       │   ├── dependencies.py
│       │   ├── debug_log.py
│       │   ├── redaction.py
│       │   ├── clipboard.py
│       │   ├── i18n.py
│       │   ├── updater.py
│       │   └── platform.py
│       └── ui/
│           ├── screens/
│           ├── widgets/
│           ├── themes.py
│           ├── bindings.py
│           ├── formatting.py
│           └── styles/
├── scripts/
│   ├── fetchy.sh
│   └── build_installer.py
├── release/
└── tests/
    ├── unit/
    └── integration/
```

### Layer responsibilities

- `domain`: typed models, enums, state definitions, and domain errors. No Textual or subprocess imports.
- `core`: URL inspection, option validation, argument building, process execution, task orchestration, progress interpretation.
- `config`: read/write/validate TOML configuration.
- `storage`: SQLite schema, migrations, and repositories.
- `services`: dependency detection, translations, update checks, and platform-specific helpers.
- `ui`: Textual screens, widgets, styling, key bindings, and user-facing presentation.
- `app.py`: composition root that wires services and UI together.

## 9. Domain models

Create typed models for at least:

- `MediaInfo`: original URL, canonical webpage URL if available, title, uploader, duration, thumbnail URL if available, content kind, playlist metadata, available formats with codec, FPS, size, and language details, plus detected audio-language and manual/automatic subtitle tracks.
- `DownloadOptions`: media mode, quality preset, output container/format, destination, metadata/thumbnail/subtitle choices including manual versus automatic subtitles, filename template, existing-file policy, cookie source, exact format ID, audio-language preference, detected JS runtime/EJS choices, and an optional download section for trimming.
- `DownloadTask`: stable ID, URL, title, options snapshot, state, progress values, timestamps, output path, duration, uploader, and safe error summary with original detail.
- `FFmpegOptions`: local operation, input file, output directory/name, target format, compression level, and overwrite choice.
- `FFmpegJob`: stable ID, options snapshot, state, media progress, output path, timestamps, and safe error fields. FFmpeg jobs are in-memory and are not stored in History.
- `DependencyStatus`: executable path, availability, version, and diagnostic detail.
- `AppSettings`: validated user preferences.

Use enums for task state, media mode, content kind, and quality presets. Avoid passing arbitrary dictionaries through the whole application.

## 10. Task lifecycle

Implemented states:

`QUEUED → DOWNLOADING → COMPLETED`

Failure/cancellation paths:

- `DOWNLOADING` may transition to `FAILED` with a recorded safe summary, suggestion, and
  original detail.
- `QUEUED` or `DOWNLOADING` may transition to `CANCELLED`.
- Only `FAILED` and `CANCELLED` tasks may be retried; retry creates a new task with a
  new stable ID and the same request snapshot. The previous attempt remains.
- Only terminal tasks may be removed. Invalid transitions are rejected with a
  user-facing `DownloadError`.

Progress fields are optional. Unknown values remain unknown; never show fake zero
speed or fabricated ETA. In-memory tasks are not restored after restart; SQLite history
is the durable record.

Local ffmpeg jobs use a separate in-memory lifecycle:
`QUEUED → RUNNING → COMPLETED`, with `FAILED` and `CANCELLED` paths. Jobs are not
restored after restart and are not written to history.

## 11. Configuration and filesystem locations

On Linux, follow XDG:

- Config: `$XDG_CONFIG_HOME/fetchy/config.toml`, default `~/.config/fetchy/config.toml`
- Data/database: `$XDG_DATA_HOME/fetchy/history.sqlite3`, default `~/.local/share/fetchy/history.sqlite3`
- Cache: `$XDG_CACHE_HOME/fetchy/`, default `~/.cache/fetchy/`

Use platform-appropriate user directories on other systems if portability is implemented. Do not hardcode `/home/<user>`.

Configuration must be versioned or migrated safely. Preserve unknown keys when feasible or clearly document migration behavior.

## 12. Error handling

Provide distinct user-facing cases for:
- yt-dlp missing or not executable.
- ffmpeg missing when required.
- Invalid URL or unsupported URL.
- Metadata extraction failure.
- Network failure.
- Content unavailable or restricted.
- Disk full / permission denied.
- Download process failure.
- Local ffmpeg operation failure (unsupported container, missing encoder, invalid input).
- Cancellation.
- Invalid settings.

Show concise explanations in the UI. Keep detailed stderr and diagnostic context in a log file, with secrets redacted.

## 13. Quality requirements

- UI stays responsive during all external operations.
- No shell command construction.
- Local ffmpeg operations never modify the source file and refuse to overwrite an
  existing output by default.
- No network access in normal unit tests.
- No secrets in logs or history.
- No silent deletion or overwrite of user media.
- Handle terminal resize and small terminal dimensions gracefully.
- Core behavior remains testable without Textual.
- Startup should fail gracefully if optional dependencies are missing.
