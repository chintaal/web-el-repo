#!/usr/bin/env bash
# =============================================================================
# Switch environment profile
# =============================================================================
# Usage:
#   ./scripts/switch-env.sh local        # Local development (default)
#   ./scripts/switch-env.sh docker       # Docker Compose
#   ./scripts/switch-env.sh production   # GCP Cloud Run (edit values first!)
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"  # repo root (this script lives in scripts/)
ENVS_DIR="$SCRIPT_DIR/envs"
ROOT_ENV="$SCRIPT_DIR/.env"
CURRENT_PROFILE_FILE="$ENVS_DIR/.current-profile"

PROFILE="${1:-}"
SAVE_CURRENT="${SWITCH_ENV_SAVE_CURRENT:-0}"

if [[ -z "$PROFILE" ]]; then
    echo "Usage: ./scripts/switch-env.sh <local|docker-db|docker|production>"
    echo ""
    echo "Available profiles:"
    for f in "$ENVS_DIR"/*.env; do
        name=$(basename "$f" .env)
        echo "  - $name"
    done
    exit 1
fi

SOURCE="$ENVS_DIR/${PROFILE}.env"

if [[ ! -f "$SOURCE" ]]; then
    echo "❌ Profile '$PROFILE' not found at $SOURCE"
    echo ""
    echo "Available profiles:"
    for f in "$ENVS_DIR"/*.env; do
        name=$(basename "$f" .env)
        echo "  - $name"
    done
    exit 1
fi

# Persist the currently active profile before switching (opt-in).
# Default is OFF to avoid surprising rewrites of envs/<profile>.env.
if [[ "$SAVE_CURRENT" == "1" && -f "$ROOT_ENV" ]]; then
    PREV_PROFILE="$(grep '^ENVIRONMENT=' "$ROOT_ENV" 2>/dev/null | cut -d= -f2- || true)"
    if [[ -z "$PREV_PROFILE" && -f "$CURRENT_PROFILE_FILE" ]]; then
        PREV_PROFILE="$(tr -d '\n' < "$CURRENT_PROFILE_FILE")"
    fi

    if [[ -n "$PREV_PROFILE" && -f "$ENVS_DIR/${PREV_PROFILE}.env" ]]; then
        cp "$ROOT_ENV" "$ENVS_DIR/${PREV_PROFILE}.env"
        echo "💾 Saved current '$PREV_PROFILE' values back to envs/${PREV_PROFILE}.env"
    fi
fi

# Copy selected profile to root .env
cp "$SOURCE" "$ROOT_ENV"
echo "$PROFILE" > "$CURRENT_PROFILE_FILE"
echo "✅ Switched to '$PROFILE' environment"
echo "   Copied $SOURCE → .env"

# Generate service-level .env files from root
# Backend: extract backend-relevant variables (never hardcode service URLs in code)
grep -E "^(DATABASE_URL|POSTGRES_|ENVIRONMENT|BACKEND_|ALLOWED_ORIGINS|UPLOAD_DIR|MAX_UPLOAD_SIZE|GCP_|GCS_|STORAGE_|PDF_|DEFAULT_DECK_NAME|APP_NAME|DEBUG|DOCUMENT_INTELLIGENCE_URL|DI_|LLM_|ANKICONNECT_|OPENAI_|ANTHROPIC_|GEMINI_)" "$ROOT_ENV" > "$SCRIPT_DIR/backend/.env" 2>/dev/null || true
echo "   Generated backend/.env"

# Frontend: extract frontend-relevant variables
grep -E "^(VITE_API_URL|VITE_SUPABASE_URL|VITE_SUPABASE_ANON_KEY|ORIGIN|FRONTEND_PORT|PRIVATE_API_URL)=" "$ROOT_ENV" > "$SCRIPT_DIR/frontend/.env" 2>/dev/null || true
echo "   Generated frontend/.env"

# Document Intelligence: subset for native `make di-dev` (reads document-intelligence/.env)
grep -E "^(DI_|ENVIRONMENT)=" "$ROOT_ENV" > "$SCRIPT_DIR/document-intelligence/.env" 2>/dev/null || true
if ! grep -q '^DI_PORT=' "$SCRIPT_DIR/document-intelligence/.env" 2>/dev/null; then
  echo "DI_PORT=8040" >> "$SCRIPT_DIR/document-intelligence/.env"
fi
echo "   Generated document-intelligence/.env"

echo ""
echo "🔧 Active configuration:"
echo "   ENVIRONMENT=$(grep '^ENVIRONMENT=' "$ROOT_ENV" | cut -d= -f2)"
echo "   DATABASE_URL=$(grep '^DATABASE_URL=' "$ROOT_ENV" | cut -d= -f2 | sed 's/:[^@]*@/:***@/')"
echo "   BACKEND_PORT=$(grep '^BACKEND_PORT=' "$ROOT_ENV" | cut -d= -f2)"
echo "   FRONTEND_PORT=$(grep '^FRONTEND_PORT=' "$ROOT_ENV" | cut -d= -f2)"
echo "   VITE_API_URL=$(grep '^VITE_API_URL=' "$ROOT_ENV" | cut -d= -f2)"
echo "   DOCUMENT_INTELLIGENCE_URL=$(grep '^DOCUMENT_INTELLIGENCE_URL=' "$ROOT_ENV" 2>/dev/null | cut -d= -f2- || echo '(unset)')"
