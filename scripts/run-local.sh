#!/usr/bin/env bash
# Cogito — full native local dev (no Docker)
set -euo pipefail

# macOS ships bash 3.2 — associative arrays need bash 4+
if (( ${BASH_VERSINFO[0]:-0} < 4 )); then
  for _bash in /opt/homebrew/bin/bash /usr/local/bin/bash; do
    if [[ -x "$_bash" ]]; then
      exec "$_bash" "$0" "$@"
    fi
  done
  echo "❌ bash 4+ required (associative arrays). Install: brew install bash" >&2
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
export PATH="$HOME/.local/bin:$PATH"
# shellcheck source=resolve-python.sh
source "$REPO_ROOT/scripts/resolve-python.sh"

LOG_DIR="$REPO_ROOT/logs/local-dev"
mkdir -p "$LOG_DIR"

_bold() { printf '\033[1m%s\033[0m\n' "$*"; }
_info() { printf '  %s\n' "$*"; }
_ok()   { printf '  ✓ %s\n' "$*"; }
_warn() { printf '  ⚠️  %s\n' "$*"; }
_err()  { printf '  ❌ %s\n' "$*" >&2; }

declare -A SVC_PID=() SVC_PORT=() SVC_HEALTH_URL=() SVC_START_DIR=() SVC_START_CMD=() SVC_LOG=()
MAX_START_RETRIES=3
WATCHDOG_INTERVAL=30

cleanup() {
  echo ""
  _bold "Stopping native services..."
  for name in "${!SVC_PID[@]}"; do
    stop_service "$name"
  done
  exit 0
}
trap cleanup INT TERM

stop_service() {
  local name=$1
  local pid="${SVC_PID[$name]:-}"
  [[ -z "$pid" ]] && return 0
  pkill -P "$pid" 2>/dev/null || true
  kill "$pid" 2>/dev/null || true
  SVC_PID[$name]=""
}

free_port() {
  local port=$1 pids
  pids=$(lsof -ti tcp:"$port" 2>/dev/null || true)
  if [[ -n "$pids" ]]; then
    _warn "Port $port in use — killing PID(s): $pids"
    kill -9 $pids 2>/dev/null || true
    sleep 0.5
  fi
}

port_open() { (echo >/dev/tcp/"$1"/"$2") 2>/dev/null; }
url_healthy() { curl -sf --max-time 3 "$1" >/dev/null 2>&1; }

wait_healthy() {
  local url=$1 label=$2 max=${3:-45} interval=${4:-2} i
  for ((i=1; i<=max; i++)); do
    url_healthy "$url" && return 0
    if (( i % 5 == 0 )); then _info "Waiting for ${label}... ($i/$max)"; fi
    sleep "$interval"
  done
  return 1
}

register_service() {
  local name=$1 port=$2 health_url=$3 dir=$4 cmd=$5 log=$6
  SVC_PORT[$name]=$port; SVC_HEALTH_URL[$name]=$health_url
  SVC_START_DIR[$name]=$dir; SVC_START_CMD[$name]=$cmd; SVC_LOG[$name]=$log
}

start_service() {
  local name=$1
  local port="${SVC_PORT[$name]:-}"
  local dir="${SVC_START_DIR[$name]:-}"
  local cmd="${SVC_START_CMD[$name]:-}"
  local log="${SVC_LOG[$name]:-}"
  stop_service "$name"
  free_port "$port"
  sleep 0.3
  _info "Starting ${name} on :${port}..."
  (cd "$dir" && eval "$cmd") >"$LOG_DIR/$log" 2>&1 &
  SVC_PID[$name]=$!
  _ok "${name} started (PID ${SVC_PID[$name]}, log: logs/local-dev/${log})"
}

show_service_errors() {
  local name=$1
  local log="${SVC_LOG[$name]:-}"
  _err "${name} failed. Recent log output:"
  tail -n 40 "$LOG_DIR/$log" >&2 || true
  if grep -qE 'ModuleNotFoundError|ImportError|SyntaxError' "$LOG_DIR/$log" 2>/dev/null; then
    _err "Import/dependency error detected — check Poetry env Python version (need 3.11 or 3.12, not 3.14)."
  fi
}

ensure_service_ready() {
  local name=$1
  local url="${SVC_HEALTH_URL[$name]:-}"
  local attempt=1
  while (( attempt <= MAX_START_RETRIES )); do
    start_service "$name"
    sleep 2
    if wait_healthy "$url" "$name" 45 2; then
      _ok "${name} is healthy"
      return 0
    fi
    _warn "${name} not ready (attempt ${attempt}/${MAX_START_RETRIES})"
    show_service_errors "$name"
    attempt=$((attempt + 1))
  done
  show_service_errors "$name"
  exit 1
}

