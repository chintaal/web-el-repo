#!/usr/bin/env bash
# Resolve a Python interpreter compatible with project constraints.
# Usage (source from another script):
#   source "$(dirname "$0")/resolve-python.sh"
#   PY=$(resolve_python 3.14)   # highest < 3.14  -> python3.12 or python3.11
#   PY=$(resolve_python 3.13)   # highest < 3.13  -> python3.12 or python3.11

resolve_python() {
  local max_exclusive="${1:-3.14}"
  local major="${max_exclusive%%.*}"
  local max_minor="${max_exclusive#*.}"
  local candidate ver cmaj cmin

  for candidate in python3.12 python3.11 python3.10; do
    if ! command -v "$candidate" >/dev/null 2>&1; then
      continue
    fi
    ver="$("$candidate" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
    cmaj="${ver%%.*}"
    cmin="${ver#*.}"
    if (( cmaj < major || (cmaj == major && cmin < max_minor) )); then
      echo "$candidate"
      return 0
    fi
  done

  return 1
}

poetry_use_python() {
  local project_dir=$1
  local max_exclusive=$2
  local py
  py="$(resolve_python "$max_exclusive")" || return 1
  (
    cd "$project_dir"
    poetry env use "$py" >/dev/null
    poetry env info --path >/dev/null
  )
  echo "$py"
}

poetry_python_version() {
  local project_dir=$1
  (
    cd "$project_dir"
    poetry run python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
  )
}

# Allow: ./scripts/resolve-python.sh 3.14
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  resolve_python "${1:-3.14}"
fi
