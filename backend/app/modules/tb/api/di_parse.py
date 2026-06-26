"""POST /di/parse — upload a PDF, run Docling/MinerU via the DI service, return topic tree.

This is a standalone endpoint that does NOT require a book record.
It accepts a raw PDF upload, forwards it to the document-intelligence service,
and returns the topic_tree + chapter_cuts for display in the frontend parser view.
"""
from __future__ import annotations

import json
import logging

import httpx
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from typing import Any

from app.config import settings

router = APIRouter(prefix="/di", tags=["document-intelligence"])
_log = logging.getLogger(__name__)
REQUIRED_PARSERS = {"docling", "mineru"}


# ── Minimal wire types (mirrors di/schemas/topic_tree.py and chapter_cuts.py) ──

class SpanInfo(BaseModel):
    page: int
    start_y: float = 0.0
    end_y: float = 0.0


class TopicNode(BaseModel):
    id: str
    title: str
    numbering: str | None = None
    level: int
    span_start: SpanInfo
    span_end: SpanInfo | None = None
    children: list["TopicNode"] = Field(default_factory=list)
    confidence: float


TopicNode.model_rebuild()


class ChapterCut(BaseModel):
    heading: str
    level: int
    start_page: int
    end_page: int | None = None
    confidence: float


class DocumentMeta(BaseModel):
    document_id: str
    file_name: str
    page_count: int
    has_text_layer: bool
    is_likely_scanned: bool
    parsers_used: list[str]
    ocr_used: bool
    elapsed_ms: float


class ParseResponse(BaseModel):
    document: DocumentMeta
    topic_tree: list[TopicNode] = Field(default_factory=list)
    chapter_cuts: list[ChapterCut] = Field(default_factory=list)
    per_engine_topic_trees: dict[str, list[TopicNode]] = Field(default_factory=dict)
    # Raw blocks (all content, pre-fusion) from each parser — key is engine name.
    per_engine_blocks: dict[str, list[dict]] = Field(default_factory=dict)
    strict_mode_ok: bool = True
    required_parsers: list[str] = Field(default_factory=lambda: sorted(REQUIRED_PARSERS))
    missing: dict[str, list[str]] = Field(default_factory=dict)
    parser_engine_errors: dict[str, str] = Field(default_factory=dict)
    # Direct parser payloads (no normalization/fusion); useful for parser eval UI.
    raw_parser_payloads: dict[str, dict[str, Any]] = Field(default_factory=dict)
    raw_parser_markdown: dict[str, str] = Field(default_factory=dict)
    # "Processed markdown" synthesized from normalized per_engine_blocks for comparison.
    processed_markdown: dict[str, str] = Field(default_factory=dict)


# ── Endpoint ─────────────────────────────────────────────────────────────────

