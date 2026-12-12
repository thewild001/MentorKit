#!/usr/bin/env bash
# Backward-compatible entry point. The supported installer is bootstrap.sh.
set -euo pipefail

REPO="thewild001/MentorKit"
BRANCH="${MENTORKIT_BRANCH:-main}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -f "$SCRIPT_DIR/bootstrap.sh" ]]; then
    exec bash "$SCRIPT_DIR/bootstrap.sh" "$@"
fi

command -v curl >/dev/null 2>&1 || {
    echo "MentorKit requiere curl para descargar el bootstrap." >&2
    exit 1
}

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
URL="https://raw.githubusercontent.com/$REPO/$BRANCH/bootstrap.sh"
curl -fsSL --retry 3 --retry-delay 2 "$URL" -o "$TMP/bootstrap.sh"
[[ -s "$TMP/bootstrap.sh" ]] || {
    echo "No se pudo descargar el bootstrap oficial de MentorKit." >&2
    exit 1
}
bash "$TMP/bootstrap.sh" "$@"
