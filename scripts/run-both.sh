#!/bin/bash

set -e  # Exit on error

echo "🚀 Starting Textbook Tools"
echo "========================"
echo ""

# Get the directory where the script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"  # repo root (this script lives in scripts/)
cd "$SCRIPT_DIR"

# Source root .env if available
if [[ -f "$SCRIPT_DIR/.env" ]]; then
    set -a; source "$SCRIPT_DIR/.env"; set +a
fi
# Source backend .env if available (overrides root)
if [[ -f "$SCRIPT_DIR/backend/.env" ]]; then
    set -a; source "$SCRIPT_DIR/backend/.env"; set +a
fi

# Resolve config from env vars
BACKEND_PORT="${BACKEND_PORT:-8039}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "Stopping services..."
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
    exit
}

trap cleanup INT TERM

# ============================================
# Free ports if already in use
# ============================================

# Kill any process occupying the backend or frontend ports so we get a clean
# start instead of crashing with "Address already in use".
free_port() {
    local port=$1
    local pids
    pids=$(lsof -ti tcp:"$port" 2>/dev/null || true)
    if [ -n "$pids" ]; then
        echo "  ⚠️  Port $port in use — killing PID(s): $pids"
        kill -9 $pids 2>/dev/null || true
        sleep 0.5  # give the kernel a moment to release the socket
    fi
}

free_port "$BACKEND_PORT"   # FastAPI backend
free_port "$FRONTEND_PORT"   # SvelteKit frontend (Vite default)

# ============================================
# Database setup / health check
# ============================================

echo "🗄️  Checking database..."

# Parse DATABASE_URL from backend .env or fall back to config default
DB_URL=""
if [ -f "$SCRIPT_DIR/backend/.env" ]; then
    DB_URL=$(grep -E "^DATABASE_URL=" "$SCRIPT_DIR/backend/.env" | cut -d'=' -f2- | tr -d '"' | tr -d "'")
fi
if [ -z "$DB_URL" ]; then
    DB_URL="${DATABASE_URL:-}"
fi
if [ -z "$DB_URL" ]; then
    echo "  ❌ DATABASE_URL not set. Create a .env file (see .env.example)"
    exit 1
fi

# Extract connection parts from the URL
# Expected format: postgresql://user:pass@host:port/dbname
DB_USER=$(echo "$DB_URL" | sed -E 's|.*://([^:]+):.*|\1|')
DB_PASS=$(echo "$DB_URL" | sed -E 's|.*://[^:]+:([^@]+)@.*|\1|')
DB_HOST=$(echo "$DB_URL" | sed -E 's|.*@([^:/]+)[:/].*|\1|')
DB_PORT=$(echo "$DB_URL" | sed -E 's|.*:([0-9]+)/.*|\1|')
DB_NAME=$(echo "$DB_URL" | sed -E 's|.*/([^/]+)$|\1|')

# Verify psql is available for health checks
PSQL_CMD=""
if command -v psql &> /dev/null; then
    PSQL_CMD="psql"
fi

