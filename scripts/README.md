# scripts/ — Local Development Helpers

> Convenience scripts for local development. Most are wrapped by the `Makefile`,
> which is the preferred interface. They keep the repository root clean.

---

## Layout

```
scripts/
├── switch-env.sh      Switch the active environment profile (local/docker/production)
├── setup.sh           First-time Docker setup (creates .env files, starts stack, migrates)
├── setup-local.sh     First-time native setup (Poetry + npm, no Docker)
├── run-backend.sh     Start the FastAPI backend natively on :8039
├── run-frontend.sh    Start the SvelteKit frontend natively on :5173
└── run-both.sh        Start backend + frontend together (background, with logs)
```

---

## Path resolution

Every script resolves the repository root on its own, so it works from anywhere:

```bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"  # repo root
```

`./scripts/run-backend.sh`, `make dev-backend`, and `cd scripts && ./run-backend.sh` all behave identically.

---

## Common commands

| Via Makefile (preferred) | Direct equivalent | What it does |
|---|---|---|
| `make env-local` | `./scripts/switch-env.sh local` | Use local PostgreSQL profile |
| `make env-docker` | `./scripts/switch-env.sh docker` | Use Docker Compose profile |
| `make env-prod` | `./scripts/switch-env.sh production` | Use GCP production profile |
| `make dev-backend` | `./scripts/run-backend.sh` | Native backend dev server |
| `make dev-frontend` | `./scripts/run-frontend.sh` | Native frontend dev server |
| — | `./scripts/run-both.sh` | Both services in the background |
| — | `./scripts/setup.sh` | One-shot Docker bootstrap |
| — | `./scripts/setup-local.sh` | One-shot native (no-Docker) bootstrap |

---

## `switch-env.sh` — how it works

1. Copies `envs/<profile>.env` → root `.env`.
2. Extracts service-specific subsets into `backend/.env`, `frontend/.env`, and `document-intelligence/.env`.
3. Records the active profile in `envs/.current-profile`.

Profiles live in [`envs/`](../envs/). See [docs/ENVIRONMENT.md](../docs/ENVIRONMENT.md) for the full variable reference.

> **Note:** The recommended day-to-day workflow is Docker Compose (`make env-docker && make dev`). The native runners (`run-*.sh`) are for when you want to run a service outside containers.
