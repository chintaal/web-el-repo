# Deployment Guide — GCP Cloud Run

This document covers deploying Textbook Tools to Google Cloud Platform using Cloud Run, Cloud SQL, and Cloud Storage.

## Architecture

```
                    ┌─────────────────┐
                    │   Cloud Build   │
                    │  (CI/CD builds) │
                    └────────┬────────┘
                             │ pushes images
                    ┌────────▼────────┐
                    │ Artifact Registry│
                    │  Docker images  │
                    └───┬─────────┬───┘
                        │         │
              ┌─────────▼──┐  ┌──▼──────────┐
              │  Cloud Run  │  │  Cloud Run   │
Users ──────▶ │  Frontend   │  │  Backend     │
              │  (Node.js)  │  │  (FastAPI)   │
              └─────────────┘  └──────┬───────┘
                                      │
                         ┌────────────┼────────────┐
                         │            │            │
                   ┌─────▼─────┐ ┌───▼────┐ ┌────▼──────┐
                   │ Cloud SQL │ │  GCS   │ │  Secret   │
                   │ PostgreSQL│ │ Bucket │ │  Manager  │
                   └───────────┘ └────────┘ └───────────┘
```

The **Document Intelligence** service is a third Cloud Run service (`DI_SERVICE_NAME`, default `textbook-document-intelligence`). The backend calls it over HTTPS using `DOCUMENT_INTELLIGENCE_URL`, which `infra/gcp/deploy.sh` sets automatically (never hardcoded in application code).

## Prerequisites

