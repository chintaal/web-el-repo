# Environment Configuration

Books to Anki uses environment variables for all configuration. No URLs, credentials, or service endpoints are hardcoded.

## Quick Reference

```bash
./scripts/switch-env.sh local        # Local dev (native PostgreSQL on localhost:5432)
./scripts/switch-env.sh docker-db    # Docker Postgres on localhost:5433 + native app
./scripts/switch-env.sh docker       # Full Docker Compose stack
./scripts/switch-env.sh production   # GCP Cloud Run (edit values first)
```

## How It Works

```
envs/local.env ──┐
envs/docker.env ─┤─── scripts/switch-env.sh ──▶ .env (root)
envs/production.env ─┘     │
                           ├──▶ backend/.env  (filtered for backend vars)
                           ├──▶ frontend/.env (filtered for frontend vars)
                           └──▶ document-intelligence/.env (`DI_*` for native `make di-dev`)
```

1. **Profile files** live in `envs/`. They are committed to the repo as templates.
2. `scripts/switch-env.sh` copies the selected profile to `.env` at the project root, then extracts subsets for `backend/.env`, `frontend/.env`, and `document-intelligence/.env`.
3. `.env` files at root, `backend/`, and `frontend/` are gitignored — they contain your real values.
4. The backend uses [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) which reads from `.env` automatically.
5. The frontend uses Vite's `import.meta.env.VITE_*` convention. `VITE_API_URL` is baked in at build time.

## Priority Order

For the backend, values are resolved in this order (first wins):

1. OS environment variables (e.g., set by Docker, Cloud Run)
2. `backend/.env` file
3. Root `.env` file (fallback)
4. Code defaults in `config.py` (only for non-critical settings)

For the frontend:

1. OS environment variables at build time
2. `frontend/.env` file at build time
3. `VITE_API_URL` must be set — there is no fallback

## All Variables

### Core

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `ENVIRONMENT` | No | `local` | `local`, `docker`, or `production` |
| `DATABASE_URL` | **Yes** | — | Full PostgreSQL connection string |
| `ALLOWED_ORIGINS` | **Yes** | — | Space-separated CORS origins |

### Database (used by Docker Compose)

| Variable | Default | Description |
|----------|---------|-------------|
| `POSTGRES_USER` | — | PostgreSQL username |
| `POSTGRES_PASSWORD` | — | PostgreSQL password |
| `POSTGRES_DB` | — | Database name |
| `POSTGRES_HOST` | — | Hostname (`localhost` or `postgres` in Docker) |
| `POSTGRES_PORT` | `5432` | PostgreSQL port |

> `DATABASE_URL` can be constructed from these: `postgresql://$POSTGRES_USER:$POSTGRES_PASSWORD@$POSTGRES_HOST:$POSTGRES_PORT/$POSTGRES_DB`

### Backend

| Variable | Default | Description |
|----------|---------|-------------|
| `BACKEND_HOST` | `0.0.0.0` | Listen address |
| `BACKEND_PORT` | `8039` | Listen port |
| `BACKEND_DEBUG` | `false` | Enable debug mode and verbose logging |
| `BACKEND_WORKERS` | `1` | Uvicorn worker count (increase in production) |
| `APP_NAME` | `Books to Anki` | Application title shown in API docs |
| `DOCUMENT_INTELLIGENCE_URL` | — | Base URL of the Document Intelligence service (no trailing slash). Docker Compose default: `http://document-intelligence:8040`. On GCP, `infra/gcp/deploy.sh` sets this on the backend Cloud Run service after deploying DI. |

### Document Intelligence (service + deploy)

| Variable | Default | Description |
|----------|---------|-------------|
| `DI_PORT` | `8040` | HTTP port inside the DI container |
| `DI_SERVICE_NAME` | `textbook-document-intelligence` | Cloud Run service name used by `infra/gcp/deploy.sh` |
| `DI_DOCLING_SERVE_URL` | `http://docling-serve:5001` (docker) | URL DI uses to call Docling (`POST /v1/convert/file`) |
| `DI_MINERU_API_URL` | `http://mineru-api:8000` (docker) | URL DI uses to call MinerU (`POST /file_parse`) |
| `DI_MINERU_BACKEND` | `pipeline` | MinerU backend (`pipeline` CPU, `hybrid-auto-engine` GPU) |
| `DI_MINERU_PARSE_METHOD` | `auto` | MinerU parse mode (`auto`, `txt`, `ocr`) |
| `DOCLING_SERVICE_NAME` | `textbook-docling-serve` | Cloud Run service name used to auto-resolve `DI_DOCLING_SERVE_URL` |
| `MINERU_SERVICE_NAME` | `textbook-mineru-api` | Cloud Run service name used to auto-resolve `DI_MINERU_API_URL` |
| `DI_*` | see `document-intelligence/di/config.py` | Tunables copied into `document-intelligence/.env` when you run `scripts/switch-env.sh` |

