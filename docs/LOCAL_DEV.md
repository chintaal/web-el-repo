# Local Development Guide

Everything you need to run Books to Anki on your machine.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [First-time setup](#2-first-time-setup)
3. [Running the app](#3-running-the-app)
4. [How it works](#4-how-it-works)
5. [Day-to-day workflow](#5-day-to-day-workflow)
6. [Environment variables explained](#6-environment-variables-explained)
7. [Database operations](#7-database-operations)
8. [Tests and linting](#8-tests-and-linting)
9. [Deploying to GCP](#9-deploying-to-gcp)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Prerequisites

| Tool | Min version | Install |
|------|-------------|---------|
| Docker + Compose | v2.20+ | [docker.com](https://www.docker.com/get-started/) |
| Git | any | ships with Xcode tools |

That's the **full list** for Docker-based development. No Python, Poetry, or Node.js required on the host.

### Optional: native dev (without Docker)

If you prefer running processes directly on your machine:

| Tool | Min version | Install |
|------|-------------|---------|
| Python | 3.12 | `brew install python@3.12` |
| Poetry | latest | `curl -sSL https://install.python-poetry.org \| python3 -` |
| Node.js | 20 | `brew install node` |

---

## 2. First-time setup

```bash
git clone <repo-url>
cd textbook-app

# Generate .env from the docker profile
./scripts/switch-env.sh docker
```

That's it. `scripts/switch-env.sh docker` copies `envs/docker.env` to the project root `.env` and generates `backend/.env` + `frontend/.env`.

---

## 3. Running the app

### Docker (recommended)

```bash
make dev
```

Or equivalently:

```bash
docker compose up --build
```

On first run this builds images, then starts services in dependency order:

| Step | What happens |
|------|-------------|
| 1 | PostgreSQL starts and passes its healthcheck |
| 2 | `migrate` runs `alembic upgrade head` (backend schema), then exits |
| 3 | `migrate-scrapers` + `seed-scrapers` run (scrapers schema), then exit |
| 4 | Backend, document-intelligence, anki-svc, scrapers start |
| 5 | Frontend dev server starts with HMR |

Subsequent runs reuse cached Docker layers — startup takes seconds.

```bash
# Stop everything
make stop          # or: docker compose down

# Tail logs
make docker-logs   # or: docker compose logs -f

# Rebuild if you change package.json or pyproject.toml
docker compose up --build
```

### URLs

| Service | URL |
|---------|-----|
| Frontend (SvelteKit HMR) | http://localhost:5173 |
| Backend (FastAPI + reload) | http://localhost:8039 |
| Interactive API docs | http://localhost:8039/docs |
| Health check | http://localhost:8039/health |
| Document Intelligence | http://localhost:8040/docs |
| Scrapers | http://localhost:8041/docs |
| Anki-svc | http://localhost:8060/docs |

### Native (alternative — requires Poetry + Node)

If you prefer running directly on the host:

```bash
./scripts/switch-env.sh local    # switch env to use localhost postgres
docker compose up -d postgres   # still need the DB

make install             # poetry install + npm install
make migrate             # alembic upgrade head

# Two separate terminals:
make dev-backend         # Terminal 1
make dev-frontend        # Terminal 2
```

## 4. How it works

### `scripts/switch-env.sh <profile>`

Copies `envs/<profile>.env` to `.env`, then generates `backend/.env` and `frontend/.env`. Profiles:

| Profile | When to use |
|---------|-------------|
| `docker` | Docker Compose stack (default dev) |
| `local` | Native processes on localhost |
| `production` | GCP Cloud Run |

### `docker-compose.yml`

Key services, started in dependency order:

```
postgres ──► migrate ──► migrate-scrapers ──► seed-scrapers
                │                                    │
                └──────────────► backend ◄───────────┘
                                    │
              document-intelligence, anki-svc, scrapers, frontend (parallel)
```

| Service | What it does |
|---------|-------------|
| `postgres` | PostgreSQL 18 + pgvector, healthchecked |
| `migrate` | Runs backend `alembic upgrade head`, then exits |
| `migrate-scrapers` | Runs scrapers schema migrations, then exits |
| `seed-scrapers` | Loads DSA seed data, then exits |
| `backend` | FastAPI with `--reload`; source code mounted |
| `document-intelligence` | PDF analysis service on :8040 |
| `anki-svc` | Anki collection service on :8060 |
| `scrapers` | TechPrep DSA aggregation on :8041 |
| `frontend` | Vite dev server with HMR; source code mounted |

The frontend image uses the `builder` stage from `frontend/Dockerfile`, which installs all dev dependencies (Vite, SvelteKit compiler, etc.). The `runner` stage is only used for production builds.

---

## 5. Day-to-day workflow

### Starting fresh after pulling changes

```bash
git pull
docker compose up --build   # rebuilds images if pyproject.toml or package.json changed
```

### Making backend changes

Backend is mounted at `./backend:/app` with `--reload`. Save a `.py` file → uvicorn restarts automatically inside the container.

### Making frontend changes

Source files (`src/`, `static/`, config files) are mounted into the container. Vite's HMR updates the browser without a page reload for most changes.

### Adding a Python dependency

```bash
# Edit pyproject.toml or run:
cd backend && poetry add <package>

# Rebuild the backend image to install the new package:
docker compose up --build backend
```

### Adding a npm dependency

```bash
cd frontend && npm install <package>

# Rebuild frontend image to install into node_modules:
docker compose up --build frontend
```

### Adding a new backend route

1. Create/edit `backend/app/api/<resource>.py`
2. Register in `backend/app/main.py`:  `app.include_router(<resource>.router)`
3. Add types + client method in `frontend/src/lib/api/client.ts`

See [AGENTS.md](../AGENTS.md) for the full step-by-step.

### Adding a database column

```bash
# After editing the model in backend/app/models/
make migrate-create   # prompts for a message, auto-generates migration
make migrate          # apply it
```

---

## 6. Environment variables explained

### How loading works

```
OS environment (highest priority)
    ▼
backend/.env  (or frontend/.env)
    ▼
.env (root)
    ▼
config.py defaults (lowest priority)
```

### Key variables

| Variable | Default | Notes |
|----------|---------|-------|
| `DATABASE_URL` | (required) | Full PostgreSQL DSN |
| `BACKEND_PORT` | `8039` | FastAPI port |
| `FRONTEND_PORT` | `5173` | Vite dev server port |
| `VITE_API_URL` | `http://localhost:8039` | Baked into the frontend at build time |
| `ALLOWED_ORIGINS` | (required) | **Space-separated** CORS origins |
| `BACKEND_DEBUG` | `false` | Enables `--reload` and verbose errors |
| `GCS_BUCKET_NAME` | `` (empty) | Empty = local disk storage under `./uploads/` |
| `ANKICONNECT_URL` | `http://127.0.0.1:8765` | Where AnkiConnect listens |

> **Gotcha:** `ALLOWED_ORIGINS` is space-separated, not comma-separated. Multi-word values (e.g. `APP_NAME`) must be quoted in `.env` or they break bash's `set -a` sourcing.

Full reference: [docs/ENVIRONMENT.md](ENVIRONMENT.md) and [docs/ENV_MATRIX.md](ENV_MATRIX.md).

---

## 7. Database operations

### Migrations run automatically via Docker

When you do `docker compose up`, the `migrate` service always runs `alembic upgrade head` before the backend starts. Manual migration commands are only needed if you're developing natively.

```bash
# Apply all pending migrations (native dev only)
make migrate

# Create a new migration after changing a model
make migrate-create

# View migration history (native)
cd backend && poetry run alembic history --verbose

# Drop everything and start fresh (⚠️ destroys all data)
make db-reset

# Connect to the Postgres container with psql
docker exec -it books-to-anki-db psql -U anki_user -d books_to_anki_db
```

### Migrations are linear

Always extend the chain with `make migrate-create`. Never branch or merge migration files. See [AGENTS.md](../AGENTS.md#critical-invariants).

---

## 8. Tests and linting

```bash
# Run all 71 backend tests
make test

# Lint (ruff)
make lint

# Auto-fix lint + format
make fmt
```

Tests use transactional rollback — no data is written to the database. Prerequisite: `make migrate` must have been run at least once.

---

## 9. Deploying to GCP

### First-time GCP setup

```bash
# One-time: provision Cloud SQL, GCS, service accounts
./infra/gcp/setup.sh

# Switch to production env profile
./scripts/switch-env.sh production
# Edit .env: fill in GCP_PROJECT_ID, DATABASE_URL (Cloud SQL), etc.
```

### Deploying

```bash
make deploy              # backend + frontend + migrations
make deploy-backend      # backend only  
make deploy-frontend     # frontend only
make deploy-dry-run      # preview what would be deployed
```

See [docs/DEPLOYMENT.md](DEPLOYMENT.md) for the full Cloud Run setup, CI/CD pipeline, and rollback procedure.

---

## 10. Troubleshooting

### Backend won't start — "waiting for migrate"

Migrations must complete before the backend starts. Check migrate logs:

```bash
docker compose logs migrate
```

If the DB isn't reachable, check postgres is healthy:

```bash
docker compose ps postgres
docker compose logs postgres
```

### Frontend dev server shows "vite: command not found"

This happens if Docker used the `runner` stage (prod) instead of `builder` (dev). Force a rebuild:

```bash
docker compose down
docker compose up --build
```

The `target: builder` in `docker-compose.yml` ensures Vite and all dev dependencies are available.

### Port 8039 or 5173 already in use

```bash
# Stop all compose services
docker compose down

# Or free just the port
kill -9 $(lsof -ti tcp:8039)
```

### `ALLOWED_ORIGINS` CORS errors

Check `.env` — the value must be **quoted** and **space-separated**:

```dotenv
ALLOWED_ORIGINS="http://localhost:5173 http://localhost:3000"
```

Re-run `./scripts/switch-env.sh docker` to regenerate `.env` from the template.

### `alembic: command not found` in migrate container

The migrate container uses the backend image which installs all `pyproject.toml` main dependencies, including alembic. If the image is stale:

```bash
docker compose build migrate
docker compose up
```

### Hot-reload not working

- **Backend**: Make sure `./backend` is mounted (it is by default). Check `BACKEND_DEBUG=true` is in `.env`.
- **Frontend**: Only `src/`, `static/`, and the config files at root are mounted. Changes to `package.json` or `svelte.config.js` require `docker compose up --build`.

### `Import "fitz" could not be resolved` in VS Code

Pylance is using the wrong Python interpreter. Press `Cmd+Shift+P` → **Python: Select Interpreter** → choose the Poetry virtualenv:

```
~/.local/share/pypoetry/virtualenvs/books-to-anki-backend-*/bin/python
```

Or use the [.vscode/settings.json](../.vscode/settings.json) already in the repo which sets this automatically.
