# Fetchy 1.1.0 — Release Notes

Fetchy is a keyboard-first terminal UI for YouTube downloads through the installed
`yt-dlp` and `ffmpeg` executables. Version 1.1.0 adds a dedicated **FFmpeg** tab for
local media processing, optional download trimming, and workflow polish across
Downloads, History, and Settings.

## Highlights

- **FFmpeg tools:** a new **FFmpeg** tab (`7`) with separate sub-tabs for local media:
  convert MP4, MKV, MOV, WebM, AVI, or MPEG-TS containers by stream copy or
  compatibility re-encoding; compress video into MP4, MKV, MOV, or WebM; and convert
  audio to MP3, M4A, AAC, OGG, Opus, FLAC, or WAV.
- **Batches and preview:** choose multiple files through a file picker with extension
  filters, multi-selection, recursive folder scanning, and “Add all matching”. The live
  preview shows the output path or batch pattern, container, codecs, quality, scale,
  trim range, source size, and collision state before starting.
- **Local trim:** optional start/end times for every FFmpeg operation. Copy mode cuts
  near keyframes; re-encoding is more precise.
- **Download trimming:** optional start/end times passed to yt-dlp as
  `--download-sections`, stored in the option snapshot and history.
- **Local job queue:** progress, cancellation, retry, clear-finished actions, and
  final output size. Existing outputs are never overwritten unless overwrite is
  explicitly selected, and source files are never modified.
- **Downloads workflow:** open completed output, copy the output path or source URL,
  and reorder queued downloads.
- **History workflow:** search and state filtering, summary statistics, CSV export, and
  clipboard actions.
- **Settings:** metadata, thumbnail, subtitle, and default subtitle-language controls,
  plus a confirmed reset to built-in defaults.
- **Keyboard help:** a `?` reference for global and screen-specific shortcuts.
- **Audio mode fix:** the audio-language selector now stays compact instead of pushing
  the **Start download** button out of reach.

Existing features include in-app Settings, English and Russian interfaces with ten
themes, a filename-template builder, real format and audio-language selection,
searchable playlist item selection, asynchronous queueing with configurable
concurrency, truthful progress, cancellation/retry, SQLite history, Debug logs with
credential redaction, clipboard paste, XDG configuration, yt-dlp update checking, and
the self-contained Linux installer.

## Requirements

- Python 3.12+
- `yt-dlp` **2025.11.12+** for YouTube (or configured in `config.toml`)
- `ffmpeg` for merging, local conversion, compression, audio extraction, trimming, and
  metadata/thumbnail embedding
- `ffprobe` (usually installed with ffmpeg) is optional; it enables percentage and
  duration display for local FFmpeg jobs
- **Deno 2.3+** (recommended), Node 22+, QuickJS, or Bun for YouTube JS challenges
- A terminal of at least 50 x 12 for the normal layout

Dependencies are not bundled. The installer can install system packages with consent
and prints Deno guidance when no JavaScript runtime is found; Fetchy itself never
installs or updates tools silently. Fetchy enables yt-dlp remote EJS components when
the installed yt-dlp supports them.

## Known limitations

- Playlist range selection is not implemented; individual entries can be selected.
- There is no pause/resume.
- Subtitle language codes can be changed per download and default to the value from
  Settings; automatic subtitles are deferred.
- Video and audio codec selection is not exposed; Fetchy selects streams and shows
  resolutions, FPS, container, and audio language.
- The preferred audio language is not saved in Settings; it is chosen per download.
- The FFmpeg tab is not a video editor: it has no filters, subtitle editing, or codec
  workbench. It runs one local job at a time and keeps job history in memory for the
  session.
- Trimming in copy mode cuts near keyframes; re-encoding gives a more precise cut.
- YouTube may require an updated yt-dlp and working JavaScript runtime support. Fetchy
  enables remote EJS scripts automatically when supported but does not bypass YouTube
  checks.
- The installer's clean-system behavior has dry-run coverage in the test suite, but
  should still be verified manually on real distribution hosts.
- Python 3.12+ is required. Linux Mint 21 and other older Debian/Ubuntu releases that
  ship Python 3.10 need a newer distribution or a separate Python 3.12+ installation.
- The application is focused on YouTube. Other yt-dlp sources are not officially
  supported.

## Upgrade notes

- Update with `./fetchy-1.1.0.sh update` (or install normally). Existing settings,
  history, and downloaded media are preserved.
- Existing TOML configuration remains version 1. Metadata, thumbnail, subtitle, and
  subtitle-language defaults are now also editable on the Settings screen.
- History databases at schema version 1 are migrated automatically to version 2.
- New history option snapshots use JSON version 5 and include the trim section.
  Snapshots at versions 1–4 still decode with no trim.
- If a previous installer created `~/.local/share/fetchy/venv` without `pip`, run the
  1.1.0 installer again. It detects the broken environment and recreates it.
- Language defaults to `auto`; set `interface.language` to `en` or `ru` to override.
