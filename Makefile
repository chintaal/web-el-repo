.PHONY: help install up dev dev-build dev-mineru stop build test lint fmt clean postgres-up docker-up docker-down docker-logs migrate db-reset deploy deploy-app-only deploy-backend deploy-frontend deploy-di deploy-dry-run deploy-prod domain env-local env-docker-db env-docker env-prod di-install di-dev di-test di-build update-parsers update-containers update-own-containers check-docker

help:
	@echo "Available commands:"
	@echo ""
	@echo "  Environment switching (5-second context switch):"
	@echo "    make env-local      Switch to local development"
	@echo "    make env-docker-db  Docker Postgres + native app"
	@echo "    make env-docker     Switch to full Docker Compose stack"
	@echo "    make env-prod       Switch to production (GCP)"
	@echo ""
	@echo "  Docker (primary dev workflow):"
	@echo "    make up             Start full stack without forced rebuild (fast path)"
	@echo "    make dev            Rebuild images, then start full stack"
	@echo "    make dev-build      Alias for make dev"
	@echo "    make dev-mineru     Start stack with optional MinerU profile enabled"
	@echo "    make update-parsers Pull latest docling-serve image + rebuild mineru-api"
	@echo "    make update-containers Update all images except docling-serve/mineru-api"
	@echo "    make update-own-containers Rebuild only containers from this codebase"
	@echo "    make stop           Stop all Docker containers"
	@echo "    make postgres-up    Start Docker Postgres only (use with env-docker-db)"
	@echo "    make docker-up      Start Docker Compose stack (detached)"
	@echo "    make docker-down    Stop Docker Compose stack"
	@echo "    make docker-logs    Tail Docker Compose logs"
	@echo ""
	@echo "  Native development (optional, requires Poetry + Node):"
	@echo "    make install        Install backend and frontend dependencies"
	@echo "    make dev-backend    Start backend dev server natively"
	@echo "    make dev-frontend   Start frontend dev server natively"
	@echo "    make build          Build production bundles"
	@echo "    make test           Run backend tests"
	@echo "    make lint           Run ruff lint check"
	@echo "    make fmt            Auto-format with black + ruff fix"
	@echo "    make migrate        Run Alembic (Docker if .env uses host postgres; else host Poetry)"
	@echo "    make migrate-create Create a new migration (needs env-local; for docker .env use: docker compose run --rm --entrypoint alembic backend revision --autogenerate -m 'msg')"
	@echo "    make db-reset       Drop and recreate database, re-run migrations"
	@echo ""
	@echo "  Document Intelligence (separate container/service):"
	@echo "    make di-install     Install document-intelligence dependencies"
	@echo "    make di-dev         Run document-intelligence service natively on :8040"
	@echo "    make di-test        Run document-intelligence tests"
	@echo "    make di-build       Build document-intelligence Docker image"
	@echo ""
	@echo "  GCP Deploy (requires GCP_PROJECT_ID env var):"
	@echo "    make deploy           Deploy Document Intelligence + backend + frontend + migrations"
	@echo "    make deploy-app-only  Deploy only DI + backend + frontend code (skip parser sidecars, keep migrations)"
	@echo "    make deploy-prod      Switch to production env, then deploy full stack"
	@echo "    make deploy-backend   Deploy backend only (still wires DI URL if DI service exists)"
	@echo "    make deploy-frontend  Deploy frontend only"
	@echo "    make deploy-di        Deploy Document Intelligence Cloud Run only"
	@echo "    make deploy-dry-run   Show what would be deployed"
	@echo "    make domain           Map custom domains to Cloud Run (see envs/production.env)"
	@echo ""
	@echo "  Cleanup:"
	@echo "    make clean          Remove build artifacts"

# ── Environment Switching ───────────────────────────────────────────────────

env-local:
	@./scripts/switch-env.sh local

env-docker-db:
	@./scripts/switch-env.sh docker-db

env-docker:
	@./scripts/switch-env.sh docker

env-prod:
	@./scripts/switch-env.sh production

install:
	@export PATH="$$HOME/.local/bin:$$PATH" && echo "Installing backend dependencies..." && cd backend && poetry install
	@export PATH="$$HOME/.local/bin:$$PATH" && echo "Installing document-intelligence dependencies..." && cd document-intelligence && poetry install --extras parsers
	@echo "Installing frontend dependencies..." && cd frontend && npm install

dev-backend:
	@export PATH="$$HOME/.local/bin:$$PATH" && ./scripts/run-backend.sh

dev-frontend:
	@./scripts/run-frontend.sh

# Docker fast path — runs everything without forcing image rebuild.
up:
	@[ -f .env ] || ./scripts/switch-env.sh docker
	docker compose up

# Primary dev workflow — rebuild images, then start the full stack.
dev:
	@[ -f .env ] || ./scripts/switch-env.sh docker
	docker compose up --build

