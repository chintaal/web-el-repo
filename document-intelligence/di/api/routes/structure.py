"""POST /extract-structure — headings + topic tree only.

Convenient for callers that don't need figures or chapter cuts (e.g. a
"build a TOC" workflow).
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from di.api.routes.analyze import _parse_options
from di.ingestion.workspace import save_upload_to_workspace, workspace
from di.schemas.document import DocumentMeta
from di.schemas.headings import Heading
from di.schemas.topic_tree import TopicNode
from di.services.analyzer import analyze_pdf

router = APIRouter(tags=["structure"])


class ExtractStructureResponse(BaseModel):
    document: DocumentMeta
    headings: list[Heading]
    topic_tree: list[TopicNode]


@router.post("/extract-structure", response_model=ExtractStructureResponse)
async def extract_structure(
    file: UploadFile = File(...),
    options: Optional[str] = Form(None),
) -> ExtractStructureResponse:
    parsed = _parse_options(options)
    parsed.detect_figures = False
    parsed.detect_chapter_cuts = False

    with workspace() as (root, document_id):
        ws = await save_upload_to_workspace(file, root, document_id)
        full = analyze_pdf(
            ws.pdf_path,
            document_id=ws.document_id,
            file_name=ws.file_name,
            options=parsed,
        )

    return ExtractStructureResponse(
        document=full.document,
        headings=full.headings,
        topic_tree=full.topic_tree,
    )
