#!/bin/sh
# Fetchy installer and maintenance hub.
set -eu

if [ -n "${HOME:-}" ]; then
    PATH="$HOME/.local/bin:$PATH"
    export PATH
fi

FETCHY_VERSION="1.1.2"
FETCHY_EMBEDDED_VERSION=""
FETCHY_PAYLOAD_SHA256=""
PAYLOAD_MARKER="__FETCHY_PAYLOAD_BELOW__"
PATH_MARKER="# >>> fetchy >>>"
PATH_END="# <<< fetchy <<<"

DRY_RUN=0
ASSUME_YES=0
PURGE=0
OS_RELEASE="${OS_RELEASE:-/etc/os-release}"
SOURCE_DIR=""
COMMAND=""
FAMILY=""
TMP_DIR=""

usage() {
    cat <<EOF
Fetchy $FETCHY_VERSION installer and manager

Usage:
  $0 [install|update|uninstall|status] [options]
  $0                         interactive menu

Options:
  --yes                      install missing system packages without asking
  --dry-run                  print actions without changing the system
  --purge                    with uninstall: also remove config, history, cache
  --os-release FILE          read distribution information from FILE
  --source DIR               install from a source checkout (no embedded payload)
  -h, --help                 show this help

The release copy of this file contains the Fetchy program itself. Install it
with one command; it creates an isolated virtual environment and adds a
"fetchy" launcher to your PATH for bash, zsh, fish, and POSIX shells.
EOF
}

log() {
    printf '%s\n' "$*"
}

die() {
    printf 'Fetchy: %s\n' "$*" >&2
    exit 1
}

run() {
    if [ "$DRY_RUN" -eq 1 ]; then
        printf '[dry-run]'
        printf ' %s' "$@"
        printf '\n'
    else
        "$@"
    fi
}

run_sudo() {
    if [ "$DRY_RUN" -eq 1 ]; then
        printf '[dry-run] sudo'
        printf ' %s' "$@"
        printf '\n'
    else
        sudo "$@"
    fi
}

cleanup() {
    if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
        rm -rf "$TMP_DIR"
    fi
}

parse_args() {
    while [ "$#" -gt 0 ]; do
        case "$1" in
            install|update|uninstall|remove|status|help)
                COMMAND=$1
                ;;
            --yes)
                ASSUME_YES=1
                ;;
            --dry-run)
                DRY_RUN=1
                ;;
            --purge)
                PURGE=1
                ;;
            --os-release)
                [ "$#" -ge 2 ] || die "--os-release needs a file"
                OS_RELEASE=$2
                shift
                ;;
            --source)
                [ "$#" -ge 2 ] || die "--source needs a directory"
                SOURCE_DIR=$2
                shift
                ;;
            -h|--help)
                COMMAND=help
                ;;
            *)
                die "unknown option: $1 (use --help)"
                ;;
        esac
        shift
    done
}

read_value() {
    grep -E "^$1=" "$OS_RELEASE" 2>/dev/null | head -n1 | cut -d= -f2- | tr -d '"' || true
}

detect_family() {
    if [ ! -r "$OS_RELEASE" ]; then
        die "cannot read $OS_RELEASE; unsupported system"
    fi
    _distro_id=$(read_value ID)
    _distro_like=$(read_value ID_LIKE)
    case " $_distro_id $_distro_like " in
        *" arch "*) FAMILY=arch ;;
        *" debian "*|*" ubuntu "*|*" linuxmint "*) FAMILY=debian ;;
        *" fedora "*) FAMILY=fedora ;;
        *" opensuse"*|*" suse "*) FAMILY=opensuse ;;
        *" alpine "*) FAMILY=alpine ;;
        *) FAMILY=unsupported ;;
    esac
    if [ "$FAMILY" = unsupported ]; then
        printf 'Unsupported distribution: ID=%s ID_LIKE=%s\n' "$_distro_id" "$_distro_like" >&2
        printf 'Supported: Arch, Debian/Ubuntu/Mint, Fedora, openSUSE, Alpine.\n' >&2
        exit 1
    fi
}

python_ok() {
    command -v python3 >/dev/null 2>&1 &&
        python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)' >/dev/null 2>&1
}

