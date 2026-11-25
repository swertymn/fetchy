# Fetchy

Fetchy is a keyboard-first terminal UI for downloading YouTube videos and audio with
[yt-dlp](https://github.com/yt-dlp/yt-dlp). It aims to make everyday downloads
understandable without requiring knowledge of yt-dlp command-line flags.

Fetchy is an interface and task manager around yt-dlp; it does not download media itself.

## Status

Fetchy is at release candidate **0.1.0rc1** with the post-MVP milestones **M9–M15**
implemented: interface language and themes, filename builder, real format selection,
playlist item selection, richer download/history cards, an active-download bar,
yt-dlp update checking, and Linux installer/uninstaller scripts.

See [ROADMAP.md](ROADMAP.md) for the implementation sequence,
[docs/SPECIFICATION.md](docs/SPECIFICATION.md) for the product and technical
specification, [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for the settings schema,
and [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md) for release notes.

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/) for development
- `yt-dlp` and `ffmpeg` on `PATH` (or configured in `config.toml`) for downloads.
  Fetchy detects them and reports missing tools; it does not bundle them.

## Installation

The guided installer supports Arch Linux, Debian/Ubuntu/Linux Mint, Fedora,
openSUSE, and Alpine Linux. It detects the distribution and package manager, checks
Python 3.12+, `yt-dlp`, and `ffmpeg`, asks before installing missing system packages,
creates an isolated virtual environment under
`$XDG_DATA_HOME/fetchy/venv`, installs Fetchy, and adds a launcher and desktop entry.

From a source checkout:

```bash
./scripts/install.sh            # interactive
./scripts/install.sh --dry-run  # show every action without changing the system
./scripts/install.sh --yes      # install missing system packages without prompting
```

The launcher is written to `~/.local/bin/fetchy`; make sure that directory is on
`PATH`. Configuration stays in `~/.config/fetchy`, and history stays in
`~/.local/share/fetchy`.

To remove Fetchy:

```bash
./scripts/uninstall.sh          # remove the app, launcher, and desktop entry
./scripts/uninstall.sh --purge  # also remove configuration, history, and cache
```

Downloaded media files are never removed by the uninstaller.

## Setup for development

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
section and come back. Playlist URLs are detected and shown with their entry list.
For a single video, inspect its direct video link instead.

## Playlists

Playlist inspection loads each available entry with its title, duration, and channel.
Nothing is selected initially:

- type in the search field to filter the list;
- toggle individual entries, or use **Select all** / **Clear**;
- the selected count updates as you choose items;
- **Download selected** queues only the chosen entries, each as a separate task with
  the shared download options.

Fetchy never starts a whole playlist automatically. If an entry list cannot be
retrieved, the playlist cannot be queued from the selection view.

## Downloading

After inspection, the Dashboard shows a download setup form:

- **Mode:** Video or Audio.
- **Video:** quality preset (best, 2160p, 1440p, 1080p, 720p, 480p, lowest) and
  container preference (MP4, MKV, automatic). A preset is a maximum/preferred
  resolution, not a guarantee that the source provides it.
- **Specific format:** when yt-dlp reports real formats, choose an exact format from
  the inspected source. The selector shows resolution, container, video codec, FPS,
  and approximate size when available. Leave it on automatic to use the quality
  preset.
- **Audio:** best available without re-encoding, or MP3, M4A, Opus, FLAC, WAV.
- **Audio language:** when the source exposes multiple audio languages, choose a
  preferred track or leave it to yt-dlp.
- **Save to** and **filename template** (flat filenames only; subfolders are not
  allowed in the template).
- **Extras:** embed metadata, embed thumbnail, subtitles with language codes.

Cookies and the existing-file policy come from Settings and apply to new tasks.
Press **Start download** and Fetchy switches to Downloads. Progress, speed, ETA,
and the final path are shown only when yt-dlp provides them.

Downloads are queued. The concurrency limit comes from
`general.max_concurrent_downloads` in the configuration (default 2, range 1–8).
The Downloads screen shows queued, active, and finished tasks:

- each task card shows title, state, quality or audio format, duration, uploader,
  size, format, and the saved path when known;
- select a task with the arrow keys and read its details below the table;
- **Cancel** (`c`) removes a queued task or terminates an active download;
- **Retry** (`r`) starts a failed or cancelled task again as a new attempt;
- **Cancel all** (`a`) stops every active and queued download after confirmation;
  partial files are kept.
- **Delete** (`d`) removes a completed, failed, or cancelled task from the list
  and from History. It never deletes downloaded or partial media files.

While a download is active, a compact bar at the bottom of every other tab shows its
title, percentage, speed, and ETA when available. Errors show a short explanation, the
original error line in parentheses, and a practical next step; full details remain in
the Debug tab and log file.

Quitting Fetchy cancels active and queued downloads; there are no detached
background processes.

`ffmpeg` is checked before starting: options that require merging, conversion, or
metadata/thumbnail embedding fail with a clear message when ffmpeg is unavailable.

## Settings

The Settings tab edits the same values as the TOML file and saves them atomically:

- **Interface:** language (`auto`, English, Russian) and one of ten themes:
  Fetchy Dark, Fetchy Light, Nord, Dracula, Gruvbox, Solarized Dark,
  Solarized Light, Catppuccin Mocha, Tokyo Night, or Monokai. Theme changes apply
  immediately; language changes after restart. `auto` follows `LANG`/`LC_ALL` and
  falls back to English.
- **Downloads:** destination, maximum concurrent downloads, and existing-file policy
  (`skip` or `overwrite`).
- **Filename builder:** add, reorder, and remove fields such as title, uploader, date,
  video ID, quality, and extension, or edit the template manually with a live preview.
- **Video and audio:** default quality, container, and audio format.
- **Metadata:** embed metadata and thumbnail, download subtitles, subtitle languages.
- **Cookies:** a cookies file or browser cookies. The two sources are mutually
  exclusive; a selected file must exist. Cookie contents are never logged or stored
  by Fetchy.
- **Tools:** custom yt-dlp and ffmpeg paths.

Use **Save settings**; invalid values are rejected with a clear message and keep the
previous configuration intact.

## yt-dlp maintenance

The About screen shows the installed yt-dlp version and offers **Check for updates**
against the latest GitHub release. When a newer version is available, **Update yt-dlp**
runs yt-dlp's own update command after confirmation. Fetchy never updates yt-dlp or
ffmpeg automatically, and update errors are shown in the screen and Debug log.

## Configuration and diagnostics

Fetchy reads an optional TOML file at `$XDG_CONFIG_HOME/fetchy/config.toml`
(usually `~/.config/fetchy/config.toml`). When it is missing, built-in defaults are
used. Invalid values fall back safely and are reported in the app.

The About screen shows detected `yt-dlp` and `ffmpeg` versions, executable paths,
configuration path, data/cache directories, and the log location. It also checks for
yt-dlp updates and runs a manual update after confirmation. The Dashboard shows
a compact dependency summary. See [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for
the schema and validation rules.

## History

Completed, failed, and cancelled downloads are saved to the local SQLite database at
`$XDG_DATA_HOME/fetchy/history.sqlite3` (usually `~/.local/share/fetchy/history.sqlite3`).
History survives restarts.

On the History screen:

- each record shows title, state, quality or audio format, duration, uploader, size,
  format, date, output path, and the original error line when failed;
- select a record with the arrow keys to see its details;
- **Open** (`o`) opens the output file, or its containing folder when the file is gone;
- **Retry** (`r`) queues failed or cancelled records again using the saved options;
- **Clear history** (`x`) asks for confirmation. It removes database records only and
  never deletes downloaded or partial media files.

History entries are schema-versioned; databases created by earlier versions are
migrated in place. Deleting a task from Downloads also removes its History entry, but
not any media files.

## Debug logs

The **Debug** tab (`6`) shows recent logs from Fetchy, `yt-dlp`, and `ffmpeg`, with
live updates while a download is running. Entries are tagged by source (`yt-dlp`,
`ffmpeg`, or `fetchy`); warnings and errors are highlighted.

The full log is written to `$XDG_CACHE_HOME/fetchy/fetchy.log` (usually
`~/.cache/fetchy/fetchy.log`) and rotated automatically. It contains commands,
versions, progress-related process output, and stderr from failed yt-dlp/ffmpeg runs.
Cookie file paths and browser names may appear in command arguments, but cookie
contents and authentication tokens are never logged. Logs stay on this machine.
Fetchy does not collect telemetry.

## Troubleshooting

- **`YouTube rejected the download request` / `n challenge solving failed`**:
  yt-dlp could not pass YouTube's JavaScript challenge. Update yt-dlp from the About
  screen (or your package manager) and make sure its supported JavaScript runtime is
  working. Fetchy does not bypass these checks and never updates tools automatically.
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
