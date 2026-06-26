"""POST /extract-figures — figures + tables only."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from di.api.routes.analyze import _parse_options
from di.ingestion.workspace import save_upload_to_workspace, workspace
from di.schemas.document import DocumentMeta
from di.schemas.figures import Figure, Table
from di.services.analyzer import analyze_pdf

router = APIRouter(tags=["figures"])


class ExtractFiguresResponse(BaseModel):
    document: DocumentMeta
    figures: list[Figure]
    tables: list[Table]


@router.post("/extract-figures", response_model=ExtractFiguresResponse)
async def extract_figures(
    file: UploadFile = File(...),
    options: Optional[str] = Form(None),
) -> ExtractFiguresResponse:
    parsed = _parse_options(options)
    parsed.build_topic_tree = False
    parsed.detect_chapter_cuts = False

    with workspace() as (root, document_id):
        ws = await save_upload_to_workspace(file, root, document_id)
        full = analyze_pdf(
            ws.pdf_path,
            document_id=ws.document_id,
            file_name=ws.file_name,
            options=parsed,
        )

    return ExtractFiguresResponse(
        document=full.document,
        figures=full.figures,
        tables=full.tables,
    )