venv_support_ok() {
    python_ok && python3 -c 'import ensurepip' >/dev/null 2>&1
}

js_runtime_ok() {
    command -v deno >/dev/null 2>&1 ||
        command -v node >/dev/null 2>&1 ||
        command -v qjs >/dev/null 2>&1 ||
        command -v quickjs >/dev/null 2>&1 ||
        command -v bun >/dev/null 2>&1
}

warn_js_runtime() {
    if js_runtime_ok; then
        return 0
    fi
    log "JavaScript runtime not found. YouTube downloads may fail without it."
    case "$FAMILY" in
        arch) log "Install Deno with: sudo pacman -S deno" ;;
        fedora) log "Install Deno with: sudo dnf install deno" ;;
        opensuse) log "Install Deno from the openSUSE JavaScript repository." ;;
        alpine) log "Install Deno with: sudo apk add deno" ;;
        debian) log "Install Deno >=2.3 from https://deno.com/ for YouTube support." ;;
    esac
}

pipx_ytdlp_installed() {
    command -v pipx >/dev/null 2>&1 || return 1
    if pipx list --short 2>/dev/null | awk '{print $1}' | grep -qx 'yt-dlp'; then
        return 0
    fi
    [ -d "${PIPX_HOME:-$HOME/.local/share/pipx}/venvs/yt-dlp" ] ||
        [ -d "$HOME/.local/pipx/venvs/yt-dlp" ]
}

system_dependencies_missing() {
    _missing=""
    python_ok || _missing="$_missing python>=3.12"
    venv_support_ok || _missing="$_missing python3-venv"
    command -v pipx >/dev/null 2>&1 || _missing="$_missing pipx"
    command -v ffmpeg >/dev/null 2>&1 || _missing="$_missing ffmpeg"
    printf '%s' "$_missing"
}

missing_dependencies() {
    _missing=$(system_dependencies_missing)
    pipx_ytdlp_installed || _missing="$_missing yt-dlp"
    js_runtime_ok || _missing="$_missing deno"
    printf '%s' "$_missing"
}

install_system_packages() {
    case "$FAMILY" in
        arch)
            run_sudo pacman -S --needed --noconfirm python python-pipx ffmpeg
            ;;
        debian)
            _pyvenv="python3-venv"
            if python_ok; then
                _pyver=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")' 2>/dev/null || true)
                if [ -n "$_pyver" ]; then
                    _pyvenv="python${_pyver}-venv"
                fi
            fi
            run_sudo apt-get update
            if ! run_sudo apt-get install -y "$_pyvenv"; then
                log "Package $_pyvenv is unavailable; trying python3-venv instead."
                run_sudo apt-get install -y python3-venv
            fi
            run_sudo apt-get install -y python3 python3-pip pipx ffmpeg
            ;;
        fedora)
            run_sudo dnf install -y python3 python3-pip pipx ffmpeg
            ;;
        opensuse)
            run_sudo zypper --non-interactive install python3 python3-venv python3-pip python3-pipx ffmpeg
            ;;
        alpine)
            run_sudo apk add python3 py3-pip pipx ffmpeg
            ;;
    esac
}

install_ytdlp() {
    if [ "$DRY_RUN" -eq 1 ]; then
        log "[dry-run] install or upgrade yt-dlp with pipx"
        return 0
    fi
    command -v pipx >/dev/null 2>&1 || die "pipx is required to install yt-dlp; install pipx and run the installer again."
    if pipx_ytdlp_installed; then
        run pipx upgrade yt-dlp
    else
        run pipx install yt-dlp
    fi
    hash -r 2>/dev/null || true
    command -v yt-dlp >/dev/null 2>&1 || die "yt-dlp was installed with pipx, but its launcher is not available on PATH."
}

download_file() {
    _url=$1
    _dest=$2
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL "$_url" -o "$_dest"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$_dest" "$_url"
    elif command -v python3 >/dev/null 2>&1; then
        python3 - "$_url" "$_dest" <<'PY'
import sys
from urllib.request import urlretrieve

urlretrieve(sys.argv[1], sys.argv[2])
PY
    else
        return 1
    fi
}

