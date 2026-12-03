#!/usr/bin/env bash
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNTIME_DIR="${MENTORKIT_RUNTIME_DIR:-$SCRIPT_DIR/../.mentorkit}"
PY=""
for candidate in "$RUNTIME_DIR/venv/bin/python" "$RUNTIME_DIR/venv/Scripts/python.exe" python3 python py; do
  if [[ -x "$candidate" ]] || command -v "$candidate" >/dev/null 2>&1; then PY="$candidate"; break; fi
done
[[ -n "$PY" ]] || { echo "Python no disponible. Ejecuta el instalador de MentorKit." >&2; exit 1; }
exec "$PY" "$SCRIPT_DIR/mentorkit.py" verify "$@"
