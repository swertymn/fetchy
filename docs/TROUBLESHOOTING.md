# Fetchy — Troubleshooting

The guided installer can install missing system packages, `yt-dlp` through **pipx**,
and Deno after your consent. At startup Fetchy checks for newer Fetchy and yt-dlp
releases and automatically fetches a newer yt-dlp using `pipx upgrade yt-dlp` when pipx
manages it, otherwise `yt-dlp --update`; the result is shown on the Dashboard. The About
screen offers **Check for updates**, **Update yt-dlp**, and **Update Fetchy** (downloads
the latest release installer after confirmation; restart Fetchy afterwards). Other
fixes involving `ffmpeg`, system packages, or system JavaScript runtimes must be applied
by you.

## Where to look first

- **About** shows the detected `yt-dlp`/`ffmpeg`/JavaScript runtime paths and
  versions, configuration path, data/cache directories, log location, and yt-dlp
  update check.
- **Debug** (`6`) shows recent process logs tagged `yt-dlp`, `ffmpeg`, or `fetchy`.
- Full log: `$XDG_CACHE_HOME/fetchy/fetchy.log`, usually
  `~/.cache/fetchy/fetchy.log`. It is rotated automatically and credentials are
  redacted before writing.

## YouTube rejects the download

Typical messages:

```
YouTube rejected the download request.
n challenge solving failed
Requested format is not available
```

YouTube's JavaScript challenge could not be solved by yt-dlp. For YouTube you need:

- `yt-dlp` **2025.11.12 or newer**;
- **Deno 2.3+** (recommended), Node 22+, QuickJS, or Bun;
- network access to GitHub if yt-dlp has no bundled EJS scripts.

Fetchy automatically passes `--remote-components ejs:github` when the detected yt-dlp
supports it, so the matching EJS challenge scripts are fetched into yt-dlp's cache.
If GitHub is unavailable, install the matching `yt-dlp-ejs` package into the same
environment as yt-dlp instead. Fetchy normally fetches a newer yt-dlp at startup; if
the network was unavailable, use **Check for updates** and **Update yt-dlp** on the
About screen. Fetchy intentionally does not bypass these checks.

Install Deno:

```bash
# Arch
sudo pacman -S deno

# Fedora
sudo dnf install deno

# Alpine
sudo apk add deno
```

On Debian/Ubuntu the apt package may be unavailable or outdated; the Fetchy installer
downloads the official Deno binary into `~/.local/bin/deno` when the distro package is
not available. Manual installs can use <https://deno.com/>. Node must be version 22 or
newer.

## ffmpeg is required

Video merging, audio conversion, metadata/thumbnail embedding, and some container
changes use ffmpeg. Install ffmpeg with your package manager, or set
`tools.ffmpeg_path` in the configuration file. Fetchy checks availability before
starting these tasks. Download-time trimming also requires ffmpeg.

## Local FFmpeg jobs

The **FFmpeg** tab (`7`) works on local files. The source is only read; choose a
different output name/folder to create a new file.

- **“The source streams cannot be used in the selected container”**: conversion in
  **Copy streams** mode does not re-encode. Choose **Re-encode for compatibility** or
  use **Compress video**.
- **The file picker shows no files**: clear the extension filter or enter matching
  extensions such as `mp4, mkv`; enable **Include subfolders** to scan nested folders.
- **“The output file already exists”**: enable **Overwrite existing output file** or
  choose another output name. A cancelled job may leave a partial output behind; Fetchy
  never deletes it automatically.
- **“This ffmpeg build is missing a required encoder”**: install a full ffmpeg build or
  choose another output format.
- **No percentage, only processed time**: install `ffprobe` (usually part of the ffmpeg
  package). Fetchy never fabricates a percentage without a known duration.
- **A copy-mode trim starts before the requested time**: stream copy can only cut at
  keyframes. Use **Re-encode for compatibility** or **Compress video** for a precise cut.
- **Audio quality does not change FLAC/WAV output**: those formats are lossless or
  uncompressed; the preset affects lossy codecs such as MP3, AAC, Opus, and Vorbis.
- Local jobs are session-only. Quitting Fetchy cancels them; partial outputs are not
  deleted automatically.

## Thumbnail preview does not appear

Thumbnail images are rendered in **Kitty** and **Ghostty** using Kitty graphics Unicode
placeholders. In other terminals, or when `NO_COLOR` is set, Fetchy shows the
thumbnail URL text instead. You can force the preview with
`FETCHY_KITTY_IMAGE=1` on a terminal that supports Kitty graphics placeholders, or
disable it with `FETCHY_KITTY_IMAGE=0`. Non-PNG thumbnails need `ffmpeg` for
conversion; check the Debug log if the image still fails.

