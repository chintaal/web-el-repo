# Backend — Textbook Tools

FastAPI backend for Textbook Tools. Hosts the textbook pipeline (`modules/tb/`), shared taxonomy routes, and auth.

## Prerequisites

- Python 3.12+ (install via `brew install python@3.12` on macOS — system Python 3.9 cannot create venvs)
- Poetry (`curl -sSL https://install.python-poetry.org | python3.12 -`)
- PostgreSQL 18 (via Docker or `brew install postgresql@18`)

## Setup

```bash
# From the project root — use the profile switcher to generate .env files
./scripts/switch-env.sh local

# Install dependencies
cd backend && poetry install

# Apply migrations
poetry run alembic upgrade head

# Start dev server
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8039 --reload
```

API: `http://localhost:8039` · Swagger: `http://localhost:8039/docs`

## Database Migrations

```bash
# Apply all pending migrations
poetry run alembic upgrade head

# Create a new migration
poetry run alembic revision --autogenerate -m "description"

# Roll back one step
poetry run alembic downgrade -1
```

## Database Features (PostgreSQL 18)

- `cuts_data` on `cut_templates` stored as native **JSONB** with a GIN index
- Composite indexes: `cuts(book_id, page_number)`, `cuts(book_id, section_order)`,  
  `chapters(book_id, level, order)`, `chapters(book_id, parent_id)`
- Connection pooling: `pool_size=5`, `max_overflow=10`, `pool_recycle=1800`
- Docker tuning: `shared_buffers=256MB`, `work_mem=16MB`, `effective_cache_size=512MB`

## API Endpoints (Textbook pipeline)

### Books
- `POST /books/` — Upload PDF
- `GET /books/` — List all books
- `GET /books/{id}` — Get details
- `PUT /books/{id}` — Update metadata
- `DELETE /books/{id}` — Delete

### Cuts
- `POST /cuts/` — Create cut
- `GET /cuts/?book_id=&page_number=` — List cuts
- `PUT /cuts/{id}` — Update
- `DELETE /cuts/{id}` — Delete

### PDF
- `GET /pdf/books/{id}/pages/{page}` — Render page as PNG
- `GET /pdf/books/{id}/pages/{page}/dimensions` — Page dimensions

### Anki
- `POST /anki/generate` — Generate `.apkg` deck
- `GET /anki/preview/{book_id}` — Preview deck info

### Areas, Topics, Templates, Chapters
Full CRUD at `/areas/`, `/topics/`, `/templates/`, `/chapters/`

Additional routes: `/auto-cutter/`, `/cv-cards/`, `/textbook-pipeline/` (see Swagger for the full list).

## Project Structure

```
backend/
├── app/
│   ├── main.py              # FastAPI entrypoint; mounts all routers
│   ├── config.py            # Pydantic settings (reads .env)
│   ├── database.py          # SQLAlchemy engine + DeclarativeBase
│   ├── api/                 # Shared taxonomy routes (areas, topics)
│   ├── auth/                # JWT verification, actor identity
│   ├── models/              # Shared taxonomy ORM (area, topic)
│   ├── schemas/             # Shared taxonomy Pydantic schemas
│   ├── services/
│   │   ├── storage.py       # Local disk + GCS abstraction
│   │   └── llm_service.py   # Shared LLM client
│   └── modules/
│       ├── tb/               # Textbook → Anki pipeline
│       │   ├── api/          # Route handlers
│       │   ├── models/       # ORM (book, chapter, cut, card, …)
│       │   ├── schemas/      # Pydantic request/response types
│       │   └── services/     # Business logic (auto-cutter, anki, PDF, …)
│       └── core/             # Learner identity/ownership bridge (no routes mounted)
│           ├── api/          # current_learner_or_401 (used by shared taxonomy routes)
│           └── models/       # Learner, LearnerProfile
├── alembic/                 # Migration files
├── tests/                   # pytest suite (~430 tests)
└── pyproject.toml           # Dependencies (Poetry)
```

## Tests

```bash
cd backend
poetry run pytest -v
```
