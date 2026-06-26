"""End-to-end analyzer.

Wires the layers together in the order documented in the README:

    ingest → parse (Docling, MinerU, …) → OCR fallback if weak text layer
           → geometry baseline → fusion (headings, figures, reading order)
           → semantic reconstruction (topic tree, chapter cuts) → output

Parsers run in a thread pool because each one is CPU/GPU-bound but releases
the GIL during model inference.
"""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from di.fusion.figures.link import link_figures
from di.fusion.headings.fuse import fuse_headings
from di.fusion.reading_order.order import sort_reading_order
from di.geometry.pymupdf.analyzer import GeometryResult, PyMuPdfGeometry
from di.ocr.tesseract.ocr import TesseractOcr
from di.parsers.base import ParserBase, ParserResult, RawBlock
from di.parsers.registry import build_parsers, parser_engine_infos
from di.schemas.analyze import AnalyzeOptions, AnalyzeResponse, CompareEnginesResponse
from di.schemas.document import DocumentMeta
from di.schemas.headings import Heading
from di.semantics.chapter_cuts.cutter import build_chapter_cuts
from di.semantics.topic_tree.builder import build_topic_tree
from di.services.output_builder import build_response
from di.utils.ids import file_hash

_log = logging.getLogger(__name__)


def analyze_pdf(
    pdf_path: Path,
    *,
    document_id: str,
    file_name: str,
    options: AnalyzeOptions,
) -> AnalyzeResponse:
    """Run the full analyze pipeline on ``pdf_path`` and return the response."""

    t0 = time.perf_counter()

    # ── 1. Geometry baseline (always-on; cheap, drives OCR + heading fallback)
    geometry = _run_geometry(pdf_path)

    # ── 2. Parsers (Docling + MinerU, in parallel)
    parsers = build_parsers(restrict=options.parsers)
    parser_results = _run_parsers(parsers, pdf_path)

    parser_blocks: list[RawBlock] = []
    for r in parser_results:
        if r.error:
            _log.warning("Parser %s errored: %s", r.parser, r.error)
        parser_blocks.extend(r.blocks)

    # ── 3. OCR fallback when geometry says the text layer is too weak
    ocr_blocks: list[RawBlock] = []
    ocr_pages = 0
    if options.enable_ocr_fallback and geometry.is_likely_scanned:
        ocr = TesseractOcr()
        ocr_blocks, ocr_pages = ocr.recover_text(pdf_path, geometry)
        if ocr_pages:
            _log.info("OCR contributed text for %d pages", ocr_pages)

    # ── 4. Reading-order normalization (used by downstream consumers)
    all_blocks = sort_reading_order(parser_blocks + ocr_blocks + geometry.blocks)

    # ── 5. Fusion
    headings = fuse_headings(all_blocks, geometry)
    figures: list = link_figures(all_blocks) if options.detect_figures else []

    # ── 6. Semantic reconstruction
    topic_tree = (
        build_topic_tree(headings, page_count=geometry.page_count)
        if options.build_topic_tree
        else []
    )
    chapter_cuts = (
        build_chapter_cuts(topic_tree, page_count=geometry.page_count)
        if options.detect_chapter_cuts
        else []
    )

    # ── 7. Per-engine debug payload (opt-in)
    per_engine = (
        _per_engine_headings(parser_results, geometry)
        if options.include_per_engine_headings
        else None
    )

    # Build independent topic trees from each engine's headings (no fusion).
    per_engine_trees = (
        {
            engine: build_topic_tree(hs, page_count=geometry.page_count)
            for engine, hs in per_engine.items()
        }
        if per_engine is not None
        else None
    )

    # Serialize raw blocks from each parser (all content, pre-fusion).
    per_engine_blocks = (
        {
            r.parser: [_block_to_dict(b) for b in r.blocks]
            for r in parser_results
            if not r.error and r.blocks
        }
        if options.include_per_engine_headings
        else None
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    document = DocumentMeta(
        document_id=document_id,
        file_name=file_name,
        content_hash=file_hash(pdf_path),
        page_count=geometry.page_count,
        has_text_layer=any(p.has_text_layer for p in geometry.pages),
        avg_chars_per_page=geometry.avg_chars_per_page,
        is_likely_scanned=geometry.is_likely_scanned,
        parsers_used=[r.parser for r in parser_results if r.error is None and r.blocks],
        ocr_used=ocr_pages > 0,
        elapsed_ms=elapsed_ms,
    )
    response = build_response(
        document=document,
        headings=headings,
        figures=figures,
        topic_tree=topic_tree,
        chapter_cuts=chapter_cuts,
        options=options,
        per_engine_headings=per_engine,
        per_engine_topic_trees=per_engine_trees,
        per_engine_blocks=per_engine_blocks,
    )
    _log.info(
        "Analyze done: %d headings, %d figures, %d cuts in %.0f ms",
        len(headings),
        len(figures),
        len(chapter_cuts),
        elapsed_ms,
    )
    return response


def compare_engines(
    pdf_path: Path,
    *,
    document_id: str,
    file_name: str,
) -> CompareEnginesResponse:
    """Run every available parser and surface their outputs side-by-side."""

    t0 = time.perf_counter()
    geometry = _run_geometry(pdf_path)
    parsers = build_parsers()
    parser_results = _run_parsers(parsers, pdf_path)

    headings_by_engine: dict[str, list[Heading]] = {}
    figures_by_engine: dict = {}
    for r in parser_results:
        if r.error:
            continue
        per_engine_blocks = r.blocks
        engine_geom = _empty_geometry_like(geometry)
        headings_by_engine[r.parser] = fuse_headings(per_engine_blocks, engine_geom)
        figures_by_engine[r.parser] = link_figures(per_engine_blocks)

    document = DocumentMeta(
        document_id=document_id,
        file_name=file_name,
        content_hash=file_hash(pdf_path),
        page_count=geometry.page_count,
        has_text_layer=any(p.has_text_layer for p in geometry.pages),
        avg_chars_per_page=geometry.avg_chars_per_page,
        is_likely_scanned=geometry.is_likely_scanned,
        parsers_used=list(headings_by_engine),
        ocr_used=False,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )

    return CompareEnginesResponse(
        document=document,
        engines=parser_engine_infos(),
        headings_by_engine=headings_by_engine,
        figures_by_engine=figures_by_engine,
        agreement=_pairwise_agreement(headings_by_engine),
    )


# ── internals ───────────────────────────────────────────────────────────────


def _run_geometry(pdf_path: Path) -> GeometryResult:
    g = PyMuPdfGeometry()
    if not g.is_available():
        raise RuntimeError("PyMuPDF is required for geometric analysis but is not installed")
    return g.analyze(pdf_path)


def _run_parsers(parsers: list[ParserBase], pdf_path: Path) -> list[ParserResult]:
    if not parsers:
        return []
    results: list[ParserResult] = []
    with ThreadPoolExecutor(max_workers=max(1, len(parsers))) as pool:
        futures = {pool.submit(p.parse, pdf_path): p for p in parsers}
        for fut in as_completed(futures):
            p = futures[fut]
            try:
                results.append(fut.result())
            except Exception as e:  # noqa: BLE001 — defensive
                _log.exception("Parser %s crashed", p.name)
                results.append(ParserResult(parser=p.name, error=f"{type(e).__name__}: {e}"))
    return results


def _block_to_dict(b: RawBlock) -> dict:
    """Serialize a RawBlock dataclass to a plain JSON-safe dict."""
    return {
        "page": b.page,
        "bbox": {"x": b.bbox.x, "y": b.bbox.y, "w": b.bbox.w, "h": b.bbox.h},
        "text": b.text,
        "kind": b.kind.value if hasattr(b.kind, "value") else str(b.kind),
        "source": b.source,
        "raw_level": b.raw_level,
        "font_size": b.font_size,
        "is_bold": b.is_bold,
        "confidence": b.confidence,
    }


def _per_engine_headings(
    parser_results: list[ParserResult], geometry: GeometryResult
) -> dict[str, list[Heading]]:
    out: dict[str, list[Heading]] = {}
    for r in parser_results:
        if r.error or not r.blocks:
            continue
        out[r.parser] = fuse_headings(r.blocks, _empty_geometry_like(geometry))
    return out


def _empty_geometry_like(g: GeometryResult) -> GeometryResult:
    """Return a geometry shell with the same page-count but no blocks.

    Used when running fusion against a single engine — we don't want
    PyMuPDF's geometric heading guesses bleeding in and inflating the
    "agreement" signal.
    """
    return GeometryResult(
        blocks=[],
        pages=g.pages,
        page_count=g.page_count,
        avg_chars_per_page=g.avg_chars_per_page,
        is_likely_scanned=g.is_likely_scanned,
        median_body_font_size=g.median_body_font_size,
        elapsed_ms=0.0,
    )


def _pairwise_agreement(by_engine: dict[str, list[Heading]]) -> dict[str, float]:
    keys = sorted(by_engine)
    out: dict[str, float] = {}
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            out[f"{a}__vs__{b}"] = _jaccard(by_engine[a], by_engine[b])
    return out


def _jaccard(a: list[Heading], b: list[Heading]) -> float:
    sa = {(h.span.page, _norm(h.title)) for h in a}
    sb = {(h.span.page, _norm(h.title)) for h in b}
    if not sa and not sb:
        return 0.0
    return len(sa & sb) / max(1, len(sa | sb))


def _norm(t: str) -> str:
    return " ".join((t or "").strip().lower().split())
