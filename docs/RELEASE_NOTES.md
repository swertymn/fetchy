# Fetchy 1.1.4 — Release Notes

Fetchy is a keyboard-first terminal UI for YouTube downloads through the installed
`yt-dlp` and `ffmpeg` executables. Version 1.1.4 fixes cookies handling so the
configured cookie source is always used for every yt-dlp invocation.

## Highlights

- **Cookies on inspection and downloads:** the browser or cookies file selected in
  Settings is now passed to metadata inspection too, not only to download commands.
  This fixes YouTube "Sign in to confirm you're not a bot" errors while inspecting a
  link even when browser cookies were already configured.
- **Always current cookies:** new downloads, retries from Downloads, and retries from
  History use the currently configured cookie source instead of an old or empty
  snapshot.
- **Clearer bot-check guidance:** the inspection error now suggests selecting browser
  cookies or a cookies file in Settings.
- **GPL-3.0-only license:** included from 1.1.3 in the repository, package metadata,
  and release artifacts.

Also included from 1.1.3:

- Startup release checks for Fetchy and yt-dlp with an automatic pipx-aware yt-dlp
  update and Dashboard status notice.
- **Update Fetchy** on the About screen downloads the latest release installer and runs
  its update command after confirmation; restart Fetchy afterwards.
- **Check for updates** on About checks both Fetchy and yt-dlp.

Also included from 1.1.2:

- `yt-dlp` is installed and upgraded through **pipx**; About uses `pipx upgrade yt-dlp`
  when pipx manages yt-dlp.
- The installer installs **Deno** automatically when no JavaScript runtime is present,
  using the distro package or the official Linux binary in `~/.local/bin/deno`.
- Better `~/.local/bin` PATH handling for installer checks and user shells.

Existing features include local FFmpeg tools, download trimming, playlists, queue
management, history search/CSV export, Settings, keyboard help, English/Russian
interfaces, ten themes, and the self-contained Linux installer.

## Requirements

- Python 3.12+
- `yt-dlp` **2025.11.12+** for YouTube (installed via pipx by the installer)
- `ffmpeg` for merging, local conversion, compression, audio extraction, trimming, and
  metadata/thumbnail embedding
- `ffprobe` (usually installed with ffmpeg) is optional; it enables percentage and
  duration display for local FFmpeg jobs
- **Deno 2.3+** (recommended), Node 22+, QuickJS, or Bun for YouTube JS challenges;
  the installer installs Deno automatically when no runtime is present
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
- Fetchy self-update relies on GitHub HTTPS and the installer's embedded wheel checksum;
  there is no separate code-signing scheme.
- The installer's clean-system behavior has dry-run coverage in the test suite, but
  should still be verified manually on real distribution hosts.
- Python 3.12+ is required. Linux Mint 21 and other older Debian/Ubuntu releases that
  ship Python 3.10 need a newer distribution or a separate Python 3.12+ installation.
- The application is focused on YouTube. Other yt-dlp sources are not officially
  supported.

## Upgrade notes

- Update with `./fetchy-1.1.4.sh update` (or install normally), or use **Update Fetchy**
  on the About screen. Existing settings, history, and downloaded media are preserved.
- Existing cookie settings need no changes; the next inspection and every retried or new
  download will use the currently configured cookie source.
- After **Update Fetchy** succeeds, restart Fetchy to load the new version.
- At each launch Fetchy checks for newer Fetchy and yt-dlp releases and shows the result
  on the Dashboard; a newer yt-dlp is fetched automatically.
- Fetchy is licensed under GNU GPL v3.0 only (`GPL-3.0-only`).
- Existing TOML configuration remains version 1. History databases at schema version 1
  are migrated automatically to version 2. Option snapshots at versions 1–5 decode
  with automatic subtitles disabled and no trim section when absent; new snapshots use
  JSON version 6.
- If a previous installer created `~/.local/share/fetchy/venv` without `pip`, run the
  1.1.4 installer again. It detects the broken environment and recreates it.
- Language defaults to `auto`; set `interface.language` to `en` or `ru` to override.
