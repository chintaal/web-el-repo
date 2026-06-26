"""Native Docling heading extraction — the semantic flesh.

Runs the Docling library *in-process* (no docling-serve, no MinerU) against a
PDF or a page sub-range.  Docling is excellent at *finding* headings, reading
order, captions and chapter objectives, but its ``section_header`` items come
back at a flat hierarchy level — so we never trust Docling's nesting and always
re-level via :mod:`di.smart.levels` (numbering-driven).

The converter is expensive to construct (model load) so it is cached per
configuration.  For enrichment we disable OCR and table-structure to keep
per-chapter passes fast — we only want heading text + page, not full layout.
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

from di.smart.levels import classify
from di.smart.model import StructNode

_log = logging.getLogger(__name__)

# Docling section_header text that is pure noise (page numbers, running heads).
_NOISE = re.compile(r"^\s*(\d{1,4}|[ivxlcdm]{1,6})\s*$", re.IGNORECASE)


def docling_available() -> bool:
    try:
        import docling  # noqa: F401
        return True
    except ImportError:
        return False


@lru_cache(maxsize=2)
def _converter(fast: bool):
    """Build (and cache) a DocumentConverter.

    ``fast=True`` strips OCR + table structure for heading-only enrichment.
    """
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions

    opts = PdfPipelineOptions()
    opts.do_ocr = not fast
    opts.do_table_structure = not fast
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
    )


def extract_headings(
    pdf_path: Path,
    *,
    page_range: Optional[tuple[int, int]] = None,
    page_offset: int = 0,
    fast: bool = True,
) -> list[StructNode]:
    """Return flat heading nodes (no children) found by Docling.

    ``page_range`` is a 1-indexed inclusive ``(start, end)`` physical range.
    ``page_offset`` is added back to Docling's local page numbers so callers
    that sliced the PDF still get absolute physical pages — but when we use
    Docling's native ``page_range`` the numbers are already absolute, so the
    default offset is 0.
    """
    if not docling_available():
        raise RuntimeError("docling is not installed in this environment")

    conv = _converter(fast)
    kwargs = {}
    if page_range is not None:
        kwargs["page_range"] = page_range
    result = conv.convert(str(pdf_path), **kwargs)
    doc = result.document

    nodes: list[StructNode] = []
    for item, _depth in doc.iterate_items():
        if getattr(item, "label", None) != "section_header":
            continue
        text = (getattr(item, "text", "") or "").strip()
        if not text or _NOISE.match(text):
            continue
        page = _item_page(item)
        if page is None:
            continue
        canonical, numbering, kind = classify(text)
        nodes.append(
            StructNode(
                title=text,
                level=canonical,
                start_page=page + page_offset,
                numbering=numbering,
                kind=kind,
                confidence=0.8,
                source="docling",
            )
        )

    nodes.sort(key=lambda n: (n.start_page, n.level))
    _log.info("Docling found %d heading(s) in %s%s",
              len(nodes), pdf_path.name,
              f" pages {page_range}" if page_range else "")
    return nodes


def _item_page(item) -> Optional[int]:
    prov = getattr(item, "prov", None)
    if prov:
        page_no = getattr(prov[0], "page_no", None)
        if isinstance(page_no, int):
            return page_no
    return None
