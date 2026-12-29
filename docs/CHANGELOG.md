# Fetchy — Changelog

All notable changes are recorded here. Version dates are the commit dates of the
release tags. Detailed upgrade notes are in [`RELEASE_NOTES.md`](RELEASE_NOTES.md).

## 1.2.0 — 2026-12-29

### Added

- Inline thumbnail image previews in the media details view for terminals supporting
  Kitty graphics Unicode placeholders (Kitty and Ghostty; `FETCHY_KITTY_IMAGE` can
  force or disable the feature).
- Background thumbnail fetching with a 10-second timeout and 8 MB size limit; PNG
  images are passed through and JPEG/WebP thumbnails are converted to 480px PNG via
  ffmpeg when available.
- Kitty graphics protocol helpers with chunked virtual placements and Unicode
  placeholder cells that follow Textual scrolling, resizing, and redraws; images are
  deleted when replaced or unmounted.
- Non-supporting terminals, missing ffmpeg for non-PNG thumbnails, download failures,
  headless runs, and `NO_COLOR` fall back to the existing thumbnail URL text.
- Offline tests for terminal detection, Kitty protocol encoding, thumbnail fetch and
  conversion, and widget behavior.

### Verification

- 390 tests passing at the release commit.
- `ruff format --check`, `ruff check`, and strict `mypy` pass.
- Release artifacts rebuilt: `fetchy-1.2.0.sh`, `fetchy-1.2.0-linux.zip`.

## 1.1.4 — 2026-12-22

### Fixed

- Configured cookies (browser or cookies file) are now applied to metadata inspection as
  well as downloads, fixing YouTube "Sign in to confirm you're not a bot" failures
  during URL inspection when cookies were set in Settings.
- New downloads, retries from Downloads, and retries from History always use the
  currently configured cookies source instead of an old or empty snapshot.
- The bot-check error suggestion now points to selecting cookies in Settings.

### Verification

- 370 tests passing at the release commit.
- `ruff format --check`, `ruff check`, and strict `mypy` pass.
- Release artifacts rebuilt: `fetchy-1.1.4.sh`, `fetchy-1.1.4-linux.zip`.

## 1.1.3 — 2026-12-16

### Added

- Fetchy checks for new Fetchy and yt-dlp releases in the background at startup and
  shows the result on the Dashboard.
- When a newer yt-dlp is available, Fetchy automatically fetches the update using
  `pipx upgrade yt-dlp` for pipx-managed installations or `yt-dlp --update` otherwise,
  refreshing the dependency report and showing the version change or error on the
  Dashboard.
- **Update Fetchy** on the About screen downloads the latest release installer from
  GitHub after confirmation and runs its update command; a restart notice appears
  afterwards.
- About now checks both Fetchy and yt-dlp releases, with separate **Update Fetchy** and
  **Update yt-dlp** actions.
- Licensed Fetchy under the GNU General Public License v3.0 only (`GPL-3.0-only`) and
  added the full `LICENSE` text and package metadata.

### Changed

- About displays Fetchy update availability and restarts guidance using the shared
  startup check result instead of fetching only when the button is pressed.
- Release artifacts now include the license in the package wheel metadata and files.
- English and Russian UI strings cover update checks, startup update progress, and
  self-update confirmations.

### Verification

- 364 tests passing at the release commit.
- `ruff format --check`, `ruff check`, and strict `mypy` pass.
- Release artifacts rebuilt: `fetchy-1.1.3.sh`, `fetchy-1.1.3-linux.zip`.

## 1.1.2 — 2026-12-16

### Added

- The installer installs `yt-dlp` through **pipx**, keeping it isolated and easy to
  upgrade.
- The installer automatically installs **Deno** when no supported JavaScript runtime is
  available, trying the distribution package and falling back to the official Deno
  binary in `~/.local/bin`.

### Fixed

- **Update yt-dlp** on the About screen now runs `pipx upgrade yt-dlp` when yt-dlp is
  managed by pipx, instead of failing with yt-dlp's "installed with pip" error.
- Opening a terminal after installation finds pipx-installed `yt-dlp` and the Deno
  fallback binary immediately; the installer also prepends `~/.local/bin` to its
  working `PATH`.
- System package lists no longer install distro `yt-dlp`; existing pipx installations
  are detected and preserved.

### Verification