watchdog() {
  for name in "${!SVC_HEALTH_URL[@]}"; do
    local url="${SVC_HEALTH_URL[$name]:-}"
    local pid="${SVC_PID[$name]:-}"
    if [[ -z "$pid" ]] || ! kill -0 "$pid" 2>/dev/null; then
      _warn "Watchdog: $name process gone — restarting"
      ensure_service_ready "$name"; continue
    fi
    if ! url_healthy "$url"; then
      _warn "Watchdog: $name unhealthy — restarting"
      ensure_service_ready "$name"
    fi
  done
}

_bold "Cogito — native local dev (no Docker)"
echo "======================================"
echo ""

[[ -f "$REPO_ROOT/envs/local.env" ]] || { _err "Missing envs/local.env"; exit 1; }
./scripts/switch-env.sh local
set -a; source "$REPO_ROOT/.env"; set +a

BACKEND_PORT="${BACKEND_PORT:-8039}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
DI_PORT="${DI_PORT:-8040}"
ANKI_PORT="${ANKI_SVC_PORT:-8060}"
DOCLING_PORT="${DOCLING_SERVE_PORT:-5001}"
DB_URL="${DATABASE_URL:-}"
[[ -n "$DB_URL" ]] || { _err "DATABASE_URL not set"; exit 1; }

_bold "Freeing app ports..."
for p in "$FRONTEND_PORT" "$BACKEND_PORT" "$DI_PORT" "$ANKI_PORT"; do free_port "$p"; done

_bold "Checking prerequisites..."
for c in poetry npm node curl; do command -v "$c" >/dev/null || { _err "$c not installed"; exit 1; }; _ok "$c found"; done

PY_BACKEND="$(resolve_python 3.14)" || { _err "Need Python 3.11 or 3.12 for backend (not 3.13/3.14). brew install python@3.12"; exit 1; }
PY_DI="$(resolve_python 3.13)" || { _err "Need Python 3.11 or 3.12 for document-intelligence. brew install python@3.12"; exit 1; }
PY_ANKI="$(resolve_python 3.14)" || { _err "Need Python 3.11 or 3.12 for anki-svc. brew install python@3.12"; exit 1; }
_ok "Python backend: ${PY_BACKEND} ($(${PY_BACKEND} --version))"
_ok "Python DI:      ${PY_DI} ($(${PY_DI} --version))"
_ok "Python anki-svc: ${PY_ANKI} ($(${PY_ANKI} --version))"

if command -v ffmpeg >/dev/null 2>&1; then _ok "ffmpeg found (Coursito audio)"; else _warn "ffmpeg missing — Coursito YouTube audio may fail (brew install ffmpeg)"; fi

if command -v tesseract >/dev/null 2>&1; then _ok "tesseract found"; else _warn "tesseract missing — OCR disabled"; export DI_TESSERACT_ENABLED=false; fi
if url_healthy "http://localhost:${DOCLING_PORT}/health"; then _ok "docling-serve on :$DOCLING_PORT"; else
  _warn "docling-serve not on :$DOCLING_PORT — geometry/Tesseract only"; export DI_DOCLING_SERVE_URL=; export DI_MINERU_API_URL=
fi

_bold "Checking PostgreSQL..."
DB_USER=$(echo "$DB_URL" | sed -E 's|.*://([^:]+):.*|\1|')
DB_PASS=$(echo "$DB_URL" | sed -E 's|.*://[^:]+:([^@]+)@.*|\1|')
DB_HOST=$(echo "$DB_URL" | sed -E 's|.*@([^:/]+)[:/].*|\1|')
DB_PORT=$(echo "$DB_URL" | sed -E 's|.*:([0-9]+)/.*|\1|')
DB_NAME=$(echo "$DB_URL" | sed -E 's|.*/([^/]+)$|\1|')

try_start_postgres() {
  [[ "${OSTYPE:-}" == darwin* ]] && command -v brew >/dev/null || return 1
  for svc in postgresql@18 postgresql@17 postgresql@16 postgresql@15 postgresql; do
    brew services list 2>/dev/null | grep -qE "^${svc}[[:space:]]" || continue
    brew services start "$svc" >/dev/null 2>&1 || true; sleep 3
    port_open "$DB_HOST" "$DB_PORT" && return 0
  done
  return 1
}

if ! port_open "$DB_HOST" "$DB_PORT"; then try_start_postgres || true; fi
if ! port_open "$DB_HOST" "$DB_PORT"; then
  _err "PostgreSQL not running at $DB_HOST:$DB_PORT"
  _info "macOS: brew install postgresql@18 && brew services start postgresql@18"
  exit 1
fi
_ok "PostgreSQL on $DB_HOST:$DB_PORT"

check_db_connection() {
  cd "$REPO_ROOT/backend"
  poetry run python -c "import psycopg2; c=psycopg2.connect('$DB_URL'); c.close()" 2>/dev/null
}

