# Fetchy 0.1.0rc1 — Release Notes

First release candidate of Fetchy, a keyboard-first terminal UI for YouTube
downloads through the installed `yt-dlp` and `ffmpeg` executables.

## Highlights

- Dashboard URL inspection with metadata summary, clipboard paste, and explicit
  playlist handling.
- Video presets (best through 480p/lowest), container preference, audio presets,
  destination and filename template, metadata/thumbnail/subtitle extras.
- Asynchronous download queue with configurable concurrency, truthful progress,
  cancellation, retry, removal, and a **Cancel all** action.
- SQLite history with open, retry, and confirmation-protected clearing.
- Debug tab with live `yt-dlp`/`ffmpeg` logs and credential redaction.
- XDG configuration with validation and safe fallbacks.
- Explicit playlist downloads: every entry is confirmed, then queued as a separate
  task.

## Requirements

- Python 3.12+
- `yt-dlp` on `PATH` (or configured in `config.toml`)
- `ffmpeg` for merging, conversion, and metadata/thumbnail embedding
- A terminal of at least 50 x 12 for the normal layout

Dependencies are not bundled. Fetchy does not update external tools automatically.

## Known limitations

- Settings are edited through the TOML file; the in-app Settings editor is not
  implemented.
- Playlist range selection is not implemented.
- There is no pause/resume.
- YouTube may require an updated yt-dlp and working JavaScript runtime support. Fetchy
  does not bypass YouTube checks.
- Only one History database schema version exists; newer schemas are rejected safely.
- The application is focused on YouTube. Other yt-dlp sources are not officially
  supported.

## Upgrade notes

This is the first release candidate, so no migration from an earlier Fetchy release is
required.
