# infra/ — Deployment & Cloud Configuration

> All cloud/deployment plumbing lives here so the repository root stays clean.
> The **primary interface is the `Makefile`** (`make deploy`, `make domain`, …) —
> you rarely need to call these scripts directly.

---

## Layout

```
infra/
├── gcp/                         Google Cloud Platform (Cloud Run + Cloud SQL + GCS)
│   ├── deploy.sh                Build + deploy + migrate all services to Cloud Run
│   ├── setup.sh                 ONE-TIME provisioning (Cloud SQL, GCS, service accounts, APIs)
│   ├── domain.sh                Map FRONTEND_DOMAIN + API_DOMAIN to Cloud Run
│   ├── redeploy-us-central1.sh  Fast region-pinned redeploy of backend + frontend
│   └── cloudbuild/              Cloud Build configs (consumed by deploy.sh / setup.sh)
│       ├── backend.yaml
│       ├── frontend.yaml
│       ├── document-intelligence.yaml
│       └── docling-mirror.yaml
└── cloudflare/                  Cloudflare DNS
    ├── dns-cleanup.sh           Remove stale DNS records
    └── dns-records.zone         Reference zone file
```

---

## How the scripts resolve paths

Each script computes two locations:

```bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"   # this dir (infra/gcp)
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"                  # repository root
```

- **`REPO_ROOT`** is the Docker build context and the location of the root `.env`.
- **`SCRIPT_DIR/cloudbuild/`** holds the Cloud Build configs.

This means the scripts work **no matter where you invoke them from** — `./infra/gcp/deploy.sh`, `make deploy`, or `cd infra/gcp && ./deploy.sh` all behave identically.

---

## Common commands (via Makefile — preferred)

| Command | What it does |
|---|---|
| `make deploy` | Deploy DI + backend + frontend + run migrations |
| `make deploy-app-only` | Deploy app code, skip parser sidecars |
| `make deploy-backend` | Backend only |
| `make deploy-frontend` | Frontend only |
| `make deploy-di` | Document Intelligence only |
| `make deploy-dry-run` | Show what would happen, change nothing |
| `make deploy-prod` | Switch to production env, then full deploy |
| `make domain` | Map custom domains to Cloud Run |

## Direct invocation (equivalent)

```bash
./infra/gcp/deploy.sh                 # full deploy
./infra/gcp/deploy.sh --dry-run       # preview
./infra/gcp/deploy.sh --backend-only  # backend only
./infra/gcp/setup.sh                  # one-time provisioning
./infra/gcp/domain.sh                 # domain mapping
```

For the full deployment guide, see [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md).
For incident response, see [docs/ONCALL_RUNBOOK.md](../docs/ONCALL_RUNBOOK.md).

---

## First-time setup order

1. `./scripts/switch-env.sh production` (then edit `.env` with real values)
2. `./infra/gcp/setup.sh` — provision Cloud SQL, GCS, service accounts (idempotent)
3. `./infra/gcp/deploy.sh` — build + deploy
4. `./infra/gcp/domain.sh` — map custom domains, then add the printed DNS records