## Trimming downloads

The download form accepts optional start and end times in `mm:ss` or `hh:mm:ss`. Leave a
field empty for the beginning or end of the video. Fetchy passes the range to yt-dlp as
a download section; ffmpeg must be installed. Trimming is not frame-accurate and some
sources may return a segment that starts at a nearby keyframe.

## Thumbnail embedding is not supported

Not every output format can contain an embedded cover. Use MP3, M4A, FLAC, MP4, or
MKV, or disable **Embed thumbnail** in the download form.

## Metadata embedding needs mutagen

If yt-dlp reports `module mutagen was not found`, install `mutagen` for the Python
environment that provides yt-dlp, or disable **Embed metadata**.

## Disk or permission errors

- “The destination disk is full”: free space or choose another folder.
- “Fetchy cannot write to the destination”: choose a writable folder.
- Fetchy never overwrites existing files silently.

## Cancelled or failed downloads and partial files

Cancel removes a queued task or terminates an active yt-dlp/ffmpeg process group.
Delete removes a finished task from the list and history but **does not delete files**,
including partial files that yt-dlp may have written. Remove those manually after
checking the destination folder.

Quitting Fetchy cancels active and queued downloads; it does not leave detached
downloads running.

## Clipboard

The **Paste** button and read actions need `wl-paste`, `xclip`, or `xsel`. Copy path and
copy URL need `wl-copy`, `xclip`, or `xsel`. If none is available, use the terminal paste
shortcut, usually `Ctrl+Shift+V`.

## History export

**Export CSV** writes `history-export-<timestamp>.csv` under
`$XDG_DATA_HOME/fetchy/`. If export fails, check write permission for that directory.
Exports contain paths and URLs; treat them as local sensitive data.

## Keyboard help

Press `?` on any screen. If the terminal or input field consumes `?`, use the Footer
hints or open the Help binding through the terminal key sequence; `Esc` closes it.

## Playlists

Playlist URLs show a searchable list of available entries. Nothing is selected by
default; toggle items, use **Select all** or **Clear selection**, then choose
**Download selected**. Each selected entry becomes a separate queued task. If entries
cannot be loaded, inspect the playlist again or open a direct video link. Fetchy never
starts a whole playlist automatically. Playlist range selection is not implemented yet.

## History

History is stored in `$XDG_DATA_HOME/fetchy/history.sqlite3`. **Clear history** removes
database records only; downloaded media is never removed. Deleting a task from
Downloads also removes its history entry, not its files.

If the database cannot be opened, check permissions for the data directory. A database
created by a newer Fetchy version is rejected rather than modified.

## Terminals and keys

- `F10`, `0`, and `q` quit. Some terminals/IDE terminals reserve `Ctrl` shortcuts such
  as `Ctrl+Q`; Fetchy does not depend on them.
- On a non-Latin keyboard layout, digit navigation (`1`–`6`) and `F10` remain reliable.
- Below 50 x 12 Fetchy shows a “Terminal too small” message. Narrow layouts use
  scrolling and compact tables.

## Installer reports `No module named pip`

The Python interpreter is missing virtual-environment support, so the Fetchy
environment was created without `pip`. On Debian, Ubuntu, and Linux Mint install the
matching package and run the installer again:

```bash
sudo apt update
sudo apt install python3-venv python3-pip
python3 --version
```

The installer now detects this case and installs the versioned package
(`python3.12-venv`, `python3.13-venv`, and so on) automatically. It also repairs an
existing environment that has no `pip` by recreating it. See
[`INSTALLER.md`](INSTALLER.md) for the implementation details.

If you prefer to repair manually:

```bash
rm -rf ~/.local/share/fetchy/venv
./fetchy-1.2.0.sh install
```

Fetchy requires Python **3.12 or newer**. Linux Mint 21 ships Python 3.10 and is not
supported; use Linux Mint 22 or install Python 3.12 and make it available as
`python3`. Check with `python3 --version`.

## Configuration problems

Invalid values fall back to defaults and are reported on About. See
[CONFIGURATION.md](CONFIGURATION.md) for the schema. Fetchy stores only the cookie file
path or browser name you choose; cookie contents are read by yt-dlp and never stored in
Fetchy configuration, history, or logs.
