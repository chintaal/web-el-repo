"""Export the user's collection as a .apkg package."""
from __future__ import annotations

import os
import tempfile
from typing import Annotated

from anki.collection import Collection
from anki.import_export_pb2 import ExportAnkiPackageOptions
from fastapi import APIRouter, Depends
from fastapi.responses import Response

from app.auth import get_current_user_id
from app.collection.session import manager

router = APIRouter(tags=["export"])

UserId = Annotated[str, Depends(get_current_user_id)]


@router.post("/export/apkg")
async def export_apkg(user_id: UserId) -> Response:
    def _export(col: Collection) -> bytes:
        out_dir = tempfile.mkdtemp()
        out_path = os.path.join(out_dir, "collection.apkg")
        col.export_anki_package(
            out_path=out_path,
            options=ExportAnkiPackageOptions(
                with_scheduling=True, with_media=True, legacy=False
            ),
            limit=None,
        )
        with open(out_path, "rb") as fh:
            return fh.read()

    data = await manager.run(user_id, _export)
    return Response(
        content=data,
        media_type="application/octet-stream",
        headers={"Content-Disposition": 'attachment; filename="collection.apkg"'},
    )
