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

## Deferred ideas (do not implement before the first release unless explicitly reprioritized)

- Non-YouTube sources.
- Cookie/authentication management.
- Browser cookie import.
- Channel subscriptions or monitoring.
- Scheduled downloads.
- Playlist range editor.
- Download pause/resume if not reliable through the chosen process model.
- Plugin system.
- GUI frontend.
- Bundled yt-dlp/ffmpeg.
- Themes beyond a small initial selection.