extract_deno_zip() {
    _zip=$1
    _dest=$2
    mkdir -p "$(dirname "$_dest")"
    if command -v unzip >/dev/null 2>&1; then
        unzip -p "$_zip" deno > "$_dest"
    else
        python3 - "$_zip" "$_dest" <<'PY'
import shutil
import sys
import zipfile
from pathlib import Path

with zipfile.ZipFile(sys.argv[1]) as archive:
    dest = Path(sys.argv[2])
    dest.parent.mkdir(parents=True, exist_ok=True)
    with archive.open("deno") as source, dest.open("wb") as target:
        shutil.copyfileobj(source, target)
PY
    fi
    chmod +x "$_dest"
}

install_deno_binary() {
    _machine=$(uname -m 2>/dev/null || printf 'unknown')
    case "$_machine" in
        x86_64|amd64) _deno_arch="x86_64-unknown-linux-gnu" ;;
        aarch64|arm64) _deno_arch="aarch64-unknown-linux-gnu" ;;
        *)
            log "Automatic Deno install is not supported for architecture $_machine."
            return 1
            ;;
    esac
    _deno_work=""
    if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
        _deno_work="$TMP_DIR"
    else
        _deno_work=$(mktemp -d "${TMPDIR:-/tmp}/fetchy-deno.XXXXXX")
    fi
    _deno_zip="$_deno_work/deno.zip"
    _deno_url="https://github.com/denoland/deno/releases/latest/download/deno-${_deno_arch}.zip"
    _deno_dest="$HOME/.local/bin/deno"
    log "Downloading Deno from GitHub..."
    if ! download_file "$_deno_url" "$_deno_zip"; then
        log "Could not download Deno."
        [ "$_deno_work" = "$TMP_DIR" ] || rm -rf "$_deno_work"
        return 1
    fi
    run mkdir -p "$(dirname "$_deno_dest")"
    if ! extract_deno_zip "$_deno_zip" "$_deno_dest"; then
        log "Could not extract the Deno binary."
        [ "$_deno_work" = "$TMP_DIR" ] || rm -rf "$_deno_work"
        return 1
    fi
    [ "$_deno_work" = "$TMP_DIR" ] || rm -rf "$_deno_work"
    return 0
}

install_js_runtime() {
    if js_runtime_ok; then
        return 0
    fi
    if [ "$DRY_RUN" -eq 1 ]; then
        case "$FAMILY" in
            arch) log "[dry-run] sudo pacman -S --needed --noconfirm deno" ;;
            debian) log "[dry-run] install Deno automatically via apt or the official binary" ;;
            fedora) log "[dry-run] install Deno automatically via dnf or the official binary" ;;
            opensuse) log "[dry-run] install Deno automatically via zypper or the official binary" ;;
            alpine) log "[dry-run] sudo apk add deno" ;;
        esac
        return 0
    fi
    log "JavaScript runtime not found; installing Deno..."
    case "$FAMILY" in
        arch) run_sudo pacman -S --needed --noconfirm deno || true ;;
        debian) run_sudo apt-get install -y deno || true ;;
        fedora) run_sudo dnf install -y deno || true ;;
        opensuse) run_sudo zypper --non-interactive install deno || true ;;
        alpine) run_sudo apk add deno || true ;;
    esac
    if js_runtime_ok; then
        return 0
    fi
    log "Installing the official Deno binary into $HOME/.local/bin..."
    if install_deno_binary && js_runtime_ok; then
        return 0
    fi
    log "Could not install Deno automatically. YouTube downloads may fail without it."
    return 0
}

install_dependencies() {
    _missing=$(missing_dependencies)
    if [ -z "$_missing" ]; then
        return 0
    fi
    log "Missing dependencies:$_missing"
    _install=0
    if [ "$ASSUME_YES" -eq 1 ] || [ "$DRY_RUN" -eq 1 ]; then
        _install=1
    else
        printf 'Install missing dependencies now (may use sudo and download tools)? [y/N] '
        read -r _answer || _answer=""
        case "$_answer" in
            y|Y|yes|YES) _install=1 ;;
        esac
    fi
    if [ "$_install" -eq 0 ]; then
        die "install the missing tools manually and run the installer again"
    fi
    if [ -n "$(system_dependencies_missing)" ]; then
        install_system_packages
        hash -r 2>/dev/null || true
    fi
    if ! pipx_ytdlp_installed; then
        install_ytdlp
        hash -r 2>/dev/null || true
    fi
    if ! js_runtime_ok; then
        install_js_runtime
        hash -r 2>/dev/null || true
    fi
}

