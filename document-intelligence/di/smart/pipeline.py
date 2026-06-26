"""Smart textbook structure pipeline — tiered, confidence-driven.

Decision flow
-------------
1. Extract the embedded outline (instant).  Score its quality.
2. Strong outline  → use it as the spine.  Optionally enrich with Docling,
   but *targeted*: run Docling only over chapter page-ranges (never the whole
   944-page book blindly), and only where the outline is thin.
3. Weak / no outline → fall back to a full native Docling pass.
4. Build the tree, close page spans, attach metadata.

The expensive Docling work is opt-in (``enrich`` / ``docling_fallback``) so the
common case — a textbook with a good outline — returns in well under a second.
"""

from __future__ import annotations

import logging
from pathlib import Path

from di.smart import docling_native, outline as outline_mod
from di.smart.docling_tree import build_docling_only, recover_chapter_titles
from di.smart.model import KIND_CHAPTER, KIND_PART, StructNode, StructureResult
from di.smart.tree import build_tree, reconcile

_log = logging.getLogger(__name__)

# Below this outline-quality score we don't trust the bookmarks as a spine.
_OUTLINE_TRUST = 0.6


def analyze_structure(
    pdf_path: Path,
    *,
    enrich: bool = False,
    docling_fallback: bool = True,
    enrich_min_chapter_pages: int = 4,
) -> StructureResult:
    """Map the full structure of ``pdf_path``.

    Parameters
    ----------
    enrich
        When True and a trustworthy outline exists, run Docling over each
        chapter's page-range to add subsections the bookmarks omit.
    docling_fallback
        When True and there is no trustworthy outline, run a full Docling pass.
    enrich_min_chapter_pages
        Skip Docling enrichment for chapters shorter than this (nothing to gain;
        keeps the pass cheap).
    """
    pdf_path = Path(pdf_path)
    flat, page_count = outline_mod.extract_outline(pdf_path)
    score, notes = outline_mod.outline_quality(flat)

    if flat and score >= _OUTLINE_TRUST:
        return _from_outline(
            pdf_path, flat, page_count, score, notes,
            enrich=enrich, min_chapter_pages=enrich_min_chapter_pages,
        )

    # No trustworthy outline → Docling-only (or fail loudly with a useful note).
    if docling_fallback and docling_native.docling_available():
        notes.append("weak/no outline — full native Docling pass")
        docling_nodes = docling_native.extract_headings(pdf_path, fast=False)
        flat = build_docling_only(docling_nodes, page_count=page_count)
        roots = build_tree(flat, page_count=page_count)
        recovered = recover_chapter_titles(roots, pdf_path)
        notes.append(f"docling: {len(docling_nodes)} raw → {len(flat)} structural headings, "
                     f"{recovered} chapter title(s) recovered from running headers")
        return StructureResult(
            file_name=pdf_path.name,
            page_count=page_count,
            strategy="docling",
            confidence=0.72 if docling_nodes else 0.0,
            roots=roots,
            notes=notes,
        )

    # Last resort: whatever outline we have, even if weak.
    roots = build_tree(flat, page_count=page_count)
    notes.append("returned weak outline (Docling unavailable)")
    return StructureResult(
        file_name=pdf_path.name,
        page_count=page_count,
        strategy="outline",
        confidence=score,
        roots=roots,
        notes=notes,
    )


def _from_outline(
    pdf_path: Path,
    flat: list[StructNode],
    page_count: int,
    score: float,
    notes: list[str],
    *,
    enrich: bool,
    min_chapter_pages: int,
) -> StructureResult:
    strategy = "outline"
    confidence = max(score, 0.9)

    if enrich and docling_native.docling_available():
        # Build a provisional tree so we know each chapter's page-range, then
        # run Docling only over those ranges.
        provisional = build_tree([_copy(n) for n in flat], page_count=page_count)
        ranges = _chapter_ranges(provisional, min_pages=min_chapter_pages)
        added_total = 0
        for start, end in ranges:
            try:
                found = docling_native.extract_headings(
                    pdf_path, page_range=(start, end), fast=True,
                )
            except Exception as exc:  # noqa: BLE001 — enrichment is best-effort
                _log.warning("Docling enrichment failed for pp.%d–%d: %s", start, end, exc)
                continue
            flat, added = reconcile(flat, found)
            added_total += added
        notes.append(f"Docling enrichment over {len(ranges)} chapter range(s) "
                     f"added {added_total} subsection(s)")
        if added_total:
            strategy = "outline+docling"

    roots = build_tree(flat, page_count=page_count)
    return StructureResult(
        file_name=pdf_path.name,
        page_count=page_count,
        strategy=strategy,
        confidence=confidence,
        roots=roots,
        notes=notes,
    )


def _chapter_ranges(roots: list[StructNode], *, min_pages: int) -> list[tuple[int, int]]:
    """Physical page-ranges for every chapter/part worth enriching."""
    ranges: list[tuple[int, int]] = []

    def walk(node: StructNode) -> None:
        if node.kind in (KIND_CHAPTER, KIND_PART) and node.end_page:
            if node.end_page - node.start_page + 1 >= min_pages:
                ranges.append((node.start_page, node.end_page))
        for c in node.children:
            walk(c)

    for r in roots:
        walk(r)
    return ranges


def _copy(n: StructNode) -> StructNode:
    return StructNode(
        title=n.title, level=n.level, start_page=n.start_page, end_page=n.end_page,
        numbering=n.numbering, kind=n.kind, confidence=n.confidence, source=n.source,
    )
