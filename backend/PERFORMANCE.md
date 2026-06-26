# Backend Performance Plan

> FastAPI backend (`backend/`) — textbook pipeline, taxonomy, CoachPilot, Coursito, TimeTunes.
> Last assessed: 2026-06-26.

## Executive summary — top 3 levers

1. **Database query efficiency** — N+1 lazy loads on taxonomy routes (`/areas/`), unbounded list endpoints (`/tb/cards/`, `/tb/chapters/`), and analytics that load full time-entry sets into Python. Composite indexes on hot filter columns reduce scan cost.
2. **Response payload & transfer** — Large JSON arrays (cuts, cards, chapters) ship uncompressed. GZip middleware and pagination caps cut TTFB and bandwidth on Cloud Run.
3. **Cold start & blocking I/O** — Heavy imports (OpenCV, scikit-learn, ChromaDB, CoachPilot RAG) load at import time; sync DB/CPU work runs inside `async def` upload handlers, blocking the event loop under concurrent load.

---

## Current state

### What's working

| Area | Status |
|------|--------|
| Connection pooling | SQLAlchemy pool with `pool_pre_ping`, `pool_recycle=1800` ([database.py](app/database.py)) |
| Composite indexes | `cuts`, `chapters`, `cards` have book-scoped indexes ([models](app/modules/tb/models/)) |
| Request timing | `RequestMiddleware` logs method, path, status, duration, request-id ([main.py](app/main.py)) |
| Pagination (partial) | `/books/`, `/cuts/` (opt-in limit), TimeTunes CRUD use `skip`/`limit` |
| LLM timeouts | LiteLLM `timeout_seconds` + retries configured at startup |
| JWKS cache | 1-hour in-memory cache with lock ([jwt_verify.py](app/auth/jwt_verify.py)) |
| CoachPilot cache | MD5-keyed in-memory cache (100 entries) |

### Bottlenecks (prioritized)

#### P0 — High impact, low–medium effort

| Issue | Location | Impact |
|-------|----------|--------|
| **N+1 on `/areas/`** | [areas.py](app/api/areas.py) — lazy `area.topics` → `topic.books` per row | 1 + N + M queries per library page load |
| **Unbounded card/chapter lists** | [cards.py](app/modules/tb/api/cards.py), [chapters.py](app/modules/tb/api/chapters.py) | Memory + serialization blow-up for large books |
| **No response compression** | [main.py](app/main.py) | Large cut/card payloads over WAN |
| **TimeTunes analytics load-all** | [crud.py](app/modules/timetunes/crud.py) `get_time_*` — `.all()` then Python aggregation | Full-table scan + O(n) Python for date ranges |

#### P1 — Medium impact

| Issue | Location | Impact |
|-------|----------|--------|
| **Sync blocking in async routes** | [books.py](app/modules/tb/api/books.py) `upload_book`, [di_parse.py](app/modules/tb/api/di_parse.py) | Event-loop starvation under concurrent uploads |
| **Heavy module-level imports** | [main.py](app/main.py) mounts 15+ TB routers at import; CoachPilot imports Chroma/OpenAI at load | Slow Cloud Run cold starts (~seconds) |
| **Health check opens new session** | [main.py](app/main.py) `health_check()` uses `SessionLocal()` per probe | Extra pool churn from K8s/Cloud Run probes |
| **Missing composite indexes** | `areas(learner_id, sort_order)`, `topics(learner_id, area_id, sort_order)`, `time_entries(learner_id, start_time)` | Sequential scans as data grows |
| **Cuts default unlimited** | [cuts.py](app/modules/tb/api/cuts.py) `limit=0` returns all cuts | Intentional for editor; risky for very large books |

#### P2 — Lower priority / structural

| Issue | Location | Impact |
|-------|----------|--------|
| **No Redis / shared cache** | CoachPilot, CV guidance caches are process-local | Cache miss on every Cloud Run instance |
| **No APM / metrics** | Logging only (`app.requests`, `app.api`) | No p50/p99 dashboards, no slow-query tracing |
| **CoachPilot RAG sync** | [coachpilot/api.py](app/modules/coachpilot/api.py) blocking OpenAI + Chroma in async handler | Long tail latency |
| **PDF/CPU on request thread** | `pdf_processor`, `cv_cards_engine`, OpenCV paths | CPU-bound; needs worker queue for scale |

