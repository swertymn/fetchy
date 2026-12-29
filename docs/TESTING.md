# Fetchy — Testing Guide

Fetchy uses `pytest` with `pytest-asyncio` in auto mode. The default suite is offline,
deterministic, and does not require a real YouTube download. The v1.2.0 release
collects **390 tests**; the v1.1.4 release collected 370, the v1.1.3 release collected
364, the v1.1.2 release collected 357, the v1.1.1 release collected 352, the v1.1.0
release collected 344, and the v1.0.3 release commit collected 239.

## 1. Commands

```bash
uv run pytest                          # full suite
uv run pytest -q                       # quieter output
uv run pytest tests/unit -q            # unit tests only
uv run pytest tests/integration -q     # subprocess/installer tests
uv run pytest -x                       # stop on first failure
uv run pytest -k "playlist or history"
uv run pytest tests/unit/test_task_manager.py::test_name -q
```

Before a release, also run:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy
```

CI runs formatting, linting, type checking, and tests on pushes and pull requests;
there is no coverage threshold. The local suite is still the main gate.

## 2. Test layers

| Layer | Location | What it proves |
|---|---|---|
| Unit | `tests/unit/` | Pure logic, validation, serialization, command construction, state transitions |
| Textual smoke | `tests/unit/test_app_smoke.py` | Screens compose, navigate, save settings, render translations, and handle actions |
| Subprocess integration | `tests/integration/` | Async process capture, cancellation, progress streaming, dependency probes |
| Installer integration | `tests/integration/test_installer_scripts.py` | Distro detection, dry-run safety, PATH behavior, release payload integrity |

Textual tests use the built-in pilot:

```python
async with app.run_test(size=(100, 50)) as pilot:
    await pilot.press("1")
    await pilot.pause()
    ...
```

Use `await app.workers.wait_for_complete()` when a screen starts a worker whose result
the assertion depends on.

## 3. Suite inventory

The table describes focus, not a frozen test count. Parametrization changes the
collected count.

| File | Focus |
|---|---|
| `tests/unit/test_urls.py` | Scheme, host, whitespace, port, and userinfo validation |
| `tests/unit/test_options.py` | Download-form validation, cookie rules, templates, destinations |
| `tests/unit/test_time_range.py` | Shared trim-time parsing, open-ended ranges, formatting |
| `tests/unit/test_command_builder.py` | Inspection/download arguments, JS/EJS flags, presets |
| `tests/unit/test_download_command.py` | Full download command variants, trim sections, collision policy |
| `tests/unit/test_ffmpeg_command_builder.py` | Local convert/compress/extract arguments, CRF, overwrite |
| `tests/unit/test_ffmpeg_options.py` | Local input/output validation, operation/format matrix, source protection |
| `tests/unit/test_ffmpeg_progress.py` | ffmpeg `-progress` blocks, timestamps, unavailable values |
| `tests/unit/test_ffmpeg_files.py` | Extension filters, folder scanning, recursive discovery, limits |
| `tests/unit/test_ffmpeg_manager.py` | Local job queue, progress, cancellation, retry, clear, shutdown |
| `tests/unit/test_progress_parser.py` | Tagged progress/path parsing, unavailable values, estimates |
| `tests/unit/test_url_inspector.py` | JSON parsing, missing fields, playlist/format extraction, error mapping |
| `tests/unit/test_task_manager.py` | Queue, concurrency, cancellation, retry, shutdown, persistence callbacks |
| `tests/unit/test_config.py` | Defaults, invalid values, version rejection, atomic save/load |
| `tests/unit/test_dependencies.py` | yt-dlp/ffmpeg/JS probes, version parsing, EJS gating |
| `tests/unit/test_history_repository.py` | Schema, round trips, option versions, deletion, newer-schema rejection |
| `tests/unit/test_history_export.py` | CSV headers, escaping, size and quality columns |
| `tests/unit/test_history_screen.py` | History rendering, search/filter, stats, export, copy, actions |
| `tests/unit/test_app_smoke.py` | App startup, screens, downloads, playlists, settings, translations, errors, file picker, FFmpeg batches, help |
| `tests/unit/test_i18n.py` | Locale detection, fallback, formatting, playlist controls |
| `tests/unit/test_thumbnail_preview.py` | Kitty graphics detection, placeholder rows/chunking, thumbnail fetch/PNG conversion |
| `tests/unit/test_clipboard.py` | Clipboard command selection, read/write, size/timeout/error handling |
| `tests/unit/test_debug_log.py` | Memory/file logging and redaction integration |
| `tests/unit/test_redaction.py` | URL credentials, signed query parameters, auth headers |
| `tests/unit/test_platform.py` | XDG paths and open-with handler |
| `tests/unit/test_updater.py` | Version comparison, release checks, pipx yt-dlp update, Fetchy self-update flow |
| `tests/integration/test_process_runner.py` | Captured output, truncation, timeout, argument validation |
| `tests/integration/test_downloader_processes.py` | Streaming progress, final path, failure output, cancellation |
| `tests/integration/test_ffmpeg_processes.py` | Local ffmpeg progress, output creation, failure mapping, cancellation |
| `tests/integration/test_dependency_processes.py` | Version probes, missing/slow/failing tools, JS runtime selection |
| `tests/integration/test_installer_scripts.py` | Dry-run distro commands, venv repair path, PATH, uninstall, embedded wheel checksum |

## 4. Offline and deterministic rules

- Never call YouTube or GitHub in the default suite.
- Use fake executables or Python snippets instead of real yt-dlp/ffmpeg.
- Use `tmp_path` for configuration, databases, destinations, and fake tools.
- Do not depend on the host's installed tools or versions.
- Do not use real cookies, accounts, private videos, or credentials.
- Avoid fixed sleeps where an awaitable/event can be used. The cancellation tests use
  a short delay only to let the fake process start.
- Keep tests independent; there are no shared global fixtures or `conftest.py`.

### Fake subprocess pattern

Integration tests write a small Python script with a shebang and make it executable:

```python
def _write_executable(path: Path, body: str) -> Path:
    path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    path.chmod(0o755)
    return path


