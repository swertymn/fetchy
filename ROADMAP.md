# Fetchy — Roadmap

This roadmap is the implementation sequence. Complete milestones in order unless a dependency requires otherwise. Keep each milestone small enough to review and test.

Status legend: `[ ]` not started · `[~]` in progress · `[x]` complete

## M0 — Repository and development foundation

- [x] Create the Python package using `src/` layout.
- [x] Add `pyproject.toml` with Python version, Textual, pytest, Ruff, and chosen type checker.
- [x] Add console entry point and `python -m fetchy` entry point.
- [x] Configure formatting, linting, type checking, and pytest.
- [x] Add minimal README with setup and development commands.
- [x] Add a basic Textual app that starts and exits cleanly.
- [x] Add smoke test for application startup.

**Exit criteria:** project installs in a virtual environment, quality commands run, and a minimal TUI launches.
**Status:** complete.

## M1 — UI skeleton and navigation

- [x] Establish the visual language: restrained modern layout, spacing, typography hierarchy, semantic colors.
- [x] Implement main shell and navigation.
- [x] Add Dashboard, Downloads, History, Settings, and About/Diagnostics screens as simple placeholders.
- [x] Add global key bindings and visible key hints.
- [x] Handle terminal resize and minimum dimensions.
- [x] Add empty states for screens.

**Exit criteria:** all primary screens are navigable with keyboard; no download logic is required yet.
**Status:** complete.

## M2 — Configuration and dependency diagnostics

- [x] Implement XDG-aware config/data/cache paths.
- [x] Add default settings model and TOML loading/saving.
- [x] Validate settings and handle malformed config gracefully.
- [x] Detect yt-dlp and ffmpeg executables and versions.
- [x] Allow custom executable paths.
- [x] Display dependency status in Diagnostics and relevant UI areas.
- [x] Add a Debug screen for recent yt-dlp and ffmpeg logs.
- [x] Add unit tests for paths, defaults, validation, and dependency detection.

**Exit criteria:** settings survive restart; missing dependencies are clearly reported without crashing.
**Status:** complete.

## M3 — URL inspection

- [x] Implement URL validation for HTTP(S) URLs.
- [x] Build a centralized safe subprocess runner.
- [x] Implement metadata-only yt-dlp invocation.
- [x] Parse metadata into a typed `MediaInfo`.
- [x] Display title, uploader, duration, thumbnail when available, and content kind.
- [x] Detect playlist URLs and require an explicit playlist decision.
- [x] Add loading, empty, and error states.
- [x] Test with mocked subprocess output; keep tests offline.

**Exit criteria:** user can inspect a supported YouTube URL and see useful metadata without downloading media.
**Status:** complete.

## M4 — Download options and first successful download

- [x] Define typed `DownloadOptions` and enums for video/audio presets.
- [x] Implement centralized command/argument builder.
- [x] Add Video and Audio selection flows.
- [x] Add video quality presets and container preference.
- [x] Add audio format presets.
- [x] Add destination selection and filename template handling.
- [x] Add optional metadata, thumbnail, and subtitle choices.
- [x] Execute one download asynchronously.
- [x] Add progress parsing and completion/failure result handling.
- [x] Verify ffmpeg requirement behavior.
- [x] Add unit tests for argument construction and mocked process tests.

**Exit criteria:** one video and one audio download can be started from the UI; the UI remains responsive and reports truthful status.
**Status:** complete. Playlist downloads remain explicitly blocked until a dedicated selection flow is implemented.

## M5 — Task manager and queue

- [x] Introduce stable task IDs and explicit lifecycle states.
- [x] Implement queue and configurable concurrency limit.
- [x] Show queued and active tasks on Downloads screen.
- [x] Implement cancellation.
- [x] Implement retry for failed/cancelled tasks.
- [x] Allow removing finished tasks from the list without deleting files.
- [x] Show progress, speed, and ETA only when available.
- [x] Handle app shutdown with active tasks safely and explain what happens.
- [x] Test state transitions, cancellation, concurrency, and process cleanup.

