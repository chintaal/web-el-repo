"""PyMuPDF-based geometric analysis.

Always runs as a baseline because:
  * we need bboxes / page sizes regardless of which parsers ran,
  * we need a scan-detection heuristic to decide whether OCR is required,
  * we need a font-size distribution for the heading-fusion fallback.

The output is normalized so the rest of the pipeline never sees pixel
coordinates or PyMuPDF objects directly.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from importlib.util import find_spec
from pathlib import Path
from statistics import median
from typing import Optional

from di.parsers.base import BlockKind, RawBlock
from di.schemas.common import Bbox

_log = logging.getLogger(__name__)


@dataclass
class PageMetrics:
    page: int  # 1-indexed
    width: float
    height: float
    char_count: int
    image_count: int
    has_text_layer: bool


@dataclass
class GeometryResult:
    blocks: list[RawBlock] = field(default_factory=list)
    pages: list[PageMetrics] = field(default_factory=list)
    page_count: int = 0
    avg_chars_per_page: float = 0.0
    is_likely_scanned: bool = False
    median_body_font_size: float = 0.0
    elapsed_ms: float = 0.0


class PyMuPdfGeometry:
    name = "pymupdf"
    role = "geometry"

    def __init__(self) -> None:
        self.version: Optional[str] = None

    def is_available(self) -> bool:
        if find_spec("fitz") is None:
            return False
        try:
            import fitz  # noqa: WPS433

            self.version = getattr(fitz, "__doc__", None) or "unknown"
            self.version = getattr(fitz, "version", (None,))[0] or self.version
            return True
        except Exception:  # noqa: BLE001
            return False

    def analyze(self, pdf_path: Path) -> GeometryResult:
        if not self.is_available():
            raise RuntimeError("PyMuPDF (fitz) is not installed")
        import time

        import fitz

        t0 = time.perf_counter()
        result = GeometryResult()
        font_sizes: list[float] = []

        with fitz.open(pdf_path) as doc:
            result.page_count = doc.page_count
            total_chars = 0

            for page_index in range(doc.page_count):
                page = doc.load_page(page_index)
                rect = page.rect
                page_w, page_h = float(rect.width), float(rect.height)

                # ── text blocks ──────────────────────────────────────────────
                text_dict = page.get_text("dict")
                page_chars = 0

                for block in text_dict.get("blocks", []):
                    btype = block.get("type", 0)
                    if btype == 1:
                        # image block
                        bbox = block.get("bbox", (0, 0, 0, 0))
                        result.blocks.append(
                            RawBlock(
                                page=page_index + 1,
                                bbox=_bbox_from_pymupdf(bbox, page_w, page_h),
                                text="",
                                kind=BlockKind.IMAGE,
                                source="pymupdf",
                                confidence=0.6,
                            )
                        )
                        continue

                    for line in block.get("lines", []):
                        line_text_parts: list[str] = []
                        line_sizes: list[float] = []
                        line_bold = False
                        for span in line.get("spans", []):
                            line_text_parts.append(span.get("text", ""))
                            line_sizes.append(float(span.get("size", 0.0)))
                            if span.get("flags", 0) & 16:  # bold flag
                                line_bold = True

                        text = "".join(line_text_parts).strip()
                        if not text:
                            continue
                        page_chars += len(text)
                        bbox = line.get("bbox", (0, 0, 0, 0))
                        size = max(line_sizes) if line_sizes else 0.0
                        if size > 0:
                            font_sizes.append(size)

                        result.blocks.append(
                            RawBlock(
                                page=page_index + 1,
                                bbox=_bbox_from_pymupdf(bbox, page_w, page_h),
                                text=text,
                                kind=BlockKind.PARAGRAPH,  # geometry can't classify; fusion will
                                source="pymupdf",
                                font_size=size,
                                is_bold=line_bold,
                                confidence=0.5,
                            )
                        )

                # ── page metric ─────────────────────────────────────────────
                image_count = sum(
                    1 for b in text_dict.get("blocks", []) if b.get("type", 0) == 1
                )
                result.pages.append(
                    PageMetrics(
                        page=page_index + 1,
                        width=page_w,
                        height=page_h,
                        char_count=page_chars,
                        image_count=image_count,
                        has_text_layer=page_chars > 0,
                    )
                )
                total_chars += page_chars

            if result.page_count > 0:
                result.avg_chars_per_page = total_chars / result.page_count

        # ── derived stats ───────────────────────────────────────────────────
        result.median_body_font_size = float(median(font_sizes)) if font_sizes else 0.0
        # Heuristic: average <50 chars/page → scan or near-scan.
        result.is_likely_scanned = result.avg_chars_per_page < 50.0
        result.elapsed_ms = (time.perf_counter() - t0) * 1000.0
        _log.info(
            "Geometry: %d pages, ~%.0f chars/page, scanned=%s, median font=%.1fpt (%.0f ms)",
            result.page_count,
            result.avg_chars_per_page,
            result.is_likely_scanned,
            result.median_body_font_size,
            result.elapsed_ms,
        )
        return result


def _bbox_from_pymupdf(b, page_w: float, page_h: float) -> Bbox:
    x0, y0, x1, y1 = b
    return Bbox.from_pixels(
        float(x0), float(y0), float(x1) - float(x0), float(y1) - float(y0), page_w, page_h
    )
