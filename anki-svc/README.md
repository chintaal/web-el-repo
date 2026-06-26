# anki-svc

FastAPI microservice that wraps **Anki's compiled Rust core** (via the `anki`
PyPI wheel = `pylib` + the Rust backend) and serves a **multi-tenant** study /
edit / export API to the Textbook Tools SvelteKit frontend.

No Rust toolchain, no rewrite — `pip install anki` ships the abi3 binary core.
This service is the Phase 1/2 deliverable of `repo_audit/ANKI_MIGRATION_PLAN.md`.

## Why a separate service
- Clean boundary around the (commercially-licensed) Anki code.
- The Anki `Collection` is sync, single-writer, thread-affine — it wants its own
  process/scaling profile, isolated from the async backend API.

## Architecture (this service)
```
HTTP (+ Supabase JWT → user_id)
  → CollectionManager.run(user_id, fn)        app/collection/session.py
      → user_locks.acquire(user_id)           app/collection/locks.py  (single writer)
      → CollectionSession (1 worker thread)    opens/owns the anki.Collection
          → fn(collection): scheduler / notes / export
  per-user collection.anki2                    app/storage.py  (local now, GCS-ready)
```
One collection per user; one writer at a time. See PLAN §2 for the cluster-wide
lock + GCS work needed for multi-instance production.

## Run locally
```bash
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8060
```
> Your global `poetry` is currently broken (its venv points at a removed
> Homebrew python). Use the venv above, or `poetry env use python3.13` after
> repairing poetry. `pyproject.toml` is provided for when poetry is fixed.

## Auth in dev
No Supabase secret needed locally: pass `-H 'X-Debug-User: <id>'` (or omit for
the `dev-user` fallback). In production set `SUPABASE_JWT_SECRET`/`SUPABASE_JWKS_URL`.

## Endpoints (Phase 1)
| Method | Path | Purpose |
|---|---|---|
| GET  | `/healthz`, `/version` | liveness + Anki buildhash |
| POST | `/collection/open` | open/create the caller's collection; return counts |
| GET  | `/decks` · POST `/decks` | list / create decks |
| GET  | `/models` | list notetypes |
| POST | `/notes/add` | add a note (`{deck, model, fields}`) |
| GET  | `/review/next` | next due card (rendered Q/A html + FSRS button labels) |
| POST | `/review/answer` | answer (`{card_id, rating, time_taken_ms}`) through FSRS |
| POST | `/export/apkg` | export the collection as `.apkg` |

```bash
# example study loop
curl -s -XPOST localhost:8060/collection/open -H 'X-Debug-User: me'
curl -s -XPOST localhost:8060/notes/add -H 'X-Debug-User: me' \
  -H 'content-type: application/json' \
  -d '{"deck":"Default","model":"Basic","fields":{"Front":"2+2?","Back":"4"}}'
curl -s localhost:8060/review/next -H 'X-Debug-User: me'
curl -s -XPOST localhost:8060/review/answer -H 'X-Debug-User: me' \
  -H 'content-type: application/json' -d '{"card_id":<id>,"rating":"good"}'
```

## Test
```bash
pytest -q
```

## What this is NOT yet (next phases — see PLAN)
- **Proto bridge** for the ported `ts/` Svelte components (`POST /anki/<method>`,
  the `mediasrv.py` equivalent) — these typed JSON endpoints prove the loop; the
  exact-twin UI needs the generated proto client.
- **GCS storage** + **cluster-wide lock** for multi-instance prod (currently
  in-process lock + local disk).
- **Media serving**, **sync**, and the rest of the 245-RPC surface.
