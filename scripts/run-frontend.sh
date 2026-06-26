#!/bin/bash

set -e  # Exit on error

# Get the directory where the script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"  # repo root (this script lives in scripts/)

# Source root .env if available
if [[ -f "$SCRIPT_DIR/.env" ]]; then
    set -a; source "$SCRIPT_DIR/.env"; set +a
fi
# Source frontend .env if available (overrides root)
if [[ -f "$SCRIPT_DIR/frontend/.env" ]]; then
    set -a; source "$SCRIPT_DIR/frontend/.env"; set +a
fi

cd "$SCRIPT_DIR/frontend"

# Resolve config from env vars
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
VITE_API_URL="${VITE_API_URL:-http://localhost:${BACKEND_PORT:-8039}}"
export VITE_API_URL

echo "📋 Checking frontend prerequisites..."

# Check if npm is installed
if ! command -v npm &> /dev/null; then
    echo "❌ npm is not installed. Please install Node.js first."
    exit 1
fi
echo "  ✓ npm found"

# Free the port if already occupied
_pids=$(lsof -ti tcp:"$FRONTEND_PORT" 2>/dev/null || true)
if [ -n "$_pids" ]; then
    echo "  ⚠️  Port $FRONTEND_PORT in use — killing PID(s): $_pids"
    kill -9 $_pids 2>/dev/null || true
    sleep 0.4
fi

# Check if node_modules exists, if not run npm install
if [ ! -d "node_modules" ]; then
    echo "  → Installing npm dependencies..."
    npm install
else
    echo "  ✓ node_modules exists"
fi

echo ""
echo "🚀 Starting SvelteKit frontend on http://localhost:${FRONTEND_PORT}"
echo "   Backend API: ${VITE_API_URL}"
echo ""
npm run dev -- --port "$FRONTEND_PORT"