check_db_connection() {
    if [ -z "$PSQL_CMD" ]; then
        # Fall back to a Python check using the poetry venv
        cd "$SCRIPT_DIR/backend"
        poetry run python -c "
import sys, psycopg2
try:
    conn = psycopg2.connect(\"$DB_URL\")
    conn.close()
    sys.exit(0)
except Exception as e:
    print(f'DB error: {e}', file=sys.stderr)
    sys.exit(1)
" 2>/dev/null
        return $?
    else
        PGPASSWORD="$DB_PASS" "$PSQL_CMD" -U "$DB_USER" -d "$DB_NAME" -h "$DB_HOST" -p "$DB_PORT" -c "SELECT 1" > /dev/null 2>&1
        return $?
    fi
}

# Check if PostgreSQL is reachable at all (any user)
pg_accepting_connections() {
    # Try TCP connection to the port
    (echo >/dev/tcp/"$DB_HOST"/"$DB_PORT") 2>/dev/null
    return $?
}

if ! pg_accepting_connections; then
    echo "  ❌ PostgreSQL is not reachable at $DB_HOST:$DB_PORT"
    echo "     Please ensure PostgreSQL is running. If using Docker:"
    echo "       docker run -d --name postgres-dev -e POSTGRES_USER=$DB_USER \\"
    echo "         -e POSTGRES_PASSWORD=$DB_PASS -e POSTGRES_DB=$DB_NAME \\"
    echo "         -p 5432:5432 postgres:18-alpine"
    echo "     Or start the docker-compose stack: docker-compose up -d postgres"
    exit 1
fi

echo "  ✓ PostgreSQL is reachable at $DB_HOST:$DB_PORT"

# Detect which admin connection (if any) we can use to create roles/databases
ADMIN_URL=""
ADMIN_DB_CONTAINER=""

# Check if we're using a Docker container exposing port 5432
if command -v docker &> /dev/null || command -v sudo &> /dev/null; then
    # Try to find a running postgres container
    DOCKER_CMD=""
    if docker ps &>/dev/null 2>&1; then
        DOCKER_CMD="docker"
    elif sudo docker ps &>/dev/null 2>&1; then
        DOCKER_CMD="sudo docker"
    fi

    if [ -n "$DOCKER_CMD" ]; then
        ADMIN_DB_CONTAINER=$($DOCKER_CMD ps --filter "publish=5432" --format "{{.Names}}" 2>/dev/null | head -1)
    fi
fi

ensure_db_user_and_db() {
    local created=0

    if [ -n "$ADMIN_DB_CONTAINER" ]; then
        # Get superuser from the container env
        SUPER_USER=$($DOCKER_CMD inspect "$ADMIN_DB_CONTAINER" --format '{{range .Config.Env}}{{println .}}{{end}}' 2>/dev/null | grep POSTGRES_USER | cut -d= -f2)
        SUPER_PASS=$($DOCKER_CMD inspect "$ADMIN_DB_CONTAINER" --format '{{range .Config.Env}}{{println .}}{{end}}' 2>/dev/null | grep POSTGRES_PASSWORD | cut -d= -f2)
        [ -z "$SUPER_USER" ] && SUPER_USER="postgres"

        # Create user if not exists
        $DOCKER_CMD exec "$ADMIN_DB_CONTAINER" psql -U "$SUPER_USER" -d postgres \
            -c "DO \$\$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='$DB_USER') THEN CREATE USER $DB_USER WITH PASSWORD '$DB_PASS'; END IF; END \$\$;" > /dev/null 2>&1 && created=1

        # Create database if not exists
        DB_EXISTS=$($DOCKER_CMD exec "$ADMIN_DB_CONTAINER" psql -U "$SUPER_USER" -d postgres -tAc \
            "SELECT 1 FROM pg_database WHERE datname='$DB_NAME';" 2>/dev/null | tr -d '[:space:]')
        if [ "$DB_EXISTS" != "1" ]; then
            $DOCKER_CMD exec "$ADMIN_DB_CONTAINER" psql -U "$SUPER_USER" -d postgres \
                -c "CREATE DATABASE $DB_NAME OWNER $DB_USER;" > /dev/null 2>&1
            $DOCKER_CMD exec "$ADMIN_DB_CONTAINER" psql -U "$SUPER_USER" -d postgres \
                -c "GRANT ALL PRIVILEGES ON DATABASE $DB_NAME TO $DB_USER;" > /dev/null 2>&1
            created=1
        fi

        # Ensure schema privileges for existing databases
        $DOCKER_CMD exec "$ADMIN_DB_CONTAINER" psql -U "$SUPER_USER" -d "$DB_NAME" \
            -c "GRANT ALL ON SCHEMA public TO $DB_USER;" > /dev/null 2>&1

        return $created
    fi

    # Fallback: try local psql with postgres superuser
    if [ -n "$PSQL_CMD" ]; then
        for SU in postgres "$USER"; do
            if PGPASSWORD="" "$PSQL_CMD" -U "$SU" -d postgres -h "$DB_HOST" -p "$DB_PORT" -c "SELECT 1" > /dev/null 2>&1; then
                PGPASSWORD="" "$PSQL_CMD" -U "$SU" -d postgres -h "$DB_HOST" -p "$DB_PORT" \
                    -c "DO \$\$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='$DB_USER') THEN CREATE USER $DB_USER WITH PASSWORD '$DB_PASS'; END IF; END \$\$;" > /dev/null 2>&1
                DB_EXISTS=$(PGPASSWORD="" "$PSQL_CMD" -U "$SU" -d postgres -h "$DB_HOST" -p "$DB_PORT" -tAc \
                    "SELECT 1 FROM pg_database WHERE datname='$DB_NAME';" 2>/dev/null | tr -d '[:space:]')
                if [ "$DB_EXISTS" != "1" ]; then
                    PGPASSWORD="" "$PSQL_CMD" -U "$SU" -d postgres -h "$DB_HOST" -p "$DB_PORT" \
                        -c "CREATE DATABASE $DB_NAME OWNER $DB_USER;" > /dev/null 2>&1
                    PGPASSWORD="" "$PSQL_CMD" -U "$SU" -d postgres -h "$DB_HOST" -p "$DB_PORT" \
                        -c "GRANT ALL PRIVILEGES ON DATABASE $DB_NAME TO $DB_USER;" > /dev/null 2>&1
                fi
                return 0
            fi
        done
    fi

    return 1
}

if ! check_db_connection; then
    echo "  ⚠️  Cannot connect as '$DB_USER' to '$DB_NAME'. Attempting to create user/database..."
    if ensure_db_user_and_db; then
        echo "  ✓ Database user and database created/verified"
    else
        echo "  ⚠️  Could not auto-create user/database. Attempting to proceed anyway..."
        echo "     If startup fails, manually run:"
        echo "       CREATE USER $DB_USER WITH PASSWORD '$DB_PASS';"
        echo "       CREATE DATABASE $DB_NAME OWNER $DB_USER;"
    fi

    # Re-check after attempted fix
    if check_db_connection; then
        echo "  ✓ Database connection verified"
    else
        echo "  ❌ Database connection still failing for user '$DB_USER' on '$DB_HOST:$DB_PORT/$DB_NAME'"
        echo "     Please fix the database credentials and try again."
        exit 1
    fi
else
    echo "  ✓ Database connection verified ($DB_USER@$DB_HOST:$DB_PORT/$DB_NAME)"
fi

# ============================================
# Check prerequisites
# ============================================

echo "📋 Checking prerequisites..."

# Check if poetry is installed
if ! command -v poetry &> /dev/null; then
    echo "❌ Poetry is not installed. Please install it first:"
    echo "   curl -sSL https://install.python-poetry.org | python3 -"
    exit 1
fi
echo "  ✓ Poetry found"

# Check if npm is installed
if ! command -v npm &> /dev/null; then
    echo "❌ npm is not installed. Please install Node.js first."
    exit 1
fi
echo "  ✓ npm found"

# ============================================
# Backend setup
# ============================================

echo ""
echo "📦 Setting up backend..."

cd "$SCRIPT_DIR/backend"

# Use Python 3.11/3.12 — not system python3 (often 3.13+ which breaks pydub/litellm)
# shellcheck source=resolve-python.sh
source "$SCRIPT_DIR/scripts/resolve-python.sh"
PY_BACKEND="$(resolve_python 3.14)" || { echo "❌ Need Python 3.11 or 3.12. brew install python@3.12"; exit 1; }
poetry env use "$PY_BACKEND"

# Always run poetry install to ensure dependencies are up to date
echo "  → Installing/updating Python dependencies..."
poetry install --no-interaction

# Verify the virtual environment is activated and genanki is available
if ! poetry run python -c "import genanki" 2>/dev/null; then
    echo "  → Reinstalling dependencies (genanki not found)..."
    poetry install --no-interaction --sync
fi

echo "  ✓ Backend dependencies ready"

# Run database migrations
echo "  → Running database migrations..."
if poetry run alembic upgrade head 2>&1 | grep -E "(ERROR|FAILED)"; then
    echo "  ❌ Database migration failed. Check alembic output above."
    exit 1
fi
echo "  ✓ Database schema up to date"

cd "$SCRIPT_DIR"

# ============================================
# Frontend setup
# ============================================

echo ""
echo "📦 Setting up frontend..."

cd "$SCRIPT_DIR/frontend"

# Check if node_modules exists, if not run npm install
if [ ! -d "node_modules" ]; then
    echo "  → Installing npm dependencies..."
    npm install
else
    echo "  ✓ node_modules exists"
fi

cd "$SCRIPT_DIR"

# ============================================
# Start services
# ============================================

echo ""
echo "🚀 Starting services..."
echo ""

# Start backend
cd "$SCRIPT_DIR/backend"
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8039 --reload > "$SCRIPT_DIR/backend.log" 2>&1 &
BACKEND_PID=$!
cd "$SCRIPT_DIR"

echo "  ✓ Backend started (PID: $BACKEND_PID)"
echo "    Logs: tail -f backend.log"

# Wait for backend to be ready
echo "  → Waiting for backend to initialize..."
sleep 3

# Start frontend
cd "$SCRIPT_DIR/frontend"
npm run dev > "$SCRIPT_DIR/frontend.log" 2>&1 &
FRONTEND_PID=$!
cd "$SCRIPT_DIR"

echo "  ✓ Frontend started (PID: $FRONTEND_PID)"
echo "    Logs: tail -f frontend.log"

echo ""
echo "=============================="
echo "✅ Application is running!"
echo "=============================="
echo ""
echo "  Frontend: http://localhost:5173"
echo "  Backend:  http://localhost:8039"
echo "  API Docs: http://localhost:8039/docs"
echo ""
echo "  Backend logs:  tail -f backend.log"
echo "  Frontend logs: tail -f frontend.log"
echo ""
echo "Press Ctrl+C to stop both services"
echo ""

# Wait for processes
wait