tool = _write_executable(
    tmp_path / "fake-yt-dlp",
    """
import sys
from pathlib import Path
args = sys.argv
output = Path(args[args.index("-o") + 1])
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text("fake media", encoding="utf-8")
print("fetchy-progress:downloading|500|1000|NA|100.5|5")
print(f"fetchy-path:{output}")
""",
)
```

This exercises the real `asyncio` process code, output parsing, and cancellation without
network access.

### Installer tests

Installer tests run `scripts/fetchy.sh` with:

- a temporary `HOME` and XDG directories;
- a fake `PATH` containing symlinks to basic utilities and a fake `python3`;
- a synthetic `--os-release` file;
- `--dry-run` so no package manager or system change runs.

The release-artifact test decodes the base64 wheel appended to
`release/fetchy-<version>.sh`, verifies its SHA-256, opens the wheel metadata, and
checks that the embedded version matches `fetchy.__version__`.

## 5. What the suite does not cover

- Real yt-dlp behavior, YouTube changes, or JavaScript challenge solving.
- Real ffmpeg merging, conversion, compression, or encoding quality on real media.
- Real ffprobe duration parsing on unusual or damaged files.
- A real package-manager install on a clean Arch/Debian/Fedora/openSUSE/Alpine host.
- A real desktop session, clipboard owner, terminal emulator, or file manager.
- Long-running stability beyond the bounded integration helpers.
- Performance or memory profiling.
- Optional dependency combinations such as every theme/locale/terminal size.

Treat these as manual verification areas, especially before a release.

## 6. Adding tests

For a behavior change:

1. Add a failing test that describes the expected behavior.
2. Prefer the smallest layer that can prove it: unit for pure logic, integration for
   subprocess lifetime, Textual smoke for wiring.
3. Add failure paths, not only the happy path.
4. Cover persisted compatibility when changing options or schema.
5. Keep the test offline and independent.
6. Run formatting, lint, mypy, and the full suite.

For a new screen, add at least one `run_test` smoke test that composes it and exercises
the primary action. For a new yt-dlp flag, assert the exact argument list or its
presence/absence under the relevant option. For a new dependency, test missing, broken,
too-old, and available cases.

## 7. Manual release checks

Before tagging:

```bash
sh -n scripts/fetchy.sh
sh -n release/fetchy-<version>.sh
uv run pytest -q
```

Then, with a temporary `HOME`:

1. Install from the release script.
2. Run `status`.
3. Re-run `install` or `update`.
4. Break the venv with `python3 -m venv --without-pip` before an install and verify the
   repair path.
5. Uninstall and verify the launcher/desktop entry are gone.
6. Verify `uninstall --purge` removes config/history/cache but not media.

See [`RELEASING.md`](RELEASING.md) for the complete checklist.