# Backward-compatible alias for scripts/docs that still call `make dev-build`.
dev-build: dev

dev-mineru:
	@[ -f .env ] || ./scripts/switch-env.sh docker
	docker compose --profile mineru up --build

stop:
	docker compose down

build:
	cd backend && poetry build
	cd frontend && npm run build

test:
	cd backend && poetry run pytest

lint:
	cd backend && poetry run ruff check .

fmt:
	cd backend && poetry run ruff check --fix . && poetry run black .

clean:
	rm -rf backend/__pycache__
	rm -rf backend/.pytest_cache
	rm -rf backend/dist
	rm -rf frontend/build
	rm -rf frontend/.svelte-kit


postgres-up: check-docker
	@docker compose up -d postgres

docker-up: check-docker
	docker compose up -d

docker-down: check-docker
	docker compose down

docker-logs: check-docker
	docker compose logs -f

# If DATABASE_URL uses the Compose hostname "postgres", only the migrate container
# (or the Docker network) can resolve it. Host-side Poetry must use env-local
# (localhost) or you get: could not translate host name "postgres".
migrate:
	@if [ -f .env ] && grep -E '^DATABASE_URL=.*@postgres[:/]' .env >/dev/null 2>&1; then \
		$(MAKE) check-docker && docker compose run --rm migrate; \
	else \
		export PATH="$$HOME/.local/bin:$$PATH" && cd backend && poetry run alembic upgrade head; \
	fi

migrate-create:
	@export PATH="$$HOME/.local/bin:$$PATH" && read -p "Enter migration message: " msg; \
	cd backend && poetry run alembic revision --autogenerate -m "$$msg"

db-reset:
	@echo "⚠️  This will drop and recreate the database."
	@read -p "Continue? (y/N) " confirm; \
	if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
		cd backend && poetry run alembic downgrade base && poetry run alembic upgrade head; \
		echo "✅ Database reset complete."; \
	else \
		echo "Cancelled."; \
	fi

# ── Document Intelligence ───────────────────────────────────────────────────

di-install:
	@export PATH="$$HOME/.local/bin:$$PATH" && cd document-intelligence && poetry install

di-dev:
	@export PATH="$$HOME/.local/bin:$$PATH" && cd document-intelligence && poetry run uvicorn di.main:app --host 0.0.0.0 --port $${DI_PORT:-8040} --reload

di-test:
	@export PATH="$$HOME/.local/bin:$$PATH" && cd document-intelligence && poetry run pytest

di-build:
	docker build -t textbook-document-intelligence document-intelligence

# Pull the latest docling-serve image and rebuild the mineru-api image.
# Run this whenever new versions of Docling or MinerU are released.
update-parsers: check-docker
	@echo "Pulling latest docling-serve CPU image…"
	docker compose pull docling-serve
	@echo "Rebuilding mineru-api with latest mineru package (optional profile)…"
	docker compose --profile mineru build --no-cache mineru-api
	@echo "Done. Restart with: docker compose up -d"

# Pull/build all Docker Compose services except parser sidecars.
# Keeps docling-serve/mineru-api pinned while refreshing the rest.
update-containers: check-docker
	@set -e; \
	pull_services="postgres fake-gcs"; \
	build_services="backend document-intelligence frontend"; \
	echo "Pulling third-party images (excluding docling-serve/mineru-api): $$pull_services"; \
	docker compose pull $$pull_services; \
	echo "Building local app images (excluding docling-serve/mineru-api): $$build_services"; \
	docker compose build $$build_services; \
	echo "Done. Restart with: docker compose up -d"

# Rebuild only services that are built from this repository's source code.
# Does NOT pull/update postgres, fake-gcs, docling-serve, or mineru-api.
update-own-containers: check-docker
	@set -e; \
	build_services="backend document-intelligence frontend anki-svc"; \
	echo "Rebuilding local code services only: $$build_services"; \
	docker compose build $$build_services; \
	echo "Done. Restart with: docker compose up -d"

# Ensure Docker daemon is reachable before running Docker-related targets.
check-docker:
	@docker info >/dev/null 2>&1 || (echo "Docker daemon is not reachable. Start Docker and retry." && exit 1)

# ── GCP Deploy ──────────────────────────────────────────────────────────────

deploy:
	./infra/gcp/deploy.sh

deploy-app-only:
	./infra/gcp/deploy.sh --skip-parsers

deploy-prod:
	./scripts/switch-env.sh production
	./infra/gcp/deploy.sh

deploy-backend:
	./infra/gcp/deploy.sh --backend-only

deploy-frontend:
	./infra/gcp/deploy.sh --frontend-only

deploy-dry-run:
	./infra/gcp/deploy.sh --dry-run

deploy-di:
	./infra/gcp/deploy.sh --di-only

domain:
	./infra/gcp/domain.sh
