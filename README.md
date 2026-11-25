# Fetchy

Fetchy is a keyboard-first terminal UI for downloading YouTube videos and audio with
[yt-dlp](https://github.com/yt-dlp/yt-dlp). It aims to make everyday downloads
understandable without requiring knowledge of yt-dlp command-line flags.

Fetchy is an interface and task manager around yt-dlp; it does not download media itself.

## Status

Early development. **M0 — repository and development foundation** is complete: the
package skeleton, development tooling, and a minimal Textual app exist. The next
milestone is M1, the UI skeleton and navigation. Download workflows are not implemented
yet.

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
src/fetchy/        application package
tests/unit/        offline unit tests
docs/              product and technical specification
```

UI, application orchestration, download execution, configuration, and persistence
are kept in separate layers as described in [PROJECT.md](PROJECT.md).