- 357 tests passing at the release commit.
- `ruff format --check`, `ruff check`, and strict `mypy` pass.
- Release artifacts rebuilt: `fetchy-1.1.2.sh`, `fetchy-1.1.2-linux.zip`.

## 1.1.1 — 2026-12-15

### Added

- Source-driven language menus in the download form: Fetchy reads audio languages and
  manual/automatic subtitle tracks from inspected metadata and presents them as
  selectable lists.
- The audio-language menu is available in both Video and Audio modes and uses
  readable language names from metadata when provided.
- The Subtitles menu lists manual and auto-generated tracks separately, marks
  automatic tracks, and disables itself with a note when the source reports no
  subtitles.
- Automatic subtitle downloads via `--write-auto-subs`, stored as options JSON v6;
  versions 1–5 decode with automatic subtitles disabled.

### Fixed

- Audio-language selection now actually changes the chosen track in both video and
  audio downloads by filtering yt-dlp format selection instead of relying on the
  ineffective language sort field.
- Downloads that cannot reach YouTube's video CDN now stop after bounded network
  retries and show an actionable connection error instead of waiting through yt-dlp's
  long default retry loop.

### Verification

- 352 tests passing at the release commit.
- `ruff format --check`, `ruff check`, and strict `mypy` pass.
- Release artifacts rebuilt: `fetchy-1.1.1.sh`, `fetchy-1.1.1-linux.zip`.

## 1.1.0 — 2026-12-09

### Added

- New **FFmpeg** tab (`7`) with separate sub-tabs for local media files:
  - convert MP4, MKV, MOV, WebM, AVI, or MPEG-TS containers by stream copy or
    compatibility re-encoding;
  - compress video into MP4, MKV, MOV, or WebM at high, balanced, or small-file
    quality, using H.264/AAC, H.264/copied audio, or VP9/Opus as appropriate;
  - convert audio to MP3, M4A, AAC, OGG, Opus, FLAC, or WAV.
- Multi-file batches through a file picker with extension filters, multi-selection,
  recursive folder scanning, and “Add all matching”.
- Download workflow: open completed output, copy path or source URL, and reorder queued
  downloads.
- History workflow: search, state filter, summary statistics, CSV export, and clipboard
  actions.
- Settings: metadata/thumbnail/subtitle defaults, default subtitle languages, and a
  confirmed reset to built-in defaults.
- Keyboard shortcut reference on `?`.
- Local trim start/end for every operation; copy mode cuts near keyframes, re-encoding
  is more precise.
- Resolution scaling for re-encoded video and audio quality presets for the converter.
- Live output preview with the resulting path or batch pattern, container, codecs,
  CRF/qscale, resolution, audio quality, trim range, source size, and collision state
  before starting jobs.
- Final output size is shown in the job details after completion.
- Local ffmpeg job queue with progress, cancellation, retry, and clear-finished actions.
- Output collision protection and a source file that is never modified.
- Optional ffprobe duration detection for accurate percentage display.
- Optional download-time trimming with start/end times, passed to yt-dlp as
  `--download-sections`.
- History options JSON version 5 with the trim section; versions 1–4 decode with no
  trim.

### Fixed

- Audio mode no longer stretches the audio-language selector to the full viewport,
  which pushed the **Start download** button out of reach.

### Changed

- Local ffmpeg argument construction is centralized in `core/ffmpeg_command_builder.py`.
- Process-group termination is shared between yt-dlp and ffmpeg runners.
- The quit path cancels and waits for local ffmpeg jobs as well as downloads.

### Documentation

- Added a complete project documentation set: index, architecture, data model,
  development guide, testing guide, installer guide, release process, security
  boundaries, decision records, changelog, and implementation-accurate limitations.
- Corrected older documents that described metadata/subtitle settings, codec selection,
  and clean-system verification as implemented when they are not.
- Updated architecture, data model, configuration, testing, roadmap, security, and
  troubleshooting docs for the FFmpeg tools and download trimming.

### Verification

- 344 tests passing at the release commit.
- `ruff format --check`, `ruff check`, and strict `mypy` pass.
- Release artifacts rebuilt: `fetchy-1.1.0.sh`, `fetchy-1.1.0-linux.zip`.

## 1.0.3 — 2026-11-29

### Fixed

- Installer detects missing `ensurepip`/`pip` support on Debian, Ubuntu, and Linux Mint.
- Debian-family installer installs the versioned `python3.X-venv` package and falls
  back to `python3-venv` when necessary.
