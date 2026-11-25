# Fetchy — Troubleshooting

Fetchy does not install, update, or replace external tools automatically. Fixes that
involve `yt-dlp`, `ffmpeg`, or system packages must be applied by you.

## Where to look first

- **About** shows the detected `yt-dlp`/`ffmpeg` paths and versions, configuration
  path, data/cache directories, and log location.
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

YouTube's JavaScript challenge could not be solved by yt-dlp. Update `yt-dlp` and make
sure its supported JavaScript runtime is installed and working. Fetchy intentionally
does not bypass these checks and does not update yt-dlp for you.

## ffmpeg is required

Video merging, audio conversion, metadata/thumbnail embedding, and some container
changes use ffmpeg. Install ffmpeg with your package manager, or set
`tools.ffmpeg_path` in the configuration file. Fetchy checks availability before
starting these tasks.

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

The **Paste** button needs `wl-paste`, `xclip`, or `xsel`. If none is available, use
the terminal paste shortcut, usually `Ctrl+Shift+V`.

## Playlists

Playlist URLs show their entry count. Downloading all items requires ticking the
explicit confirmation box; each item becomes a separate queued task. If entries cannot
be loaded, inspect the playlist again or open a direct video link. Fetchy never starts
a whole playlist automatically. Playlist range selection is not implemented yet.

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

## Configuration problems

Invalid values fall back to defaults and are reported on About. See
[CONFIGURATION.md](CONFIGURATION.md) for the schema. Fetchy does not store browser
cookies or authentication data.
