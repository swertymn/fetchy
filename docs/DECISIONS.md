# Fetchy — Architecture Decisions

This is a lightweight decision log. It records choices that are expensive to reverse or
that explain visible product behavior. Implementation details live in
[`ARCHITECTURE.md`](ARCHITECTURE.md) and [`DATA_MODEL.md`](DATA_MODEL.md).

## ADR-001 — Python 3.12+ and Textual

**Context:** Fetchy needs a keyboard-first TUI with responsive layouts, themes, and
asynchronous workers.

**Decision:** Implement in Python 3.12+ with Textual 8.2–<9.

**Consequences:**

- Textual provides screens, widgets, CSS, bindings, workers, and test pilots.
- Python 3.12 is a hard requirement; older Mint/Debian releases cannot run Fetchy 1.x.
- The UI is not a web or native desktop app.

## ADR-002 — Invoke yt-dlp as an external process

**Context:** yt-dlp is the download engine. Linking to its Python API would couple
Fetchy to its internals and to a specific installed version.

**Decision:** Run the user's installed `yt-dlp` executable with
`asyncio.create_subprocess_exec`.

**Consequences:**

- Users control their yt-dlp version and update it independently.
- Fetchy must parse machine-readable output and translate errors.
- Missing tools are diagnosed instead of bundled.
- No `shell=True`, no command strings, no fragile human-output parsing where a template
  can be used.

## ADR-003 — One command builder

**Context:** yt-dlp has a large, easy-to-misuse option surface, and UI code should not
know flags.

**Decision:** `core/command_builder.py` is the only module that constructs yt-dlp
arguments. It receives typed options.

**Consequences:**

- Argument behavior is testable offline.
- Adding a flag requires touching one module and its tests.
- UI changes cannot silently alter download semantics.
- `--ignore-config` is always passed so user yt-dlp config cannot change Fetchy behavior.

## ADR-004 — Immutable option snapshots per task

**Context:** Settings can change while tasks are queued, running, or historical.

**Decision:** Each `DownloadTask` stores a frozen `DownloadOptions` snapshot.

**Consequences:**

- A queued task is unaffected by later Settings edits.
- History can retry with the original options.
- Storage must version the options JSON; v5 is current.
- Changing an option requires updating serialization and tests.

## ADR-005 — Retry creates a new task

**Context:** Reusing a failed task ID would overwrite history and make concurrent
attempts ambiguous.

**Decision:** Retry creates a new `DownloadTask` with a new UUID, copying the original
request. Only `FAILED` and `CANCELLED` tasks are retryable.

**Consequences:**

- Every attempt has an unambiguous history record.
- The task list can contain multiple attempts of the same URL.
- The old task remains available for inspection until deleted.

## ADR-006 — Playlists are explicit and per-entry

**Context:** Automatically downloading a channel or playlist is dangerous and
surprising; yt-dlp playlist behavior is easy to trigger accidentally.

**Decision:** A playlist URL shows a searchable, unselected entry list. The user must
select entries and confirm. Each selected entry becomes a separate single-video task
with `--no-playlist`.

**Consequences:**

- No silent whole-playlist download.
- Per-entry progress, cancellation, retry, and history work naturally.
- Range selection, “select all across pages,” and channel workflows are deferred.
- A playlist itself is never a task.

## ADR-007 — SQLite history for terminal tasks only

**Context:** Users need durable history without a database that becomes a second task
queue on restart.

**Decision:** Persist only completed, failed, and cancelled tasks. Active and queued
tasks remain in memory. History uses SQLite with schema/version migrations and a
repository boundary.

**Consequences:**

- Restarting the app does not resume downloads.
- History is a record, not a scheduler.
- Clearing history or deleting a record never deletes media.
- Databases from newer Fetchy versions are rejected, not modified.

## ADR-008 — TOML configuration with safe atomic saves

**Context:** Users need a readable, hand-editable configuration; partial writes can
corrupt it.

**Decision:** Use TOML at `$XDG_CONFIG_HOME/fetchy/config.toml`, validate each value
independently, fall back to defaults with warnings, and save atomically via a temporary
file and replace.

**Consequences:**

- Missing keys use defaults; invalid values do not prevent startup.
- Unknown keys are ignored and are not preserved on save.
- The schema is versioned (`config_version = 1`); newer versions are rejected.
- Metadata defaults are available in TOML even though the current Settings screen does
  not expose every one of them.

## ADR-009 — English-keyed translations

**Context:** The UI must support English and Russian without a heavy i18n framework.

**Decision:** Use English phrases as keys and a Python dictionary for Russian. `auto`
detects `ru*` from the locale and falls back to English.

**Consequences:**

