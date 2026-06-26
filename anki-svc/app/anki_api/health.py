"""Liveness + version endpoints."""
from __future__ import annotations

from fastapi import APIRouter

from app.schemas import VersionInfo

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/version", response_model=VersionInfo)
async def version() -> VersionInfo:
    import anki.buildinfo
    from anki import _rsbridge

    return VersionInfo(
        anki_version=anki.buildinfo.version,
        buildhash=_rsbridge.buildhash(),
    )
