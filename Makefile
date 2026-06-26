# Cogito — development Makefile
# Run `make` or `make help` to see all targets.

.DEFAULT_GOAL := help

COMPOSE        := docker compose
COMPOSE_PROD   := docker compose -f docker-compose.yml -f docker-compose.prod.yml
OWN_SERVICES   := backend document-intelligence frontend anki-svc
PULL_SERVICES  := postgres fake-gcs docling-serve
POETRY         := export PATH="$$HOME/.local/bin:$$PATH" && poetry

.PHONY: help \
	setup setup-local install \
	env-local env-docker-db env-docker env-prod \
	up up-d dev dev-d dev-build dev-mineru stop restart restart-% \
	build-images build-images-nocache rebuild rebuild-nocache \
	rebuild-backend rebuild-frontend rebuild-di rebuild-anki \
	update-parsers update-containers update-own-containers pull-images \
	postgres-up docker-up docker-down docker-logs logs logs-% \
	ps status urls shell shell-% containers-clean \
	dev-backend dev-frontend dev-both dev-native dev-local \
	build test test-all test-frontend test-di \
	lint lint-frontend fmt check-frontend \
	migrate migrate-create db-reset \
	di-install di-dev di-test di-build \
	clean clean-docker nuke \
	deploy deploy-app-only deploy-prod deploy-backend deploy-frontend deploy-di deploy-dry-run domain \
	check-docker ensure-env-docker

# ── Help ────────────────────────────────────────────────────────────────────

help:
	@echo "Cogito — common commands (run \`make <target>\`)"
	@echo ""
	@echo "  Quick start"
	@echo "    make setup            First-time Docker bootstrap (.env + stack + migrate)"
	@echo "    make setup-local      First-time native bootstrap (Poetry + npm, no Docker app stack)"
	@echo "    make dev              Rebuild images, start full stack (foreground, attached logs)"
	@echo "    make up               Start stack without rebuild (fast path)"
	@echo "    make dev-d            Rebuild + start detached (background)"
	@echo "    make stop             Stop all containers"
	@echo ""
	@echo "  Environment"
	@echo "    make env-local        Local Postgres + native app processes"
	@echo "    make env-docker-db    Docker Postgres only + native app"
	@echo "    make env-docker       Full Docker Compose profile (default for make dev/up)"
	@echo "    make env-prod         Production (GCP) profile"
	@echo ""
	@echo "  Docker — run / rebuild"
	@echo "    make build-images         Build all app images (no start)"
	@echo "    make build-images-nocache Build app images without cache"
	@echo "    make rebuild              Build app images, then restart stack detached"
	@echo "    make rebuild-nocache      Same as rebuild, but --no-cache"
	@echo "    make rebuild-backend      Rebuild + restart backend only"
	@echo "    make rebuild-frontend     Rebuild + restart frontend only"
	@echo "    make rebuild-di           Rebuild + restart document-intelligence"
	@echo "    make rebuild-anki         Rebuild + restart anki-svc"
	@echo "    make pull-images          Pull third-party images (postgres, fake-gcs, docling-serve)"
	@echo "    make update-own-containers Rebuild only images built from this repo"
	@echo "    make update-containers    Pull third-party + rebuild app images (skip parser sidecars)"
	@echo "    make update-parsers       Pull latest docling-serve; rebuild mineru-api if profile exists"
	@echo "    make dev-mineru             Start stack with optional MinerU profile (if configured)"
	@echo "    make postgres-up            Start Postgres container only"
	@echo "    make prod                   Start production compose override (detached)"
	@echo ""
	@echo "  Docker — observe / debug"
	@echo "    make ps / make status     Container status"
	@echo "    make docker-logs            Tail all service logs"
	@echo "    make logs                   Alias for docker-logs"
	@echo "    make logs-backend           Tail one service (also: frontend, postgres, di, anki-svc, …)"
	@echo "    make shell-backend          Open a shell in a container (also: postgres, frontend, di, …)"
	@echo "    make urls                   Print local service URLs"
	@echo "    make restart                Restart entire stack"
	@echo "    make containers-clean     Remove stale textbook-* containers (fixes name conflicts)"
	@echo ""
	@echo "  Native development (Poetry + Node on host)"
	@echo "    make install              Install backend, DI, anki-svc, and frontend deps"
	@echo "    make dev-backend            FastAPI on :8039 with reload"
	@echo "    make dev-frontend           SvelteKit on :5173 with HMR"
	@echo "    make dev-both               Backend + frontend together (run-both.sh)"
	@echo "    make dev-local              Full native stack, no Docker (run-local.sh)"
	@echo "    make di-dev                 Document intelligence on :8040"
	@echo ""
	@echo "  Database"
	@echo "    make migrate              Alembic upgrade head (Docker or host, auto-detected)"
	@echo "    make migrate-create       New migration (host Poetry; needs env-local)"
	@echo "    make db-reset             Downgrade to base + upgrade (prompts for confirmation)"
	@echo ""
	@echo "  Quality"
	@echo "    make test                 Backend pytest"
	@echo "    make test-frontend        Frontend vitest"
	@echo "    make test-di              Document-intelligence pytest"
	@echo "    make test-all             All of the above"
	@echo "    make lint                 Backend ruff"
	@echo "    make lint-frontend        Frontend design lint"
	@echo "    make check-frontend       svelte-check + typecheck"
	@echo "    make fmt                  black + ruff --fix (backend)"
	@echo "    make build                Production bundles (backend wheel + frontend vite build)"
	@echo ""
	@echo "  GCP deploy (requires GCP_PROJECT_ID in production env)"
	@echo "    make deploy               Full stack deploy"
	@echo "    make deploy-app-only      App code only (skip parser sidecars)"
	@echo "    make deploy-prod          Switch to production env, then deploy"
	@echo "    make deploy-backend       Backend only"
	@echo "    make deploy-frontend      Frontend only"
	@echo "    make deploy-di            Document intelligence only"
	@echo "    make deploy-dry-run       Preview deploy"
	@echo "    make domain               Map custom domains"
	@echo ""
	@echo "  Cleanup"
	@echo "    make clean                Remove build artifacts and caches"
	@echo "    make clean-docker         Stop stack + remove dangling build cache"
	@echo "    make nuke                 Stop stack and DELETE volumes (destructive)"