- New text is readable in code but requires discipline to add keys.
- Missing translations fall back to English safely.
- Large text changes touch `services/i18n.py`.
- Non-English layout lengths must be checked in narrow terminals.

## ADR-010 — Bundled themes with predictable focus styling

**Context:** Users requested themes and the default Textual focus behavior reverses
button text, which looked like a selection.

**Decision:** Register ten built-in themes and set
`button-focus-text-style = none` for each.

**Consequences:**

- Theme changes apply immediately.
- No user theme files or plugin system.
- New themes must be added to `THEMES`, config validation, and UI labels.

## ADR-011 — JS runtime is optional; EJS is gated

**Context:** YouTube increasingly requires JavaScript challenge solving. yt-dlp supports
external runtimes and remote EJS components, but not every system has a suitable
runtime and old yt-dlp versions do not understand the flags.

**Decision:**

- Detect Deno, Node, QuickJS, and Bun, with minimum Deno 2.3 and Node 22.
- Treat JS as optional so Fetchy still starts and reports a diagnostic.
- Enable `--remote-components ejs:github` only with a supported runtime and
  yt-dlp 2025.11.12+.
- Add `--js-runtimes` only for non-Deno runtimes.
- Snapshot these choices in `DownloadOptions`.

**Consequences:**

- YouTube support improves automatically when the user installs a runtime and a recent
  yt-dlp.
- Fetchy depends on GitHub access for the remote EJS path.
- The installer warns but does not install a JS runtime.
- Tests must cover version gating and flag placement.

## ADR-012 — Embedded-wheel installer, system packages by consent

**Context:** Distributing a Python TUI to users who may not have a development
environment needs a simple artifact, but silently changing system packages is unsafe.

**Decision:** Ship a single POSIX shell installer with a base64 wheel and checksum. It
detects the distro, installs missing system packages only after consent, creates a
user-local venv, and writes a launcher/desktop entry.

**Consequences:**

- One file installs Fetchy without PyPI access for Fetchy itself; Python dependencies
  still require network access during install.
- The release file embeds the application and must be rebuilt for every version.
- System package installation is explicit and auditable with `--dry-run`.
- The installer is not a replacement for distro packaging.

## ADR-013 — Repair broken pip environments

**Context:** On Debian/Ubuntu/Mint, a venv can be created without `pip` when
`python3-venv`/`ensurepip` is missing. This produced `No module named pip` during
installation.

**Decision:** Detect `ensurepip`, install the versioned `python3.X-venv` package on
Debian-family systems, and have install/update recreate a venv whose `pip` is missing.
Fall back to `ensurepip --upgrade` before failing with guidance.

**Consequences:**

- Existing broken installations can be repaired by re-running the installer.
- The installer may remove and recreate only the Fetchy venv.
- Linux Mint 21 (Python 3.10) still cannot run Fetchy; version 3.12+ remains mandatory.
- The repair path has integration coverage in the installer tests and needs manual
  clean-system verification.

## ADR-014 — Local ffmpeg tools with a separate command builder

**Context:** Users want common local media operations (container conversion, video
compression, audio extraction) and download-time trimming without leaving Fetchy. yt-dlp
already delegates merging and conversion to ffmpeg, but it cannot process arbitrary
local files.

**Decision:**

- Add a dedicated **FFmpeg** screen for local files.
- Invoke the configured ffmpeg executable directly with
  `asyncio.create_subprocess_exec`; all local arguments are built in
  `core/ffmpeg_command_builder.py`.
- Keep local jobs in an in-memory `FFmpegManager`; do not persist them to history.
- Convert containers by stream copy or compatibility re-encoding into MP4, MKV, MOV,
  WebM, AVI, or MPEG-TS.
- Compress video into MP4, MKV, MOV, or WebM using H.264/AAC, H.264/copied audio, or
  VP9/Opus.
- Convert audio with explicit MP3, M4A, AAC, OGG, Opus, FLAC, or WAV encoders and a
  quality preset.
- Accept optional local trim start/end for every operation; use `-ss`/`-t` and document
  keyframe cuts for stream copy.
- Offer resolution scaling for re-encoded video.
- Provide a modal file picker with extension filtering, multi-selection, recursive
  folder scanning, and “Add all matching”; each selected file becomes a separate job.
- Show a live output preview with the derived path or batch pattern, codecs, CRF/qscale,
  source size, and collision state instead of guessing a final size.
- Never write to the source path, use `-n` by default, and add `-y` only when the user
  selects overwrite.
- Use `ffmpeg -progress pipe:1` and optional ffprobe duration; unknown percentage stays
  unknown.
- Implement download trimming through yt-dlp `--download-sections` rather than a second
  ffmpeg pass.

**Consequences:**

