# Fetchy — Installer and Distribution

**Source file:** `scripts/fetchy.sh`
**Release builder:** `scripts/build_installer.py`
**Current artifacts:** `release/fetchy-1.1.4.sh`,
`release/fetchy-1.1.4-linux.zip`

The installer is a POSIX `sh` script with two roles:

1. A user-facing install/update/uninstall/status hub.
2. A self-contained release archive with the Fetchy wheel appended as base64.

## 1. Commands and options

```text
fetchy-<version>.sh [install|update|uninstall|remove|status|help]
                    [--yes] [--dry-run] [--purge]
                    [--os-release FILE] [--source DIR]
```

| Option | Effect |
|---|---|
| `--yes` | Install missing system packages without prompting |
| `--dry-run` | Print actions without creating files or running package managers |
| `--purge` | With uninstall, also remove configuration, history, and cache |
| `--os-release FILE` | Read distribution data from a synthetic/test file |
| `--source DIR` | Install from a checkout instead of the embedded wheel |
| `-h`, `--help` | Show usage |

With no command and a TTY, the script opens an interactive menu. With no command and no
TTY, it prints usage and exits with status 2.

## 2. Supported distributions

Detection reads `ID` and `ID_LIKE` from `/etc/os-release`:

| Family | Matching IDs/examples | Package manager |
|---|---|---|
| Arch | `arch`, Arch derivatives | `pacman` |
| Debian | `debian`, `ubuntu`, `linuxmint` | `apt-get` |
| Fedora | `fedora` | `dnf` |
| openSUSE | `opensuse`, `suse` | `zypper` |
| Alpine | `alpine` | `apk` |

Unsupported distributions exit with a clear message before changing anything.

## 3. Installation flow

```text
install
  → detect_family()
  → install_dependencies()
       python3 >= 3.12?
       ensurepip available?          (python3-venv)
       pipx on PATH?
       ffmpeg on PATH?
       yt-dlp installed through pipx?
       JavaScript runtime available? (Deno/Node/QuickJS/Bun)
       ask before installing missing dependencies
       install system packages (Python, pipx, ffmpeg)
       install or upgrade yt-dlp with pipx
       install Deno if no runtime exists
  → warn_js_runtime()                (fallback warning only)
  → verify Python 3.12+
  → resolve XDG paths
  → mkdir data/bin/applications
  → prepare_venv()
  → pip install --upgrade pip
  → install embedded wheel (or source checkout)
  → symlink ~/.local/bin/fetchy
  → write desktop entry
  → add ~/.local/bin to shell PATHs
  → print paths and next step
```

The installer does not require root for the application itself. `sudo` is used only
for system packages and only after consent (`--yes` counts as consent). The script
prepends `~/.local/bin` to its own `PATH` so pipx-installed `yt-dlp` and a
user-installed Deno binary are immediately discoverable.

### Dependency checks and automatic installation

`missing_dependencies()` checks:

- `python3` version 3.12 or newer;
- `python3 -c 'import ensurepip'` success (Python venv support);
- `pipx` on `PATH`;
- `ffmpeg` on `PATH`;
- `yt-dlp` installed as a pipx application (`pipx list --short` or a pipx venv
  directory);
- a JavaScript runtime (`deno`, `node`, `qjs`, `quickjs`, or `bun`).

System packages no longer install a distro `yt-dlp`; `yt-dlp` is installed and upgraded
through **pipx** (`pipx install yt-dlp` or `pipx upgrade yt-dlp`). On update, the
installer keeps an existing pipx installation.

When no JavaScript runtime is found, `install_js_runtime()` tries the distribution
package for Deno first and falls back to downloading the official Deno binary from
GitHub into `~/.local/bin/deno` (x86_64 and aarch64 Linux releases). If automatic
installation still fails, `warn_js_runtime()` prints distribution-specific guidance;
Fetchy still checks runtime versions at startup.

### Debian-family venv handling

On Debian, Ubuntu, and Linux Mint:

1. If Python 3.12+ is available, the installer derives
   `python3.<minor>-venv` (for example `python3.12-venv`).
2. It runs `apt-get update` and installs the versioned package.
3. If that package is unavailable, it falls back to `python3-venv`.
4. It also installs `python3`, `python3-pip`, `pipx`, and `ffmpeg` as needed.
5. `yt-dlp` is then installed into its own pipx environment, and Deno is installed
   automatically if no other JavaScript runtime is found.