**Exit criteria:** multiple tasks can be managed predictably without blocking the UI or corrupting task state.
**Status:** complete. Retry creates a new task with a new stable ID, preserving the previous attempt.

## M6 — SQLite history

- [x] Create database schema and schema versioning.
- [x] Implement repository layer.
- [x] Persist task details and terminal states.
- [x] Populate History screen.
- [x] Add open-folder/open-file action where supported.
- [x] Add clear-history action with confirmation; never delete media files.
- [x] Add tests for persistence and migration behavior.
- [x] Retry failed/cancelled records from History.

**Exit criteria:** history survives restart and clearing history never removes downloaded media.
**Status:** complete.

## M7 — UX refinement and resilience

- [x] Refine all loading, empty, success, warning, and error states.
- [x] Add useful diagnostic log location and secret redaction.
- [x] Test malformed URLs, unavailable content, network failures, disk errors, missing tools, and interrupted processes.
- [x] Improve narrow-terminal behavior.
- [x] Review key bindings and focus behavior.
- [x] Ensure playlist actions are explicit and safe.
- [x] Implement an explicit playlist download mode instead of blocking playlist downloads.
- [x] Add user documentation and troubleshooting guide.

**Exit criteria:** common and failure workflows are understandable and robust.
**Status:** complete.

## M8 — First release candidate

- [x] Review README and installation instructions.
- [x] Add version display and release notes.
- [x] Run full offline test suite, lint, and type checks.
- [x] Perform manual smoke test on Linux.
- [x] Verify clean install in a fresh virtual environment.
- [x] Confirm no local database, downloads, secrets, or caches are committed.
- [x] Tag first release candidate.

**Exit criteria:** a new user can install Fetchy, understand dependencies, inspect a YouTube URL, download video/audio, and review history.
**Status:** complete — release candidate `0.1.0rc1`.

## M9 — Settings and personalization

- [x] Add built-in themes and theme selection.
- [x] Add English/Russian interface translations with system-locale detection.
- [x] Save language and theme preferences and apply them on startup.
- [x] Add existing-file policy, cookies file, and browser-cookie settings.
- [x] Build the full in-app Settings screen with validation.
- [x] Validate cookie paths and prevent file/browser sources from being combined.
- [x] Keep cookie contents out of configuration, history, and logs.

**Exit criteria:** users can configure Fetchy without hand-editing TOML.
**Status:** complete. Language changes apply after restart; theme changes apply immediately.

## M10 — Filename builder

- [x] Add a widget for title, uploader, date, ID, resolution, and extension tokens.
- [x] List available fields above an editable template input.
- [x] Append a field token when it is selected.
- [x] Support manual template editing.
- [x] Show a live preview and validate the template.
- [x] Integrate the builder into Settings.

**Exit criteria:** users can construct a filename template without knowing yt-dlp syntax.
**Status:** complete.

## M11 — Format selector

- [x] Parse real formats, codecs, FPS, sizes, and audio languages from yt-dlp metadata.
- [x] Show only formats reported for the inspected source.
- [x] Build concise quality options from available resolutions, with an FPS suffix
  such as `1080p60`; omit resolutions the source does not offer.
- [x] Add audio-language selection from detected tracks; store the chosen language in
  each task snapshot and history.
- [x] Build yt-dlp arguments centrally for selected formats and audio languages.
- [x] Keep best-quality and audio-only paths as simple defaults.

**Exit criteria:** users control quality and audio tracks through the UI.
**Status:** complete.

## M12 — Playlist manager

- [x] Parse playlist entries with title, duration, and channel.
- [x] Add a searchable, multi-select playlist list.
- [x] Add select-all and clear actions with a selected count.
- [x] Start with no entries selected.
- [x] Queue only explicitly selected entries as separate tasks.
- [x] Reject empty or stale selections safely.

