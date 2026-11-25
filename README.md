# Fetchy

Fetchy is a keyboard-first terminal UI for downloading YouTube videos and audio with
[yt-dlp](https://github.com/yt-dlp/yt-dlp). It aims to make everyday downloads
understandable without requiring knowledge of yt-dlp command-line flags.

Fetchy is an interface and task manager around yt-dlp; it does not download media itself.

## Status

Early development. **M0 — repository and development foundation** and **M1 — UI
skeleton and navigation** are complete: the application shell, primary screens, and
keyboard navigation exist. The next milestone is M2, configuration and dependency
diagnostics. Download workflows are not implemented yet.

See [ROADMAP.md](ROADMAP.md) for the implementation sequence and
[docs/SPECIFICATION.md](docs/SPECIFICATION.md) for the product and technical specification.

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/) for development
- `yt-dlp` and `ffmpeg` on `PATH` once download features land (not bundled with Fetchy)

## Setup

```bash
uv sync
```

This creates `.venv` and installs Fetchy in editable mode with development tools.

## Running

```bash
uv run fetchy
# or
uv run python -m fetchy
```

Press `Ctrl+Q` to quit.

### Navigation

| Key | Action |
|---|---|
| `1`–`5` | Open Dashboard, Downloads, History, Settings, or About |
| `Tab` / `Shift+Tab` | Move focus between the navigation bar and content |
| `←` / `→` | Move between sections when the navigation bar is focused |
| `F10` | Quit |
| `0`, `q`, `Ctrl+Q`, `Ctrl+C` | Quit (fallbacks) |

`F10` and `0` are layout-independent, so they also work with a non-Latin keyboard
layout. Some terminals and IDE terminals reserve `Ctrl` shortcuts such as `Ctrl+Q`
or `Ctrl+P`; Fetchy does not rely on them for its primary actions.

The interface adapts to narrow terminals and shows a message when the terminal is
smaller than 50 x 12.

## Development commands

```bash
uv run pytest              # tests (offline, no network or real downloads)
uv run ruff check .        # lint
uv run ruff format --check .
uv run mypy                # type check
```

Apply formatting with `uv run ruff format .`.

## Project layout

```text
src/fetchy/
├── app.py         root app, theme, global bindings
└── ui/
    ├── screens/   application shell and primary screens
    ├── widgets/   reusable widgets
    └── styles/    Textual CSS
tests/unit/        offline unit tests
docs/              product and technical specification
```

UI, application orchestration, download execution, configuration, and persistence
are kept in separate layers as described in [PROJECT.md](PROJECT.md).
