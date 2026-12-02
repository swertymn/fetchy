# Fetchy — Development Guide

This guide covers the repository workflow, conventions, and the safest way to add
features without breaking the architecture. Product intent is in
[`PROJECT.md`](../PROJECT.md); module responsibilities are in
[`ARCHITECTURE.md`](ARCHITECTURE.md).

## 1. Prerequisites

- Linux (primary target) or another platform with Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- `yt-dlp` and `ffmpeg` on `PATH` or configured in `config.toml`
- For YouTube: `yt-dlp` 2025.11.12+ and Deno 2.3+, Node 22+, QuickJS, or Bun

The test suite does not need network access, a real yt-dlp, or real media.

## 2. Setup

```bash
git clone <repository>
cd fetchy
uv sync
```

`uv sync` creates `.venv`, installs Fetchy in editable mode, and installs the
development tools from `pyproject.toml`.

Run the app:

```bash
uv run fetchy
# or
uv run python -m fetchy
```

The console entry point is `fetchy = "fetchy.app:main"`.

## 3. Verification commands

Run these before considering a change complete:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest
```

Useful variants:

```bash
uv run ruff format .                     # apply formatting
uv run pytest tests/unit/test_task_manager.py -q
uv run pytest -k "playlist or history"   # targeted selection
uv run pytest -x                        # stop on first failure
```

`mypy` is strict and checks both `src` and `tests`. `ruff` uses a 100-column limit,
Python 3.12 target, and the rule sets configured in `pyproject.toml`.

There is currently no CI workflow and no coverage threshold. The local commands are
the gate.

## 4. Repository layout

| Path | Contents |
|---|---|
| `src/fetchy/domain/` | Dataclasses, enums, domain errors |
| `src/fetchy/core/` | Validation, yt-dlp and ffmpeg commands, subprocesses, download and media-job lifecycle |
| `src/fetchy/config/` | Defaults, TOML load/validate/save |
| `src/fetchy/storage/` | SQLite schema and history repository |
| `src/fetchy/services/` | Dependencies, JS runtimes, logs, redaction, i18n, platform, updater |
| `src/fetchy/ui/` | Textual screens, widgets, themes, formatting, styles |
| `tests/unit/` | Offline unit and Textual smoke tests |
| `tests/integration/` | Controlled subprocess and installer tests |
| `scripts/fetchy.sh` | Installer template |
| `scripts/build_installer.py` | Embeds a wheel into a release installer |
| `release/` | Versioned installer and Linux ZIP artifacts |
| `docs/` | Project documentation |

## 5. Coding conventions

- Python 3.12+, full type hints on public functions and important internals.
- `from __future__ import annotations` in Python modules.
- Frozen `slots` dataclasses for domain data; `StrEnum` for closed sets.
- `pathlib.Path` for filesystem paths.
- `logging` for diagnostics; never log cookie contents or tokens.
- UI text goes through `Translator.t()` when it is user-facing.
- Use `asyncio` APIs for I/O. Do not block the event loop.
- Use `asyncio.create_subprocess_exec` with an argument list. Never build a shell
  string and never set `shell=True`.
- Keep yt-dlp flags in `core/command_builder.py` only.
- Keep SQL in `storage/`. Screens call repositories or `FetchyApp` methods.
- Prefer standard-library functionality unless a dependency provides clear value.
- Do not add a dependency without explaining why it is needed.

### Error handling

Expected failures should use a `FetchyError` subclass with:

- a short, safe `summary`;
- an optional actionable `suggestion`;
- optional sanitized `detail` for logs or a shortened UI line.

Do not expose raw tracebacks as normal UI messages. Catch unexpected exceptions at
worker or orchestration boundaries, log the type and message, and show a generic
actionable error.

### Text and markup

Metadata such as titles, uploader names, URLs, and paths is untrusted. Use
`Static(..., markup=False)` or Rich `Text` for such values. Do not interpolate
untrusted strings into Textual/Rich markup.

## 6. Common change recipes

### Add a yt-dlp argument or preset

1. Add the enum/value and validation in `domain/enums.py` or `core/options.py`.
2. Add the argument in `core/command_builder.py`.
3. Cover it in `tests/unit/test_command_builder.py` or
   `tests/unit/test_download_command.py`.
4. Update `docs/DATA_MODEL.md` if the option is stored, and user docs if visible.

Never add a flag directly in a screen or downloader.

### Add a local ffmpeg operation or format

1. Add the enum values in `domain/enums.py`.
2. Update `core/ffmpeg_options.py` validation and the operation/format matrix.
3. Build the exact arguments in `core/ffmpeg_command_builder.py`.
4. Update the FFmpeg screen select options and translations if the UI changes.
5. Cover argument construction, validation, and subprocess behavior in the ffmpeg
   tests.
6. Update `docs/DATA_MODEL.md` and user documentation if the operation is visible.

Do not construct ffmpeg flags in `core/ffmpeg_runner.py` or in a screen.

### Add a setting

1. Add the default and allowed values in `config/defaults.py`.
2. Add the field to `AppSettings` in `domain/models.py` if it is new.
3. Parse and validate it in `config/manager.py`; add a warning message for invalid
   values.
4. Serialize it in `save_settings`.
5. Add it to `SettingsScreen` if it belongs in the UI, or document it as TOML-only.
6. Add tests in `tests/unit/test_config.py` and, when UI behavior changes, the smoke
   tests.
7. Update `docs/CONFIGURATION.md`.

Remember that existing settings files must keep loading. Missing keys use defaults;
unknown keys are ignored. If the schema changes incompatibly, bump `CONFIG_VERSION`
and add a safe migration or rejection path.

### Add a screen or widget

- Create the screen under `ui/screens/` inheriting `FetchyScreen`.
- Implement `compose_contents()` and set `NAV_ID`.
- Register it in `FetchyApp.SCREENS` and `Navigation.NAV_ITEMS` if it is a primary tab.
- Add localized binding descriptions and translation keys.
- Handle empty, loading, success, and error states.
- Add a Textual smoke test with `app.run_test(size=(...))`.
- Check narrow and too-small layouts.

### Add a translation

Use the English phrase as the key:

```python
yield Static(self.t("Some text"))
```

Add the Russian mapping in `services/i18n.py`. Unknown keys fall back to English.
Add an assertion to `tests/unit/test_i18n.py` for important strings, and a UI test when
the text is part of a workflow.

### Add a persisted task field

1. Update the dataclass.
2. Update task creation, progress/finish transitions, and history encoding/decoding.
3. Bump the options JSON version or SQLite schema version.
4. Add a migration for existing databases.
5. Test round trips and old-version decoding.
6. Update `docs/DATA_MODEL.md`.

### Change the installer

1. Edit `scripts/fetchy.sh`, not a generated release file.
2. Run `sh -n scripts/fetchy.sh` and installer tests.
3. Keep `--dry-run` safe: it must not create directories, write files, or run sudo.
4. Test install, update, uninstall, and status with a temporary `HOME`.
5. Rebuild the release installer and update artifacts; see
   [`RELEASING.md`](RELEASING.md).

Never edit `release/fetchy-<version>.sh` directly; it is generated.

## 7. Working with the task lifecycle

When changing queue behavior, preserve these invariants:

- concurrency is bounded and at least 1;
- each attempt has a stable ID;
- retry creates a new task, never mutates the old one;
- cancellation terminates the process group and records `CANCELLED`;
- only terminal tasks reach history;
- remove/delete never touches media;
- shutdown waits for running processes.

Use fake runners in unit tests rather than sleeping in real time. The existing
`tests/unit/test_task_manager.py` shows the pattern.

Local ffmpeg jobs follow the same principles in `FFmpegManager`: one job at a time,
stable IDs, retry creates a new job, cancellation terminates the process group, and jobs
are never persisted. See `tests/unit/test_ffmpeg_manager.py`.

## 8. Working with subprocesses

Use `core/process_runner.run_process` for bounded, captured commands (inspection,
clipboard, dependency probes, updater). Use `core/downloader.download_media` for
streaming downloads that need progress and process-group cancellation. Use
`core/ffmpeg_runner.run_ffmpeg` for local media jobs; never call ffmpeg from a screen or
from `ffmpeg_manager`.

Guidelines:

- pass an argument list, never a shell string;
- set a timeout for metadata and helper commands;
- bound retained stdout/stderr;
- treat non-zero exit codes explicitly;
- sanitize and truncate error output before showing it;
- start downloads in a new session on POSIX so cancellation can reach children.

## 9. Debugging

- Run `uv run fetchy`; use the Debug tab (`6`) for tag-filtered recent logs.
- Full log: `~/.cache/fetchy/fetchy.log` (or `$XDG_CACHE_HOME/fetchy/fetchy.log`).
- Use a temporary config and data root while testing:

```bash
XDG_CONFIG_HOME=/tmp/fetchy-test/config \
XDG_DATA_HOME=/tmp/fetchy-test/data \
XDG_CACHE_HOME=/tmp/fetchy-test/cache \
uv run fetchy
```

- To inspect a real URL without the TUI:

```bash
uv run python - <<'PY'
import asyncio
from fetchy.core.url_inspector import inspect_url

async def main():
    media = await inspect_url("https://www.youtube.com/watch?v=...", "yt-dlp")
    print(media.title, media.content_kind, len(media.formats))

asyncio.run(main())
PY
```

Real network checks are manual, never part of the default test suite.

## 10. Git and release workflow

- Work in small, coherent commits.
- Do not rewrite history, force-push, or delete user work.
- Do not commit caches, databases, downloaded media, virtual environments, or secrets.
- Update tests and docs with behavior changes.
- Update [`docs/CHANGELOG.md`](CHANGELOG.md) and
  [`docs/RELEASE_NOTES.md`](RELEASE_NOTES.md) for releases.
- Follow [`RELEASING.md`](RELEASING.md) when producing artifacts and tags.

## 11. Definition of done

A change is complete when:

- behavior matches the product scope and the architecture invariants;
- tests cover the new behavior and relevant failure paths;
- `ruff format --check`, `ruff check`, `mypy`, and `pytest` pass;
- loading, empty, success, and error states are handled where relevant;
- narrow-terminal behavior is checked for UI changes;
- documentation and configuration examples are updated;
- no unrelated scope or generated files were added.