@router.post("/parse", response_model=ParseResponse)
async def parse_pdf(
    file: UploadFile = File(..., description="PDF file to parse"),
) -> ParseResponse:
    """Upload a PDF and parse it with Docling/MinerU via the DI service.

    Returns the fused topic tree, chapter cuts, and per-engine topic trees.
    """
    if not settings.DOCUMENT_INTELLIGENCE_URL:
        raise HTTPException(
            status_code=503,
            detail="DOCUMENT_INTELLIGENCE_URL is not configured",
        )

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    di_url = f"{settings.DOCUMENT_INTELLIGENCE_URL.rstrip('/')}/analyze-document"
    _log.info("Forwarding %s to DI %s", file.filename, di_url)

    pdf_bytes = await file.read()

    timeout = httpx.Timeout(
        connect=30.0,
        read=float(settings.BACKEND_DI_PARSE_TIMEOUT_SECONDS),
        write=60.0,
        pool=30.0,
    )

    _di_headers = {}
    if settings.DI_INTERNAL_SECRET:
        _di_headers["x-internal-secret"] = settings.DI_INTERNAL_SECRET

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                di_url,
                headers=_di_headers,
                files={"file": (file.filename, pdf_bytes, "application/pdf")},
                # Strict mode: require only docling + mineru, no fallback engines.
                data={
                    "options": json.dumps(
                        {
                            "include_per_engine_headings": True,
                            "parsers": ["docling", "mineru"],
                            # Parser-eval endpoint must not rely on fallback recovery.
                            "enable_ocr_fallback": False,
                        }
                    )
                },
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="DI service timed out") from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not reach DI service: {exc}",
        ) from exc

    if response.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail=f"DI service returned {response.status_code}: {response.text[:500]}",
        )

    payload: dict[str, Any] = response.json()

    doc_raw = payload.get("document", {})
    document = DocumentMeta(
        document_id=doc_raw.get("document_id", ""),
        file_name=doc_raw.get("file_name", file.filename or ""),
        page_count=doc_raw.get("page_count", 0),
        has_text_layer=doc_raw.get("has_text_layer", True),
        is_likely_scanned=doc_raw.get("is_likely_scanned", False),
        parsers_used=doc_raw.get("parsers_used", []),
        ocr_used=doc_raw.get("ocr_used", False),
        elapsed_ms=doc_raw.get("elapsed_ms", 0.0),
    )

    def _node(raw: dict[str, Any]) -> TopicNode:
        ss = raw.get("span_start") or {}
        se = raw.get("span_end")
        return TopicNode(
            id=raw.get("id", ""),
            title=raw.get("title", ""),
            numbering=raw.get("numbering"),
            level=raw.get("level", 0),
            span_start=SpanInfo(page=ss.get("page", 1), start_y=ss.get("start_y", 0.0), end_y=ss.get("end_y", 0.0)),
            span_end=SpanInfo(page=se.get("page", 1), start_y=se.get("start_y", 0.0), end_y=se.get("end_y", 0.0)) if se else None,
            children=[_node(c) for c in raw.get("children", [])],
            confidence=raw.get("confidence", 0.0),
        )

    topic_tree = [_node(n) for n in payload.get("topic_tree", [])]

    chapter_cuts = [
        ChapterCut(
            heading=c.get("heading", ""),
            level=c.get("level", 0),
            start_page=c.get("start_page", 1),
            end_page=c.get("end_page"),
            confidence=c.get("confidence", 0.0),
        )
        for c in payload.get("chapter_cuts", [])
    ]

    per_engine_topic_trees: dict[str, list[TopicNode]] = {
        engine: [_node(n) for n in nodes]
        for engine, nodes in (payload.get("per_engine_topic_trees") or {}).items()
    }

    per_engine_blocks: dict[str, list[dict]] = {
        engine: blocks
        for engine, blocks in (payload.get("per_engine_blocks") or {}).items()
    }
    raw_parser_payloads = await _fetch_raw_parser_payloads(pdf_bytes, file.filename)
    raw_parser_markdown = {
        engine: md
        for engine, md in {
            "docling": _extract_docling_markdown(raw_parser_payloads.get("docling")),
            "mineru": _extract_mineru_markdown(raw_parser_payloads.get("mineru")),
        }.items()
        if md
    }
    processed_markdown = {
        engine: _blocks_to_markdown(blocks)
        for engine, blocks in per_engine_blocks.items()
        if blocks
    }
    parser_engine_errors: dict[str, str] = {
        e.get("name"): (e.get("error") or "unknown parser error")
        for e in (payload.get("engines") or [])
        if e.get("role") == "parser" and not e.get("available", False) and e.get("name")
    }

    used_parsers = set(document.parsers_used)
    returned_trees = set(per_engine_topic_trees.keys())
    returned_blocks = set(per_engine_blocks.keys())
    missing_from_used = sorted(REQUIRED_PARSERS - used_parsers)
    missing_from_trees = sorted(REQUIRED_PARSERS - returned_trees)
    missing_from_blocks = sorted(REQUIRED_PARSERS - returned_blocks)

    _log.info(
        "DI parse debug file=%s parsers_used=%s trees=%s blocks=%s",
        file.filename,
        sorted(used_parsers),
        sorted(returned_trees),
        sorted(returned_blocks),
    )

    strict_mode_ok = not (missing_from_used or missing_from_trees or missing_from_blocks)
    if not strict_mode_ok or parser_engine_errors:
        # Hard fail for parser-eval route: never return fused fallback output if
        # required parser engines are missing/disabled/errored.
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Strict parser mode failed: required parser outputs are incomplete",
                "required_parsers": sorted(REQUIRED_PARSERS),
                "missing": {
                    "parsers_used": missing_from_used,
                    "per_engine_topic_trees": missing_from_trees,
                    "per_engine_blocks": missing_from_blocks,
                },
                "parser_engine_errors": parser_engine_errors,
            },
        )

    return ParseResponse(
        document=document,
        topic_tree=topic_tree,
        chapter_cuts=chapter_cuts,
        per_engine_topic_trees=per_engine_topic_trees,
        per_engine_blocks=per_engine_blocks,
        strict_mode_ok=strict_mode_ok,
        required_parsers=sorted(REQUIRED_PARSERS),
        missing={
            "parsers_used": missing_from_used,
            "per_engine_topic_trees": missing_from_trees,
            "per_engine_blocks": missing_from_blocks,
        },
        parser_engine_errors=parser_engine_errors,
        raw_parser_payloads=raw_parser_payloads,
        raw_parser_markdown=raw_parser_markdown,
        processed_markdown=processed_markdown,
    )


