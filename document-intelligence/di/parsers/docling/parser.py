"""Docling parser adapter — HTTP client for docling-serve.

Calls the official ``quay.io/docling-project/docling-serve`` container via its
REST API (``POST /v1/convert/file``) instead of importing the heavy Docling
Python library directly.  The DI service itself stays lean; all model weights
live inside the dedicated docling-serve container.

Configuration (via Settings):
  DI_DOCLING_SERVE_URL  URL of the docling-serve container, e.g.
                        ``http://docling-serve:5001``.  When unset the parser
                        reports itself as unavailable.

Wire format
  Request:  multipart/form-data with ``files`` (PDF binary) and conversion
            options as top-level form fields.
  Response: ``{"document": {"json_content": <DoclingDocument>}, "status": "…"}``
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Optional

import httpx

from di.config import settings
from di.parsers.base import BlockKind, ParserResult, RawBlock
from di.schemas.common import Bbox

_log = logging.getLogger(__name__)


class DoclingParser:
    name = "docling"
    version: Optional[str] = None  # filled from response header when available

    # Docling-serve options sent with every request. Keep this minimal so we
    # get JSON output without enabling expensive optional features.
    _CONVERT_FORM = {
        "to_formats": "json",
        "do_ocr": "false",          # DI service handles OCR fallback separately
        "do_table_structure": "true",
        "image_export_mode": "placeholder",
    }

    def is_available(self) -> bool:
        """True when DI_DOCLING_SERVE_URL is configured."""
        url = settings.DI_DOCLING_SERVE_URL
        if not url:
            _log.debug("DI_DOCLING_SERVE_URL not set; docling parser unavailable")
            return False
        return True

    def parse(self, pdf_path: Path) -> ParserResult:
        t0 = time.perf_counter()
        if not self.is_available():
            return ParserResult(parser=self.name, error="DI_DOCLING_SERVE_URL not configured")
        try:
            blocks = self._do_parse(pdf_path)
            return ParserResult(
                parser=self.name,
                blocks=blocks,
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )
        except Exception as e:  # noqa: BLE001
            _log.exception("Docling HTTP parsing failed: %s", e)
            return ParserResult(
                parser=self.name,
                error=f"{type(e).__name__}: {e}",
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )

    # ── internals ────────────────────────────────────────────────────────────

    def _do_parse(self, pdf_path: Path) -> list[RawBlock]:
        base_url = settings.DI_DOCLING_SERVE_URL.rstrip("/")  # type: ignore[union-attr]
        endpoint = f"{base_url}/v1/convert/file"

        _log.info("Sending %s to docling-serve at %s", pdf_path.name, endpoint)
        pdf_bytes = pdf_path.read_bytes()

        with httpx.Client(timeout=settings.DI_DOCLING_TIMEOUT) as client:
            response = client.post(
                endpoint,
                files={"files": (pdf_path.name, pdf_bytes, "application/pdf")},
                data=self._CONVERT_FORM,
            )

        if response.status_code != 200:
            raise RuntimeError(
                f"docling-serve returned HTTP {response.status_code}: "
                f"{response.text[:400]}"
            )

        payload = response.json()
        status = payload.get("status", "")
        if status not in ("success", "partial_success"):
            errors = payload.get("errors", [])
            raise RuntimeError(
                f"docling-serve status={status!r}; errors={errors}"
            )

        doc_json = (payload.get("document") or {}).get("json_content") or {}
        blocks = list(_parse_docling_json(doc_json, source=self.name))
        _log.info("Docling produced %d blocks for %s", len(blocks), pdf_path.name)
        return blocks


# ── DoclingDocument JSON walker ──────────────────────────────────────────────
# The JSON structure mirrors the Docling SDK's DoclingDocument model.
# ``texts``, ``tables``, and ``pictures`` are flat arrays of items; each item
# carries ``prov`` (provenance) with page_no + bbox.


def _parse_docling_json(doc: dict, *, source: str) -> list[RawBlock]:
    page_sizes = _collect_page_sizes_json(doc)
    blocks: list[RawBlock] = []

    for item in _iter_items_json(doc):
        label_str = _label_str(item)
        kind = _classify_label(label_str)
        text = _item_text(item)
        raw_level = _item_level(item, label_str) if kind == BlockKind.HEADING else None

        for prov in item.get("prov") or []:
            page_no = prov.get("page_no")
            if page_no is None:
                continue
            page_size = page_sizes.get(int(page_no)) or page_sizes.get(str(page_no))
            bbox = _bbox_from_prov_json(prov.get("bbox") or {}, page_size)
            if bbox is None:
                continue
            blocks.append(
                RawBlock(
                    page=int(page_no),
                    bbox=bbox,
                    text=text,
                    kind=kind,
                    source=source,
                    raw_level=raw_level,
                    confidence=0.85 if kind == BlockKind.HEADING else 0.7,
                )
            )

    return blocks


def _iter_items_json(doc: dict):
    """Yield every text / table / picture item from the Docling JSON doc."""
    for section in ("texts", "tables", "pictures"):
        for item in doc.get(section) or []:
            yield item


def _label_str(item: dict) -> str:
    label = item.get("label") or ""
    if isinstance(label, dict):
        label = label.get("value") or ""
    return str(label).lower()


def _item_text(item: dict) -> str:
    for key in ("text", "orig", "caption_text"):
        v = item.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _item_level(item: dict, label_str: str) -> Optional[int]:
    lvl = item.get("level")
    if isinstance(lvl, int):
        return lvl
    if label_str.startswith("section_header"):
        return 2
    if label_str == "title":
        return 0
    return None


def _classify_label(label_str: str) -> BlockKind:
    if "title" in label_str or "section_header" in label_str or "heading" in label_str:
        return BlockKind.HEADING
    if "list_item" in label_str:
        return BlockKind.LIST_ITEM
    if "caption" in label_str:
        return BlockKind.CAPTION
    if "picture" in label_str or "image" in label_str:
        return BlockKind.IMAGE
    if "table" in label_str:
        return BlockKind.TABLE
    if "formula" in label_str:
        return BlockKind.FORMULA
    if "footnote" in label_str:
        return BlockKind.FOOTNOTE
    if "page_header" in label_str:
        return BlockKind.HEADER
    if "page_footer" in label_str:
        return BlockKind.FOOTER
    if "text" in label_str or "paragraph" in label_str:
        return BlockKind.PARAGRAPH
    return BlockKind.OTHER


def _collect_page_sizes_json(doc: dict) -> dict:
    """Return {page_no (int): (width, height)} from the Docling JSON ``pages`` dict."""
    out: dict = {}
    pages = doc.get("pages") or {}
    if isinstance(pages, dict):
        items = pages.items()
    else:
        # Fallback: pages as a list (older Docling versions)
        items = enumerate(pages, start=1)  # type: ignore[assignment]
    for k, v in items:
        if isinstance(v, dict):
            size = v.get("size") or {}
            w = size.get("width")
            h = size.get("height")
        else:
            w = h = None
        if w and h:
            try:
                out[int(k)] = (float(w), float(h))
            except (TypeError, ValueError):
                continue
    return out


def _bbox_from_prov_json(
    bbox: dict,
    page_size: Optional[tuple[float, float]],
) -> Optional[Bbox]:
    """Convert a Docling JSON bbox dict to a normalised :class:`Bbox`.

    Docling stores bbox as ``{l, t, r, b, coord_origin}`` where the origin is
    typically ``"BOTTOMLEFT"`` (y increases upward, t > b) but can also be
    ``"TOPLEFT"`` (y increases downward, b > t).
    """
    if not bbox or page_size is None:
        return None

    l = bbox.get("l")
    t = bbox.get("t")
    r = bbox.get("r")
    b = bbox.get("b")
    if None in (l, t, r, b):
        return None

    pw, ph = page_size
    if pw <= 0 or ph <= 0:
        return None

    l, t, r, b = float(l), float(t), float(r), float(b)
    coord_origin = (bbox.get("coord_origin") or "BOTTOMLEFT").upper()

    if coord_origin == "BOTTOMLEFT":
        # t > b; y increases upward.  Map to top-down normalized space.
        y_upper = max(t, b)   # highest y-from-bottom = visually highest point
        y_lower = min(t, b)   # lowest  y-from-bottom = visually lowest point
        y_top = ph - y_upper  # distance from top of page to top of box
        height = y_upper - y_lower
    else:
        # TOPLEFT: t < b; y increases downward.  Direct mapping.
        y_top = min(t, b)
        height = abs(b - t)

    return Bbox.from_pixels(l, y_top, r - l, height, pw, ph)
