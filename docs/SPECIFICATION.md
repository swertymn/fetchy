# Fetchy — Product and Technical Specification

**Document status:** Original implementation specification. It is a design target, not
a claim that every item shipped. The implemented state at v1.0.3 is documented in
[`README.md`](../README.md), [`ARCHITECTURE.md`](ARCHITECTURE.md),
[`DATA_MODEL.md`](DATA_MODEL.md), and [`INDEX.md`](INDEX.md).
**Product:** Fetchy
**Platform priority:** Linux
**Interface:** Modern terminal UI
**Engine:** yt-dlp

> Deferred items from this specification include automatic subtitles, subtitle-language
> defaults in Settings, metadata toggles in Settings, playlist range selection, a
> recent-activity panel, an open-destination action on Downloads, and in-app
> authentication. They remain design goals, not current behavior.

## 1. Overview

Fetchy is a terminal application that provides a friendly interface for downloading YouTube videos and audio. It wraps the installed `yt-dlp` executable and presents a small set of understandable choices instead of exposing a large collection of command-line flags.

The initial release should be useful without advanced configuration.

## 2. Primary user stories

1. As a user, I can paste a YouTube URL and inspect its title and basic metadata before downloading.
2. As a user, I can choose video or audio without understanding yt-dlp format expressions.
3. As a user, I can choose a quality preset and destination.
4. As a user, I can see the progress of active downloads.
5. As a user, I can cancel a task and retry a failed one.
6. As a user, I can find previously downloaded items in history.
7. As a user, I can configure sensible defaults once and reuse them.
8. As a user, I can see whether yt-dlp and ffmpeg are installed and which versions are detected.

## 3. Navigation and screens

### 3.1 Application shell

The application shell contains:
- Application identity and version.
- Primary navigation.
- Main content region.
- Context-sensitive footer with key hints.
- Optional compact status area for dependency/task summary.

Navigation must remain usable without a mouse.

### 3.2 Dashboard

Purpose: start a download quickly.

Elements:
- URL input.
- Inspect action.
- Recent tasks.
- Quick access to video/audio workflows.
- Dependency warning if yt-dlp is unavailable; ffmpeg warning when relevant;
  JavaScript-runtime warning for YouTube challenges.

Behavior:
- Empty URL cannot be inspected.
- Enter may trigger inspection when focus is in the URL field, provided the binding is clear.
- On successful inspection, open a media summary / download setup view.
- Do not start a download merely because metadata inspection succeeded.

### 3.3 Media summary and download setup

Show available metadata:
- Title.
- Uploader/channel.
- Duration.
- Content type (video or playlist).
- Thumbnail when available.
- Playlist entries with title, duration, and channel when available.
- Available formats with resolution, container, codec, FPS, size, and audio language
  when reported by the source.

Download setup:
- Mode: Video or Audio.
- Quality list built from the formats actually available for this source, with one
  concise option per resolution and an FPS suffix for high-frame-rate variants.
  Resolutions that are not offered are not shown.
- Container preference and audio format appropriate to the mode.
- Audio-language preference when the source exposes multiple tracks.
- Destination and an editable filename template prefilled from Settings.
- Optional extras.
- Start and cancel/back actions.

Playlist handling:
- A playlist URL must never silently trigger a full playlist download.
- Present an explicit selection list; nothing is selected by default.
- Support search, per-item toggles, select all, clear, and a selected count.
- Queue only selected entries, each as a separate task.
- Playlist range selection is a later enhancement.

### 3.4 Downloads

Each task row/card should show:
- Title or URL fallback.
- Video/audio indicator.
- State.
- Quality or audio format, duration, size, file format, and uploader when known.
- Progress bar when measurable.
- Downloaded/total values when available.
- Speed and ETA when available.
- Destination or a way to inspect it.

Actions:
- Cancel active/queued task.
- Retry failed/cancelled task.
- Open destination after completion.
- View error details for failed tasks. Show a short explanation and the original error
  line; keep full diagnostic detail in logs.

Show the current download in a compact bottom bar on every screen except Downloads,
including title, percentage, speed, and ETA when available.

