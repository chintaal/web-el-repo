# Cogito

One unified app: the textbook → Anki pipeline (`/tb/...`) plus the Cogito learning apps (CoachPilot, Coursito, TimeTunes) on a single FastAPI backend, single SvelteKit frontend, and a single PostgreSQL database.

## What this is

- **Textbook pipeline** (`backend/app/modules/tb/`, `frontend/src/routes/(app)/tb/`, `document-intelligence/`) — PDF upload, chapter detection, cutting, card generation, and deck export. Lives under the `/tb/*` route namespace on both backend and frontend.
- **CoachPilot** (`backend/app/modules/coachpilot/`, `frontend/src/routes/(app)/coachpilot/`) — RAG-backed coaching content generation over the `KnowledgeBaseParsing/` book corpus (Chroma vector store + OpenAI).
- **Coursito** (`backend/app/modules/coursito/`, `frontend/src/routes/(app)/coursito*`) — turns a YouTube video into a transcript, notes, and flashcards.
- **TimeTunes** (`backend/app/modules/timetunes/`, `frontend/src/routes/(app)/timetunes/`) — time tracking (entries, projects, tags, analytics), now persisted in the shared Postgres database instead of its own SQLite file.
- **Auth bridge** — `core.learners` table + ownership helpers (Supabase JWT) guard the `/tb/*` API; CoachPilot/Coursito/TimeTunes are currently open endpoints (no auth required).
- **Anki service** (`anki-svc/`) for collection operations.
- **Taxonomy** — areas and topics for organizing books in the library.

## Stack

| Component | Tech | Port (default) |
|-----------|------|----------------|
| frontend | SvelteKit + Vite | 5173 |
| backend | FastAPI + Alembic | 8039 |
| document-intelligence | FastAPI | 8040 |
| anki-svc | FastAPI + anki wheel | 8060 |
| postgres | PostgreSQL 18 | 5432 |

## Quick start (Docker)

```bash
./scripts/switch-env.sh docker
docker compose up --build
```

After containers are healthy, migrations run automatically via the `migrate` service. To re-run manually:

```bash
docker compose exec backend alembic upgrade head
```

Open **http://localhost:5173** (frontend). Backend API: **http://localhost:8039**.

## Local native dev

Requires Poetry (Python 3.11+) and Node.js 20+.

```bash
./scripts/switch-env.sh local
make install
# Start Postgres locally, then:
make dev-backend    # terminal 1
make dev-frontend   # terminal 2
```

Or use `./scripts/run-both.sh` to start backend + frontend together.

For the **full native stack** (DI, anki-svc, backend, frontend — no Docker):

```bash
make dev-local   # or ./scripts/run-local.sh
```

## API surface

- `/tb/*` — textbook pipeline (books, chapters, cuts, cards, anki, margins, templates, pdf, auto-cutter, tree, etc.), requires a learner JWT.
- `/areas`, `/topics` — taxonomy, requires a learner JWT.
- `/api/coachpilot/*` — CoachPilot RAG/LLM endpoints.
- `/api/coursito/*` — Coursito YouTube processing.
- `/api/timetunes/*` — TimeTunes time-tracking CRUD + analytics.

## Environment

Templates live in `envs/local.env`, `envs/docker.env`, and `envs/production.env`. Copy or switch with `./scripts/switch-env.sh <profile>`.

Key variables:

- `DATABASE_URL` — PostgreSQL connection string (shared by every module, including TimeTunes)
- `OPENAI_API_KEY` — used by CoachPilot (RAG/embeddings) and Coursito (transcription/notes)
- `DOCUMENT_INTELLIGENCE_URL` — DI service URL
- `VITE_API_URL` — backend URL for the browser
- `APP_NAME` — display name (`Cogito`)
- Supabase vars for auth (optional in local dev, gates `/tb/*` only)

See `docs/ENVIRONMENT.md` for the full variable reference.

## Database migrations

Alembic head: **`t5u6v7w8x9y0`** (`tighten_ownership_and_link_timetunes`), built on top of `s4t5u6v7w8x9`.

## GCP deploy (optional)

Provisioning and deploy scripts live under `infra/gcp/`. Configure `envs/production.env` (project ID, domains, service names), then:

```bash
./scripts/switch-env.sh production
./infra/gcp/setup.sh    # one-time
./infra/gcp/deploy.sh   # build + deploy
```

See `docs/DEPLOYMENT.md` for details.

## Notes

- Page numbers are 1-indexed; call `ensure_local()` before PDF reads; Anki model IDs are immutable.
- AI tree fronts endpoint returns 503 (not implemented in this build).
- TimeTunes, CoachPilot, and Coursito were merged in from the standalone Cogito-aiml app; see migration `s4t5u6v7w8x9_add_timetunes_tables.py` for the schema change.