This addresses the common `No module named pip` failure where `venv` was created
without `ensurepip`. Linux Mint 21 ships Python 3.10 and cannot run Fetchy 1.1.4; Mint
22 or a separate Python 3.12+ is required.

### Virtual-environment repair

`prepare_venv()` runs on both install and update:

1. If `$VENV/bin/python -m pip --version` works, nothing is removed.
2. Otherwise, if the venv exists, it is removed and recreated with
   `python3 -m venv`.
3. If `pip` is still missing, it runs the venv's
   `python -m ensurepip --upgrade`.
4. If pip remains unavailable, it stops with an actionable error naming
   `python3-venv` and the venv path.

The venv contains only Fetchy and its Python dependencies. Removing it does not touch
configuration, history, cache, or downloaded media.

## 4. Installed paths

| Purpose | Path |
|---|---|
| Virtual environment | `$XDG_DATA_HOME/fetchy/venv` (default `~/.local/share/fetchy/venv`) |
| Launcher | `~/.local/bin/fetchy` |
| pipx `yt-dlp` launcher | `~/.local/bin/yt-dlp` (managed by pipx) |
| Deno fallback binary | `~/.local/bin/deno` |
| Desktop entry | `$XDG_DATA_HOME/applications/fetchy.desktop` |
| Configuration | `$XDG_CONFIG_HOME/fetchy/config.toml` |
| History | `$XDG_DATA_HOME/fetchy/history.sqlite3` |
| Cache/logs | `$XDG_CACHE_HOME/fetchy/` |

The launcher is a symlink to `$VENV/bin/fetchy`. The desktop entry uses
`Terminal=true` and `Exec=<launcher>`.

### PATH setup

The installer appends an idempotent block delimited by:

```sh
# >>> fetchy >>>
# <<< fetchy <<<
```

Files touched:

- `~/.profile`
- `~/.bashrc` (when bash exists)
- `~/.bash_profile` (when present)
- `~/.zshrc` (when zsh exists)
- `~/.config/fish/conf.d/fetchy.fish` (when fish exists)

The block adds `~/.local/bin` only once. Uninstall removes the block from all of these
files.

## 5. Update, status, uninstall

### Update

- If Fetchy is not installed, `update` performs a normal install.
- Otherwise it re-runs dependency checks (installing missing Python/pipx/ffmpeg/yt-dlp/
  Deno dependencies when needed), repairs the venv if needed, installs the embedded
  wheel with `--force-reinstall`, refreshes the launcher, desktop entry, and PATH block.
- Configuration, history, cache, and media are preserved.
- Updating `yt-dlp` itself uses `pipx upgrade yt-dlp` when pipx manages the executable;
  this happens automatically at startup and is available manually from About.
- **Update Fetchy** on About downloads the latest release `fetchy.sh` installer from
  GitHub over HTTPS and runs `sh fetchy.sh update --yes`, then asks the user to restart
  Fetchy. It uses the same installer update flow described above.

### Status

Reports:

- installed version (by importing `fetchy` inside the venv) or `no`;
- installer version and embedded Fetchy version;
- JavaScript runtime availability;
- whether `~/.local/bin` is in the current `PATH`;
- config, history, cache, and launcher paths.

### Uninstall

Default uninstall removes:

- the launcher symlink;
- the desktop entry;
- the virtual environment;
- Fetchy PATH blocks.

`--purge` additionally removes:

- `$XDG_CONFIG_HOME/fetchy`;
- `$XDG_DATA_HOME/fetchy`;
- `$XDG_CACHE_HOME/fetchy`.

Downloaded and partial media files are **never** touched. The script always prints this
guarantee.

## 6. Self-contained payload format

The generated release file is:

```text
<installer shell script>
__FETCHY_PAYLOAD_BELOW__
<base64-encoded wheel>
```

Generated variables in the script header:

```sh
FETCHY_VERSION="1.1.4"
FETCHY_EMBEDDED_VERSION="1.1.4"
FETCHY_PAYLOAD_SHA256="<sha256 of the wheel bytes>"
```

At install time:

1. `extract_payload()` finds the marker.
2. It decodes the base64 tail to a temporary wheel.
3. It verifies the wheel SHA-256.
4. It installs the wheel with the venv's pip.
5. The temporary directory is removed by an exit trap.

If the checksum fails or the payload is missing, installation stops.

### Build

```bash
uv run python scripts/build_installer.py
```

The builder:

1. Reads `__version__` from `src/fetchy/__init__.py`.
2. Runs `uv build --wheel`.
3. Finds the matching wheel in `dist/`.
4. Computes its SHA-256.
5. Substitutes the embedded version and checksum into `scripts/fetchy.sh`.
6. Appends the base64 wheel.
7. Writes and chmods `release/fetchy-<version>.sh`.

Do not edit generated release scripts by hand.

## 7. Release ZIP

The Linux archive contains only:

```text
fetchy-1.1.4.sh
README.txt
```

Create it with:

```bash
zip -j release/fetchy-1.1.4-linux.zip \
    release/fetchy-1.1.4.sh release/README.txt
```

Current checksums:

```text
installer: 3d4d13afadd294b47051d1e43bd7bcf219d5bbb61028d4895b70db786a4d0be2
zip:       dff3f1d5e69191683a8d449be6a45e8a0a265b0324d09299c150f08ac15a564d
```

`release/README.txt` is the Russian quick-start and must contain the installer's
SHA-256. Update it whenever the installer is rebuilt.

## 8. Safety properties

- `--dry-run` executes no package manager, creates no directories, writes no files, and
  does not modify PATH blocks.
- No `eval`, no `shell=True`, no interpolation into a shell command. Package names and
  paths are passed as individual arguments.
- The embedded wheel checksum is verified before installation.
- The uninstaller never deletes media.
- Existing user shell files are appended to, not replaced.
- Unsupported systems stop before changes.
- Deno is installed only when no supported JavaScript runtime is present; it tries the
  distro package and falls back to the official binary in `~/.local/bin/deno`.

Known limitations:

- Clean-system behavior is covered by dry-run tests and manual smoke tests, not by a
  container matrix in CI.
- On Debian/Ubuntu the apt Deno package may be unavailable or outdated; the official
  binary fallback is used when it cannot be installed via the package manager.
- Python 3.10 distributions need an external Python 3.12+ or a newer release.

## 9. Tests

`tests/integration/test_installer_scripts.py` verifies:

- dry-run package-manager commands for Arch, Debian, Fedora, openSUSE, Alpine;
- real `os-release` variants (`ubuntu` with `ID_LIKE=debian`, openSUSE Tumbleweed);
- unsupported-distribution rejection;
- missing `ensurepip` detection and versioned `python3-venv` installation;
- PATH block messages for available shells;
- purge output and the media guarantee;
- help text;
- embedded wheel version, checksum, metadata, and executable bit.

The tests run the real shell script with a fake `PATH`, but always in dry-run mode, so
they do not touch the host.

## 10. Manual verification

Use an isolated home:

```bash
rm -rf /tmp/fetchy-install-test
mkdir -p /tmp/fetchy-install-test

HOME=/tmp/fetchy-install-test \
XDG_DATA_HOME=/tmp/fetchy-install-test/data \
XDG_CACHE_HOME=/tmp/fetchy-install-test/cache \
XDG_CONFIG_HOME=/tmp/fetchy-install-test/config \
sh release/fetchy-1.1.4.sh install --yes

# Check the installed version
/tmp/fetchy-install-test/data/fetchy/venv/bin/python \
  -c 'import fetchy; print(fetchy.installed_version())'

# Exercise the pip-repair path
rm -rf /tmp/fetchy-install-test/data/fetchy/venv
python3 -m venv --without-pip /tmp/fetchy-install-test/data/fetchy/venv
# Re-run install and confirm "Repairing the Fetchy Python environment"

# Uninstall
HOME=/tmp/fetchy-install-test \
XDG_DATA_HOME=/tmp/fetchy-install-test/data \
XDG_CACHE_HOME=/tmp/fetchy-install-test/cache \
XDG_CONFIG_HOME=/tmp/fetchy-install-test/config \
sh release/fetchy-1.1.4.sh uninstall --purge --yes
```

See [`RELEASING.md`](RELEASING.md) for the full release checklist.
