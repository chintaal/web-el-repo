"""MinerU parser adapter — HTTP client for the mineru-api service.

Calls the custom CPU-based MinerU API container (built from
``document-intelligence/docker/mineru-api/``) via its REST API
(``POST /file_parse``) instead of importing ``magic_pdf`` / ``mineru``
directly.  The DI service stays lean; all model weights live inside the
dedicated mineru-api container.

Configuration (via Settings):
  DI_MINERU_API_URL       URL of the mineru-api container, e.g.
                          ``http://mineru-api:8000``.  When unset the parser
                          reports itself as unavailable.
  DI_MINERU_BACKEND       MinerU backend to request (default: ``pipeline``).
                          Use ``pipeline`` for CPU; ``hybrid-auto-engine`` for
                          GPU-accelerated processing.
  DI_MINERU_PARSE_METHOD  Parse method (default: ``auto``).
                          ``txt`` skips OCR (faster, for text PDFs);
                          ``auto`` selects automatically.

Wire format
  Request:  multipart/form-data — ``files`` (PDF binary), ``backend``,
            ``parse_method``, ``return_middle_json=true``, ``return_md=false``.
  Response: ``{"results": {"<stem>": {"middle_json": "<JSON string>"}}, …}``
  The ``middle_json`` value is parsed with the same logic as the old
  in-process MinerU adapter (``pdf_info`` → ``para_blocks``).
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Optional

import httpx

from di.config import settings
from di.parsers.base import BlockKind, ParserResult, RawBlock
from di.schemas.common import Bbox

_log = logging.getLogger(__name__)


class MineruParser:
    name = "mineru"
    version: Optional[str] = None  # filled from response field when available

    def is_available(self) -> bool:
        """True when DI_MINERU_API_URL is configured."""
        url = settings.DI_MINERU_API_URL
        if not url:
            _log.debug("DI_MINERU_API_URL not set; mineru parser unavailable")
            return False
        return True

    def parse(self, pdf_path: Path) -> ParserResult:
        t0 = time.perf_counter()
        if not self.is_available():
            return ParserResult(parser=self.name, error="DI_MINERU_API_URL not configured")
        try:
            blocks = self._do_parse(pdf_path)
            return ParserResult(
                parser=self.name,
                blocks=blocks,
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )
        except Exception as e:  # noqa: BLE001
            _log.exception("MinerU HTTP parsing failed: %s", e)
            return ParserResult(
                parser=self.name,
                error=f"{type(e).__name__}: {e}",
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )

    # ── internals ────────────────────────────────────────────────────────────

    def _do_parse(self, pdf_path: Path) -> list[RawBlock]:
        base_url = settings.DI_MINERU_API_URL.rstrip("/")  # type: ignore[union-attr]
        endpoint = f"{base_url}/file_parse"
        backend = settings.DI_MINERU_BACKEND
        parse_method = settings.DI_MINERU_PARSE_METHOD

        _log.info(
            "Sending %s to mineru-api at %s (backend=%s method=%s)",
            pdf_path.name, endpoint, backend, parse_method,
        )
        pdf_bytes = pdf_path.read_bytes()

        with httpx.Client(timeout=settings.DI_MINERU_TIMEOUT) as client:
            response = client.post(
                endpoint,
                files={"files": (pdf_path.name, pdf_bytes, "application/pdf")},
                data={
                    "backend": backend,
                    "parse_method": parse_method,
                    "return_middle_json": "true",
                    "return_md": "false",
                    "return_content_list": "false",
                    "return_images": "false",
                },
            )

        if response.status_code not in (200, 202):
            raise RuntimeError(
                f"mineru-api returned HTTP {response.status_code}: "
                f"{response.text[:400]}"
            )

        payload = response.json()
        self.version = payload.get("version")

        results: dict = payload.get("results") or {}
        if not results:
            raise RuntimeError("mineru-api returned empty results dict")

        # There is exactly one key — the PDF stem.
        file_data = next(iter(results.values()))
        middle_json_raw = file_data.get("middle_json")
        if not middle_json_raw:
            raise RuntimeError("mineru-api response missing middle_json")

        middle: dict = (
            json.loads(middle_json_raw)
            if isinstance(middle_json_raw, str)
            else middle_json_raw
        )
        blocks = list(_parse_middle_json(middle, source=self.name))
        _log.info("MinerU produced %d blocks for %s", len(blocks), pdf_path.name)
        return blocks


# ── middle.json walker ──────────────────────────────────────────────────────
# This section is identical in logic to the previous in-process adapter so
# that switching to the HTTP backend produces byte-for-byte the same output.


def _parse_middle_json(middle: dict, *, source: str):
    pdf_info = middle.get("pdf_info") or middle.get("pdf_info_list") or []
    for page_idx, page in enumerate(pdf_info):
        page_w, page_h = _page_size(page)
        page_no = int(page.get("page_idx", page_idx)) + 1
        for blk in page.get("para_blocks", []) or page.get("blocks", []) or []:
            yield from _walk_block(blk, page_no, page_w, page_h, source)


def _walk_block(blk: dict, page_no: int, pw: float, ph: float, source: str):
    btype = (blk.get("type") or "").lower()
    bbox_raw = blk.get("bbox") or blk.get("poly") or [0, 0, 0, 0]
    bbox = _bbox_from_xyxy(bbox_raw, pw, ph)
    text = _block_text(blk)

    kind = _kind_for(btype, blk)
    raw_level = blk.get("level")
    if raw_level is None and "text_level" in blk:
        raw_level = int(blk["text_level"])

    yield RawBlock(
        page=page_no,
        bbox=bbox,
        text=text,
        kind=kind,
        source=source,
        raw_level=int(raw_level) if isinstance(raw_level, (int, float)) else None,
        confidence=0.85 if kind == BlockKind.HEADING else 0.7,
    )

    # Captions are often a child block on figures/tables in MinerU.
    for child_field in ("captions", "caption_block", "footnote"):
        for c in blk.get(child_field, []) or []:
            cb = _bbox_from_xyxy(c.get("bbox") or [0, 0, 0, 0], pw, ph)
            ctext = _block_text(c)
            if ctext:
                yield RawBlock(
                    page=page_no,
                    bbox=cb,
                    text=ctext,
                    kind=BlockKind.CAPTION,
                    source=source,
                    confidence=0.7,
                )


def _kind_for(btype: str, blk: dict) -> BlockKind:
    if btype in {"title", "heading", "section_header"}:
        return BlockKind.HEADING
    if btype == "text":
        # MinerU marks headings as text with text_level set; treat that as heading.
        if blk.get("text_level"):
            return BlockKind.HEADING
        return BlockKind.PARAGRAPH
    if btype in {"image", "figure", "picture"}:
        return BlockKind.IMAGE
    if btype in {"table", "table_caption"}:
        return BlockKind.TABLE
    if btype in {"equation", "interline_equation", "inline_equation", "formula"}:
        return BlockKind.FORMULA
    if btype in {"list", "list_item"}:
        return BlockKind.LIST_ITEM
    if btype in {"footnote"}:
        return BlockKind.FOOTNOTE
    if btype in {"header", "page_header"}:
        return BlockKind.HEADER
    if btype in {"footer", "page_footer"}:
        return BlockKind.FOOTER
    return BlockKind.PARAGRAPH


def _block_text(blk: dict) -> str:
    for key in ("text", "content", "caption"):
        v = blk.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    # Some blocks nest text inside a "lines" list.
    for line in blk.get("lines") or []:
        spans = line.get("spans") or []
        for span in spans:
            t = span.get("content") or span.get("text") or ""
            if t.strip():
                return t.strip()
    return ""


def _page_size(page: dict) -> tuple[float, float]:
    size = page.get("page_size") or page.get("size") or [0, 0]
    if isinstance(size, dict):
        return float(size.get("w", 0)), float(size.get("h", 0))
    if len(size) >= 2:
        return float(size[0]), float(size[1])
    return 0.0, 0.0


def _bbox_from_xyxy(xyxy, pw: float, ph: float) -> Bbox:
    if not xyxy or pw <= 0 or ph <= 0:
        return Bbox(x=0.0, y=0.0, w=0.0, h=0.0)
    if len(xyxy) == 8:  # poly: x1,y1,x2,y2,x3,y3,x4,y4
        xs = xyxy[0::2]
        ys = xyxy[1::2]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
    else:
        x0, y0, x1, y1 = xyxy[:4]
    return Bbox.from_pixels(float(x0), float(y0), float(x1) - float(x0), float(y1) - float(y0), pw, ph)
