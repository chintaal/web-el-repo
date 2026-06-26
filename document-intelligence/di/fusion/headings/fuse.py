"""Heading fusion.

We combine four sources of evidence:
  * Parser blocks classified as ``HEADING`` (Docling, MinerU)
  * PyMuPDF font-size outliers (a bold/large line on a page is likely a heading)
  * Numbering pattern hits (``parse()`` from :mod:`di.utils.numbering`)
  * OCR text matched against numbering patterns (when OCR ran)

Two heading candidates from different sources are considered the *same*
heading when they sit on the same page, their bboxes overlap meaningfully,
and their normalized titles are similar (RapidFuzz token-set ratio).

The output is sorted in reading order (page asc, y asc, x asc) and assigned
a normalized level via numbering depth → parser raw level → font-size rank.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

try:
    from rapidfuzz.fuzz import token_set_ratio  # type: ignore
except ImportError:  # pragma: no cover — rapidfuzz is a runtime dep
    def token_set_ratio(a: str, b: str) -> float:  # type: ignore[no-redef]
        return 100.0 if a == b else 0.0

from di.config import settings
from di.geometry.pymupdf.analyzer import GeometryResult
from di.parsers.base import BlockKind, RawBlock
from di.schemas.common import Span
from di.schemas.headings import Heading
from di.utils.ids import stable_id
from di.utils.numbering import Numbering
from di.utils.numbering import parse as parse_numbering
from di.utils.text import normalize, normalize_title

_log = logging.getLogger(__name__)


@dataclass
class _Candidate:
    block: RawBlock
    numbering: Optional[Numbering]
    sources: list[str] = field(default_factory=list)


def fuse_headings(
    parser_blocks: list[RawBlock],
    geometry: GeometryResult,
) -> list[Heading]:
    """Return a fused, deduplicated, level-normalized heading list."""

    candidates = _gather_candidates(parser_blocks, geometry)
    grouped = _dedupe(candidates)
    headings = _to_public_headings(grouped, geometry)
    headings.sort(key=lambda h: (h.span.page, h.span.bbox.y, h.span.bbox.x))
    headings = _merge_split_chapter_titles(headings)
    headings = _cross_page_dedupe(headings)
    return headings


# ── candidate collection ────────────────────────────────────────────────────


def _gather_candidates(
    blocks: list[RawBlock], geometry: GeometryResult
) -> list[_Candidate]:
    out: list[_Candidate] = []

    # 1. Direct heading blocks from any parser.
    for b in blocks:
        if b.kind == BlockKind.HEADING and b.text:
            out.append(_Candidate(block=b, numbering=parse_numbering(b.text)))

    # 2. Numbering hits in non-heading paragraph blocks (covers cases where a
    #    parser missed the classification but the title is unambiguous).
    seen = {(c.block.page, normalize(c.block.text)) for c in out}
    for b in blocks:
        if b.kind != BlockKind.PARAGRAPH or len(b.text) > 120:
            continue
        n = parse_numbering(b.text)
        if n is None:
            continue
        # Bare large integers (e.g. "118", "147") match DECIMAL but are almost
        # certainly page numbers or section dividers, not headings.  Reject when
        # the entire text is just the number token and the value exceeds the
        # plausible maximum for a single-level section counter.
        if n.token.isdigit() and int(n.token) > 50:
            after = b.text.strip()[len(n.token):].lstrip(":.) \t–—-")
            if not after:
                continue
        key = (b.page, normalize(b.text))
        if key in seen:
            continue
        seen.add(key)
        promoted = RawBlock(
            page=b.page,
            bbox=b.bbox,
            text=b.text,
            kind=BlockKind.HEADING,
            source=b.source,
            font_size=b.font_size,
            is_bold=b.is_bold,
            confidence=0.6,
        )
        out.append(_Candidate(block=promoted, numbering=n))

    # 3. Geometric heuristic: pymupdf paragraph-blocks whose font is
    #    significantly larger than the page median and whose text is short.
    if geometry.median_body_font_size > 0:
        threshold = geometry.median_body_font_size * 1.25
        for b in geometry.blocks:
            if b.kind != BlockKind.PARAGRAPH:
                continue
            if not b.font_size or b.font_size < threshold:
                continue
            if len(b.text) > 140 or not b.text.strip():
                continue
            key = (b.page, normalize(b.text))
            if key in seen:
                continue
            seen.add(key)
            out.append(
                _Candidate(
                    block=RawBlock(
                        page=b.page,
                        bbox=b.bbox,
                        text=b.text,
                        kind=BlockKind.HEADING,
                        source="geometry",
                        font_size=b.font_size,
                        is_bold=b.is_bold,
                        confidence=0.55,
                    ),
                    numbering=parse_numbering(b.text),
                )
            )

    return out


# ── dedupe across sources ───────────────────────────────────────────────────


def _dedupe(candidates: list[_Candidate]) -> list[_Candidate]:
    """Cluster candidates by (page, bbox-overlap, fuzzy title) and merge sources."""
    by_page: dict[int, list[_Candidate]] = {}
    for c in candidates:
        by_page.setdefault(c.block.page, []).append(c)

    merged: list[_Candidate] = []
    for page_cands in by_page.values():
        used = [False] * len(page_cands)
        for i, ci in enumerate(page_cands):
            if used[i]:
                continue
            cluster = [ci]
            used[i] = True
            for j in range(i + 1, len(page_cands)):
                if used[j]:
                    continue
                cj = page_cands[j]
                if _is_same_heading(ci, cj):
                    cluster.append(cj)
                    used[j] = True
            merged.append(_merge_cluster(cluster))
    return merged


def _is_same_heading(a: _Candidate, b: _Candidate) -> bool:
    if a.block.bbox.overlap_ratio(b.block.bbox) >= 0.4:
        return True
    if token_set_ratio(normalize(a.block.text), normalize(b.block.text)) >= 90:
        # Same title appears twice on the same page rarely; treat as same.
        return True
    return False


def _merge_cluster(cluster: list[_Candidate]) -> _Candidate:
    sources = sorted({c.block.source for c in cluster})
    # Pick the candidate with the highest confidence as the representative.
    rep = max(cluster, key=lambda c: c.block.confidence)
    rep.sources = sources
    if rep.numbering is None:
        for c in cluster:
            if c.numbering is not None:
                rep.numbering = c.numbering
                break
    return rep


# ── split-chapter-title merge ───────────────────────────────────────────────


def _merge_split_chapter_titles(headings: list[Heading]) -> list[Heading]:
    """Merge a bare "Chapter N" heading with the title that follows it on the same page.

    Many textbook PDFs render a chapter opener as two consecutive lines:
      line 1 (large): "Chapter 2"
      line 2 (large): "Software processes"

    Both get classified as headings at the same level.  We detect this pattern
    and combine them into a single "Chapter 2: Software processes" heading so
    the tree doesn't show bare chapter-number stubs.

    Conditions (all must hold):
      - Consecutive headings on the *same page*.
      - First heading title is *exactly* the numbering token (bare prefix, e.g.
        "Chapter 2" with no following title text).
      - Second heading has *no* numbering of its own.
      - Both are at the same level.
    """
    import re as _re

    result: list[Heading] = []
    skip: set[str] = set()

    for i, h in enumerate(headings):
        if h.id in skip:
            continue
        if h.numbering and i + 1 < len(headings):
            nxt = headings[i + 1]
            # Bare prefix: title equals just the numbering token (possibly with trailing punct)
            bare = h.title.strip().rstrip(":.) \t–—-")
            if (
                nxt.id not in skip
                and nxt.span.page == h.span.page
                and nxt.level == h.level
                and not nxt.numbering
                and _re.fullmatch(r"(?i)(chapter|ch\.?|chap\.?|part)\s+[\divxlcdm]+", bare)
            ):
                merged = h.model_copy(update={"title": f"{bare}: {nxt.title}"})
                result.append(merged)
                skip.add(nxt.id)
                _log.debug("merged split chapter title: %r + %r", h.title, nxt.title)
                continue
        result.append(h)

    return result


# ── cross-page deduplication ────────────────────────────────────────────────


def _cross_page_dedupe(headings: list[Heading]) -> list[Heading]:
    """Remove TOC-duplicates: same (level, title, numbering) on multiple pages.

    A heading title that appears in a table of contents and again at the
    actual chapter page produces two identical candidates.  Within a page the
    ``_dedupe`` step already collapses them; here we handle the cross-page
    case.  We only deduplicate when the numbering canonical is non-empty —
    unnumbered headings like "Summary" or "Introduction" are legitimately
    repeated across chapters and must not be collapsed.
    """
    from collections import defaultdict

    groups: dict[tuple, list[Heading]] = defaultdict(list)
    for h in headings:
        canonical = h.numbering  # already the canonical token string
        if not canonical:
            continue
        key = (h.level, normalize(h.title), canonical)
        groups[key].append(h)

    to_remove: set[str] = set()
    for group in groups.values():
        if len(group) <= 1:
            continue
        # Keep the last occurrence (actual chapter page); earlier ones are TOC.
        sorted_group = sorted(group, key=lambda h: (h.span.page, h.span.bbox.y))
        for h in sorted_group[:-1]:
            to_remove.add(h.id)

    if to_remove:
        _log.debug("cross-page dedupe removed %d TOC duplicate(s)", len(to_remove))
    return [h for h in headings if h.id not in to_remove]


# ── promote to public Heading + assign normalized level ─────────────────────


def _to_public_headings(
    cands: list[_Candidate], geometry: GeometryResult
) -> list[Heading]:
    # Build a font-size rank per page for the geometric fallback level.
    page_font_ranks = _font_size_ranks(geometry)
    out: list[Heading] = []
    for c in cands:
        block = c.block
        title = normalize_title(block.text)
        if not title:
            continue
        level = _resolve_level(c, page_font_ranks)
        confidence = _heading_confidence(c)
        hid = stable_id(
            "h",
            block.page,
            round(block.bbox.x, 3),
            round(block.bbox.y, 3),
            normalize(title),
        )
        out.append(
            Heading(
                id=hid,
                level=level,
                title=title,
                numbering=c.numbering.token if c.numbering else None,
                span=Span(page=block.page, bbox=block.bbox),
                confidence=confidence,
                sources=c.sources or [block.source],
            )
        )
    return out


def _resolve_level(c: _Candidate, page_font_ranks: dict[int, dict[float, int]]) -> int:
    if c.numbering is not None:
        return min(8, max(0, c.numbering.depth))
    if c.block.raw_level is not None:
        # Parser raw_level: 0 = title, 1 = h1, ... — map directly into our scale.
        return min(8, max(0, c.block.raw_level))
    # Fall back to font-size rank within the page (largest = level 1).
    rank = page_font_ranks.get(c.block.page, {}).get(c.block.font_size or 0.0)
    if rank is not None:
        return min(8, max(1, rank))
    return 2  # safe default


def _font_size_ranks(geometry: GeometryResult) -> dict[int, dict[float, int]]:
    by_page: dict[int, list[float]] = {}
    for b in geometry.blocks:
        if b.font_size:
            by_page.setdefault(b.page, []).append(b.font_size)
    out: dict[int, dict[float, int]] = {}
    for page, sizes in by_page.items():
        unique_sorted = sorted({round(s, 1) for s in sizes}, reverse=True)
        out[page] = {s: idx + 1 for idx, s in enumerate(unique_sorted)}
    return out


def _heading_confidence(c: _Candidate) -> float:
    agreement = min(1.0, len(c.sources) / 2.0) if c.sources else 0.5
    numbering_score = 1.0 if c.numbering is not None else 0.0
    geometry_score = 1.0 if c.block.font_size and c.block.font_size > 0 else 0.5
    raw = (
        settings.DI_HEADING_AGREEMENT_WEIGHT * agreement
        + settings.DI_HEADING_NUMBERING_WEIGHT * numbering_score
        + settings.DI_HEADING_GEOMETRY_WEIGHT * geometry_score
    )
    return max(0.0, min(1.0, raw))