# ── Internal helpers ──────────────────────────────────────────────────────────

check-docker:
	@docker info >/dev/null 2>&1 || (echo "Docker daemon is not reachable. Start Docker and retry." && exit 1)

ensure-env-docker:
	@[ -f .env ] || ./scripts/switch-env.sh docker

# Resolve friendly names (di, anki, …) to docker compose service names
define resolve_service
svc=$*; \
case $$svc in \
	di|document-intelligence) svc=document-intelligence ;; \
	anki|anki-svc) svc=anki-svc ;; \
	gcs|fake-gcs) svc=fake-gcs ;; \
	docling|docling-serve) svc=docling-serve ;; \
esac
endef

# ── First-time setup ──────────────────────────────────────────────────────────

setup: check-docker
	@./scripts/setup.sh

setup-local:
	@./scripts/setup-local.sh

install:
	@echo "Installing backend dependencies..."
	@cd backend && PY=$$(bash ../scripts/resolve-python.sh 3.14) && $(POETRY) env use $$PY && $(POETRY) install
	@echo "Installing document-intelligence dependencies..."
	@cd document-intelligence && PY=$$(bash ../scripts/resolve-python.sh 3.13) && $(POETRY) env use $$PY && $(POETRY) install
	@echo "Installing anki-svc dependencies..."
	@cd anki-svc && PY=$$(bash ../scripts/resolve-python.sh 3.14) && $(POETRY) env use $$PY && $(POETRY) install
	@echo "Installing frontend dependencies..."
	@cd frontend && npm install

# ── Environment switching ─────────────────────────────────────────────────────

env-local:
	@./scripts/switch-env.sh local

env-docker-db:
	@./scripts/switch-env.sh docker-db

env-docker:
	@./scripts/switch-env.sh docker

env-prod:
	@./scripts/switch-env.sh production

# ── Docker — start / stop ─────────────────────────────────────────────────────

up: ensure-env-docker check-docker
	$(COMPOSE) up

up-d: ensure-env-docker check-docker
	$(COMPOSE) up -d

