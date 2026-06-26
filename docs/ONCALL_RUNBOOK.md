# Oncall Runbook

> Last verified: June 2026
> Update this file after every incident with the root cause and resolution.

This document answers "what do I do when X breaks in production?" For architecture background, see [docs/architecture.md](architecture.md). For environment configuration, see [docs/ENVIRONMENT.md](ENVIRONMENT.md).

---

## Table of Contents

1. [Backend Is Down or Returning 500](#1-backend-is-down-or-returning-500)
2. [Document Intelligence Service Unreachable](#2-document-intelligence-service-unreachable)
3. [Database Migration Failure](#3-database-migration-failure)
4. [GCS / File Not Found Errors](#4-gcs--file-not-found-errors)
5. [Anki Export Fails](#5-anki-export-fails)
6. [Anki Model ID Conflict](#6-anki-model-id-conflict)
7. [Scraper Sync Failing](#7-scraper-sync-failing)
8. [Frontend Cannot Reach Backend](#8-frontend-cannot-reach-backend)
9. [Cloud Run Out of Memory](#9-cloud-run-out-of-memory)
10. [How to Roll Back a Deployment](#10-how-to-roll-back-a-deployment)

---

## 1. Backend Is Down or Returning 500

**Symptoms:** `/health` returns non-200, all API calls fail, frontend shows errors.

**Step 1 — Check recent deploys:**
```bash
gcloud run revisions list --service textbook-backend --region us-central1
```
If a recent revision is unhealthy, roll back (see §10).

**Step 2 — Check logs:**
```bash
gcloud logging read 'resource.type="cloud_run_revision" AND resource.labels.service_name="textbook-backend"' \
  --limit 50 --format json | jq '.[].jsonPayload'
```
Look for: startup errors, import errors, database connection failures, unhandled exceptions.

**Step 3 — Check database connectivity:**
```bash
# In Cloud Shell or a local connection with Cloud SQL Auth Proxy
psql $DATABASE_URL -c "SELECT 1;"
```
If this fails, the Cloud SQL instance may be down or the connection string is wrong.

**Step 4 — Check if it's a migration issue:**
```bash
docker compose exec backend alembic current
docker compose exec backend alembic heads
```
If `current != heads`, apply pending migrations: `alembic upgrade head`.

**Step 5 — Restart the Cloud Run revision:**
```bash
gcloud run services update textbook-backend --region us-central1 --no-traffic
gcloud run services update textbook-backend --region us-central1 --traffic LATEST=100
```

---

## 2. Document Intelligence Service Unreachable

**Symptoms:** Chapter detection returns low-confidence chapters, logs show `Connection refused :8040` or `DI service timeout`.

**Impact:** DI service is optional. Backend degrades gracefully — chapter detection still works using geometry-only heuristics (lower quality). Users can continue working; chapter quality will be worse.

**Step 1 — Verify DI is actually down:**
```bash
curl https://textbook-document-intelligence-<id>.asia-south1.run.app/health
```

**Step 2 — Check DI logs:**
```bash
gcloud logging read 'resource.labels.service_name="textbook-document-intelligence"' --limit 30
```
Common causes: Docling startup failure (large model download), OOM (increase Cloud Run memory), timeout on cold start.

**Step 3 — If DI is cold-starting slowly:**
DI with Docling loaded takes 30–60 seconds to start. Cloud Run min-instances may be set to 0. Increase to 1 to prevent cold starts:
```bash
gcloud run services update textbook-document-intelligence \
  --min-instances 1 --region asia-south1
```

**Step 4 — Check DI timeout config in Backend:**
The Backend's `DI_TIMEOUT_SECONDS` env var controls how long it waits for the DI response. If DI is slow but functional, increase this value. See `docs/ENVIRONMENT.md`.

**Step 5 — If DI is permanently down (extended outage):**
The backend will continue serving all requests with geometry-only chapter detection. No action needed until DI is restored. Users should be notified that chapter quality may be reduced.

---

## 3. Database Migration Failure

**Symptoms:** `alembic upgrade head` fails, backend won't start due to schema mismatch, `alembic.exc.MultipleHeads`.

**Case A — Multiple migration heads:**
```
ERROR: alembic.exc.MultipleHeads
```
Two migration branches were created without merging. Fix:
```bash
alembic merge heads -m "merge migration branches"
alembic upgrade head
```
Then commit the new merge migration.

**Case B — Migration fails mid-apply (partial state):**
```bash
# Check current state
alembic current

# Try to complete the failed migration
alembic upgrade head

# If that fails, roll back to the last known good state
alembic downgrade -1

# Fix the migration script, then re-apply
alembic upgrade head
```

**Case C — Migration adds NOT NULL column with no default (fails on non-empty table):**
This is a migration authoring error. Fix:
1. Roll back: `alembic downgrade -1`
2. Edit the migration to add the column as nullable first, backfill, then add NOT NULL constraint
3. Re-run: `alembic upgrade head`

**Case D — Production migration stuck:**
Never run destructive operations on the production database without a verified rollback plan. Take a snapshot of the Cloud SQL instance before any risky migration:
```bash
gcloud sql backups create --instance=textbook-postgres
```

---

## 4. GCS / File Not Found Errors

**Symptoms:** `StorageError: File not found`, PDF renders return 404, `ensure_local()` exceptions in logs.

**Cause:** In production, the local disk is ephemeral. Files should be in GCS. One of:
- The upload never reached GCS (upload failed silently)
- The GCS bucket is misconfigured or inaccessible
- The file path stored in the database doesn't match the GCS path

**Step 1 — Verify GCS bucket is accessible:**
```bash
gsutil ls gs://<project-id>-textbook-uploads/
```

**Step 2 — Check if the specific file is in GCS:**
```bash
gsutil ls "gs://<project-id>-textbook-uploads/<expected_path>"
```

**Step 3 — Check GCS credentials on the backend Cloud Run service:**
```bash
gcloud run services describe textbook-backend --region us-central1 \
  --format "value(spec.template.spec.serviceAccountName)"
```
The service account must have `storage.objectViewer` and `storage.objectCreator` on the GCS bucket.

**Step 4 — If a specific user's file is missing from GCS:**
The file may have been uploaded but the GCS write failed. Ask the user to re-upload the PDF.

---

## 5. Anki Export Fails

**Symptoms:** `POST /anki/export-apkg` returns 500, users cannot download `.apkg`.

**Step 1 — Check if it's a genanki error:**
Look for `genanki.Error` in backend logs. Common causes:
- Model ID conflict (see §6)
- Invalid card data (empty front/back)
- Image render failure (PyMuPDF error)

**Step 2 — Check if the PDF file is accessible:**
Export requires rendering page images. Verify `ensure_local()` is succeeding (see §4).

**Step 3 — Check image render:**
Manually trigger a page render: `GET /pdf/{book_id}/page/1`. If this fails, the problem is in `PDFProcessor`, not `AnkiBuilder`.

**Step 4 — Check for empty cards:**
```sql
SELECT id, cut_id FROM cards WHERE front_html = '' OR back_html = '';
```
Empty cards may cause `genanki` to reject the deck.

---

## 6. Anki Model ID Conflict

**Symptoms:** Users report that imported decks create duplicates in Anki, or existing card progress is lost after a new import.

**Root Cause:** The `ANKI_MODEL_ID_*` constants in `anki_builder.py` were changed between exports. Anki uses these IDs to identify card types. When the ID changes, Anki treats the cards as a new card type and creates duplicates.

**This is an irreversible user-facing regression.** There is no automated fix.

**Mitigation:**
1. Revert `ANKI_MODEL_ID_*` to the original values immediately.
2. Release a new export with the correct IDs.
3. Notify affected users: "Re-import your deck. Open the deck in Anki, select all cards, use 'Find Duplicates' to remove the old versions."

**Prevention:** See [CONTRIBUTING.md §8](../CONTRIBUTING.md#8-the-three-hard-invariants) and `CODEOWNERS`.

---

## 7. Scraper Sync Failing

**Symptoms:** `POST /codeforces/sync` or `/leetcode/sync` returns errors or produces no new problems.

**Codeforces:** Public API, no auth. If failing, the Codeforces API may be down or rate-limiting. Check `https://codeforces.com/api/problemset.problems` directly. No action needed; retry later.

**LeetCode:** GraphQL API with session token. If the session token has expired:
1. Log in to LeetCode in a browser
2. Extract the session cookie (`LEETCODE_SESSION`)
3. Update the `LEETCODE_SESSION_TOKEN` environment variable in Cloud Run
4. Retry the sync

**TakeUForward:** Cloudflare-protected. Requires a session JWT. If failing:
1. Log in to TUF in a browser
2. Extract the JWT from browser dev tools (Network tab, find the Authorization header)
3. Update the `TUF_SESSION_TOKEN` environment variable
4. Retry: `POST /tuf/sync` with the new token in the request body

If the Cloudflare bypass library (`cloudscraper`) is being blocked by a CF update, there may be no immediate fix — check the `cloudscraper` GitHub issues for updates.

---

## 8. Frontend Cannot Reach Backend

**Symptoms:** Browser shows CORS errors, API calls fail with network errors, "Could not connect to backend".

**Step 1 — Verify `VITE_API_URL` is correct:**
The frontend's `VITE_API_URL` env var must point to the backend. In production, this is the Cloud Run backend URL. Check the frontend Cloud Run service environment variables.

**Step 2 — Check CORS configuration:**
The backend's `ALLOWED_ORIGINS` env var must include the frontend's URL. Check `docs/ENVIRONMENT.md` for the correct format.

**Step 3 — Check Cloud Run custom domain routing:**
If using a custom domain, verify DNS maps to the correct Cloud Run service (see `docs/DEPLOYMENT.md` and `infra/cloudflare/`).

---

## 9. Cloud Run Out of Memory

**Symptoms:** Cloud Run revision is killed with `Exit code: 137 (OOM)`, service restarts frequently.

**Common causes:**
- Large PDF uploaded (>500 pages): PyMuPDF holds the entire PDF in memory
- DI service loading Docling models (requires 2–4GB)
- Backend processing many cuts simultaneously (no pagination)

**Immediate fix — Increase Cloud Run memory:**
```bash
gcloud run services update textbook-backend \
  --memory 2Gi --region us-central1

gcloud run services update textbook-document-intelligence \
  --memory 4Gi --region asia-south1
```

**Root fix:**
- Backend: Add pagination to `/cuts/` endpoint (see [technical debt C4](governance/09-technical-debt.md))
- Backend: Add background job queue for large PDF analysis (see [technical debt C3](governance/09-technical-debt.md))
- DI: Ensure Docling models are cached and not reloaded per request

---

## 10. How to Roll Back a Deployment

**Step 1 — Identify the last good revision:**
```bash
gcloud run revisions list --service textbook-backend --region us-central1 --limit 10
```

**Step 2 — Route traffic back to the last good revision:**
```bash
gcloud run services update-traffic textbook-backend \
  --to-revisions=<GOOD_REVISION_NAME>=100 \
  --region us-central1
```

**Step 3 — If the bad deployment included a database migration:**
```bash
# Roll back the migration
docker compose exec backend alembic downgrade -1

# Verify the schema is back to the previous state
docker compose exec backend alembic current
```

**Step 4 — Investigate root cause before re-deploying.**

---

## Post-Incident Protocol

After resolving any incident:
1. Add a new section to this runbook with: date, symptoms, root cause, resolution, prevention
2. If a new failure mode was discovered, add it as a scenario above
3. If a code change is needed to prevent recurrence, create a `fix/` branch
