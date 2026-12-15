# Fetchy 1.1.1 — Release Notes

Fetchy is a keyboard-first terminal UI for YouTube downloads through the installed
`yt-dlp` and `ffmpeg` executables. Version 1.1.1 adds source-driven audio-language and
subtitle menus, fixes audio-language track selection, and reports unreachable YouTube
video servers instead of waiting indefinitely.

## Highlights

- **Audio-language menu:** Fetchy reads the audio languages reported for the inspected
  video and shows them in both Video and Audio modes, using readable names from
  metadata where available (for example `Русский (ru)`). Choosing a language now
  actually selects that audio track in the yt-dlp format filter.
- **Subtitle menu:** the download form replaces free-text subtitle codes with a menu
  of the manual and auto-generated caption tracks reported by yt-dlp. Auto tracks are
  marked as `auto`; **Off** disables subtitles. The control is disabled with a note
  when a video reports no subtitles.
- **Automatic subtitles:** auto-generated captions are downloaded with
  `--write-auto-subs`. The choice is stored in history options JSON v6; older
  snapshots (v1–v5) decode with automatic subtitles disabled.
- **Playlist fallback:** flat playlist inspection does not load per-item language
  lists, so playlist downloads use the Settings subtitle-language default.
- **Stalled downloads:** downloads that cannot reach the YouTube video CDN now stop
  after bounded socket and retry limits and show a clear connection error with a
  network/VPN suggestion.

Also included from the 1.1.0 line:

- **FFmpeg tools:** a dedicated **FFmpeg** tab (`7`) for local container conversion,
  video compression, audio conversion, multi-file batches, live previews, local
  trimming, progress, cancellation, and retry.
- **Download trimming:** optional start/end times passed to yt-dlp as
  `--download-sections`.
- **Workflow polish:** open completed outputs, copy paths/URLs, reorder queued
  downloads, search/filter/export History, edit metadata and subtitle defaults in
  Settings, reset Settings, and a `?` keyboard help dialog.
- Existing features include English/Russian interfaces, ten themes, filename-template
  builder, real quality/format selection, playlists, asynchronous queueing, truthful
  progress, SQLite history, Debug logs with credential redaction, XDG configuration,
  yt-dlp update checking, and the self-contained Linux installer.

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
  Playlist subtitle selection uses the Settings default because per-item tracks are not
  inspected.
- There is no pause/resume.
- Video and audio codec selection is not exposed; Fetchy selects streams and shows
  resolutions, FPS, container, and audio language.
- The preferred audio language is not saved in Settings; it is chosen per download
  from the detected language menu.
- The FFmpeg tab is not a video editor: it has no filters, subtitle editing, or codec
  workbench. It runs one local job at a time and keeps job history in memory for the
  session.
- Trimming in copy mode cuts near keyframes; re-encoding gives a more precise cut.
- YouTube may require an updated yt-dlp and working JavaScript runtime support. Fetchy
  enables remote EJS scripts automatically when supported but does not bypass YouTube
  checks. Some networks block YouTube's video CDN; Fetchy now reports that error
  instead of hanging.
- The installer's clean-system behavior has dry-run coverage in the test suite, but
  should still be verified manually on real distribution hosts.
- Python 3.12+ is required. Linux Mint 21 and other older Debian/Ubuntu releases that
  ship Python 3.10 need a newer distribution or a separate Python 3.12+ installation.
- The application is focused on YouTube. Other yt-dlp sources are not officially
  supported.

## Upgrade notes

- Update with `./fetchy-1.1.1.sh update` (or install normally). Existing settings,
  history, and downloaded media are preserved.
- Existing TOML configuration remains version 1. Settings still holds the preferred
  default subtitle languages; the download form matches that preference against the
  tracks reported for each video.
- History databases at schema version 1 are migrated automatically to version 2.
- New history option snapshots use JSON version 6 and include
  `download_auto_subtitles`. Snapshots at versions 1–5 decode with automatic subtitles
  disabled and no trim section when absent.
- If a previous installer created `~/.local/share/fetchy/venv` without `pip`, run the
  1.1.1 installer again. It detects the broken environment and recreates it.
- Language defaults to `auto`; set `interface.language` to `en` or `ru` to override.