**Exit criteria:** users decide exactly which playlist videos to download.
**Status:** complete.

## M13 — Download and history improvements

- [x] Show quality, duration, size, format, uploader, and state on task cards.
- [x] Show the same information in History cards.
- [x] Add a bottom bar with the current task, percentage, speed, and ETA.
- [x] Show the bottom bar on every tab except Downloads.
- [x] Show a short error message plus the original error line.
- [x] Persist error detail and card metadata with a schema migration.

**Exit criteria:** users can follow active downloads from any tab and see richer history.
**Status:** complete. History schema migrated to version 2.

## M14 — yt-dlp maintenance

- [x] Show the installed yt-dlp version.
- [x] Check the latest release on request.
- [x] Report when an update is available.
- [x] Run a manual update only after explicit confirmation.
- [x] Show update results and errors.
- [x] Allow repeated checks and refresh dependency detection after updating.

**Exit criteria:** users can keep yt-dlp current without leaving the app.
**Status:** complete. Updates are never automatic.

## M15 — Distribution and installation

- [x] Add a Linux installer with distro and package-manager detection.
- [x] Support Arch, Debian/Ubuntu/Mint, Fedora, openSUSE, and Alpine.
- [x] Check Python 3.12+, yt-dlp, and ffmpeg.
- [x] Install system packages only with consent; support `--yes` and `--dry-run`.
- [x] Create an isolated virtual environment, launcher, and desktop entry.
- [x] Add an uninstaller with optional purge that never removes media.
- [x] Reject unsupported distributions with guidance.
- [x] Add dry-run tests for every supported family.
- [x] Document installation and removal in the README.

**Exit criteria:** Fetchy can be handed to another user and installed without manual environment setup.
**Status:** complete. Version `1.0.3` ships a single-file installer with the application embedded, an install/update/uninstall/status hub, PATH setup for bash/zsh/fish/POSIX shells, automatic JS-runtime detection and EJS components for YouTube, and dry-run tests. Clean-system installation should still be verified manually on real hosts.

## M16 — FFmpeg tools and download trimming

- [x] Add a dedicated FFmpeg tab with operation sub-tabs and local file controls.
- [x] Convert MP4, MKV, MOV, WebM, AVI, or MPEG-TS containers by stream copy or
  compatibility re-encoding.
- [x] Compress video into MP4, MKV, MOV, or WebM with H.264/AAC, H.264/copied audio,
  or VP9/Opus.
- [x] Convert audio to MP3, M4A, AAC, OGG, Opus, FLAC, or WAV.
- [x] Add a file picker with extension filters, multi-selection, recursive folder
  scanning, and “Add all matching”.
- [x] Queue one job per selected file for batch processing.
- [x] Add optional local trim start/end to every operation.
- [x] Add resolution scaling for re-encoded video and audio quality presets.
- [x] Show a live output preview with path or batch pattern, container, codecs,
  CRF/qscale, resolution, audio quality, trim range, source size, and collision state.
- [x] Show the final output size after completion.
- [x] Refuse output collisions unless overwrite is explicitly selected.
- [x] Never modify the source file.
- [x] Queue, cancel, retry, and clear local ffmpeg jobs with truthful progress.
- [x] Use ffprobe for duration/percentage when available.
- [x] Add optional start/end trimming to downloads via `--download-sections`.
- [x] Store the trim section in the option snapshot and history JSON v5.
- [x] Cover command construction, validation, progress parsing, jobs, subprocess
  cancellation, UI wiring, and history compatibility with tests.

**Exit criteria:** users can trim downloads and run common local convert/compress/extract operations without leaving Fetchy.
**Status:** complete; shipped in v1.1.0.

## M17 — Workflow and library polish