- Fetchy now has a narrow transcoding surface; it is not a general editing workbench.
- A second centralized command builder must be maintained alongside the yt-dlp builder.
- FFmpeg jobs disappear on restart and are not searchable in History.
- Local operations need ffmpeg; accurate percentage also needs ffprobe.
- Container conversion can fail on codecs the target container cannot hold; the error
  suggests compression or MKV instead of silently re-encoding.
- Trimming uses yt-dlp's section handling and is not frame-accurate.

## ADR-015 — Clipboard writes and history export stay explicit

**Context:** Users need quick follow-up actions (open, copy path/URL, export history)
without turning Fetchy into a file manager or cloud service.

**Decision:**

- Write to the clipboard only on an explicit action, using `wl-copy`, `xclip`, or `xsel`
  through an argument list. Never read or log clipboard contents for writes.
- Open completed outputs with the platform handler; no built-in file manager.
- Export History to a timestamped CSV under `$XDG_DATA_HOME/fetchy/`. The export is a
  point-in-time copy and never deletes or modifies media or database records.
- Keep a `?` modal with the shortcut reference instead of a new primary tab.

**Consequences:**

- Clipboard tools remain optional; failures show actionable messages.
- CSV files may contain paths and URLs and inherit filesystem permissions.
- The help modal does not change navigation state.
- No history schema change is required for export or clipboard actions.

## ADR-016 — Startup tool updates and confirmed Fetchy self-update

**Context:** Users should not have to remember to update yt-dlp or Fetchy manually, but
updating system tools or replacing the application without consent would be unsafe. The
app is installed from a self-contained release installer, so self-update can reuse that
installer instead of adding a second packaging path.

**Decision:**

- At startup, check GitHub `releases/latest` for Fetchy and yt-dlp in background workers
  and display the result on the Dashboard.
- When a newer yt-dlp is found, update it automatically using `pipx upgrade yt-dlp`
  for pipx-managed executables or `yt-dlp --update` otherwise, then refresh the
  dependency report and show the old/new versions or failure on the Dashboard.
- Fetchy self-update runs only from About after confirmation, downloads the stable
  `fetchy.sh` release installer over HTTPS into a private temporary directory, checks
  the header and size limit, and runs `sh fetchy.sh update --yes` with captured output.
  The user restarts Fetchy after success.
- Never auto-update ffmpeg, system packages, or system JavaScript runtimes.

**Consequences:**

- Each launch makes two small GitHub API requests; failures are non-blocking and shown
  quietly on the Dashboard / Debug log.
- A yt-dlp update at startup may take several seconds on a slow network; the UI stays
  responsive and shows “Updating yt-dlp…” on the Dashboard.
- Self-update relies on GitHub HTTPS and the same installer payload checksum used for
  manual updates; there is no separate code-signing scheme.
- The running process keeps the old Python modules until restart, so About displays a
  restart notice after self-update.

## ADR-017 — Kitty graphics thumbnail previews via Unicode placeholders

**Context:** In terminals with graphics support, showing the inspected video thumbnail
as an image is much more useful than a URL, but the UI is a Textual TUI that redraws
and scrolls cells. Direct Kitty placements would need manual clipping/repositioning on
scroll, resize, screen switches, and partial visibility.

**Decision:**

- Detect Kitty graphics Unicode placeholder support for Kitty and Ghostty (and allow
  `FETCHY_KITTY_IMAGE=1` / `0` overrides); disable when stdout/stderr is not a TTY or
  `NO_COLOR` is set.
- Render the preview as Unicode placeholder cells (`U+10EEEE` with row/column
  diacritics) styled with a truecolor foreground whose 0xRRGGBB value equals the image
  ID. Use palette/truecolor-amiable ID 16 (`#000010`) so both Textual color modes
  resolve to the same Kitty image ID.
- Build the PNG transmission as a chunked virtual placement (`a=T,f=100,t=d,q=2,U=1`)
  and write it through Textual's driver; delete the image on replacement and unmount.
- Fetch the thumbnail URL asynchronously with a 10-second timeout and 8 MB cap; pass PNG
  through directly and convert JPEG/WebP through ffmpeg to a 480px-wide PNG in a private
  temporary directory when ffmpeg is available. Failures stay silent and leave the URL
  text.
- Keep Textual screens and downloads independent of image bytes; no new Python
  dependency is added.

**Consequences:**

- The terminal moves and clips placeholders with normal text scrolling and resizing.
- WezTerm and other terminals that support image display but not Unicode placeholders
  show only the thumbnail URL unless placeholder support is added upstream.
- Preview loading performs one extra HTTP GET for the thumbnail; tests mock it and
  remain offline.
- Non-PNG thumbnails depend on ffmpeg; PNG thumbnails work without it.