data_paths() {
    DATA_HOME=${XDG_DATA_HOME:-$HOME/.local/share}
    CACHE_HOME=${XDG_CACHE_HOME:-$HOME/.cache}
    CONFIG_HOME=${XDG_CONFIG_HOME:-$HOME/.config}
    DATA_DIR="$DATA_HOME/fetchy"
    BIN_DIR="$HOME/.local/bin"
    APPS_DIR="$DATA_HOME/applications"
    VENV="$DATA_DIR/venv"
    LAUNCHER="$BIN_DIR/fetchy"
    DESKTOP_FILE="$APPS_DIR/fetchy.desktop"
}

find_source() {
    if [ -n "$SOURCE_DIR" ]; then
        _source=$SOURCE_DIR
    else
        _script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
        _source=$(CDPATH= cd -- "$_script_dir/.." && pwd)
    fi
    if [ ! -f "$_source/pyproject.toml" ]; then
        return 1
    fi
    printf '%s\n' "$_source"
}

checksum_file() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print $1}'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    elif command -v openssl >/dev/null 2>&1; then
        openssl dgst -sha256 "$1" | awk '{print $NF}'
    else
        die "no SHA-256 tool found (sha256sum, shasum, or openssl)"
    fi
}

extract_payload() {
    _line=$(awk -v marker="$PAYLOAD_MARKER" '$0 == marker { print NR + 1; exit }' "$0")
    [ -n "$_line" ] || die "embedded program not found in this installer"
    _wheel="$TMP_DIR/fetchy-$FETCHY_EMBEDDED_VERSION-py3-none-any.whl"
    if base64 -d </dev/null >/dev/null 2>&1; then
        tail -n +"$_line" "$0" | base64 -d > "$_wheel"
    else
        tail -n +"$_line" "$0" | base64 --decode > "$_wheel"
    fi
    [ -s "$_wheel" ] || die "could not extract the embedded program"
    _actual=$(checksum_file "$_wheel")
    if [ "$_actual" != "$FETCHY_PAYLOAD_SHA256" ]; then
        die "embedded program checksum mismatch"
    fi
    printf '%s\n' "$_wheel"
}

install_package() {
    if [ -n "$FETCHY_PAYLOAD_SHA256" ]; then
        if [ "$DRY_RUN" -eq 1 ]; then
            log "[dry-run] install embedded Fetchy $FETCHY_EMBEDDED_VERSION wheel"
        else
            _wheel=$(extract_payload)
            run "$VENV/bin/python" -m pip install --force-reinstall "$_wheel"
        fi
    else
        _source=$(find_source) || die "no embedded wheel and no source checkout found"
        if [ "$DRY_RUN" -eq 1 ]; then
            log "[dry-run] install Fetchy from $_source"
        else
            run "$VENV/bin/python" -m pip install --force-reinstall "$_source"
        fi
    fi
}

