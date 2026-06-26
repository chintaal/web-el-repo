#!/bin/bash

set -e  # Exit on error

# Get the directory where the script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"  # repo root (this script lives in scripts/)

# Poetry is installed to ~/.local/bin which is not always on PATH in
# non-interactive shells (e.g. when launched from a GUI or run-both.sh).
export PATH="$HOME/.local/bin:$PATH"

# Source root .env if available
if [[ -f "$SCRIPT_DIR/.env" ]]; then
    set -a; source "$SCRIPT_DIR/.env"; set +a
fi
# Source backend .env if available (overrides root)
if [[ -f "$SCRIPT_DIR/backend/.env" ]]; then
    set -a; source "$SCRIPT_DIR/backend/.env"; set +a
fi

cd "$SCRIPT_DIR/backend"

# Resolve config from env vars
BACKEND_PORT="${BACKEND_PORT:-8039}"
BACKEND_HOST="${BACKEND_HOST:-0.0.0.0}"

echo "📋 Checking backend prerequisites..."

# Check if poetry is installed
if ! command -v poetry &> /dev/null; then
    echo "❌ Poetry is not installed. Please install it first:"
    echo "   curl -sSL https://install.python-poetry.org | python3 -"
    exit 1
fi
echo "  ✓ Poetry found"

# Free the port if already occupied so we never get "Address already in use"
_pids=$(lsof -ti tcp:"$BACKEND_PORT" 2>/dev/null || true)
if [ -n "$_pids" ]; then
    echo "  ⚠️  Port $BACKEND_PORT in use — killing PID(s): $_pids"
    kill -9 $_pids 2>/dev/null || true
    sleep 0.4
fi

# Check if poetry virtual environment exists and is valid
VENV_PATH=$(poetry env info --path 2>/dev/null || echo "")

if [ -z "$VENV_PATH" ] || [ ! -d "$VENV_PATH" ]; then
    echo "  → Creating virtual environment..."
    poetry env use python3
fi

# Always run poetry install to ensure dependencies are up to date
echo "  → Installing/updating Python dependencies..."
poetry install --no-interaction

# Verify key dependencies are available
if ! poetry run python -c "import genanki" 2>/dev/null; then
    echo "  → Reinstalling dependencies (genanki not found)..."
    poetry install --no-interaction --sync
fi

echo "  ✓ Dependencies ready"
echo ""
echo "🚀 Starting FastAPI backend on http://${BACKEND_HOST}:${BACKEND_PORT}"
echo "   API docs: http://localhost:${BACKEND_PORT}/docs"
echo ""
poetry run uvicorn app.main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT" --reload
