"""
anki-svc — entrypoint
=====================
FastAPI microservice wrapping Anki's compiled Rust core (via the `anki` PyPI
wheel = pylib + Rust backend). Serves a multi-tenant study/edit/export API to
the Textbook Tools SvelteKit frontend. One collection per user; one writer at a
time (see app/collection/session.py).

Run (dev):  uvicorn app.main:app --reload --port 8060
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.anki_api.router import api_router
from app.collection.session import manager
from app.config import settings

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("anki-svc")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("anki-svc starting (env=%s, data_dir=%s)", settings.environment, settings.data_dir)
    yield
    log.info("anki-svc shutting down — flushing %s open collection(s)", 0)
    await manager.close_all()


app = FastAPI(title="anki-svc", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