venv_has_pip() {
    [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -m pip --version >/dev/null 2>&1
}

prepare_venv() {
    if [ "$DRY_RUN" -eq 1 ]; then
        log "[dry-run] create or repair the Python virtual environment at $VENV"
        return 0
    fi
    if ! venv_has_pip; then
        if [ -d "$VENV" ]; then
            log "Repairing the Fetchy Python environment (pip is missing)..."
            run rm -rf "$VENV"
        fi
        if ! run python3 -m venv "$VENV"; then
            die "could not create a Python virtual environment. Install python3-venv (or versioned python3.12-venv/python3.13-venv) and run the installer again."
        fi
    fi
    if ! venv_has_pip; then
        log "pip is still missing; trying Python's bundled pip bootstrapper..."
        "$VENV/bin/python" -m ensurepip --upgrade >/dev/null 2>&1 || true
    fi
    if ! venv_has_pip; then
        die "pip is unavailable in the Fetchy environment. Install python3-venv for your Python version, remove $VENV, and run the installer again."
    fi
}

path_block_shell() {
    _file=$1
    if [ -f "$_file" ] && grep -qF "$PATH_MARKER" "$_file"; then
        return 0
    fi
    if [ "$DRY_RUN" -eq 1 ]; then
        log "[dry-run] add $BIN_DIR to PATH in $_file"
        return 0
    fi
    mkdir -p "$(dirname "$_file")"
    if [ -s "$_file" ]; then
        printf '\n' >> "$_file"
    fi
    {
        printf '%s\n' "$PATH_MARKER"
        printf 'case ":$PATH:" in *":%s:"*) ;; *) export PATH="%s:$PATH" ;; esac\n' "$BIN_DIR" "$BIN_DIR"
        printf '%s\n' "$PATH_END"
    } >> "$_file"
}

path_block_fish() {
    _file="$HOME/.config/fish/conf.d/fetchy.fish"
    if [ -f "$_file" ] && grep -qF "$PATH_MARKER" "$_file"; then
        return 0
    fi
    if [ "$DRY_RUN" -eq 1 ]; then
        log "[dry-run] add $BIN_DIR to fish PATH in $_file"
        return 0
    fi
    mkdir -p "$(dirname "$_file")"
    {
        printf '%s\n' "$PATH_MARKER"
        printf 'fish_add_path "%s"\n' "$BIN_DIR"
        printf '%s\n' "$PATH_END"
    } > "$_file"
}

ensure_path() {
    path_block_shell "$HOME/.profile"
    if command -v bash >/dev/null 2>&1 || [ -f "$HOME/.bashrc" ]; then
        path_block_shell "$HOME/.bashrc"
    fi
    if [ -f "$HOME/.bash_profile" ]; then
        path_block_shell "$HOME/.bash_profile"
    fi
    if command -v zsh >/dev/null 2>&1 || [ -f "$HOME/.zshrc" ]; then
        path_block_shell "$HOME/.zshrc"
    fi
    if command -v fish >/dev/null 2>&1 || [ -d "$HOME/.config/fish" ]; then
        path_block_fish
    fi
}

remove_path_block() {
    _file=$1
    [ -f "$_file" ] || return 0
    if ! grep -qF "$PATH_MARKER" "$_file" 2>/dev/null; then
        return 0
    fi
    if [ "$DRY_RUN" -eq 1 ]; then
        log "[dry-run] remove Fetchy PATH block from $_file"
        return 0
    fi
    _tmp="$_file.fetchy.$$"
    awk -v start="$PATH_MARKER" -v end="$PATH_END" '
        $0 == start { skip = 1; next }
        $0 == end { skip = 0; next }
        !skip { print }
    ' "$_file" > "$_tmp" && mv "$_tmp" "$_file"
}

remove_path_blocks() {
    remove_path_block "$HOME/.profile"
    remove_path_block "$HOME/.bashrc"
    remove_path_block "$HOME/.bash_profile"
    remove_path_block "$HOME/.zshrc"
    remove_path_block "$HOME/.config/fish/conf.d/fetchy.fish"
}

write_desktop_file() {
    _content="[Desktop Entry]
Type=Application
Name=Fetchy
Comment=Download YouTube video and audio
Exec=$LAUNCHER
Terminal=true
Categories=AudioVideo;Network;"
    if [ "$DRY_RUN" -eq 1 ]; then
        printf '[dry-run] write %s:\n%s\n' "$DESKTOP_FILE" "$_content"
    else
        mkdir -p "$APPS_DIR"
        printf '%s\n' "$_content" > "$DESKTOP_FILE"
    fi
}

show_paths() {
    log "Configuration: $CONFIG_HOME/fetchy/config.toml"
    log "History:       $DATA_DIR/history.sqlite3"
    log "Cache/logs:    $CACHE_HOME/fetchy"
    log "Launcher:      $LAUNCHER"
}

install_fetchy() {
    if [ "$DRY_RUN" -eq 0 ]; then
        TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/fetchy-install.XXXXXX")
    fi
    detect_family
    install_dependencies
    warn_js_runtime
    if [ "$DRY_RUN" -eq 0 ] && ! python_ok; then
        die "Python 3.12 or newer is required (check with: python3 --version)"
    fi
    data_paths

    run mkdir -p "$DATA_DIR" "$BIN_DIR" "$APPS_DIR"
    prepare_venv
    run "$VENV/bin/python" -m pip install --upgrade pip
    install_package
    run ln -sfn "$VENV/bin/fetchy" "$LAUNCHER"
    write_desktop_file
    ensure_path

    log ""
    log "Fetchy installed."
    show_paths
    log ""
    log "Open a new terminal (or reload your shell) and run: fetchy"
    log "For this terminal session: export PATH=\"$BIN_DIR:\$PATH\""
}

update_fetchy() {
    data_paths
    if [ ! -x "$VENV/bin/python" ] || [ ! -x "$LAUNCHER" ]; then
        log "Fetchy is not installed yet; installing now."
        install_fetchy
        return 0
    fi
    if [ "$DRY_RUN" -eq 0 ]; then
        TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/fetchy-update.XXXXXX")
    fi
    detect_family
    install_dependencies
    warn_js_runtime
    prepare_venv
    run "$VENV/bin/python" -m pip install --upgrade pip
    install_package
    run ln -sfn "$VENV/bin/fetchy" "$LAUNCHER"
    write_desktop_file
    ensure_path
    log "Fetchy updated."
    show_paths
}

uninstall_fetchy() {
    data_paths
    if [ "$ASSUME_YES" -eq 0 ] && [ "$DRY_RUN" -eq 0 ]; then
        printf 'Remove Fetchy? [y/N] '
        read -r _answer || _answer=""
        case "$_answer" in
            y|Y|yes|YES) ;;
            *) log "Cancelled."; return 0 ;;
        esac
    fi
    run rm -f "$LAUNCHER" "$DESKTOP_FILE"
    run rm -rf "$VENV"
    remove_path_blocks
    if [ "$PURGE" -eq 1 ]; then
        run rm -rf "$CONFIG_HOME/fetchy" "$DATA_DIR" "$CACHE_HOME/fetchy"
        log "Configuration, history, and cache removed."
    else
        run rmdir "$DATA_DIR" 2>/dev/null || true
        log "History and configuration were kept."
    fi
    log "Downloaded media files were not touched."
    log "Fetchy uninstalled."
}