### Frontend

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `VITE_API_URL` | **Yes** | — | Backend API URL (baked in at build time) |
| `ORIGIN` | No | — | SvelteKit ORIGIN for CSRF (must match public URL) |
| `FRONTEND_PORT` | `5173` | Dev server port |

### Storage

| Variable | Default | Description |
|----------|---------|-------------|
| `UPLOAD_DIR` | `./uploads` | Where PDFs are stored (`/tmp/uploads` on Cloud Run) |
| `MAX_UPLOAD_SIZE` | `52428800` | Max upload in bytes (50 MB) |
| `GCS_BUCKET_NAME` | — | Google Cloud Storage bucket (empty = local disk) |
| `GCP_PROJECT_ID` | — | GCP project ID |

### PDF Processing

| Variable | Default | Description |
|----------|---------|-------------|
| `PDF_DPI` | `150` | DPI for page rendering |
| `PDF_QUALITY` | `95` | JPEG quality for rendered pages |

### Anki

| Variable | Default | Description |
|----------|---------|-------------|
| `DEFAULT_DECK_NAME` | `Books to Anki` | Default Anki deck name |

### Deployment (used by `infra/gcp/deploy.sh` and `infra/gcp/setup.sh`)

| Variable | Default | Description |
|----------|---------|-------------|
| `GCP_REGION` | `asia-south1` | GCP region for all resources |
| `BACKEND_SERVICE_NAME` | `textbook-backend` | Cloud Run backend service name |
| `FRONTEND_SERVICE_NAME` | `textbook-frontend` | Cloud Run frontend service name |
| `MIGRATE_JOB_NAME` | `textbook-migrate` | Cloud Run migration job name |

## Profile Details

### `envs/local.env`

For running directly on your machine with a local PostgreSQL.

- `DATABASE_URL` → `localhost:5432`
- `VITE_API_URL` → `http://localhost:8039`
- `ALLOWED_ORIGINS` → `http://localhost:5173 http://localhost:3000`
- `BACKEND_DEBUG` → `true`
- Cloud variables blank

### `envs/docker.env`

For `docker compose up`. Services communicate by Docker DNS.

- `DATABASE_URL` → `postgres:5432` (Docker service name)
- `VITE_API_URL` → `http://localhost:8039` (host-exposed port)
- `ALLOWED_ORIGINS` → `http://localhost:5173 http://localhost:3000`
- `BACKEND_DEBUG` → `true`

### `envs/production.env`

Template for GCP Cloud Run. You must fill in your values before using.

- `DATABASE_URL` → Cloud SQL socket path
- `VITE_API_URL` → `https://YOUR-BACKEND-SERVICE.run.app`
- `ALLOWED_ORIGINS` → `https://YOUR-FRONTEND-SERVICE.run.app`
- `BACKEND_DEBUG` → `false`
- `GCS_BUCKET_NAME` → your GCS bucket
- `UPLOAD_DIR` → `/tmp/uploads` (Cloud Run ephemeral disk)

## Multi-Deployment Setup

You can run multiple independent deployments by creating custom profiles:

```bash
# Create a staging profile
cp envs/production.env envs/staging.env

# Edit envs/staging.env:
#   BACKEND_SERVICE_NAME=textbook-backend-staging
#   FRONTEND_SERVICE_NAME=textbook-frontend-staging
#   VITE_API_URL=https://textbook-backend-staging-xxxxx.run.app
#   ALLOWED_ORIGINS=https://textbook-frontend-staging-xxxxx.run.app

# Switch to it
./scripts/switch-env.sh staging

# Deploy
./infra/gcp/deploy.sh
```

Each deployment is fully decoupled:

- Different Cloud Run service names
- Different `VITE_API_URL` → each frontend talks to its own backend
- Different `ALLOWED_ORIGINS` → each backend only accepts its own frontend
- Can use separate databases or share one

## Docker Compose Variable Interpolation

`docker-compose.yml` reads all variables from the root `.env` file:

```yaml
# Credentials flow from .env to Postgres container
POSTGRES_USER: ${POSTGRES_USER}
POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}

# Backend constructs its own DATABASE_URL via the postgres service name
DATABASE_URL: postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:${POSTGRES_PORT:-5432}/${POSTGRES_DB}

# Ports are configurable
ports:
  - "${BACKEND_PORT:-8039}:${BACKEND_PORT:-8039}"
```

## Adding New Variables

1. Add the variable to the `Settings` class in `backend/app/config.py`
2. Add it to all `envs/*.env` profiles
3. Add it to `backend/.env.example`
4. Update the grep filter in `scripts/switch-env.sh` if it uses a new prefix
5. Update this document
