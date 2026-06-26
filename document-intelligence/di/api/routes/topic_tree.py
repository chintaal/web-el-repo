"""POST /build-topic-tree — recursive topic tree only."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from di.api.routes.analyze import _parse_options
from di.ingestion.workspace import save_upload_to_workspace, workspace
from di.schemas.chapter_cuts import ChapterCut
from di.schemas.document import DocumentMeta
from di.schemas.topic_tree import TopicNode
from di.services.analyzer import analyze_pdf

router = APIRouter(tags=["topic-tree"])


class TopicTreeResponse(BaseModel):
    document: DocumentMeta
    topic_tree: list[TopicNode]
    chapter_cuts: list[ChapterCut]


@router.post("/build-topic-tree", response_model=TopicTreeResponse)
async def build_topic_tree_endpoint(
    file: UploadFile = File(...),
    options: Optional[str] = Form(None),
) -> TopicTreeResponse:
    parsed = _parse_options(options)
    parsed.detect_figures = False

    with workspace() as (root, document_id):
        ws = await save_upload_to_workspace(file, root, document_id)
        full = analyze_pdf(
            ws.pdf_path,
            document_id=ws.document_id,
            file_name=ws.file_name,
            options=parsed,
        )

    return TopicTreeResponse(
        document=full.document,
        topic_tree=full.topic_tree,
        chapter_cuts=full.chapter_cuts,
    )