Do not show pause/resume in the first release unless it has been verified to work reliably with the subprocess and output-file behavior.

### 3.5 History

Show persisted tasks with:
- Title.
- Media mode.
- Quality or audio format, duration, size, format, and uploader when known.
- Completion date.
- Final state.
- Output path.
- Short error explanation and original error line for failures.

Actions:
- Open file or containing directory when supported.
- Retry a task when the URL and options are available.
- Clear history with confirmation.

Clearing history removes database records only. It must never remove media files.

### 3.6 Settings

Group settings into understandable categories.

**General**
- Default output directory.
- Maximum simultaneous downloads.
- Filename template with a visual builder.
- Existing-file policy: skip or explicit overwrite.

**Video**
- Default quality preset.
- Preferred output container.
- Exact format selection for the current download.

**Audio**
- Default audio format.
- Best-audio behavior.
- Audio-language preference for the current download.

**Metadata**
- Embed metadata.
- Embed thumbnail.
- Download subtitles.
- Subtitle language preferences.

**Cookies**
- Cookies file path or browser cookies.
- The two sources are mutually exclusive.
- Validate the file and never store or log cookie contents.

**Tools**
- yt-dlp executable path.
- ffmpeg executable path.
- Detected versions.

**Interface**
- Interface language: automatic, English, or Russian.
- Theme selection.
- Key-binding reference.

Every setting must have a default, validation, and a clear effect on future tasks. A task should retain a snapshot of the options with which it was started. Changes apply
atomically; language changes take effect after restart and theme changes immediately.

### 3.7 About and diagnostics

Display:
- Fetchy version.
- Python version.
- yt-dlp version/path.
- ffmpeg version/path.
- JavaScript runtime name/version/path when available.
- Config, data, cache, and log locations.
- Action to re-check dependencies.
- Latest yt-dlp release check and explicit manual update.
- Update results and errors.

## 4. Download presets

Presets are product-level choices translated to yt-dlp arguments by the core layer.

### 4.1 Video presets

Initial choices:
- Best available.
- 2160p.
- 1440p.
- 1080p.
- 720p.
- 480p.
- Automatic/lower available quality.

The implementation must inspect available formats or use yt-dlp's format selection semantics safely. A preset is a maximum/preferred height, not a promise that the source contains that exact resolution.

Container preference:
- MP4 preferred.
- MKV/automatic alternative.

The application must explain that stream availability and codecs determine the actual output. ffmpeg may be required to merge separate streams or remux.

### 4.2 Audio presets

Initial choices:
- Best available audio.
- MP3.
- M4A.
- Opus.
- FLAC.
- WAV.

Best available audio should avoid unnecessary re-encoding. Conversion formats may require ffmpeg. Explain that converting a lossy source to FLAC or WAV does not restore lost information.

### 4.3 Optional extras

- Embed metadata.
- Embed thumbnail when supported.
- Download subtitles.
- Choose subtitle languages.
- Include automatic subtitles.
- Playlist mode.

Keep optional extras out of the primary flow unless they are frequently used. Defaults should be configurable.

## 5. Download process design

### 5.1 Process invocation

Use `asyncio.create_subprocess_exec` with an argument list. Never use `shell=True` or shell interpolation.

All arguments are assembled by a dedicated command builder from validated typed options. The UI must not know raw yt-dlp flags.

Use an output/progress mechanism that is as machine-readable and stable as possible. Parse progress defensively. Retain stderr for diagnostics, with bounded buffering and secret redaction.

### 5.2 Metadata inspection

Metadata inspection must not download the media. Use a metadata-only yt-dlp invocation and parse structured output (for example, JSON output) into `MediaInfo`.

The parser must tolerate missing fields and unexpected values. Do not assume every item has a thumbnail, duration, uploader, or playlist count.

### 5.3 Progress

Progress values are optional:
- Percentage.
- Downloaded bytes.
- Total bytes.
- Speed.
- ETA.
- Current fragment when applicable.

Display unknown values as unavailable rather than fabricating values. Handle fragment-based downloads and cases where total size is unknown.

