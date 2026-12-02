# Fetchy

Fetchy is a keyboard-first terminal UI for downloading YouTube videos and audio with
[yt-dlp](https://github.com/yt-dlp/yt-dlp). It aims to make everyday downloads
understandable without requiring knowledge of yt-dlp command-line flags.

Fetchy is an interface and task manager around yt-dlp; it does not download media itself.

## Status

Fetchy is at **1.0.3**. It includes the complete MVP plus the post-MVP milestones
**M9–M15**: interface language and themes, filename builder, real format selection,
playlist item selection, richer download/history cards, an active-download bar,
yt-dlp update checking, and a self-contained Linux installer.

See [ROADMAP.md](ROADMAP.md) for the implementation sequence,
[docs/INDEX.md](docs/INDEX.md) for the full documentation map,
[docs/SPECIFICATION.md](docs/SPECIFICATION.md) for the product and technical
specification, [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the implemented
architecture, [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for the settings schema,
and [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md) for release notes.

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/) for development
- `yt-dlp` and `ffmpeg` on `PATH` (or configured in `config.toml`) for downloads.
- For YouTube, `yt-dlp` **2025.11.12 or newer** and a JavaScript runtime:
  **Deno 2.3+** (recommended), Node 22+, QuickJS, or Bun. Fetchy detects the runtime
  and enables yt-dlp's remote EJS challenge scripts when that yt-dlp version supports
  them.

Fetchy detects missing tools and reports them; it does not bundle `yt-dlp`, `ffmpeg`,
or the JavaScript runtime.

## Installation

The release installer is a single shell script with Fetchy embedded inside it. It
supports Arch Linux, Debian/Ubuntu/Linux Mint, Fedora, openSUSE, and Alpine Linux. It
detects the distribution and package manager, checks Python 3.12+, `yt-dlp`,
`ffmpeg`, and a JavaScript runtime, asks before installing missing system packages,
creates an isolated virtual environment under `$XDG_DATA_HOME/fetchy/venv`, installs
Fetchy, and adds a launcher and desktop entry. If no JS runtime is found, it prints the
correct Deno install command for your distribution.

```bash
./release/fetchy-1.0.3.sh                 # interactive menu
./release/fetchy-1.0.3.sh install --yes   # install dependencies without prompting
./release/fetchy-1.0.3.sh update          # update Fetchy to this embedded version
./release/fetchy-1.0.3.sh status          # show installed version and paths
./release/fetchy-1.0.3.sh uninstall       # remove the app, launcher, and desktop entry
./release/fetchy-1.0.3.sh uninstall --purge  # also remove settings, history, cache
```

The launcher is written to `~/.local/bin/fetchy`. The installer adds that directory to
`PATH` for POSIX shells, bash, zsh, and fish, so after opening a new terminal Fetchy
starts from any directory with:

```bash
fetchy
```

Use `--dry-run` with any command to preview changes. Downloaded media files are never
removed by the uninstaller.

For development from a source checkout, the same hub works without an embedded
payload:

```bash
./scripts/fetchy.sh install --source .
```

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
- **Video:** quality options are built from the formats actually reported for this
  source, with one concise option per resolution (for example 1080p60, 720p, 480p).
  Unavailable resolutions such as 4K are not shown. **Best available** and
  **Lowest available** are always offered. Container preference is MP4, MKV, or
  automatic.
- **Audio:** best available without re-encoding, or MP3, M4A, Opus, FLAC, WAV.
- **Audio language:** when the source exposes multiple audio languages, choose a
  preferred track or leave it to yt-dlp.
- **Save to** and **filename template** (flat filenames only; subfolders are not
  allowed in the template). The filename field is prefilled from Settings and can be
  changed for this download.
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

The Settings tab edits the most-used runtime values and saves them atomically:

- **Interface:** language (`auto`, English, Russian) and one of ten themes:
  Fetchy Dark, Fetchy Light, Nord, Dracula, Gruvbox, Solarized Dark,
  Solarized Light, Catppuccin Mocha, Tokyo Night, or Monokai. Theme changes apply
  immediately; language changes after restart. `auto` follows `LANG`/`LC_ALL` and
  falls back to English.
- **Downloads:** destination, maximum concurrent downloads, and existing-file policy
  (`skip` or `overwrite`).
- **Filename builder:** a list of available fields above an editable template input.
  Click a field to append it, then adjust the template manually with a live preview.
- **Video and audio:** default quality, container, and audio format.
- **Metadata:** embed metadata and thumbnail defaults live in `[metadata]` in
  `config.toml`; they prefill the download form. The current Settings screen does not
  edit them. Subtitle languages are entered per download and start at `en`.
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

The About screen shows detected `yt-dlp`, `ffmpeg`, and JavaScript-runtime versions,
executable paths, configuration path, data/cache directories, and the log location. It
also checks for yt-dlp updates and runs a manual update after confirmation. The
Dashboard shows a compact dependency summary. See
[docs/CONFIGURATION.md](docs/CONFIGURATION.md) for the schema and validation rules and
[docs/DATA_MODEL.md](docs/DATA_MODEL.md) for stored data and limits.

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
  yt-dlp could not pass YouTube's JavaScript challenge. Update yt-dlp to
  **2025.11.12+**, install **Deno 2.3+** (recommended), and check the JavaScript
  runtime line on the About screen. For supported yt-dlp versions Fetchy passes
  `--remote-components ejs:github`, so the matching EJS scripts are downloaded into
  yt-dlp's own cache. Fetchy does not bypass these checks.
- **`No module named pip` during installation** (common on Linux Mint/Ubuntu):
  the Python virtual-environment support is incomplete. Install it and rerun the
  installer:
  ```bash
  sudo apt update
  sudo apt install python3-venv python3-pip
  ```
  If `python3 --version` is older than 3.12 (Linux Mint 21 ships 3.10), use Linux
  Mint 22 or install Python 3.12 and make it available as `python3`. The installer
  repairs an existing broken environment automatically; to do it manually, remove
  `~/.local/share/fetchy/venv` and install again.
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

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for the full workflow and
[docs/TESTING.md](docs/TESTING.md) for the test strategy and suite inventory.

## Project layout

```text
src/fetchy/
├── app.py         root app, theme, global bindings, startup wiring
├── domain/        typed models, enums, and domain errors
├── core/          URL validation, process runner, yt-dlp arguments, inspection
├── config/        defaults, validation, TOML load/save
├── services/      dependencies, i18n, updates, clipboard, logging, XDG paths
├── storage/       SQLite schema and history repository
└── ui/
    ├── screens/   application shell and primary screens
    ├── widgets/   reusable widgets
    └── styles/    Textual CSS
scripts/           installer template and release builder
release/           self-contained Fetchy installer
tests/unit/        offline unit tests
tests/integration/ controlled subprocess tests
docs/              product, architecture, data model, development, testing,
                   installer, security, decisions, configuration, and troubleshooting
```

UI, application orchestration, download execution, configuration, and persistence
are kept in separate layers as described in [PROJECT.md](PROJECT.md) and
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
