# AGENTS.md — Fetchy

## Mission

Build Fetchy, a modern, keyboard-first terminal user interface for downloading YouTube videos and audio through `yt-dlp`. Fetchy must make common tasks understandable without requiring users to learn yt-dlp flags.

The product is a focused YouTube downloader, not a general-purpose media suite. Keep the interface calm, clear, and efficient.

## Source of truth

Before making changes:
1. Read `PROJECT.md` for product goals, scope, UX principles, architecture, and technical decisions.
2. Read `docs/INDEX.md` for the documentation map and current limitations.
3. Read `ROADMAP.md` and identify the current milestone.
4. Read `docs/ARCHITECTURE.md` and `docs/DATA_MODEL.md` before changing flows, models, storage, or yt-dlp commands.
5. Read relevant code and tests before editing.
6. If a decision is not specified, choose the simplest option consistent with these documents and record consequential decisions in `PROJECT.md` and `docs/DECISIONS.md`.

Do not silently change product scope, architecture, configuration formats, or user-facing behavior.

## Documentation

- Keep `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md`, and `docs/CONFIGURATION.md` synchronized with behavior.
- Update `docs/TESTING.md` when the test strategy or coverage changes.
- Update `docs/INSTALLER.md` and `docs/RELEASING.md` for distribution changes.
- Record new architectural trade-offs in `docs/DECISIONS.md`.
- Update `docs/CHANGELOG.md` and `docs/RELEASE_NOTES.md` for releases.
- Do not let documentation claim unimplemented behavior; mark deferred items explicitly.

## Working method

- Work in small, reviewable increments.
- Implement one coherent task at a time.
- Before coding, briefly state the intended files and approach.
- After coding, run relevant tests, linters, and type checks that are configured.
- Fix regressions before moving to another task.
- Update `ROADMAP.md` when a task is completed or its status changes.
- Update documentation when behavior, configuration, or architecture changes.
- Do not claim a task is complete if it has not been tested.
- Do not generate the entire application in one pass.

## Architecture rules

- Keep UI, application orchestration, download execution, configuration, persistence, and integrations separated.
- UI screens must not construct yt-dlp command lines directly.
- All download requests must pass through a typed application-level download-options model and a dedicated download service.
- Centralize yt-dlp argument construction in one module. Never scatter raw yt-dlp flags throughout the UI.
- Use `asyncio`-compatible process management. The Textual event loop must never be blocked by a download, metadata probe, filesystem operation, or long-running subprocess.
- Treat each download as a task with a stable ID and explicit lifecycle state.
- Use structured events or messages to communicate progress and state changes from the download layer to the UI.
- Keep persistence behind repositories/services; screens should not issue SQL directly.
- Avoid unnecessary abstractions. Add interfaces only where they create a real seam for testing or future replacement.
- Prefer standard-library functionality unless a dependency provides clear value.

## yt-dlp and subprocess safety

- Invoke yt-dlp as an executable with an argument list, never by building a shell command string.
- Do not use `shell=True`.
- Pass user-provided URLs as individual arguments. Validate that a URL is present and that its scheme is `http` or `https`; do not assume URL validation proves a source is safe.
- Do not interpolate user input into shell commands, file paths, or format expressions.
- Use `--no-playlist` for a single-video request unless the user explicitly selects playlist mode. Playlist behavior must be intentional and visible.
- Do not silently download an entire channel or playlist.
- Keep yt-dlp output parsing resilient. Prefer progress templates or other stable machine-readable output where practical; do not depend on fragile human-readable wording if avoidable.
- Capture stdout and stderr without allowing unbounded memory growth. Preserve useful error details for the user and logs.
- Handle cancellation, timeouts, missing executables, non-zero exit codes, and interrupted processes.
- Never delete or overwrite existing user files without an explicit, understandable policy.
- Do not automatically update ffmpeg, system packages, or system JavaScript runtimes without user consent. At startup Fetchy may check releases and automatically fetch a newer yt-dlp as documented in `PROJECT.md`; Fetchy self-update requires explicit confirmation.

## Product and UX rules

- Keyboard-first navigation is mandatory. Every primary action must have a visible key hint or discoverable binding.
- Use plain language in the UI. Technical details may be available in a secondary details view.
- Sensible defaults should make a successful first download possible with very few decisions.
- Do not expose yt-dlp flags in normal workflows.
- Advanced options must be grouped and clearly separated from common options.
- Show the user what will be downloaded before starting when metadata is available.
- Clearly distinguish video, audio, playlist, queued, active, completed, failed, and cancelled states.
- Progress should be truthful. Do not invent percentages, speeds, or ETAs when the source does not provide them.
- Errors should explain what happened and suggest a practical next step when possible.
- Avoid decorative complexity, excessive panels, and needless animation.
- Keep layouts usable in narrow terminals and handle terminal resize events.

## Python conventions

- Target Python 3.12 or newer.
- Add type hints to public functions and important internal interfaces.
- Use `pathlib.Path` for filesystem paths.
- Use dataclasses or another lightweight typed model for domain data.
- Use `subprocess` APIs safely; prefer `asyncio.create_subprocess_exec` for asynchronous subprocesses.
- Keep functions focused and modules cohesive.
- Avoid global mutable state.
- Do not add dependencies without explaining why they are needed.
- Use `logging` for diagnostics. Never log cookies, authentication tokens, or other secrets.
- Keep user-facing messages separate from diagnostic logs.

## Configuration and data

- Follow XDG Base Directory conventions on Linux.
- Store user configuration in TOML.
- Store history and task metadata in SQLite.
- Create configuration directories/files safely and preserve existing user settings during upgrades.
- Include defaults and validation. Invalid settings should produce a useful message and a safe fallback where possible.
- Never store browser cookies or authentication data in plain-text Fetchy configuration.
- Do not collect telemetry.

## Testing

- Unit-test format/argument construction, URL handling, configuration validation, task-state transitions, and persistence.
- Mock subprocesses in unit tests; normal test runs must not require network access or a real YouTube download.
- Add integration tests for subprocess lifecycle using a small controlled helper process.
- Test missing yt-dlp and ffmpeg, malformed URLs, process failure, cancellation, empty metadata, and interrupted downloads.
- Keep tests deterministic and offline by default.
- Do not use real user accounts, private videos, or real credentials in tests.

## Git and delivery

- Do not rewrite history, force-push, or delete user work.
- Do not overwrite unrelated files.
- Keep changes focused and explain notable trade-offs.
- Add or update tests with behavior changes.
- Do not add generated caches, local databases, downloaded media, virtual environments, or secrets to version control.
