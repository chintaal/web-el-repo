"""Aggregate all anki-svc routers under one APIRouter."""
from __future__ import annotations

from fastapi import APIRouter

from app.anki_api import decks, export, health, notes, review

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(decks.router)
api_router.include_router(notes.router)
api_router.include_router(review.router)
api_router.include_router(export.router)
