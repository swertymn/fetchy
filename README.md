# Fetchy

Fetchy is a keyboard-first terminal UI for downloading YouTube videos and audio with
[yt-dlp](https://github.com/yt-dlp/yt-dlp). It aims to make everyday downloads
understandable without requiring knowledge of yt-dlp command-line flags.

Fetchy is an interface and task manager around yt-dlp; it does not download media itself.

## Status

Early development. Fetchy is at release candidate **0.1.0rc1**. Milestones **M0–M8**
are complete: the application shell, configuration and diagnostics, URL inspection,
download presets and queueing, SQLite history, explicit playlist downloads, and release
packaging.

See [ROADMAP.md](ROADMAP.md) for the implementation sequence,
[docs/SPECIFICATION.md](docs/SPECIFICATION.md) for the product and technical
specification, [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for the settings schema,
and [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md) for release notes.

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/) for development
- `yt-dlp` and `ffmpeg` on `PATH` (or configured in `config.toml`) for downloads.
  Fetchy detects them and reports missing tools; it does not bundle them.

## Setup

Install Fetchy as a tool (recommended for normal use):

```bash
uv tool install .
fetchy
```

For development, create the project environment:

```bash
uv sync
```

This installs Fetchy in editable mode with development tools.

## Running

```bash
uv run fetchy
# or
uv run python -m fetchy
```

When installed with `uv tool install .`, run `fetchy` directly.

Press `F10` to quit.

### Navigation

| Key | Action |
|---|---|
| `1`–`6` | Open Dashboard, Downloads, History, Settings, About, or Debug |
| `c` / `r` | Cancel or retry the selected task on Downloads |
| `d` | Remove the selected finished task (files are kept) |
| `a` | Cancel all active and queued downloads (with confirmation) |
| `o` / `r` / `x` | Open, retry, or clear the selected History record |
| `Tab` / `Shift+Tab` | Move focus between the navigation bar and content |
| `←` / `→` | Move between sections when the navigation bar is focused |
| `F10` | Quit |
| `0`, `q`, `Ctrl+Q`, `Ctrl+C` | Quit (fallbacks) |

`F10` and `0` are layout-independent, so they also work with a non-Latin keyboard
layout. Some terminals and IDE terminals reserve `Ctrl` shortcuts such as `Ctrl+Q`
or `Ctrl+P`; Fetchy does not rely on them for its primary actions.

The interface adapts to narrow terminals and shows a message when the terminal is
smaller than 50 x 12.

## Inspecting a link

1. Press `Tab` to move focus from the navigation bar to the URL field, paste a
   YouTube link, and press `Enter` (or activate **Inspect**).
2. **Paste** fills the field from the system clipboard and immediately starts
   inspection when `wl-paste`, `xclip`, or `xsel` is available. Otherwise use the
   terminal's own paste shortcut, usually `Ctrl+Shift+V`.
3. Fetchy reads metadata only — it does not download media — and shows a details view
   with title, uploader, duration, upload date, type, link, and thumbnail URL when
   available.
4. Press `Esc` or **Back** to return to the URL form.

The inspected result stays open in the Dashboard tab when you switch to another
section and come back. Playlist URLs are detected and shown with their entry count.
Downloading every playlist item requires an explicit confirmation and queues each
item as a separate task. For a single video, inspect its direct video link instead.

## Downloading

After inspection, the Dashboard shows a download setup form:

- **Mode:** Video or Audio.
- **Video:** quality preset (best, 2160p, 1440p, 1080p, 720p, 480p, lowest) and
  container preference (MP4, MKV, automatic). A preset is a maximum/preferred
  resolution, not a guarantee that the source provides it.
- **Audio:** best available without re-encoding, or MP3, M4A, Opus, FLAC, WAV.
- **Save to** and **filename template** (flat filenames only; subfolders are not
  allowed in the template).
- **Extras:** embed metadata, embed thumbnail, subtitles with language codes.
- **Playlist URLs:** tick the explicit confirmation to queue every playlist entry as a
  separate task. Fetchy never starts a whole playlist automatically.

Press **Start download** and Fetchy switches to Downloads. Progress, speed, ETA,
and the final path are shown only when yt-dlp provides them. Existing files are not
overwritten.

Downloads are queued. The concurrency limit comes from
`general.max_concurrent_downloads` in the configuration (default 2, range 1–8).
The Downloads screen shows queued, active, and finished tasks:

- select a task with the arrow keys and read its details below the table;
- **Cancel** (`c`) removes a queued task or terminates an active download;
- **Retry** (`r`) starts a failed or cancelled task again as a new attempt;
- **Cancel all** (`a`) stops every active and queued download after confirmation;
  partial files are kept.
- **Delete** (`d`) removes a completed, failed, or cancelled task from the list
  and from History. It never deletes downloaded or partial media files.

Quitting Fetchy cancels active and queued downloads; there are no detached
background processes. History persistence arrives in M6.

`ffmpeg` is checked before starting: options that require merging, conversion, or
metadata/thumbnail embedding fail with a clear message when ffmpeg is unavailable.

## Configuration and diagnostics

Fetchy reads an optional TOML file at `$XDG_CONFIG_HOME/fetchy/config.toml`
(usually `~/.config/fetchy/config.toml`). When it is missing, built-in defaults are
used. Invalid values fall back safely and are reported in the app.

The About screen shows detected `yt-dlp` and `ffmpeg` versions, executable paths,
configuration path, data/cache directories, and the log location. The Dashboard shows
a compact dependency summary. See [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for
the schema and validation rules.

## History

Completed, failed, and cancelled downloads are saved to the local SQLite database at
`$XDG_DATA_HOME/fetchy/history.sqlite3` (usually `~/.local/share/fetchy/history.sqlite3`).
History survives restarts.

On the History screen:

- select a record with the arrow keys to see its mode, date, state, output path, and
  error details;
- **Open** (`o`) opens the output file, or its containing folder when the file is gone;
- **Retry** (`r`) queues failed or cancelled records again using the saved options;
- **Clear history** (`x`) asks for confirmation. It removes database records only and
  never deletes downloaded or partial media files.

History entries are schema-versioned. Deleting a task from Downloads also removes its
History entry, but not any media files.

## Debug logs

The **Debug** tab (`6`) shows recent logs from Fetchy, `yt-dlp`, and `ffmpeg`, with
live updates while a download is running. Entries are tagged by source (`yt-dlp`,
`ffmpeg`, or `fetchy`); warnings and errors are highlighted.

The full log is written to `$XDG_CACHE_HOME/fetchy/fetchy.log` (usually
`~/.cache/fetchy/fetchy.log`) and rotated automatically. It contains commands,
versions, progress-related process output, and stderr from failed yt-dlp/ffmpeg runs.
Logs stay on this machine. Fetchy does not use cookies or authentication data.

## Troubleshooting

- **`YouTube rejected the download request` / `n challenge solving failed`**:
  yt-dlp could not pass YouTube's JavaScript challenge. Update yt-dlp and make sure
  its supported JavaScript runtime is working. Fetchy does not bypass these checks
  and does not update external tools automatically.
- **`Thumbnail embedding is not supported for this output format`**: disable
  **Embed thumbnail** or choose MP3/M4A/FLAC for audio or MP4/MKV for video.
- **`Metadata embedding requires the mutagen module`**: install `mutagen` for the
  Python environment that provides yt-dlp, or disable **Embed metadata**.
- Detailed process output is available in the **Debug** tab and in
  `~/.cache/fetchy/fetchy.log`. Credentials and signed-URL values are redacted.

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for more cases, including
playlists, clipboard tools, disk errors, history, and terminal key handling.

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
├── app.py         root app, theme, global bindings, startup wiring
├── domain/        typed models, enums, and domain errors
├── core/          URL validation, process runner, yt-dlp arguments, inspection
├── config/        defaults, validation, TOML load/save
├── services/      XDG paths, dependency detection, clipboard, debug logging
├── storage/       SQLite schema and history repository
└── ui/
    ├── screens/   application shell and primary screens
    ├── widgets/   reusable widgets
    └── styles/    Textual CSS
tests/unit/        offline unit tests
tests/integration/ controlled subprocess tests
docs/              product, technical, configuration, and troubleshooting documentation
```

UI, application orchestration, download execution, configuration, and persistence
are kept in separate layers as described in [PROJECT.md](PROJECT.md).
