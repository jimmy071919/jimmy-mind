#!/usr/bin/env bash
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

export PYTHONDONTWRITEBYTECODE=1
export UV_CACHE_DIR="$DIR/.uv-cache"

if command -v uv >/dev/null 2>&1; then
  exec uv run --no-project --no-cache --offline python -B "$DIR/server.py" "$@"
else
  exec python3 -B "$DIR/server.py" "$@"
fi
