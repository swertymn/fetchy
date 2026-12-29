<div align="center">

# Fetchy

**YouTube downloads in your terminal — without memorizing yt-dlp flags.**

[English](README.md) · [Русский](README.ru.md)

[![Release](https://img.shields.io/github/v/release/swertymn/fetchy?style=flat-square&label=release&color=7c5cff)](https://github.com/swertymn/fetchy/releases)
[![CI](https://github.com/swertymn/fetchy/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/swertymn/fetchy/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12%2B-3776ab?style=flat-square)
![Tests](https://img.shields.io/badge/tests-390%20passing-2ea043?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Linux-6e7681?style=flat-square)
[![License](https://img.shields.io/badge/license-GPL--3.0-blue?style=flat-square)](LICENSE)

<img src="docs/assets/dashboard.png" alt="Fetchy media details and download setup with audio-language and subtitle menus" width="860">

</div>

Fetchy is a keyboard-first terminal UI around the installed
[yt-dlp](https://github.com/yt-dlp/yt-dlp) and `ffmpeg` executables. It makes everyday
YouTube downloads understandable: inspect a link, pick a real quality preset, choose
audio language and subtitles from what the video actually has, and follow progress
without typing command-line flags.

Fetchy is an interface and task manager around yt-dlp; it does not download media itself.

## Features

- **Format choices from the source** — quality presets come from the formats yt-dlp
  reports for the video, with concise labels like `1080p60` or `720p`.
- **Terminal thumbnail previews** — in **Kitty** and **Ghostty** (terminals with Kitty
  graphics protocol Unicode placeholders), the inspected video thumbnail is rendered
  as an image in the media details view. Set `FETCHY_KITTY_IMAGE=0` to disable or
  `FETCHY_KITTY_IMAGE=1` to try forcing it on another compatible terminal.
- **Audio and subtitle menus** — detected audio languages, manual subtitles, and
  automatic captions appear as selectable lists with readable names.
- **Playlists** — search, select only the items you want, and queue each as a separate
  task. Fetchy never downloads a whole playlist implicitly.
- **Local FFmpeg tools** — convert containers, compress video, extract audio, trim, and
  process batches with a live output preview and collision protection.
- **Download queue** — concurrency limit, cancel/retry, reorder, truthful progress,
  history search, CSV export, and clipboard actions.
- **Updates** — at startup Fetchy checks available updates, automatically fetches a
  newer `yt-dlp`, and shows the result on the Dashboard. The About screen can update
  yt-dlp and Fetchy itself (self-update downloads the latest release installer).
- **Configuration** — English and Russian interface, ten themes, filename builder,
  cookies, custom tool paths, and XDG-compliant config/history.

## Screenshots

| Audio language menu | Downloads |
|---|---|
| <img src="docs/assets/languages.png" alt="Audio language menu" width="420"> | <img src="docs/assets/downloads.png" alt="Downloads screen" width="420"> |

<img src="docs/assets/ffmpeg.png" alt="FFmpeg tools screen" width="860">

## Install

The release installer is a single self-contained shell script with Fetchy embedded
inside it. It supports **Arch Linux, Debian/Ubuntu/Linux Mint, Fedora, openSUSE, and
Alpine Linux**, detects the distribution and package manager, checks Python 3.12+,
`pipx`, `ffmpeg`, and a JavaScript runtime, and asks before installing missing
dependencies. It installs and upgrades `yt-dlp` through **pipx**, installs **Deno**
automatically when no JavaScript runtime is available (using the distro package or the
official Deno binary in `~/.local/bin`), creates an isolated virtual environment under
`$XDG_DATA_HOME/fetchy/venv`, installs Fetchy, and adds a launcher and desktop entry.

### Quick install (latest release)

```bash
curl -fsSL https://github.com/swertymn/fetchy/releases/latest/download/fetchy.sh -o /tmp/fetchy.sh
sh /tmp/fetchy.sh install --yes
```

`--yes` lets the installer install missing system packages without asking. Without it,
the installer asks first. After installation, open a new terminal and run:

```bash
fetchy
```

The launcher is written to `~/.local/bin/fetchy`, and the installer adds that directory
to `PATH` for POSIX shells, bash, zsh, and fish.

### Update, status, and uninstall

The same release script is the maintenance hub — run it without a command for the
interactive menu, or use a direct command:

```bash
curl -fsSL https://github.com/swertymn/fetchy/releases/latest/download/fetchy.sh -o /tmp/fetchy.sh

sh /tmp/fetchy.sh update --yes       # update Fetchy from this embedded release
sh /tmp/fetchy.sh status             # show installed version, tools, and paths
sh /tmp/fetchy.sh uninstall          # remove app, launcher, and desktop entry
sh /tmp/fetchy.sh uninstall --purge  # also remove config, history, and cache
```

Downloaded media files are never removed by the uninstaller. `--purge` only clears
Fetchy's config, history, and cache.

### From a local release file

If you downloaded the release archive or cloned the repository, run the versioned
script directly:

```bash
./release/fetchy-1.2.0.sh                 # interactive menu
./release/fetchy-1.2.0.sh install --yes   # install dependencies without prompting
./release/fetchy-1.2.0.sh update          # update Fetchy to this embedded version
./release/fetchy-1.2.0.sh status          # show installed version and paths
./release/fetchy-1.2.0.sh uninstall       # remove the app, launcher, and desktop entry
./release/fetchy-1.2.0.sh uninstall --purge  # also remove settings, history, cache
```

Use `--dry-run` with any command to preview changes. For development from a source
checkout, the same hub works without an embedded payload:

```bash
./scripts/fetchy.sh install --source .
```

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/) for development
- `yt-dlp` and `ffmpeg` on `PATH` (or configured in `config.toml`) for downloads
- `ffprobe` (usually installed with ffmpeg) is optional; it enables percentage and
  duration display for local FFmpeg jobs
- For YouTube, `yt-dlp` **2025.11.12 or newer** and a JavaScript runtime:
  **Deno 2.3+** (recommended), Node 22+, QuickJS, or Bun. Fetchy detects the runtime
  and enables yt-dlp's remote EJS challenge scripts when that yt-dlp version supports
  them

Fetchy detects missing tools and reports them; it does not bundle `yt-dlp`, `ffmpeg`,
or the JavaScript runtime.

## Status

Fetchy is at **1.2.0**, with the complete MVP plus milestones **M9–M21**: interface
language and themes, filename builder, real format selection, source-driven audio and
subtitle language menus (including automatic captions), playlist item selection,
richer download/history cards, an active-download bar, automatic startup updates for
yt-dlp, Fetchy self-update, Kitty graphics thumbnail previews, the self-contained Linux
installer, local FFmpeg tools, trimming, and workflow polish. Fetchy is licensed under
**GPL-3.0-only**.

See [ROADMAP.md](ROADMAP.md) for the implementation sequence,
[docs/INDEX.md](docs/INDEX.md) for the full documentation map,
[docs/SPECIFICATION.md](docs/SPECIFICATION.md) for the product and technical
specification, [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the implemented
architecture, [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for the settings schema,
and [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md) for release notes.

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
| `1`–`7` | Open Dashboard, Downloads, History, Settings, About, Debug, or FFmpeg |
| `o` / `y` / `u` | Open output, copy path, or copy URL for the selected download |
| `c` / `r` / `d` | Cancel, retry, or delete the selected task on Downloads |
| `a` | Cancel all active and queued downloads (with confirmation) |
| `Ctrl+↑` / `Ctrl+↓` | Move a queued download up or down |
| `o` / `r` / `x` | Open, retry, or clear the selected History record |
| `y` / `u` / `e` | Copy path, copy URL, or export History to CSV |
| `?` | Show the keyboard shortcut reference |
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
4. In Kitty or Ghostty, Fetchy also loads the thumbnail in the background and renders
   it inline in the media details view. If the terminal does not support Kitty image
   placeholders or loading fails, the thumbnail URL text is shown as usual.
5. Press `Esc` or **Back** to return to the URL form.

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
- **Audio language:** Fetchy reads the audio languages reported by the source and
  shows them in a menu for both Video and Audio modes. Choose **Automatic** or a
  specific language; the menu is hidden when no audio-language tracks are reported.
- **Save to** and **filename template** (flat filenames only; subfolders are not
  allowed in the template). The filename field is prefilled from Settings and can be
  changed for this download.
- **Extras:** embed metadata and embed thumbnail. The **Subtitles** menu lists the
  manual and auto-generated caption tracks reported for the source, with **Off** to
  disable subtitles. It is disabled with a short note when the source reports no
  subtitles; playlists fall back to the Settings default because flat playlist
  inspection does not load per-item tracks.
- **Trim:** optional start and end times (`mm:ss` or `hh:mm:ss`) passed to yt-dlp as a
  download section. Leave a field empty for the beginning or end. Trimming requires
  ffmpeg.

Cookies and the existing-file policy come from Settings and apply to new tasks.
Press **Start download** and Fetchy switches to Downloads. Progress, speed, ETA,
and the final path are shown only when yt-dlp provides them.

Downloads are queued. The concurrency limit comes from
`general.max_concurrent_downloads` in the configuration (default 2, range 1–8).
The Downloads screen shows queued, active, and finished tasks:

- each task card shows title, state, quality or audio format, duration, uploader,
  size, format, and the saved path when known;
- select a task with the arrow keys and read its details below the table;
- **Open** (`o`) opens a completed output with the system handler;
- **Copy path** (`y`) and **Copy URL** (`u`) write to the system clipboard;
- **Move up** / **Move down** (`Ctrl+↑` / `Ctrl+↓`) reorder queued downloads;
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

## FFmpeg tools

The **FFmpeg** tab (`7`) works on local files and never modifies the sources. The three
operations are separate sub-tabs:

- **Convert container** changes the container. Choose **Copy streams** for a fast,
  lossless remux, or **Re-encode for compatibility** to convert the codecs. Targets are
  MP4, MKV, MOV, WebM, AVI, and MPEG-TS.
- **Compress video** re-encodes into MP4, MKV, MOV, or WebM at high, balanced, or
  small-file quality. MP4/MOV use H.264 + AAC, MKV uses H.264 + copied audio, and WebM
  uses VP9 + Opus.
- **Audio converter** extracts or converts the first audio track to MP3, M4A, AAC,
  OGG, Opus, FLAC, or WAV, with high, balanced, or small-file quality.

Local trimming is available for every operation: enter optional start/end times in the
shared **Trim** fields. Copy mode cuts near the nearest keyframe, so the result may start
slightly before the requested time; re-encoding gives a more precise cut. Re-encoded
video can also keep its original resolution or scale to 2160p, 1440p, 1080p, 720p, or
480p.

### Choosing files

Use **Add files...** to open the file picker. It can:

- navigate folders with the path field, **Up**, and the folder selector;
- filter by extension (`mp4, mkv`, `*.mp4`, or empty for all files);
- include subfolders;
- select several files, select all, or **Add all matching** to add every file that
  matches the current filter.

Selected files appear in the input list. Use **Remove selected** or **Clear** to adjust
the batch. Every selected file becomes a separate job. With multiple files, the output
name is taken from each source and the output-name field is disabled.

### Output and jobs

1. Choose the operation and its format. For conversion, choose copy or re-encode;
   re-encoded video also gets a resolution choice.
2. Enter optional **Trim** start/end times if you need only part of each source.
3. Choose the output folder and, for a single file, an optional output name.
4. Check the **Output preview**: it shows the resulting path or batch pattern, container,
   codecs, CRF/qscale, resolution, audio quality, trim range, total source size, and
   whether existing outputs will be replaced.
5. Leave **Overwrite existing output file** off to protect existing files.
6. Press **Start job**.

Jobs are queued one at a time. The table shows each job's file, operation, state, and
percentage; the details panel shows the full output path, processed time, speed, final
size, and errors. Container conversion and compression keep the first video track and
audio tracks; subtitle tracks and attachments are not carried into the output. Use
**Cancel job** for the selected queued/running job, **Retry job** for a failed or
cancelled one, and **Clear finished** to tidy the session list.

The preview shows the source size and explains what determines the output size, but it
does not fabricate an estimate before encoding. The actual size is shown when the job
finishes. When `ffprobe` is available, Fetchy also shows an accurate percentage and
duration. Without it, only the processed time is shown, never a fabricated percentage.
FFmpeg jobs are kept in memory for the current session and are not added to History.
Quitting Fetchy cancels active jobs; their partial output files are not deleted
automatically.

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
- **Metadata:** embed metadata, embed thumbnail, and download subtitles toggles, plus
  the default subtitle language preference. These values prefill the download form;
  when the form lists available subtitle tracks, the first matching language is
  preselected.
- **Cookies:** a cookies file or browser cookies. The two sources are mutually
  exclusive; a selected file must exist. The configured cookies source is passed to
  every yt-dlp command — URL inspection, new downloads, and retries. Cookie contents
  are never logged or stored by Fetchy.
- **Tools:** custom yt-dlp and ffmpeg paths.

Use **Save settings**; invalid values are rejected with a clear message and keep the
previous configuration intact. **Reset to defaults** asks for confirmation and leaves
history and downloaded media untouched.

Press `?` on any screen for the full keyboard shortcut reference.

## Updates and maintenance

At startup Fetchy checks the latest Fetchy and yt-dlp releases in the background and
shows the result on the Dashboard. When a newer yt-dlp is available, Fetchy fetches the
update automatically: if yt-dlp is managed by **pipx**, it runs `pipx upgrade yt-dlp`;
otherwise it runs yt-dlp's own update command. Progress, the installed version change,
and errors appear on the Dashboard and in the Debug log.

The About screen shows the installed versions and offers **Check for updates**,
**Update yt-dlp**, and **Update Fetchy**. The yt-dlp button requires confirmation and
refreshes the dependency report. **Update Fetchy** downloads the latest release installer
from GitHub and runs its `update --yes` command after confirmation; restart Fetchy to
use the new version. Fetchy never updates `ffmpeg`, system packages, or system
JavaScript runtimes automatically — use your package manager for those.

## Configuration and diagnostics

Fetchy reads an optional TOML file at `$XDG_CONFIG_HOME/fetchy/config.toml`
(usually `~/.config/fetchy/config.toml`). When it is missing, built-in defaults are
used. Invalid values fall back safely and are reported in the app.

The About screen shows detected `yt-dlp`, `ffmpeg`, and JavaScript-runtime versions,
executable paths, configuration path, data/cache directories, and the log location. It
also checks for Fetchy and yt-dlp updates and runs manual updates after confirmation.
The Dashboard shows a compact dependency summary and the startup update notice. See
[docs/CONFIGURATION.md](docs/CONFIGURATION.md) for the schema and validation rules and
[docs/DATA_MODEL.md](docs/DATA_MODEL.md) for stored data and limits.

## History

Completed, failed, and cancelled downloads are saved to the local SQLite database at
`$XDG_DATA_HOME/fetchy/history.sqlite3` (usually `~/.local/share/fetchy/history.sqlite3`).
History survives restarts.

On the History screen:

- a summary line shows total records, completed/failed/cancelled counts, and combined
  size;
- search by title, URL, uploader, or output path, and filter by state;
- each record shows title, state, quality or audio format, duration, uploader, size,
  format, date, output path, and the original error line when failed;
- select a record with the arrow keys to see its details;
- **Open** (`o`) opens the output file, or its containing folder when the file is gone;
- **Copy path** (`y`) and **Copy URL** (`u`) write to the system clipboard;
- **Retry** (`r`) queues failed or cancelled records again using the saved options;
- **Export CSV** (`e`) writes the full history to
  `$XDG_DATA_HOME/fetchy/history-export-<timestamp>.csv`;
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
- **Local conversion says the streams cannot be used in the container**: container
  conversion copies streams without re-encoding. Use **Compress video** or choose MKV.
- **The FFmpeg tab shows time but no percentage**: install `ffprobe` (usually part of
  the ffmpeg package) so Fetchy can read the media duration.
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
├── core/          URL validation, process runner, yt-dlp/ffmpeg arguments, inspection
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

## License

Fetchy is free software licensed under the **GNU General Public License v3.0 only**
(`GPL-3.0-only`). See [LICENSE](LICENSE) for the full text.