1. [Google Cloud SDK](https://cloud.google.com/sdk/docs/install) installed and authenticated
2. A GCP project with billing enabled
3. `gcloud auth login` completed

## One-Time Setup

### Step 1 — Configure your environment

```bash
./scripts/switch-env.sh production
```

`scripts/switch-env.sh` now auto-saves the current `.env` back to its matching profile file in `envs/` before switching. This means profile edits are preserved when you move between `local`, `docker`, and `production`.

Edit `.env` and fill in your values:

```bash
GCP_PROJECT_ID=my-project-id
GCP_REGION=asia-south1            # or your preferred region
POSTGRES_PASSWORD=a-strong-password
BACKEND_SERVICE_NAME=textbook-backend  # customize for multi-deploy
FRONTEND_SERVICE_NAME=textbook-frontend
```

### Step 2 — Provision infrastructure

```bash
./infra/gcp/setup.sh
```

This script is **idempotent** — safe to re-run. It provisions:

| Resource | What it creates |
|----------|-----------------|
| Cloud SQL | PostgreSQL 18 instance (`db-f1-micro`) |
| Database | `books_to_anki_db` with user |
| GCS Bucket | `<project-id>-textbook-uploads` |
| Service Account | `textbook-cloudrun-sa` with SQL, GCS, and Secret Manager roles |
| Secret Manager | `textbook-database-url` secret with the Cloud SQL connection string |
| Artifact Registry | Docker repository `textbook-tools` |
| Cloud Run — Backend | Deployed with Cloud SQL, secrets, GCS config |
| Cloud Run — Frontend | Deployed with ORIGIN and BACKEND_URL |
| Migration Job | Cloud Run job that runs `alembic upgrade head` |

### Step 3 — Verify

The script prints the deployed URLs at the end:

```
Frontend:  https://textbook-frontend-xxxxx.run.app
Backend:   https://textbook-backend-xxxxx.run.app
```

## Deploying Updates

After code changes, deploy with:

```bash
make deploy-prod                    # switch to production profile, then deploy all services
./infra/gcp/deploy.sh                   # Document Intelligence + backend + frontend + migrations
./infra/gcp/deploy.sh --backend-only    # Backend only (still wires `DOCUMENT_INTELLIGENCE_URL` if DI exists)
./infra/gcp/deploy.sh --frontend-only   # Frontend only
./infra/gcp/deploy.sh --di-only         # Document Intelligence Cloud Run only
./infra/gcp/deploy.sh --skip-di         # Skip DI image build/deploy (faster backend-only iteration)
./infra/gcp/deploy.sh --skip-parsers    # Skip parser sidecar deploys (requires DI_* parser URLs pre-set)
./infra/gcp/deploy.sh --skip-migrate    # Skip Alembic migrations
./infra/gcp/deploy.sh --dry-run         # Preview what would happen
```

Equivalent Make targets: `make deploy`, `make deploy-backend`, `make deploy-frontend`, `make deploy-di`, `make deploy-dry-run`.

### What `infra/gcp/deploy.sh` does

1. Reads configuration from `.env` (`GCP_PROJECT_ID`, `GCP_REGION`, service names)
2. **Deploys parser sidecars** (unless `--skip-parsers`) as separate Cloud Run services:
   - `DOCLING_SERVICE_NAME` using `DOCLING_IMAGE` (default official `quay.io/docling-project/docling-serve-cpu:latest`)
   - `MINERU_SERVICE_NAME` using image built from `document-intelligence/docker/mineru-api`
   - Waits for `/health` on both and fails fast if either is not healthy
3. **Builds and deploys Document Intelligence** (unless `--skip-di`): pushes `textbook-document-intelligence` to Artifact Registry and Cloud Run (`DI_SERVICE_NAME`, default `textbook-document-intelligence`)
   - Sets DI parser env vars: `DI_DOCLING_SERVE_URL`, `DI_MINERU_API_URL`, `DI_MINERU_BACKEND`, `DI_MINERU_PARSE_METHOD`
   - Parser URLs come from `.env` if set, else are auto-resolved from `DOCLING_SERVICE_NAME` / `MINERU_SERVICE_NAME`
   - Fails deployment if parser URLs cannot be resolved
4. Builds the backend image via Cloud Build and deploys to Cloud Run
5. **Patches the backend** with `DOCUMENT_INTELLIGENCE_URL` pointing at the DI service’s canonical regional URL (never hardcoded in repo code)
6. Runs Alembic migrations via a Cloud Run job
7. Builds the frontend with `VITE_API_URL` set to the backend URL
8. Deploys the frontend to Cloud Run
9. Configures CORS: sets `ALLOWED_ORIGINS` on the backend to the frontend URL(s)
10. Sets `ORIGIN` on the frontend for SvelteKit CSRF
11. Runs health checks and exits non-zero on parser/DI health gate failures

### Environment variables at deploy time

The deploy script reads these from `.env`:

| Variable | Purpose |
|----------|---------|
| `GCP_PROJECT_ID` | Target GCP project |
| `GCP_REGION` | Cloud Run / Artifact Registry region |
| `BACKEND_SERVICE_NAME` | Cloud Run service name for backend |
| `FRONTEND_SERVICE_NAME` | Cloud Run service name for frontend |
| `DI_SERVICE_NAME` | Cloud Run service name for Document Intelligence (default `textbook-document-intelligence`) |
| `DOCLING_SERVICE_NAME` | Cloud Run service name for Docling parser sidecar |
| `MINERU_SERVICE_NAME` | Cloud Run service name for MinerU parser sidecar |
| `DOCLING_IMAGE` | Container image used for `DOCLING_SERVICE_NAME` |
| `MINERU_MODEL_SOURCE` | MinerU model source (`huggingface` or `modelscope`) |
| `MIGRATE_JOB_NAME` | Cloud Run job name for migrations |

The backend reads **`DOCUMENT_INTELLIGENCE_URL`** from its Cloud Run environment. `infra/gcp/deploy.sh` sets this automatically after each DI deploy or when an existing DI service is found. For local dev, use `./scripts/switch-env.sh` — values flow into `backend/.env` from the profile in `envs/*.env`.

## Frontend Build — VITE_API_URL

`VITE_API_URL` is a **build-time** variable. It gets baked into the JavaScript bundle.

- `infra/gcp/deploy.sh` automatically resolves the backend Cloud Run URL and passes it as a Docker build arg
- Cloud Build uses `infra/gcp/cloudbuild/frontend.yaml` which accepts `_VITE_API_URL` as a substitution

```yaml
# infra/gcp/cloudbuild/frontend.yaml
substitutions:
  _VITE_API_URL: ''   # Injected by infra/gcp/deploy.sh
  _REGION: 'asia-south1'
```

**If you redeploy the backend to a different URL, you must also rebuild the frontend.**

## CORS Configuration

The deploy script automatically configures CORS:

```
Backend ALLOWED_ORIGINS ← frontend Cloud Run URL
Frontend ORIGIN ← its own Cloud Run URL
```

No localhost origins are included in production. For debugging with a local frontend against a Cloud Run backend, temporarily add your local origin:

```bash
gcloud run services update textbook-backend \
  --region=asia-south1 \
  --update-env-vars="ALLOWED_ORIGINS=https://textbook-frontend-xxxxx.run.app http://localhost:5173"
```

## Database

### Connection

Cloud Run connects to Cloud SQL via Unix socket (no IP whitelisting needed):

```
postgresql://user:pass@/books_to_anki_db?host=/cloudsql/PROJECT:REGION:INSTANCE
```

The `DATABASE_URL` is stored in Secret Manager and injected into the backend service automatically.

### Migrations

Migrations run as a Cloud Run job:

```bash
# Manually trigger
gcloud run jobs execute textbook-migrate --region=asia-south1 --wait

# Or via deploy script
./infra/gcp/deploy.sh  # includes migrations by default
```

### Backup

```bash
gcloud sql export sql INSTANCE_NAME gs://BUCKET/backup.sql --database=books_to_anki_db
```

## Storage

In production, set `GCS_BUCKET_NAME` to use Google Cloud Storage instead of local disk. Cloud Run's local filesystem is ephemeral.

```bash
# Check bucket contents
gsutil ls gs://<project-id>-textbook-uploads/
```

## Multi-Environment Deployments

Deploy separate staging and production environments:

```bash
# Create a staging profile
cp envs/production.env envs/staging.env

# Edit envs/staging.env
BACKEND_SERVICE_NAME=textbook-backend-staging
FRONTEND_SERVICE_NAME=textbook-frontend-staging
MIGRATE_JOB_NAME=textbook-migrate-staging
# (keep same GCP_PROJECT_ID or use a different one)

# Deploy staging
./scripts/switch-env.sh staging
./infra/gcp/deploy.sh

# Deploy production
./scripts/switch-env.sh production
./infra/gcp/deploy.sh
```

Each deployment is fully independent:
- Separate Cloud Run services
- Separate CORS configuration
- Can share a database or use different ones
- Frontend knows its backend via `VITE_API_URL`

## CI/CD Integration

### GitHub Actions example

```yaml
name: Deploy
on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: google-github-actions/auth@v2
        with:
          credentials_json: ${{ secrets.GCP_SA_KEY }}

      - uses: google-github-actions/setup-gcloud@v2

      - name: Deploy
        env:
          GCP_PROJECT_ID: ${{ vars.GCP_PROJECT_ID }}
          GCP_REGION: ${{ vars.GCP_REGION }}
          BACKEND_SERVICE_NAME: ${{ vars.BACKEND_SERVICE_NAME }}
          FRONTEND_SERVICE_NAME: ${{ vars.FRONTEND_SERVICE_NAME }}
        run: ./infra/gcp/deploy.sh
```

### Required secrets/variables

| Name | Type | Value |
|------|------|-------|
| `GCP_SA_KEY` | Secret | Service account JSON key |
| `GCP_PROJECT_ID` | Variable | Your GCP project ID |
| `GCP_REGION` | Variable | e.g., `asia-south1` |
| `BACKEND_SERVICE_NAME` | Variable | e.g., `textbook-backend` |
| `FRONTEND_SERVICE_NAME` | Variable | e.g., `textbook-frontend` |

## Cost Optimization

The default configuration minimizes costs:

| Resource | Setting | Cost |
|----------|---------|------|
| Cloud SQL | `db-f1-micro`, HDD, no backup | ~$7/month |
| Cloud Run Backend | min 0, max 3 instances, 1 CPU, 1 GB RAM | Pay per request |
| Cloud Run Frontend | min 0, max 2 instances, 1 CPU, 256 MB RAM | Pay per request |
| GCS | Standard storage | ~$0.02/GB/month |

**Tip:** Set `--min-instances=0` (default) so services scale to zero when idle.

## Monitoring

```bash
# View logs
gcloud run services logs read textbook-backend --region=asia-south1 --limit=50
gcloud run services logs read textbook-frontend --region=asia-south1 --limit=50

# Check service status
gcloud run services describe textbook-backend --region=asia-south1
gcloud run services describe textbook-frontend --region=asia-south1

# View migration job logs
gcloud run jobs executions list --job=textbook-migrate --region=asia-south1
```

## Rollback

```bash
# List revisions
gcloud run revisions list --service=textbook-backend --region=asia-south1

# Route traffic to a previous revision
gcloud run services update-traffic textbook-backend \
  --region=asia-south1 \
  --to-revisions=textbook-backend-REVISION=100
```

## Teardown

```bash
# Delete Cloud Run services
gcloud run services delete textbook-backend --region=asia-south1
gcloud run services delete textbook-frontend --region=asia-south1
gcloud run jobs delete textbook-migrate --region=asia-south1

# Delete Cloud SQL (WARNING: destroys all data)
gcloud sql instances delete textbook-db

# Delete GCS bucket
gsutil rm -r gs://<project-id>-textbook-uploads

# Delete secrets
gcloud secrets delete textbook-database-url
```