def _blocks_to_markdown(blocks: list[dict[str, Any]]) -> str:
    """Approximate markdown generated from normalized parser blocks."""
    if not blocks:
        return ""
    sorted_blocks = sorted(
        blocks,
        key=lambda b: (int(b.get("page", 1)), float((b.get("bbox") or {}).get("y", 0.0))),
    )
    lines: list[str] = []
    for blk in sorted_blocks:
        text = str(blk.get("text") or "").strip()
        if not text:
            continue
        kind = str(blk.get("kind") or "")
        raw_level = blk.get("raw_level")
        if kind == "heading":
            level = int(raw_level) if isinstance(raw_level, int) and raw_level >= 0 else 1
            heading_level = max(1, min(6, level + 1))
            lines.append(f"{'#' * heading_level} {text}")
        elif kind == "list_item":
            lines.append(f"- {text}")
        elif kind in {"formula", "table"}:
            lines.append(f"```text\n{text}\n```")
        else:
            lines.append(text)
    return "\n\n".join(lines).strip()


async def _fetch_raw_parser_payloads(pdf_bytes: bytes, filename: str) -> dict[str, dict[str, Any]]:
    """Fetch direct parser HTTP outputs for eval/debug UI."""
    payloads: dict[str, dict[str, Any]] = {}
    timeout = httpx.Timeout(connect=20.0, read=240.0, write=60.0, pool=20.0)

    if settings.DI_DOCLING_SERVE_URL:
        endpoint = f"{settings.DI_DOCLING_SERVE_URL.rstrip('/')}/v1/convert/file"
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    endpoint,
                    files={"files": (filename, pdf_bytes, "application/pdf")},
                    # Docling expects repeated enum values for to_formats, not
                    # a single comma-separated string.
                    data=[
                        ("to_formats", "json"),
                        ("to_formats", "md"),
                        ("do_ocr", "false"),
                        ("do_table_structure", "true"),
                        ("image_export_mode", "placeholder"),
                    ],
                )
            payloads["docling"] = {"status_code": resp.status_code, "payload": _safe_json(resp)}
        except Exception as exc:  # noqa: BLE001
            payloads["docling"] = {"error": f"{type(exc).__name__}: {exc}"}

    if settings.DI_MINERU_API_URL:
        endpoint = f"{settings.DI_MINERU_API_URL.rstrip('/')}/file_parse"
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    endpoint,
                    files={"files": (filename, pdf_bytes, "application/pdf")},
                    data={
                        "backend": settings.DI_MINERU_BACKEND,
                        "parse_method": settings.DI_MINERU_PARSE_METHOD,
                        "return_middle_json": "true",
                        "return_md": "true",
                        "return_content_list": "false",
                        "return_images": "false",
                    },
                )
            payloads["mineru"] = {"status_code": resp.status_code, "payload": _safe_json(resp)}
        except Exception as exc:  # noqa: BLE001
            payloads["mineru"] = {"error": f"{type(exc).__name__}: {exc}"}

    return payloads


def _safe_json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except Exception:  # noqa: BLE001
        return {"raw_text": response.text[:20000]}


def _extract_docling_markdown(entry: dict[str, Any] | None) -> str:
    payload = (entry or {}).get("payload")
    if not isinstance(payload, dict):
        return ""
    # Support several docling-serve payload shapes.
    candidates = [
        payload.get("markdown"),
        payload.get("md_content"),
        ((payload.get("document") or {}).get("md_content")),
        ((payload.get("document") or {}).get("markdown")),
    ]
    for c in candidates:
        if isinstance(c, str) and c.strip():
            return c
    return ""


def _extract_mineru_markdown(entry: dict[str, Any] | None) -> str:
    payload = (entry or {}).get("payload")
    if not isinstance(payload, dict):
        return ""
    results = payload.get("results") or {}
    if isinstance(results, dict):
        for item in results.values():
            if not isinstance(item, dict):
                continue
            for key in ("md_content", "markdown", "md"):
                v = item.get(key)
                if isinstance(v, str) and v.strip():
                    return v
    # Fallback if provider returns markdown as top-level text blob.
    top = payload.get("markdown")
    if isinstance(top, str) and top.strip():
        return top
    return ""