dev: ensure-env-docker check-docker
	$(COMPOSE) up --build

dev-build: dev

dev-d: ensure-env-docker check-docker
	$(COMPOSE) up --build -d

dev-mineru: ensure-env-docker check-docker
	$(COMPOSE) --profile mineru up --build

stop: check-docker
	$(COMPOSE) down --remove-orphans

containers-clean: check-docker
	@echo "Removing stale textbook-* containers…"
	@docker rm -f $$(docker ps -aq --filter name=^textbook-) 2>/dev/null || true
	@$(COMPOSE) down --remove-orphans 2>/dev/null || true
	@echo "Done. Run make up to start fresh."

restart: ensure-env-docker check-docker
	$(COMPOSE) restart

restart-%: ensure-env-docker check-docker
	@$(resolve_service); $(COMPOSE) restart $$svc

postgres-up: ensure-env-docker check-docker
	$(COMPOSE) up -d postgres

docker-up: ensure-env-docker check-docker
	$(COMPOSE) up -d

docker-down: check-docker
	$(COMPOSE) down

docker-logs: check-docker
	$(COMPOSE) logs -f

logs: docker-logs

logs-%: check-docker
	@$(resolve_service); $(COMPOSE) logs -f $$svc

ps status: check-docker
	$(COMPOSE) ps

urls:
	@echo "Local URLs (default ports from envs/docker.env):"
	@echo "  Frontend     http://localhost:$${FRONTEND_PORT:-5173}"
	@echo "  Backend      http://localhost:$${BACKEND_PORT:-8039}"
	@echo "  API docs     http://localhost:$${BACKEND_PORT:-8039}/docs"
	@echo "  DI service   http://localhost:$${DI_PORT:-8040}"
	@echo "  Anki svc     http://localhost:$${ANKI_SVC_PORT:-8060}"
	@echo "  Docling      http://localhost:$${DOCLING_SERVE_PORT:-5001}"
	@echo "  Fake GCS     http://localhost:4443"

shell: shell-backend

shell-%: check-docker
	@$(resolve_service); \
	$(COMPOSE) exec $$svc sh 2>/dev/null || $(COMPOSE) exec $$svc bash

prod: ensure-env-docker check-docker
	$(COMPOSE_PROD) up -d --build

# ── Docker — build / rebuild images ───────────────────────────────────────────

build-images: ensure-env-docker check-docker
	$(COMPOSE) build $(OWN_SERVICES)

build-images-nocache: ensure-env-docker check-docker
	$(COMPOSE) build --no-cache $(OWN_SERVICES)

rebuild: build-images
	$(COMPOSE) up -d

rebuild-nocache: build-images-nocache
	$(COMPOSE) up -d

rebuild-backend: ensure-env-docker check-docker
	$(COMPOSE) build backend && $(COMPOSE) up -d backend

rebuild-frontend: ensure-env-docker check-docker
	$(COMPOSE) build frontend && $(COMPOSE) up -d frontend

rebuild-di: ensure-env-docker check-docker
	$(COMPOSE) build document-intelligence && $(COMPOSE) up -d document-intelligence

rebuild-anki: ensure-env-docker check-docker
	$(COMPOSE) build anki-svc && $(COMPOSE) up -d anki-svc

pull-images: ensure-env-docker check-docker
	$(COMPOSE) pull $(PULL_SERVICES)

update-parsers: check-docker
	@echo "Pulling latest docling-serve CPU image…"
	@$(COMPOSE) pull docling-serve
	@if $(COMPOSE) config --profiles 2>/dev/null | grep -qx mineru; then \
		echo "Rebuilding mineru-api with latest mineru package…"; \
		$(COMPOSE) --profile mineru build --no-cache mineru-api; \
	else \
		echo "mineru profile not defined in compose — skipped mineru-api rebuild."; \
	fi
	@echo "Done. Restart with: make up-d"

update-containers: check-docker
	@set -e; \
	echo "Pulling third-party images: $(PULL_SERVICES)"; \
	$(COMPOSE) pull $(PULL_SERVICES); \
	echo "Building local app images: $(OWN_SERVICES)"; \
	$(COMPOSE) build $(OWN_SERVICES); \
	echo "Done. Restart with: make up-d"