show_status() {
    data_paths
    if [ -x "$VENV/bin/python" ]; then
        _version=$("$VENV/bin/python" -c 'import fetchy; print(fetchy.installed_version())' 2>/dev/null || printf 'unknown')
        log "Installed:     yes ($_version)"
    else
        log "Installed:     no"
    fi
    if [ -n "$FETCHY_EMBEDDED_VERSION" ]; then
        log "Installer:     $FETCHY_VERSION (embedded Fetchy $FETCHY_EMBEDDED_VERSION)"
    else
        log "Installer:     $FETCHY_VERSION (source mode)"
    fi
    if js_runtime_ok; then
        log "JavaScript:    available"
    else
        log "JavaScript:    no runtime found (YouTube downloads may fail)"
    fi
    case ":$PATH:" in
        *":$BIN_DIR:"*) log "PATH:          $BIN_DIR is available" ;;
        *) log "PATH:          $BIN_DIR is not in the current PATH" ;;
    esac
    show_paths
}

hub() {
    while :; do
        printf '\nFetchy %s\n' "$FETCHY_VERSION"
        printf '  1) Install\n'
        printf '  2) Update\n'
        printf '  3) Uninstall\n'
        printf '  4) Status\n'
        printf '  5) Exit\n'
        printf '> '
        _choice=""
        IFS= read -r _choice || exit 0
        case "$_choice" in
            1) install_fetchy ;;
            2) update_fetchy ;;
            3) uninstall_fetchy ;;
            4) show_status ;;
            5|q|Q) exit 0 ;;
            *) log "Unknown choice." ;;
        esac
        printf '\nPress Enter to continue...'
        IFS= read -r _pause || exit 0
    done
}

main() {
    parse_args "$@"
    case "$COMMAND" in
        install) install_fetchy ;;
        update) update_fetchy ;;
        uninstall|remove) uninstall_fetchy ;;
        status) show_status ;;
        help) usage ;;
        "")
            if [ -t 0 ]; then
                hub
            else
                usage
                exit 2
            fi
            ;;
        *)
            usage >&2
            exit 2
            ;;
    esac
}

trap cleanup 0 1 2 15
main "$@"
exit 0
