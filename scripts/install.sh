#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
PROJECT_DIR=$(dirname "$SCRIPT_DIR")

DRY_RUN=0
ASSUME_YES=0
OS_RELEASE=/etc/os-release
WHEEL=""

usage() {
    cat <<'EOF'
Usage: install.sh [options]

Options:
  --dry-run            Print actions without changing the system
  --yes                Do not prompt before installing system packages
  --os-release FILE    Read distribut information from FILE (testing)
  --wheel FILE         Install a pre-built Fetchy wheel instead of the source tree
  -h, --help           Show this help
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run) DRY_RUN=1 ;;
        --yes) ASSUME_YES=1 ;;
        --os-release) OS_RELEASE=${2:?missing path}; shift ;;
        --wheel) WHEEL=${2:?missing wheel}; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

if [[ ! -r "$OS_RELEASE" ]]; then
    echo "Cannot read $OS_RELEASE; unsupported system." >&2
    exit 1
fi

read_value() {
    grep -E "^$1=" "$OS_RELEASE" 2>/dev/null | head -n1 | cut -d= -f2- | tr -d '"' || true
}

DISTRO_ID=$(read_value ID)
DISTRO_LIKE=$(read_value ID_LIKE)
FAMILY=""

case " $DISTRO_ID $DISTRO_LIKE " in
    *" arch "*) FAMILY=arch ;;
    *" debian "*|*" ubuntu "*|*" linuxmint "*) FAMILY=debian ;;
    *" fedora "*) FAMILY=fedora ;;
    *" opensuse"*|*" suse "*) FAMILY=opensuse ;;
    *" alpine "*) FAMILY=alpine ;;
    *) FAMILY=unsupported ;;
esac

if [[ "$FAMILY" == unsupported ]]; then
    echo "Unsupported distribution: ID=$DISTRO_ID ID_LIKE=$DISTRO_LIKE" >&2
    echo "Supported families: Arch, Debian/Ubuntu/Mint, Fedora, openSUSE, Alpine." >&2
    exit 1
fi

run() {
    if (( DRY_RUN )); then
        printf '[dry-run]'
        printf ' %q' "$@"
        printf '\n'
    else
        "$@"
    fi
}

run_shell_line() {
    if (( DRY_RUN )); then
        printf '[dry-run] %s\n' "$1"
    else
        bash -lc "$1"
    fi
}

DATA_HOME=${XDG_DATA_HOME:-$HOME/.local/share}
CACHE_HOME=${XDG_CACHE_HOME:-$HOME/.cache}
CONFIG_HOME=${XDG_CONFIG_HOME:-$HOME/.config}
DATA_DIR="$DATA_HOME/fetchy"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="$DATA_HOME/applications"
VENV="$DATA_DIR/venv"
LAUNCHER="$BIN_DIR/fetchy"
DESKTOP_FILE="$APPS_DIR/fetchy.desktop"

python_ok() {
    command -v python3 >/dev/null 2>&1 &&
        python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)' >/dev/null 2>&1
}

missing=""
python_ok || missing+=" python>=3.12"
command -v yt-dlp >/dev/null 2>&1 || missing+=" yt-dlp"
command -v ffmpeg >/dev/null 2>&1 || missing+=" ffmpeg"

if [[ -n "$missing" ]]; then
    echo "Missing dependencies:$missing"
    case "$FAMILY" in
        arch) PACKAGES=(python yt-dlp ffmpeg); PM_CMD=(sudo pacman -S --needed --noconfirm) ;;
        debian) PACKAGES=(python3 python3-venv python3-pip yt-dlp ffmpeg); PM_CMD=(sudo apt-get install -y) ;;
        fedora) PACKAGES=(python3 python3-pip yt-dlp ffmpeg); PM_CMD=(sudo dnf install -y) ;;
        opensuse) PACKAGES=(python3 python3-venv python3-pip yt-dlp ffmpeg); PM_CMD=(sudo zypper --non-interactive install) ;;
        alpine) PACKAGES=(python3 py3-pip yt-dlp ffmpeg); PM_CMD=(sudo apk add) ;;
    esac

    echo "Suggested packages: ${PACKAGES[*]}"
    install_packages=0
    if (( ASSUME_YES || DRY_RUN )); then
        install_packages=1
    else
        read -r -p "Install missing system packages now? [y/N] " answer
        [[ "$answer" =~ ^[Yy]$ ]] && install_packages=1
    fi
    if (( install_packages )); then
        if [[ "$FAMILY" == debian ]]; then
            run_shell_line "sudo apt-get update"
        fi
        run "${PM_CMD[@]}" "${PACKAGES[@]}"
    else
        echo "Install the missing tools manually and rerun this installer." >&2
        exit 1
    fi
fi

if (( ! DRY_RUN )) && ! python_ok; then
    echo "Python 3.12 or newer is required." >&2
    exit 1
fi

run mkdir -p "$DATA_DIR" "$BIN_DIR" "$APPS_DIR"
run python3 -m venv "$VENV"
run "$VENV/bin/python" -m pip install --upgrade pip
if [[ -n "$WHEEL" ]]; then
    run "$VENV/bin/python" -m pip install "$WHEEL"
else
    run "$VENV/bin/python" -m pip install "$PROJECT_DIR"
fi
run ln -sfn "$VENV/bin/fetchy" "$LAUNCHER"

DESKTOP_CONTENT="[Desktop Entry]
Type=Application
Name=Fetchy
Comment=Download YouTube video and audio
Exec=$LAUNCHER
Terminal=true
Categories=AudioVideo;Network;"

if (( DRY_RUN )); then
    printf '[dry-run] write %s:\n%s\n' "$DESKTOP_FILE" "$DESKTOP_CONTENT"
else
    printf '%s\n' "$DESKTOP_CONTENT" > "$DESKTOP_FILE"
    chmod +x "$LAUNCHER" 2>/dev/null || true
fi

echo
echo "Fetchy installed."
echo "Run: $LAUNCHER"
echo "Add $BIN_DIR to PATH if it is not already there."
echo "Configuration: $CONFIG_HOME/fetchy/config.toml"
echo "History: $DATA_DIR/history.sqlite3"
echo "Cache/logs: $CACHE_HOME/fetchy"
echo "Uninstall with: $SCRIPT_DIR/uninstall.sh"
