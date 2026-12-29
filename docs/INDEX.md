# Fetchy — Documentation Index

This index maps the project documentation and records the current state. Fetchy is a
keyboard-first Textual TUI around the installed `yt-dlp` and `ffmpeg` executables.
The application does not download media itself and does not bundle external tools.

## Current snapshot

- **Version:** 1.2.0
- **Tag:** `v1.2.0`
- **Python:** 3.12 or newer
- **TUI:** Textual 8.2–<9
- **Storage:** TOML configuration and SQLite history
- **Platform priority:** Linux; XDG paths are used by default
- **License:** GPL-3.0-only (`LICENSE`)
- **Tests:** 390 collected tests (370 at v1.1.4, 364 at v1.1.3, 357 at v1.1.2, 352 at v1.1.1, 344 at v1.1.0, 239 at v1.0.3), offline by default
- **Release artifacts:** `release/fetchy-1.2.0.sh` and
  `release/fetchy-1.2.0-linux.zip`

## Source-of-truth order

When documents disagree, use this order:

1. **Code and tests** — the actual behavior.
2. [`PROJECT.md`](../PROJECT.md) — product scope, goals, UX principles, and durable
   technical decisions.
3. [`docs/SPECIFICATION.md`](SPECIFICATION.md) — the original product and technical
   specification. It is a design target, not a claim that every item shipped.
4. [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) — the implemented architecture and
   runtime flows.
5. [`docs/DATA_MODEL.md`](DATA_MODEL.md) — implemented models, serialization,
   database schema, and limits.
6. [`docs/CONFIGURATION.md`](CONFIGURATION.md) — the configuration contract.
7. [`README.md`](../README.md) — user-facing behavior and everyday usage.
8. [`ROADMAP.md`](../ROADMAP.md) and [`docs/UPDATE.md`](UPDATE.md) — milestone history
   and deferred work.
9. [`docs/RELEASE_NOTES.md`](RELEASE_NOTES.md) and
   [`docs/CHANGELOG.md`](CHANGELOG.md) — release history.

## Document map

| Document | Purpose |
|---|---|
| [`README.md`](../README.md) | Install, run, navigate, download, configure, and troubleshoot (English) |
| [`README.ru.md`](../README.ru.md) | Russian translation of the README |
| [`PROJECT.md`](../PROJECT.md) | Product definition, goals, scope, UX rules, technical decisions |
| [`docs/SPECIFICATION.md`](SPECIFICATION.md) | Original screens, workflows, presets, and acceptance criteria |
| [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) | Layers, modules, runtime flows, concurrency, state machine, extension points |
| [`docs/DATA_MODEL.md`](DATA_MODEL.md) | Domain models, task/option serialization, SQLite schema, limits |
| [`docs/DEVELOPMENT.md`](DEVELOPMENT.md) | Setup, commands, conventions, recipes for common changes |
| [`docs/TESTING.md`](TESTING.md) | Test strategy, suite inventory, fakes, offline rules, gaps |
| [`docs/INSTALLER.md`](INSTALLER.md) | Installer modes, dependency detection, venv repair, payload, uninstall |
| [`docs/RELEASING.md`](RELEASING.md) | Version bump, artifact build, verification, commit and tag checklist |
| [`docs/SECURITY.md`](SECURITY.md) | Subprocess, URL, filesystem, cookie, logging, and privacy boundaries |
| [`docs/DECISIONS.md`](DECISIONS.md) | Architecture decision records and trade-offs |
| [`docs/CONFIGURATION.md`](CONFIGURATION.md) | TOML schema, validation, paths, filename tokens |
| [`docs/TROUBLESHOOTING.md`](TROUBLESHOOTING.md) | User-facing recovery steps for common failures |
| [`docs/RELEASE_NOTES.md`](RELEASE_NOTES.md) | What changed in the current release |
| [`docs/CHANGELOG.md`](CHANGELOG.md) | Version-by-version history |
| [`ROADMAP.md`](../ROADMAP.md) | M0–M21 implementation record and deferred ideas |
| [`docs/UPDATE.md`](UPDATE.md) | Post-MVP roadmap in Russian |
| [`AGENTS.md`](../AGENTS.md) | Working rules for coding agents |

## Quick commands

```bash
uv sync                              # create the development environment
uv run fetchy                        # run from the checkout
uv run pytest                        # offline test suite
uv run ruff format --check .         # formatting
uv run ruff check .                  # lint
uv run mypy                          # strict type checking
./scripts/fetchy.sh install --source .   # install the checkout locally
uv run python scripts/build_installer.py # rebuild the release installer
```

## Current limitations

These are intentional limits of 1.2.0, not accidental omissions:

- The product is focused on YouTube, although URL validation accepts any HTTP(S) URL
  and `yt-dlp` decides whether it is supported.
- Playlist range selection is not implemented. Individual entries can be selected.
- There is no pause/resume. Cancel and retry are the supported lifecycle actions.
- Authentication is not implemented inside Fetchy. Optional cookies can be handed to
  `yt-dlp`, but Fetchy never manages accounts.
- The download form lists available manual and auto-generated subtitle tracks reported
  by inspection and disables the menu when none are reported. Playlist inspection is
  flat, so playlist downloads use the Settings subtitle default instead of per-item
  track lists.
- The audio-language menu appears when the inspected source reports language metadata;
  playlists and sources without language metadata hide it and use yt-dlp's default.
- Metadata, thumbnail, subtitle, and subtitle-language defaults are edited on the
  Settings screen and stored in `[metadata]` TOML.
- Video/audio codec selection is not exposed. Fetchy chooses sensible streams and
  shows resolutions, FPS, container, and audio language.
- The FFmpeg tab supports container remuxing and re-encoding
  (MP4/MKV/MOV/WebM/AVI/MPEG-TS), H.264 or VP9 compression (MP4/MKV/MOV/WebM), audio
  conversion (MP3/M4A/AAC/OGG/Opus/FLAC/WAV), local trim ranges, resolution scaling, and
  audio quality presets. It has no filters, subtitle editing, or codec workbench, runs
  one job at a time, and keeps jobs in memory for the session. A file picker supports
  extension filters, multi-selection, and recursive folder scanning. Subtitle tracks and
  attachments are not carried into converted/compressed output.
- Trimming in copy mode cuts near keyframes; re-encoding gives a more precise cut. It is
  not a frame-accurate editor.
- Settings changes do not update every already-rendered label immediately. Theme
  changes apply immediately; language changes are practical after a restart.
- The installer has dry-run and release-payload tests, but clean-system installation
  on every distribution still needs manual verification.
- CI runs formatting, linting, type checking, and tests on pushes and pull requests;
  there is no coverage threshold in the repository.
- Only `yt-dlp` is updated automatically at startup; `ffmpeg`, system packages, and
  system JavaScript runtimes are managed by the user's package manager.
- Thumbnail image previews use Kitty graphics Unicode placeholders, detected for Kitty
  and Ghostty; other terminals show the thumbnail URL text unless
  `FETCHY_KITTY_IMAGE=1` is set. Non-PNG thumbnails require ffmpeg for conversion.

## Documentation maintenance

When behavior, configuration, storage, commands, or releases change:

1. Update the implementation and tests.
2. Update the affected document above.
3. Update [`docs/DATA_MODEL.md`](DATA_MODEL.md) for schema or serialization changes.
4. Update [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) for flow or module changes.
5. Update [`docs/CHANGELOG.md`](CHANGELOG.md) and
   [`docs/RELEASE_NOTES.md`](RELEASE_NOTES.md) for releases.
6. Keep examples runnable and paths relative to the repository root.