- [x] Open completed outputs from Downloads.
- [x] Copy output paths and source URLs to the clipboard.
- [x] Reorder queued downloads.
- [x] Search and filter History by title, URL, uploader, path, or state.
- [x] Show History summary counts and combined size.
- [x] Export History to CSV.
- [x] Edit metadata, subtitle, and subtitle-language defaults in Settings.
- [x] Reset Settings to built-in defaults with confirmation.
- [x] Add a `?` keyboard shortcut reference.
- [x] Cover the new service and UI paths with offline tests.

**Exit criteria:** common follow-up actions, history lookup, and configuration changes are available without editing files or leaving the keyboard.
**Status:** complete; shipped in v1.1.0.

## M18 — Source language menus

- [x] Parse available audio languages and manual/automatic subtitle tracks from
  yt-dlp metadata.
- [x] Show the audio-language menu in both video and audio modes when tracks are
  reported, using readable language names where provided.
- [x] Replace the free-text subtitle field with a menu of available manual and
  auto-generated tracks, and disable it with a note when subtitles are unavailable.
- [x] Apply the selected audio language through yt-dlp format filters in video and
  audio modes.
- [x] Support `--write-auto-subs` and store the automatic-subtitle choice in options
  JSON v6 while decoding older versions.
- [x] Cover parsing, command construction, validation, history compatibility, and UI
  menus with offline tests.

**Exit criteria:** users can see and choose available audio and subtitle languages
without knowing yt-dlp language codes.
**Status:** complete; shipped in v1.1.1.

## M19 — Tool installation and updates

- [x] Install and update `yt-dlp` through pipx instead of a distro package.
- [x] Update pipx-managed yt-dlp from About with `pipx upgrade yt-dlp`.
- [x] Install Deno automatically when no JavaScript runtime is available, falling back
  to the official Linux binary in `~/.local/bin`.
- [x] Detect existing pipx installations and keep `~/.local/bin` available to the
  installer and shells.
- [x] Cover updater and installer behavior with offline tests.

**Exit criteria:** a fresh supported Linux install gets working yt-dlp and Deno without
manual commands, and yt-dlp updates work for pipx installations.
**Status:** complete; shipped in v1.1.2.

## M20 — In-app self-update and startup tool updates

- [x] Check Fetchy and yt-dlp releases at startup in background workers.
- [x] Automatically fetch a newer yt-dlp at startup (pipx-aware) and show progress,
  result, and errors on the Dashboard.
- [x] Add a confirmed **Update Fetchy** action on About that downloads the latest
  release installer and runs its update command.
- [x] Show Fetchy update availability on the Dashboard and About; show a restart notice
  after a successful self-update.
- [x] Cover updater release checks, self-update flow, startup update status, and UI
  notices with offline tests.

**Exit criteria:** users see update status at startup, yt-dlp updates itself on launch,
and Fetchy can update itself from About with a restart notice.
**Status:** complete; shipped in v1.1.3.

## M21 — Kitty graphics thumbnail previews

- [x] Detect terminals supporting Kitty graphics Unicode placeholders and allow
  `FETCHY_KITTY_IMAGE` override.
- [x] Fetch inspected thumbnails asynchronously with bounded size/time and convert
  non-PNG images through ffmpeg when available.
- [x] Render thumbnails as Kitty virtual placements with Unicode placeholder cells in
  the media details view, replacing/deleting images cleanly.
- [x] Keep non-supporting terminals and failures on the existing thumbnail URL text.
- [x] Cover detection, Kitty protocol encoding, thumbnail fetching/conversion, and UI
  preview behavior with offline tests.

**Exit criteria:** in Kitty/Ghostty, inspected media thumbnails render inline as images;
other terminals keep the text fallback and headless runs perform no network fetch.
**Status:** complete; shipped in v1.2.0.

## Deferred ideas

- Non-YouTube sources.
- Channel subscriptions or monitoring.
- Scheduled downloads.
- Playlist range editor.
- Download pause/resume if not reliable through the chosen process model.
- Plugin system.
- GUI frontend.
- Bundled yt-dlp/ffmpeg.
