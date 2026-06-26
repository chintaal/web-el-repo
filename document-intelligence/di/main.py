"""Document Intelligence service entry-point.

Run with::

    uvicorn di.main:app --host 0.0.0.0 --port 8040 --reload

Production: gunicorn / uvicorn workers behind the existing reverse proxy.
"""

from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from di import __version__
from di.api.routes import analyze, compare, figures, health, structure
from di.api.routes import topic_tree as topic_tree_route
from di.config import settings
from di.logging_config import configure as configure_logging

configure_logging("DEBUG" if settings.DI_DEBUG else "INFO")
_log = logging.getLogger(__name__)

app = FastAPI(
    title="Document Intelligence",
    version=__version__,
    description=(
        "Turns raw documents into stable structured knowledge. "
        "Phase 1: Docling + MinerU + Tesseract + PyMuPDF, with deterministic fusion."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Internal-secret gate ──────────────────────────────────────────────────────
# Reject requests that are missing the shared Backend → DI secret.
# Exempted paths: /health, /ready (liveness probes must never require a secret).
_EXEMPT_PATHS = {"/health", "/ready"}


@app.middleware("http")
async def internal_secret_gate(request: Request, call_next):
    """Reject requests that do not carry the correct X-Internal-Secret header.

    This is defense-in-depth: the primary protection is network isolation
    (DI is not exposed to the public internet). The secret provides a last-resort
    guard if the network boundary is ever misconfigured.

    Only active when DI_INTERNAL_SECRET is set in config.
    """
    if settings.DI_INTERNAL_SECRET and request.url.path not in _EXEMPT_PATHS:
        incoming = request.headers.get("x-internal-secret", "")
        # Constant-time comparison to prevent timing attacks.
        import hmac
        if not hmac.compare_digest(incoming, settings.DI_INTERNAL_SECRET):
            return JSONResponse(
                status_code=401,
                content={"detail": "Missing or invalid X-Internal-Secret header"},
            )
    return await call_next(request)


@app.middleware("http")
async def request_context(request: Request, call_next):
    """Tag every request with an id and log timing — mirrors the backend."""
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    t0 = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:  # noqa: BLE001
        elapsed = (time.perf_counter() - t0) * 1000.0
        _log.exception("[%s] %s %s — unhandled (%.0f ms)", rid, request.method, request.url.path, elapsed)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal Server Error", "request_id": rid},
            headers={"x-request-id": rid},
        )
    elapsed = (time.perf_counter() - t0) * 1000.0
    response.headers["x-request-id"] = rid
    if request.url.path not in ("/health", "/ready"):
        _log.info("[%s] %s %s → %s (%.0f ms)", rid, request.method, request.url.path, response.status_code, elapsed)
    return response


# ── Routers ──────────────────────────────────────────────────────────────────
app.include_router(health.router)
app.include_router(analyze.router)
app.include_router(structure.router)
app.include_router(figures.router)
app.include_router(topic_tree_route.router)
app.include_router(compare.router)


@app.get("/")
def root():
    return {
        "service": "document-intelligence",
        "version": __version__,
        "endpoints": [
            "/health",
            "/ready",
            "/engines",
            "/analyze-document",
            "/extract-structure",
            "/extract-figures",
            "/build-topic-tree",
            "/compare-engines",
        ],
    }
