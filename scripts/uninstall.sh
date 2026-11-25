#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
DRY_RUN=0
PURGE=0

usage() {
    cat <<'EOF'
Usage: uninstall.sh [options]

Options:
  --dry-run   Print actions without changing the system
  --purge     Also remove Fetchy configuration, history database, and cache
              Downloaded media files are never removed.
  -h, --help  Show this help
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run) DRY_RUN=1 ;;
        --purge) PURGE=1 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

run() {
    if (( DRY_RUN )); then
        printf '[dry-run]'
        printf ' %q' "$@"
        printf '\n'
    else
        "$@"
    fi
}

DATA_HOME=${XDG_DATA_HOME:-$HOME/.local/share}
CACHE_HOME=${XDG_CACHE_HOME:-$HOME/.cache}
CONFIG_HOME=${XDG_CONFIG_HOME:-$HOME/.config}
DATA_DIR="$DATA_HOME/fetchy"
APPS_DIR="$DATA_HOME/applications"
VENV="$DATA_DIR/venv"
LAUNCHER="$HOME/.local/bin/fetchy"
DESKTOP_FILE="$APPS_DIR/fetchy.desktop"

run rm -f "$LAUNCHER" "$DESKTOP_FILE"
run rm -rf "$VENV"
run rmdir "$DATA_DIR" 2>/dev/null || true

if (( PURGE )); then
    run rm -rf "$CONFIG_HOME/fetchy" "$DATA_DIR" "$CACHE_HOME/fetchy"
    echo "Configuration, history database, and cache removed."
fi

echo "Downloaded media files were not touched."
echo "Fetchy uninstalled."