update-own-containers: check-docker
	@set -e; \
	echo "Rebuilding local code services only: $(OWN_SERVICES)"; \
	$(COMPOSE) build $(OWN_SERVICES); \
	echo "Done. Restart with: make up-d"

# ── Native development ────────────────────────────────────────────────────────

dev-backend:
	@export PATH="$$HOME/.local/bin:$$PATH" && ./scripts/run-backend.sh

dev-frontend:
	@./scripts/run-frontend.sh

dev-both dev-native:
	@./scripts/run-both.sh

dev-local:
	@./scripts/run-local.sh

# ── Production bundles (host) ─────────────────────────────────────────────────

build:
	cd backend && $(POETRY) build
	cd frontend && npm run build

# ── Tests & lint ──────────────────────────────────────────────────────────────

test:
	cd backend && $(POETRY) run pytest

test-frontend:
	cd frontend && npm run test:unit

test-di:
	cd document-intelligence && $(POETRY) run pytest

test-all: test test-di test-frontend

lint:
	cd backend && $(POETRY) run ruff check .

lint-frontend:
	cd frontend && npm run lint

check-frontend:
	cd frontend && npm run check

fmt:
	cd backend && $(POETRY) run ruff check --fix . && $(POETRY) run black .

# ── Database ──────────────────────────────────────────────────────────────────

migrate:
	@if [ -f .env ] && grep -E '^DATABASE_URL=.*@postgres[:/]' .env >/dev/null 2>&1; then \
		$(MAKE) check-docker && $(COMPOSE) run --rm migrate; \
	else \
		cd backend && $(POETRY) run alembic upgrade head; \
	fi

migrate-create:
	@read -p "Enter migration message: " msg; \
	cd backend && $(POETRY) run alembic revision --autogenerate -m "$$msg"

db-reset:
	@echo "⚠️  This will drop and recreate the database schema (alembic downgrade base → upgrade head)."
	@read -p "Continue? (y/N) " confirm; \
	if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
		if [ -f .env ] && grep -E '^DATABASE_URL=.*@postgres[:/]' .env >/dev/null 2>&1; then \
			$(MAKE) check-docker; \
			$(COMPOSE) exec backend alembic downgrade base; \
			$(COMPOSE) exec backend alembic upgrade head; \
		else \
			cd backend && $(POETRY) run alembic downgrade base && $(POETRY) run alembic upgrade head; \
		fi; \
		echo "✅ Database reset complete."; \
	else \
		echo "Cancelled."; \
	fi

# ── Document intelligence (native) ────────────────────────────────────────────

di-install:
	@cd document-intelligence && $(POETRY) install --extras parsers

di-dev:
	@cd document-intelligence && $(POETRY) run uvicorn di.main:app --host 0.0.0.0 --port $${DI_PORT:-8040} --reload

di-test:
	@cd document-intelligence && $(POETRY) run pytest

di-build:
	$(COMPOSE) build document-intelligence

# ── GCP deploy ──────────────────────────────────────────────────────────────────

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

deploy-di:
	./infra/gcp/deploy.sh --di-only

deploy-dry-run:
	./infra/gcp/deploy.sh --dry-run

domain:
	./infra/gcp/domain.sh

# ── Cleanup ───────────────────────────────────────────────────────────────────

clean:
	rm -rf backend/__pycache__ backend/.pytest_cache backend/dist
	rm -rf document-intelligence/**/__pycache__ document-intelligence/.pytest_cache 2>/dev/null || true
	rm -rf anki-svc/**/__pycache__ 2>/dev/null || true
	rm -rf frontend/build frontend/.svelte-kit frontend/node_modules/.vite 2>/dev/null || true

clean-docker: check-docker
	$(COMPOSE) down --remove-orphans
	docker builder prune -f

nuke: check-docker
	@echo "⚠️  This stops the stack and DELETES Docker volumes (Postgres data, Anki collections, DI temp)."
	@read -p "Type 'yes' to confirm: " confirm; \
	if [ "$$confirm" = "yes" ]; then \
		$(COMPOSE) down -v --remove-orphans; \
		echo "✅ Stack stopped and volumes removed."; \
	else \
		echo "Cancelled."; \
	fi
