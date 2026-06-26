"""Health and engine introspection routes."""

from __future__ import annotations

from fastapi import APIRouter

from di import __version__
from di.parsers.registry import parser_engine_infos
from di.schemas.document import EngineInfo

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    """Liveness probe — always returns 200 once the process is up."""
    return {"status": "ok", "service": "document-intelligence", "version": __version__}


@router.get("/ready")
def ready() -> dict:
    """Readiness probe — at least PyMuPDF must be importable to serve traffic."""
    engines = parser_engine_infos()
    geometry_ok = any(e.role == "geometry" and e.available for e in engines)
    return {
        "ready": geometry_ok,
        "engines": [e.model_dump() for e in engines],
    }


@router.get("/engines", response_model=list[EngineInfo])
def engines() -> list[EngineInfo]:
    """Inventory of every engine the service knows about, available or not."""
    return parser_engine_infos()