- Install/update recreates a Fetchy virtual environment that has no `pip`, then retries
  `ensurepip` before failing with guidance.
- Clearer Python-version error message.

### Documentation

- Updated installation and troubleshooting guidance for `No module named pip` and
  Mint 21/Python 3.10.

### Verification

- 239 tests passing at the release commit.
- Release artifacts rebuilt: `fetchy-1.0.3.sh`, `fetchy-1.0.3-linux.zip`.

## 1.0.2 — 2026-11-28

### Fixed

- Russian translations in the playlist selector: search placeholder, Select all, Clear
  selection, Download selected, selected count, and validation messages.
- Added an in-app UI test for the translated playlist controls.

### Verification

- 238 tests passing at the release commit.
- Release artifacts rebuilt: `fetchy-1.0.2.sh`, `fetchy-1.0.2-linux.zip`.

## 1.0.1 — 2026-11-28

### Added

- Optional JavaScript-runtime detection for Deno, Node, QuickJS, and Bun.
- Minimum runtime checks: Deno 2.3+, Node 22+.
- `--remote-components ejs:github` for yt-dlp 2025.11.12+ when a supported runtime is
  available.
- `--js-runtimes <name>` for non-Deno runtimes.
- JS runtime name/version on Dashboard and About.
- JS/EJS choices persisted in the task option snapshot and history (options JSON v4).
- Installer warning with distribution-specific Deno guidance.

### Changed

- Fetchy still starts without a JS runtime and reports a diagnostic instead.
- Retry and History retry re-prepare JS/EJS options.
- n-challenge error guidance mentions Deno 2.3+ and automatic EJS.

### Documentation

- README, troubleshooting, release notes, and project/specification updates for JS/EJS.

### Verification

- 236 tests passing at the release commit.
- Release artifacts rebuilt: `fetchy-1.0.1.sh`, `fetchy-1.0.1-linux.zip`.

## 1.0.0 — 2026-11-26

### Added

- Post-MVP milestones M9–M15:
  - ten themes and English/Russian interface localization;
  - filename builder with field tokens and live preview;
  - quality choices built from the source's real formats, including FPS suffixes;
  - audio-language preference when tracks are reported;
  - searchable playlist selection with explicit per-entry tasks;
  - richer Download/History details and an active-download bar;
  - yt-dlp update check and confirmed manual update;
  - single-file Linux installer with install/update/uninstall/status hub.
- Installer support for Arch, Debian/Ubuntu/Mint, Fedora, openSUSE, and Alpine.
- PATH setup for POSIX shells, bash, zsh, and fish.
- Desktop entry and `~/.local/bin/fetchy` launcher.
- Self-contained release archive with the wheel embedded and checksummed.
- Dry-run installer mode and installer tests.

### Changed

- Quality and filename controls simplified after initial post-MVP implementation.
- Russian footer hotkeys localized; reversed button text on focus removed.
- History schema version 2 with richer card fields.

### Verification

- Release candidate history: 0.1.0rc1 (2026-11-25) preceded 1.0.0.

## 0.1.0rc1 — 2026-11-25

### Added

- M0–M8: repository scaffold, Textual shell and navigation, configuration and
  dependency diagnostics, URL inspection, download options, task manager, SQLite
  history, UX/resilience work, and release-candidate packaging.
- Cancel/retry lifecycle and “Cancel all” action.
- Explicit playlist downloads, log redaction, and failure handling polish.

## Pre-release milestones

The repository history records the implementation sequence:

| Milestone | Scope |
|---|---|
| M0 | Project scaffold, pyproject, minimal Textual app |
| M1 | UI shell and navigation |
| M2 | Configuration and dependency diagnostics |
| M3 | URL inspection |
| M4 | Download options and first successful download |
| M5 | Task manager and bounded queue |
| M6 | SQLite history |
| M7 | UX refinement and resilience |
| M8 | Release candidate 0.1.0rc1 |
| M9 | Settings and personalization |
| M10 | Filename builder |
| M11 | Format selector |
| M12 | Playlist manager |
| M13 | Download and history improvements |
| M14 | yt-dlp maintenance |
| M15 | Distribution and installation |

See [`ROADMAP.md`](../ROADMAP.md) for the detailed milestone acceptance notes.