ensure_db_user_and_db() {
  command -v psql >/dev/null || return 1
  for su in postgres "$USER"; do
    PGPASSWORD="" psql -U "$su" -d postgres -h "$DB_HOST" -p "$DB_PORT" -c "SELECT 1" >/dev/null 2>&1 || continue
    PGPASSWORD="" psql -U "$su" -d postgres -h "$DB_HOST" -p "$DB_PORT" -v ON_ERROR_STOP=1 <<-SQL >/dev/null 2>&1 || true
DO \$\$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='${DB_USER}') THEN CREATE USER ${DB_USER} WITH PASSWORD '${DB_PASS}'; END IF; END \$\$;
SQL
    local exists=$(PGPASSWORD="" psql -U "$su" -d postgres -h "$DB_HOST" -p "$DB_PORT" -tAc "SELECT 1 FROM pg_database WHERE datname='${DB_NAME}';" 2>/dev/null | tr -d '[:space:]')
    [[ "$exists" != "1" ]] && PGPASSWORD="" psql -U "$su" -d postgres -h "$DB_HOST" -p "$DB_PORT" <<-SQL >/dev/null 2>&1 || true
CREATE DATABASE ${DB_NAME} OWNER ${DB_USER}; GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${DB_USER};
SQL
    PGPASSWORD="" psql -U "$su" -d "$DB_NAME" -h "$DB_HOST" -p "$DB_PORT" -c "GRANT ALL ON SCHEMA public TO ${DB_USER};" >/dev/null 2>&1 || true
    return 0
  done
  return 1
}

if ! check_db_connection; then
  _warn "Creating DB user/database if possible..."
  ensure_db_user_and_db || true
  check_db_connection || { _err "DB connection failed"; exit 1; }
fi
_ok "Database OK ($DB_USER@$DB_HOST:$DB_PORT/$DB_NAME)"

_bold "Installing dependencies..."
install_poetry_project() {
  local dir=$1 py=$2 label=$3
  _info "${label}: poetry env use ${py}..."
  (
    cd "$dir"
    poetry env use "$py"
    poetry install --no-interaction
  )
  _ok "${label} dependencies ready"
}

install_poetry_project "$REPO_ROOT/backend" "$PY_BACKEND" "backend"
install_poetry_project "$REPO_ROOT/document-intelligence" "$PY_DI" "document-intelligence"
install_poetry_project "$REPO_ROOT/anki-svc" "$PY_ANKI" "anki-svc"
cd "$REPO_ROOT/frontend" && npm install
mkdir -p "$REPO_ROOT/backend/uploads/books" "$REPO_ROOT/document-intelligence/temp" "$REPO_ROOT/document-intelligence/cache"
_ok "All dependencies installed"

_bold "Verifying Python imports..."
(
  cd "$REPO_ROOT/document-intelligence"
  poetry run python -c "from di.main import app"
) && _ok "document-intelligence imports OK"
(
  cd "$REPO_ROOT/anki-svc"
  poetry run python -c "from app.main import app"
) && _ok "anki-svc imports OK"
(
  cd "$REPO_ROOT/backend"
  poetry run python -c "from app.main import app; from pydub import AudioSegment"
) && _ok "backend imports OK (incl. pydub/Coursito)"

_bold "Running migrations..."
cd "$REPO_ROOT/backend" && poetry run alembic upgrade head
_ok "Schema up to date"

_bold "Starting services..."
POETRY_RUN='export PATH="$HOME/.local/bin:$PATH" && poetry run'
register_service "document-intelligence" "$DI_PORT" "http://127.0.0.1:${DI_PORT}/health" "$REPO_ROOT/document-intelligence" "$POETRY_RUN uvicorn di.main:app --host 0.0.0.0 --port ${DI_PORT} --reload" "document-intelligence.log"
register_service "anki-svc" "$ANKI_PORT" "http://127.0.0.1:${ANKI_PORT}/healthz" "$REPO_ROOT/anki-svc" "$POETRY_RUN uvicorn app.main:app --host 0.0.0.0 --port ${ANKI_PORT} --reload" "anki-svc.log"
register_service "backend" "$BACKEND_PORT" "http://127.0.0.1:${BACKEND_PORT}/health" "$REPO_ROOT/backend" "$POETRY_RUN uvicorn app.main:app --host 0.0.0.0 --port ${BACKEND_PORT} --reload" "backend.log"
register_service "frontend" "$FRONTEND_PORT" "http://127.0.0.1:${FRONTEND_PORT}/" "$REPO_ROOT/frontend" "export VITE_API_URL=${VITE_API_URL:-http://localhost:${BACKEND_PORT}} && npm run dev -- --port ${FRONTEND_PORT}" "frontend.log"

for svc in document-intelligence anki-svc backend frontend; do ensure_service_ready "$svc"; done

echo ""
_bold "✅ Cogito running (native, no Docker)"
_info "Frontend  http://localhost:${FRONTEND_PORT}"
_info "Backend   http://localhost:${BACKEND_PORT}/docs"
_info "DI        http://localhost:${DI_PORT}"
_info "Anki svc  http://localhost:${ANKI_PORT}"
_info "Logs      tail -f logs/local-dev/*.log"
_info "Ctrl+C stops all services"
echo ""

while true; do sleep "$WATCHDOG_INTERVAL"; watchdog; done