### 5.4 Concurrency

Use a task manager with a configurable maximum concurrency. A conservative default is two concurrent downloads. The UI event loop must remain responsive.

### 5.5 Cancellation and shutdown

Cancellation should terminate the relevant process cleanly, then escalate if needed. Clean up child processes where applicable. Record cancellation as a distinct state.

On application shutdown, define and communicate whether active downloads are terminated. For the initial release, prefer predictable termination and persisted task status over detached background processes. Do not leave orphaned subprocesses.

### 5.6 Output collision policy

Never silently overwrite an existing file. Use yt-dlp's safe filename behavior and configure a collision policy that avoids destructive replacement. If the output already exists, report it clearly or let yt-dlp select a safe alternative.

## 6. Data model and persistence

### 6.1 DownloadTask fields

At minimum:
- `id`: stable unique identifier.
- `url`.
- `title`.
- `media_mode`.
- `options_json` or normalized option snapshot.
- `state`.
- `progress_percent` (nullable).
- `downloaded_bytes` (nullable).
- `total_bytes` (nullable).
- `speed_bytes_per_second` (nullable).
- `eta_seconds` (nullable).
- `output_path` (nullable until known).
- `created_at`.
- `started_at`.
- `finished_at`.
- `error_summary` (nullable).

Do not persist secrets or raw authentication data.

### 6.2 SQLite

- Store history and task records in SQLite.
- Include schema versioning/migrations.
- Use transactions for state changes.
- Keep SQL out of UI screens.
- Ensure database operations do not block the UI during meaningful work.

## 7. Configuration

Use TOML and a typed settings model.

Example shape (illustrative, not a mandatory final schema):

```toml
[general]
download_directory = "~/Downloads/Fetchy"
max_concurrent_downloads = 2
filename_template = "%(title)s [%(id)s].%(ext)s"
existing_file_policy = "skip"

[interface]
language = "auto"
theme = "fetchy"

[video]
quality = "best"
container = "mp4"

[audio]
format = "best"

[metadata]
embed_metadata = true
embed_thumbnail = true
download_subtitles = false

[cookies]
file = ""
browser = ""
```

Validate values at load time. Expand `~` safely. Do not assume the example schema is final; document the chosen schema in code/docs.

## 8. Error model

Represent errors in structured form internally, with:
- Category/code.
- Safe user-facing summary.
- Optional actionable suggestion.
- Diagnostic detail for logs.

Never show raw tracebacks as the normal user-facing error. A details view may expose sanitized diagnostic output.

## 9. Security and privacy

- Never invoke a shell for yt-dlp.
- Never log cookies, tokens, credentials, or private headers.
- Read browser cookies only after an explicit user selection; never import them on
  startup or automatically.
- Do not store authentication material in TOML or SQLite; store only a cookie file path
  or browser name when the user chooses one.
- Do not send telemetry.
- Treat URLs and metadata as untrusted input.
- Use safe filesystem APIs and avoid path traversal through user-controlled filename templates.
- Do not delete user media as part of history management.

## 10. Accessibility and usability

- All core workflows available via keyboard.
- Visible focus state.
- Clear labels, not color alone, for task state.
- Support terminal resize.
- Provide useful behavior in narrow terminal windows.
- Avoid requiring mouse interaction.
- Ensure progress and status updates do not cause excessive flicker.

## 11. Test strategy

Unit tests:
- URL validation.
- Metadata parsing.
- Format/argument mapping.
- Settings validation and migration.
- Task state transitions.
- Progress parsing.
- History repository.

Integration tests:
- Controlled subprocess success/failure.
- Cancellation and process cleanup.
- Missing executable behavior.
- Database persistence.

Tests must be offline by default. Network-based smoke tests, if ever added, must be opt-in and clearly separated.

## 12. Definition of done

A feature is complete only when:
- Its behavior matches this specification.
- Relevant tests are added or updated.
- Lint and type checks pass.
- UI loading, empty, success, and failure states are handled where relevant.
- Documentation is updated.
- No unrelated scope has been introduced.
