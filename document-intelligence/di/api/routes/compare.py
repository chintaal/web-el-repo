"""POST /compare-engines — run every parser and surface their outputs side-by-side.

This is the primary tool for diagnosing parser disagreement. The response
deliberately does NOT fuse — it shows what each engine produced.
"""

from __future__ import annotations

from fastapi import APIRouter, File, UploadFile

from di.ingestion.workspace import save_upload_to_workspace, workspace
from di.schemas.analyze import CompareEnginesResponse
from di.services.analyzer import compare_engines

router = APIRouter(tags=["compare"])


@router.post("/compare-engines", response_model=CompareEnginesResponse)
async def compare_engines_endpoint(
    file: UploadFile = File(...),
) -> CompareEnginesResponse:
    with workspace() as (root, document_id):
        ws = await save_upload_to_workspace(file, root, document_id)
        return compare_engines(
            ws.pdf_path,
            document_id=ws.document_id,
            file_name=ws.file_name,
        )