---

## Roadmap

### Sprint 1 — Quick wins ✅ (implemented)

| # | Change | Effort | Risk |
|---|--------|--------|------|
| 1 | GZip response compression middleware | S | Low |
| 2 | Slow-request warnings (>500 ms) in existing middleware | S | Low |
| 3 | `selectinload` on `/areas/` to fix N+1 | S | Low |
| 4 | Pagination caps on `/tb/cards/`, `/tb/chapters/`, `/topics/` | S | Low — defaults generous (2000–5000) |
| 5 | Composite DB indexes migration | S | Low |
| 6 | Pool + slow-request settings via env ([config.py](app/config.py)) | S | Low |
| 7 | Health check uses pooled connection, not new session | S | Low |

### Sprint 2 — Structural (M/L)

| # | Change | Effort |
|---|--------|--------|
| 1 | Offload CPU/sync DB to `run_in_executor` or sync workers (`--workers 2+`) | M |
| 2 | Lazy-import heavy TB services (OpenCV, sklearn) on first use | M |
| 3 | SQL aggregation for TimeTunes analytics (replace Python `.all()`) | M |
| 4 | Redis cache layer for CoachPilot + session-scoped read caches | L |
| 5 | Background job queue (Cloud Tasks / Celery) for PDF pipeline, Anki gen | L |
| 6 | OpenTelemetry + Cloud Trace / structured JSON logging | M |
| 7 | Async SQLAlchemy (`asyncpg`) for I/O-bound routes | L |
| 8 | Frontend cursor pagination for cards/cuts when books exceed caps | M |

---

## Target architecture

```mermaid
flowchart TB
    subgraph clients [Clients]
        FE[SvelteKit Frontend]
    end

    subgraph edge [Edge]
        CF[Cloudflare / CDN]
    end

    subgraph compute [Cloud Run]
        API[FastAPI Backend]
        GZip[GZip Middleware]
        ReqMW[Request Timing Middleware]
        API --> GZip --> ReqMW
    end

    subgraph data [Data Layer]
        PG[(PostgreSQL 18)]
        GCS[(GCS / local uploads)]
        Redis[(Redis - Sprint 2)]
    end

    subgraph services [External Services]
        DI[Document Intelligence]
        SB[Supabase Auth JWKS]
        LLM[LiteLLM providers]
        CP[CoachPilot Chroma RAG]
    end

    FE --> CF --> API
    API --> PG
    API --> GCS
    API -.-> Redis
    API --> DI
    API --> SB
    API --> LLM
    API --> CP
```

**Sprint 1 focus:** compress responses, cap list payloads, eager-load taxonomy, index hot paths, tune pool + observability hooks.

---

## Measurement checklist

Before/after each sprint, capture:

- [ ] **Cold start** — Cloud Run revision deploy → first `/health` 200 (target: <3 s)
- [ ] **Library load** — `GET /areas/` p95 latency and query count (target: ≤3 queries, p95 <200 ms local)
- [ ] **Large book** — `GET /tb/cards/?book_id=X` payload size + duration with 500+ cards
- [ ] **Compression** — `curl -H 'Accept-Encoding: gzip' -w '%{size_download}'` on `/areas/` (expect ≥60% reduction on JSON)
- [ ] **Pool saturation** — log `pool.checkedout()` under 10 concurrent requests (no timeouts)
- [ ] **Slow requests** — grep `SLOW` in logs; triage any path >500 ms
- [ ] **Test suite** — `cd backend && poetry run pytest -q` green
- [ ] **Load smoke** — `hey -n 200 -c 10 http://localhost:8039/health` no 5xx

### Local profiling commands

```bash
# Run backend
cd backend && poetry run uvicorn app.main:app --port 8039

# Query count (enable SQL echo temporarily or use sqlalchemy logging)
LOG_LEVEL=DEBUG poetry run pytest tests/test_api_smoke.py -q

# Response size with compression
curl -s -H 'Accept-Encoding: gzip' -o /dev/null -w 'bytes=%{size_download} time=%{time_total}s\n' \
  -H "Authorization: Bearer $TOKEN" http://localhost:8039/areas/
```

---

## References

- [backend/README.md](README.md) — setup, existing pool/index notes
- [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md) — Cloud Run deployment
- [docs/LOCAL_DEV.md](../docs/LOCAL_DEV.md) — local dev stack
