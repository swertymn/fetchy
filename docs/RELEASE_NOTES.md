# Fetchy 1.2.0 — Release Notes

Fetchy is a keyboard-first terminal UI for YouTube downloads through the installed
`yt-dlp` and `ffmpeg` executables. Version 1.2.0 adds inline thumbnail image previews
in terminals that support the Kitty graphics protocol.

## Highlights

- **Kitty graphics thumbnail previews:** after inspecting a link, Fetchy loads the
  video thumbnail in the background and renders it as an image in the media details
  view in **Kitty** and **Ghostty** terminals. The preview uses Kitty graphics Unicode
  placeholders, so it follows Textual scrolling, resizing, and redraws automatically.
- **Bounded background loading:** thumbnail downloads use a 10-second timeout and an
  8 MB limit. PNG images are sent directly; JPEG/WebP thumbnails are converted to a
  480px-wide PNG through ffmpeg when available.
- **Graceful fallback:** other terminals, `NO_COLOR`, headless runs, download failures,
  and missing ffmpeg for non-PNG thumbnails keep the existing thumbnail URL text. Set
  `FETCHY_KITTY_IMAGE=1` to force previews on another placeholder-compatible terminal
  or `FETCHY_KITTY_IMAGE=0` to disable them.
- **Release hygiene:** new terminal preview code has offline tests for detection,
  Kitty protocol encoding, thumbnail conversion, and UI behavior.

Also included from 1.1.4:

- Configured cookies are passed to metadata inspection as well as downloads, and all
  new downloads/retries use the current Settings cookie source.
- Bot-check inspection errors point to cookie configuration.

Also included from 1.1.3:

- Startup release checks for Fetchy and yt-dlp with automatic pipx-aware yt-dlp update
  and Dashboard status notice.
- **Update Fetchy** on About downloads the latest release installer and runs its update
  command after confirmation; **Check for updates** checks both Fetchy and yt-dlp.
- Licensed under GPL-3.0-only, included in repository, wheel metadata, and release
  artifacts.

Existing features include local FFmpeg tools, download trimming, playlists, queue
management, history search/CSV export, Settings, keyboard help, English/Russian
interfaces, ten themes, and the self-contained Linux installer.

## Requirements

- Python 3.12+
- `yt-dlp` **2025.11.12+** for YouTube (installed via pipx by the installer)
- `ffmpeg` for merging, local conversion, compression, audio extraction, trimming,
  thumbnail conversion for previews, and metadata/thumbnail embedding
- `ffprobe` (usually installed with ffmpeg) is optional; it enables percentage and
  duration display for local FFmpeg jobs
- **Deno 2.3+** (recommended), Node 22+, QuickJS, or Bun for YouTube JS challenges;
  the installer installs Deno automatically when no runtime is present
- A terminal supporting Kitty graphics Unicode placeholders (Kitty or Ghostty) for
  inline thumbnail previews; all other features work in a normal terminal
- A terminal of at least 50 x 12 for the normal layout

Dependencies are not bundled. The installer can install missing system packages, pipx,
yt-dlp, and Deno after consent. At startup Fetchy updates yt-dlp automatically and
shows the result on the Dashboard; Fetchy itself is updated manually from About after
confirmation. Fetchy never updates ffmpeg, system packages, or system JavaScript
runtimes automatically.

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
- YouTube may require updated yt-dlp, working JavaScript runtime support, and valid
  cookies. Fetchy enables remote EJS scripts automatically when supported and passes
  configured cookies to every yt-dlp command, but does not bypass YouTube checks. Some
  networks block YouTube's video CDN; Fetchy reports that error instead of hanging.
- Thumbnail previews require Kitty graphics Unicode placeholders. WezTerm and other
  terminals with partial Kitty graphics support show the thumbnail URL text unless
  placeholder support is added or previews are forced with `FETCHY_KITTY_IMAGE=1`.
- Fetchy self-update relies on GitHub HTTPS and the installer's embedded wheel checksum;
  there is no separate code-signing scheme.
- The installer's clean-system behavior has dry-run coverage in the test suite, but
  should still be verified manually on real distribution hosts.
- Python 3.12+ is required. Linux Mint 21 and other older Debian/Ubuntu releases that
  ship Python 3.10 need a newer distribution or a separate Python 3.12+ installation.
- The application is focused on YouTube. Other yt-dlp sources are not officially
  supported.

## Upgrade notes

- Update with `./fetchy-1.2.0.sh update` (or install normally), or use **Update Fetchy**
  on the About screen. Existing settings, history, and downloaded media are preserved.
- In Kitty or Ghostty, inspect a YouTube link and the thumbnail preview appears
  automatically; use `FETCHY_KITTY_IMAGE=0` to turn it off.
- Existing cookie settings need no changes; inspection and all downloads/retries use
  the currently configured cookie source.
- After **Update Fetchy** succeeds, restart Fetchy to load the new version.
- Existing TOML configuration remains version 1. History databases at schema version 1
  are migrated automatically to version 2. Option snapshots at versions 1–5 decode
  with automatic subtitles disabled and no trim section when absent; new snapshots use
  JSON version 6.
- If a previous installer created `~/.local/share/fetchy/venv` without `pip`, run the
  1.2.0 installer again. It detects the broken environment and recreates it.
- Language defaults to `auto`; set `interface.language` to `en` or `ru` to override.
