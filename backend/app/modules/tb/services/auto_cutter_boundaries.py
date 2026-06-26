"""
Auto Cutter — Two-Stage Boundary Engine (v2_stable)
====================================================
Frozen baseline — April 2026.  Do not add new heuristic layers unless
downstream semantic classification exposes proven failures.

Stage A: Structural cut proposals — detect natural boundaries within each
         heading→next-heading span using labeled blocks, whitespace valleys,
         font shifts, page-boundary splits, and atomic block edges.

Stage B: Semantic boundary correction — validate and adjust proposed
         boundaries to ensure each cut represents one coherent learning unit.
         Prevents cutting inside examples/proofs, avoids orphan lines,
         merges undersized fragments, and keeps lists intact.
"""

BOUNDARY_ENGINE_VERSION = "v2_stable"

import re
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import fitz

from app.modules.tb.services.auto_cutter_page import (
    AtomicBlock,
    detect_atomic_blocks,
    detect_whitespace_valleys,
    filter_valleys_by_atomics,
)

logger = logging.getLogger(__name__)


# ── Data structures ──────────────────────────────────────────────────

@dataclass
class StructuralUnit:
    """A proposed content region from Stage A."""
    page_start: int       # 1-indexed
    y_start: float        # normalised 0-1
    page_end: int         # 1-indexed
    y_end: float          # normalised 0-1
    unit_type: str        # "labeled_block", "valley_split", "font_shift", "remainder"
    label: str            # e.g. "Definition 1.1", "Example 3", or ""
    text: str             # full extracted text
    heading_path: str     # parent heading path
    confidence: float     # 0-1, boundary quality


# ── Stage A: Structural proposals ────────────────────────────────────

# Labeled block patterns: "Definition 1.1", "Theorem 3", "Example 2.4",
# "Proof.", "Solution.", "Lemma 5", "Corollary", "Remark 1", "Note:"
_LABELED_BLOCK_RE = re.compile(
    r'^(?:'
    r'(?:definition|theorem|lemma|corollary|proposition|claim|conjecture|axiom|postulate)'
    r'\s*[\d.]*'
    r'|(?:example|exercise|problem|question|case)\s*[\d.]*'
    r'|(?:proof|solution|answer|demonstration)\.?'
    r'|(?:remark|note|observation|recall|caution|warning)\s*[\d.]*'
    r'|(?:algorithm|procedure|method|step)\s*[\d.]*'
    r')(?:\s*[.:(\[]|$)',
    re.IGNORECASE,
)

# Continuation signals that indicate a line belongs with the previous unit
_CONTINUATION_RE = re.compile(
    r'^\s*(?:'
    r'therefore|hence|thus|consequently|accordingly|'
    r'it\s+follows|we\s+conclude|this\s+(?:shows|implies|means|gives|yields|proves)|'
    r'in\s+other\s+words|that\s+is|i\.?\s*e\.?,?|'
    r'so\s+that|such\s+that|which\s+(?:gives|shows|implies|means)|'
    r'from\s+(?:this|the\s+above|equation)|'
    r'substituting|combining|rearranging|simplifying'
    r')\b',
    re.IGNORECASE,
)

# Lead-in signals: if a unit ends with these, the next unit belongs with it
_LEADIN_RE = re.compile(
    r'(?:'
    r'(?:consider|suppose|assume|let|given|recall)\s+(?:the\s+following|that)'
    r'|(?:we\s+have|this\s+gives|defined\s+as|is\s+given\s+by)'
    r'|(?:as\s+follows|shown\s+below|listed\s+below|the\s+following)'
    r')\s*[:.]?\s*$',
    re.IGNORECASE,
)

# Proof termination markers
_PROOF_END_RE = re.compile(
    r'(?:□|■|∎|▪|QED|q\.?\s*e\.?\s*d\.?|'
    r'this\s+completes?\s+the\s+proof|'
    r'the\s+proof\s+is\s+(?:complete|finished|done))\s*\.?\s*$',
    re.IGNORECASE,
)

# Proof/example start markers (for completeness checking)
_PROOF_START_RE = re.compile(
    r'^\s*(?:proof|solution|demonstration|answer)[\s.:]*$',
    re.IGNORECASE,
)

# Bullet/list-item patterns
_LIST_ITEM_RE = re.compile(
    r'^\s*(?:[•–—\-∗*◦▪▸►]|\(?[a-zA-Z0-9]{1,3}[.)]\s|\d{1,3}[.)]\s)',
)

# Minimum unit size thresholds
MIN_UNIT_LINES = 2
MIN_UNIT_CHARS = 40


def propose_structural_cuts(
    doc: fitz.Document,
    page_start: int,
    y_start: float,
    page_end: int,
    y_end: float,
    body_size: float,
    heading_path: str,
    protect_figures: bool = True,
    protect_tables: bool = True,
    valley_gap_ratio: float = 1.8,
) -> List[StructuralUnit]:
    """
    Stage A: Find natural sub-boundaries within a heading→next-heading span.

    Returns a list of StructuralUnit objects ordered by position.
    Each represents a candidate "learning unit" — a contiguous region that
    shares a single semantic purpose (definition, example, proof, etc.).

    Detection layers (applied in priority order):
    1. Labeled blocks (Definition X, Theorem Y, Example Z, Proof.)
    2. Whitespace valleys (large vertical gaps)
    3. Page-boundary splits (prevent multi-page monolithic spans)
    Each layer respects atomic blocks (figures, tables).
    """
    # Collect all candidate split points as (page, y_norm, source, label)
    split_points: List[Tuple[int, float, str, str]] = []

    for pn in range(page_start, min(page_end + 1, doc.page_count + 1)):
        page_idx = pn - 1
        if page_idx < 0 or page_idx >= doc.page_count:
            continue
        page = doc[page_idx]
        page_h = page.rect.height
        if page_h <= 0:
            continue

        # Determine scan range for this page
        scan_y_start = y_start if pn == page_start else 0.0
        scan_y_end = y_end if pn == page_end else 1.0

        # ── Layer 1: Labeled blocks ──
        _detect_labeled_blocks(
            page, pn, page_h, body_size, scan_y_start, scan_y_end, split_points
        )

        # ── Layer 2: Whitespace valleys ──
        valleys = detect_whitespace_valleys(
            page, body_size, scan_y_start, scan_y_end, valley_gap_ratio
        )

        # Filter valleys through atomic block protection
        atomics = detect_atomic_blocks(page, pn, protect_figures, protect_tables)
        valleys = filter_valleys_by_atomics(valleys, atomics, pn)

        for v in valleys:
            split_points.append((pn, v, "valley", ""))

    # ── Layer 3: Page-boundary splits ──
    # When content flows across pages without other split signals, insert
    # a split at each page transition to prevent multi-page giant spans.
    _add_page_boundary_splits(
        doc, page_start, y_start, page_end, y_end, split_points
    )

    # Deduplicate and sort split points
    split_points = _deduplicate_splits(split_points, page_start, y_start)

    # Build StructuralUnit list from split points
    units = _splits_to_units(
        doc, split_points, page_start, y_start, page_end, y_end, heading_path
    )

    return units


def _detect_labeled_blocks(
    page: fitz.Page,
    page_number: int,
    page_h: float,
    body_size: float,
    scan_y_start: float,
    scan_y_end: float,
    out: List[Tuple[int, float, str, str]],
) -> None:
    """Find lines that start labeled blocks (Definition, Theorem, etc.)."""
    blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)

    for block in blocks.get("blocks", []):
        if block.get("type", 0) == 1:  # image
            continue
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            if not spans:
                continue

            text = "".join(s.get("text", "") for s in spans).strip()
            if not text or len(text) < 3:
                continue

            y_norm = line["bbox"][1] / page_h
            if y_norm < scan_y_start + 0.005 or y_norm > scan_y_end:
                continue

            # Check for labeled block pattern
            match = _LABELED_BLOCK_RE.match(text)
            if match:
                # Check font signals: labeled blocks are often bold or
                # slightly larger than body
                sizes = [s.get("size", 0) for s in spans if s.get("text", "").strip()]
                avg_size = sum(sizes) / len(sizes) if sizes else 0
                is_bold = any(s.get("flags", 0) & (1 << 4) for s in spans)

                # Accept if bold, or larger than body, or italicised
                # (many textbooks use italic for theorem labels)
                is_italic = any(s.get("flags", 0) & (1 << 1) for s in spans)
                if is_bold or avg_size >= body_size * 1.02 or is_italic:
                    label = match.group(0).rstrip(" .:([]")
                    out.append((page_number, y_norm, "labeled_block", label))


def _add_page_boundary_splits(
    doc: fitz.Document,
    page_start: int,
    y_start: float,
    page_end: int,
    y_end: float,
    split_points: List[Tuple[int, float, str, str]],
) -> None:
    """
    Insert split points at page transitions for multi-page spans.

    For each page boundary crossing (page N → page N+1), find the best
    split point: use the last content bottom on page N (just below the
    footer zone start) or the first content top on page N+1 (just above
    the header zone end).

    Only adds page-boundary splits where no other split point already
    exists within the same page transition zone. This prevents doubling
    up when valleys or labeled blocks already split near page edges.
    """
    if page_end <= page_start:
        return

    # Header/footer zone thresholds (normalised)
    HEADER_ZONE = 0.08
    FOOTER_ZONE = 0.92

    # Build set of pages that already have splits near the top
    existing_splits_by_page: Dict[int, List[float]] = {}
    for pn, y, _src, _lbl in split_points:
        existing_splits_by_page.setdefault(pn, []).append(y)

    for pn in range(page_start, page_end):
        next_pn = pn + 1
        if next_pn > doc.page_count:
            break

        # Skip if the next page already has a split in the header zone
        next_splits = existing_splits_by_page.get(next_pn, [])
        if any(y < HEADER_ZONE + 0.05 for y in next_splits):
            continue

        # Also skip if current page has a split in the footer zone
        cur_splits = existing_splits_by_page.get(pn, [])
        if any(y > FOOTER_ZONE - 0.05 for y in cur_splits):
            continue

        # Find the best split point: top of next page content
        # (after header zone). Use the first content line on the next page.
        next_page = doc[next_pn - 1]
        next_h = next_page.rect.height
        if next_h <= 0:
            continue

        content_top = _find_first_content_y(next_page, next_h, HEADER_ZONE)
        if content_top is not None:
            split_y = max(content_top, HEADER_ZONE)
        else:
            split_y = HEADER_ZONE

        # Don't split right at the span start/end
        if next_pn == page_start and abs(split_y - y_start) < 0.03:
            continue
        if next_pn == page_end and abs(split_y - y_end) < 0.03:
            continue

        split_points.append((next_pn, split_y, "page_boundary", ""))


def _find_first_content_y(
    page: fitz.Page,
    page_h: float,
    header_zone: float,
) -> Optional[float]:
    """Find the y-position of the first real content line below the header zone."""
    blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
    best_y = None
    for block in blocks.get("blocks", []):
        if block.get("type", 0) == 1:  # image
            bbox = block.get("bbox", (0, 0, 0, 0))
            y_norm = bbox[1] / page_h
            if y_norm >= header_zone and (best_y is None or y_norm < best_y):
                best_y = y_norm
            continue
        for line in block.get("lines", []):
            text = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
            if not text:
                continue
            y_norm = line["bbox"][1] / page_h
            if y_norm >= header_zone and (best_y is None or y_norm < best_y):
                best_y = y_norm
    return best_y


def _deduplicate_splits(
    splits: List[Tuple[int, float, str, str]],
    page_start: int,
    y_start: float,
) -> List[Tuple[int, float, str, str]]:
    """Sort and remove splits that are too close together. Prefer labeled blocks."""
    if not splits:
        return []

    # Sort by position
    splits.sort(key=lambda s: (s[0], s[1]))

    # Remove splits at the very start of the span (they'd create empty units)
    splits = [
        s for s in splits
        if not (s[0] == page_start and abs(s[1] - y_start) < 0.02)
    ]

    if not splits:
        return []

    # Priority: labeled_block > font_shift > valley > page_boundary
    priority = {"labeled_block": 0, "font_shift": 1, "valley": 2, "page_boundary": 3}

    deduped: List[Tuple[int, float, str, str]] = [splits[0]]
    for s in splits[1:]:
        prev = deduped[-1]
        # Same page, very close
        if s[0] == prev[0] and abs(s[1] - prev[1]) < 0.025:
            # Keep the higher-priority one
            if priority.get(s[2], 9) < priority.get(prev[2], 9):
                deduped[-1] = s
            continue
        deduped.append(s)

    return deduped


def _splits_to_units(
    doc: fitz.Document,
    splits: List[Tuple[int, float, str, str]],
    region_start_page: int,
    region_start_y: float,
    region_end_page: int,
    region_end_y: float,
    heading_path: str,
) -> List[StructuralUnit]:
    """Convert ordered split points into StructuralUnit regions."""
    # Build boundary list: [start, split1, split2, ..., end]
    boundaries: List[Tuple[int, float]] = [(region_start_page, region_start_y)]
    for page, y, _source, _label in splits:
        boundaries.append((page, y))
    boundaries.append((region_end_page, region_end_y))

    # Map splits to their source/label for unit tagging
    split_info = {(s[0], s[1]): (s[2], s[3]) for s in splits}

    units: List[StructuralUnit] = []
    for i in range(len(boundaries) - 1):
        p_start, ys = boundaries[i]
        p_end, ye = boundaries[i + 1]

        # Skip empty/tiny regions
        if p_start == p_end and ye - ys < 0.01:
            continue

        # Determine unit type from the split that started this region
        source, label = split_info.get((p_start, ys), ("remainder", ""))

        # Extract text for the unit
        text = _extract_region_text(doc, p_start, ys, p_end, ye)

        confidence = 0.9 if source == "labeled_block" else 0.7 if source == "font_shift" else 0.6

        units.append(StructuralUnit(
            page_start=p_start,
            y_start=ys,
            page_end=p_end,
            y_end=ye,
            unit_type=source,
            label=label,
            text=text,
            heading_path=heading_path,
            confidence=confidence,
        ))

    return units


def _extract_region_text(
    doc: fitz.Document,
    start_page: int,
    start_y: float,
    end_page: int,
    end_y: float,
) -> str:
    """Extract all text within a multi-page normalised region."""
    parts: List[str] = []
    for pn in range(start_page, min(end_page + 1, doc.page_count + 1)):
        page_idx = pn - 1
        if page_idx < 0 or page_idx >= doc.page_count:
            continue
        page = doc[page_idx]
        page_h = page.rect.height
        ys = start_y * page_h if pn == start_page else 0
        ye = end_y * page_h if pn == end_page else page_h
        clip = fitz.Rect(0, ys, page.rect.width, ye)
        text = page.get_text("text", clip=clip)
        if text:
            parts.append(text.strip())
    return "\n".join(parts)


# ── Stage B: Semantic boundary correction ────────────────────────────

def correct_boundaries(units: List[StructuralUnit]) -> List[StructuralUnit]:
    """
    Stage B: Validate and adjust structural cut proposals.

    Rules applied in order:
    1. Merge continuation orphans (units starting with "Therefore", "Hence", etc.)
    2. Merge orphan list fragments (units starting mid-list)
    3. Merge incomplete proofs (don't split between "Proof" and QED)
    4. Merge lead-in tails (previous unit ends with "as follows:" etc.)
    5. Merge undersized fragments (< MIN_UNIT_LINES or < MIN_UNIT_CHARS)
    """
    if len(units) <= 1:
        return units

    # Pass 1: Mark proof spans (Proof → QED must stay together)
    units = _merge_proof_spans(units)

    # Pass 2: Merge continuation orphans
    units = _merge_continuation_orphans(units)

    # Pass 3: Merge orphan list fragments
    units = _merge_orphan_lists(units)

    # Pass 4: Merge lead-in tails
    units = _merge_leadins(units)

    # Pass 5: Merge undersized fragments
    units = _merge_undersized(units)

    return units


def _merge_proof_spans(units: List[StructuralUnit]) -> List[StructuralUnit]:
    """Merge proof blocks: everything from 'Proof.' to the QED marker stays together."""
    if len(units) <= 1:
        return units

    result: List[StructuralUnit] = []
    i = 0
    while i < len(units):
        unit = units[i]

        # Check if this unit starts a proof
        if _PROOF_START_RE.match(unit.text.split('\n')[0].strip() if unit.text else ""):
            # Scan forward to find proof end
            merged = unit
            j = i + 1
            while j < len(units):
                if _PROOF_END_RE.search(merged.text):
                    break
                # Merge next unit into proof span
                merged = _merge_two(merged, units[j])
                j += 1
            # Also check if the current merged block has the end
            result.append(merged)
            i = j
        else:
            result.append(unit)
            i += 1

    return result


def _merge_continuation_orphans(units: List[StructuralUnit]) -> List[StructuralUnit]:
    """Merge units that start with continuation signals into the previous unit."""
    if len(units) <= 1:
        return units

    result: List[StructuralUnit] = [units[0]]
    for unit in units[1:]:
        first_line = unit.text.strip().split('\n')[0].strip() if unit.text.strip() else ""
        if _CONTINUATION_RE.match(first_line):
            # This is a continuation — merge with previous
            result[-1] = _merge_two(result[-1], unit)
        else:
            result.append(unit)

    return result


def _merge_orphan_lists(units: List[StructuralUnit]) -> List[StructuralUnit]:
    """
    Merge list fragments: if a unit starts with a list item but the
    previous unit also contains list items, keep them together.
    """
    if len(units) <= 1:
        return units

    result: List[StructuralUnit] = [units[0]]
    for unit in units[1:]:
        first_line = unit.text.strip().split('\n')[0] if unit.text.strip() else ""
        prev_text = result[-1].text.strip()

        # Current unit starts with a list item
        if _LIST_ITEM_RE.match(first_line):
            # Previous unit ends with list items too → merge
            prev_lines = prev_text.split('\n')
            # Check if any of the last 3 lines of previous are list items
            tail_lines = prev_lines[-3:] if len(prev_lines) >= 3 else prev_lines
            has_list_tail = any(_LIST_ITEM_RE.match(l) for l in tail_lines)
            if has_list_tail:
                result[-1] = _merge_two(result[-1], unit)
                continue

        result.append(unit)

    return result


def _merge_leadins(units: List[StructuralUnit]) -> List[StructuralUnit]:
    """Merge units where the previous unit ends with a lead-in phrase."""
    if len(units) <= 1:
        return units

    result: List[StructuralUnit] = [units[0]]
    for unit in units[1:]:
        prev_text = result[-1].text.strip()
        # Check last non-empty line of previous unit
        prev_lines = [l for l in prev_text.split('\n') if l.strip()]
        if prev_lines and _LEADIN_RE.search(prev_lines[-1]):
            result[-1] = _merge_two(result[-1], unit)
        else:
            result.append(unit)

    return result


def _merge_undersized(units: List[StructuralUnit]) -> List[StructuralUnit]:
    """Merge units that are too small to be standalone cards."""
    if len(units) <= 1:
        return units

    result: List[StructuralUnit] = []
    for unit in units:
        text = unit.text.strip()
        line_count = len([l for l in text.split('\n') if l.strip()])
        char_count = len(text)

        if (line_count < MIN_UNIT_LINES or char_count < MIN_UNIT_CHARS) and result:
            # Too small — merge with previous
            result[-1] = _merge_two(result[-1], unit)
        else:
            result.append(unit)

    # Edge case: if first unit was undersized and there are more, merge forward
    if len(result) >= 2:
        first_text = result[0].text.strip()
        first_lines = len([l for l in first_text.split('\n') if l.strip()])
        if first_lines < MIN_UNIT_LINES or len(first_text) < MIN_UNIT_CHARS:
            result[1] = _merge_two(result[0], result[1])
            result.pop(0)

    return result


def _merge_two(a: StructuralUnit, b: StructuralUnit) -> StructuralUnit:
    """Merge two adjacent StructuralUnits into one."""
    return StructuralUnit(
        page_start=a.page_start,
        y_start=a.y_start,
        page_end=b.page_end,
        y_end=b.y_end,
        unit_type=a.unit_type,  # keep the leading unit's type
        label=a.label or b.label,
        text=a.text.rstrip() + "\n" + b.text.lstrip(),
        heading_path=a.heading_path,
        confidence=min(a.confidence, b.confidence),
    )


# ── Public entry point ───────────────────────────────────────────────

def two_stage_segment(
    doc: fitz.Document,
    page_start: int,
    y_start: float,
    page_end: int,
    y_end: float,
    body_size: float,
    heading_path: str,
    protect_figures: bool = True,
    protect_tables: bool = True,
    valley_gap_ratio: float = 1.8,
) -> List[StructuralUnit]:
    """
    Full two-stage pipeline: structural proposals → semantic correction.
    Returns a list of coherent learning units ready for card conversion.
    """
    # Stage A
    units = propose_structural_cuts(
        doc=doc,
        page_start=page_start,
        y_start=y_start,
        page_end=page_end,
        y_end=y_end,
        body_size=body_size,
        heading_path=heading_path,
        protect_figures=protect_figures,
        protect_tables=protect_tables,
        valley_gap_ratio=valley_gap_ratio,
    )

    if not units:
        # No sub-boundaries found — return the whole span as one unit
        text = _extract_region_text(doc, page_start, y_start, page_end, y_end)
        return [StructuralUnit(
            page_start=page_start,
            y_start=y_start,
            page_end=page_end,
            y_end=y_end,
            unit_type="remainder",
            label="",
            text=text,
            heading_path=heading_path,
            confidence=0.5,
        )]

    # Stage B
    units = correct_boundaries(units)

    # Filter empty or whitespace-only units
    units = [u for u in units if u.text.strip()]

    return units


# ── Cut partition validator (P2) ─────────────────────────────────────

# Minimum gap between consecutive cuts that should be filled with an
# explicit "exclude" cut. Smaller gaps are absorbed by extending the
# preceding cut (rounding noise, sub-pixel slivers).
_GAP_FILL_MIN = 0.005      # 0.5% of page height
_GAP_INSERT_MIN = 0.05      # 5% of page height → emit explicit exclude
_OVERLAP_TOLERANCE = 0.001  # ignore < 0.1% overlap (numerical noise)


def validate_and_partition_cuts(cuts):
    """
    Global single-pass validator that enforces a clean partition of every
    page covered by the supplied cuts:

      1. Sort cuts by (page, y).
      2. If two adjacent cuts on the same page overlap, shrink the earlier
         cut's bottom edge to the later cut's top edge. Tiny overlaps below
         ``_OVERLAP_TOLERANCE`` are ignored.
      3. If a non-trivial gap (≥ ``_GAP_INSERT_MIN``) exists between two
         consecutive cuts on the same page, insert an ``exclude`` cut for
         the gap so the page remains fully covered.
      4. Tiny gaps (< ``_GAP_INSERT_MIN``) are absorbed by extending the
         previous cut down to the next cut's top edge.

    The function returns a new list of cuts with ``section_order``
    re-assigned in document order. Front/back card pairing is preserved
    via ``card_index``.

    Parameters
    ----------
    cuts : list
        ``ProposedCut`` instances. Cut coordinates use ``y`` as the top
        edge and ``height`` as the height (both normalised 0-1 within a
        page). Multi-page cuts (height > 1.0) are split per page before
        partitioning.

    Returns
    -------
    list
        Partitioned cuts. The list may be longer than the input due to
        gap-fill ``exclude`` cuts. Cuts whose absolute_y / absolute_height
        were populated by the caller are recomputed where coordinates
        change.
    """
    if not cuts:
        return cuts

    from app.modules.tb.services.auto_cutter import ProposedCut

    # ── Step 1: split any multi-page cut into per-page slices ─────────
    flattened = []
    for cut in cuts:
        if cut.height + cut.y <= 1.0 + 1e-6:
            flattened.append(cut)
            continue
        flattened.extend(_split_multi_page_cut(cut))

    # ── Step 2: group by page and partition each ──────────────────────
    by_page = {}
    for cut in flattened:
        by_page.setdefault(cut.page_number, []).append(cut)

    partitioned = []
    for page_number in sorted(by_page.keys()):
        page_cuts = sorted(by_page[page_number], key=lambda c: (c.y, -c.height))
        partitioned.extend(_partition_page(page_cuts, page_number, ProposedCut))

    # ── Step 3: re-assign section_order in document order ─────────────
    for idx, cut in enumerate(partitioned):
        cut.section_order = idx

    return partitioned


def _split_multi_page_cut(cut):
    """Split a normalised cut whose height spans multiple pages into per-page slices."""
    from app.modules.tb.services.auto_cutter import ProposedCut

    slices = []
    page = cut.page_number
    y = cut.y
    remaining = cut.height
    while remaining > 0:
        on_this_page = min(remaining, 1.0 - y)
        if on_this_page <= 1e-6:
            page += 1
            y = 0.0
            continue
        slices.append(ProposedCut(
            temp_id=f"{cut.temp_id}_p{page}",
            page_number=page,
            x=cut.x,
            y=y,
            width=cut.width,
            height=on_this_page,
            absolute_y=cut.absolute_y,
            absolute_height=cut.absolute_height,
            section_type=cut.section_type,
            section_order=cut.section_order,
            content_type=cut.content_type,
            suitability_score=cut.suitability_score,
            suitability_label=cut.suitability_label,
            heading_path=cut.heading_path,
            card_index=cut.card_index,
            keywords=list(cut.keywords),
            text_preview=cut.text_preview,
            semantic_type=cut.semantic_type,
            semantic_confidence=cut.semantic_confidence,
            mixed_content=cut.mixed_content,
            front_text=cut.front_text,
            back_text=cut.back_text,
            heading_confidence=cut.heading_confidence,
            heading_font_score=cut.heading_font_score,
            heading_spacing_score=cut.heading_spacing_score,
            heading_numbering_score=cut.heading_numbering_score,
            heading_book_consistency_score=cut.heading_book_consistency_score,
            heading_detection_source=cut.heading_detection_source,
        ))
        remaining -= on_this_page
        page += 1
        y = 0.0
    return slices


def _partition_page(page_cuts, page_number, ProposedCut):
    """
    Partition a single page's cuts so they cover [0, 1] without overlap.
    Cuts come in sorted by (y, -height).
    """
    if not page_cuts:
        return []

    # Step A — resolve overlaps by shrinking the earlier cut's bottom to
    # the later cut's top edge. Very small overlaps (numerical noise) are
    # ignored. Cuts that become empty after shrinking are dropped.
    cleaned = []
    for cut in page_cuts:
        if not cleaned:
            cleaned.append(cut)
            continue
        prev = cleaned[-1]
        prev_bottom = prev.y + prev.height
        if prev_bottom - cut.y > _OVERLAP_TOLERANCE:
            # Shrink previous; if it would become empty, drop it instead.
            new_height = max(0.0, cut.y - prev.y)
            if new_height < 1e-3:
                cleaned.pop()
                cleaned.append(cut)
                continue
            prev.height = new_height
        cleaned.append(cut)

    # Step B — fill gaps. Small gaps absorbed by extending previous cut;
    # large gaps become an explicit exclude cut so the page is fully
    # covered.
    partitioned = []
    cursor = 0.0
    for cut in cleaned:
        gap = cut.y - cursor
        if gap > _GAP_INSERT_MIN:
            partitioned.append(_make_exclude_cut(
                ProposedCut, page_number, cursor, gap, cut.heading_path,
                cut.card_index, "gap_fill",
            ))
        elif gap > _GAP_FILL_MIN and partitioned:
            # Extend the previous cut downward to cover the small sliver.
            prev = partitioned[-1]
            prev.height = (cut.y - prev.y)
        partitioned.append(cut)
        cursor = cut.y + cut.height

    # Trailing gap from last cut to page bottom.
    trailing = 1.0 - cursor
    if trailing > _GAP_INSERT_MIN:
        partitioned.append(_make_exclude_cut(
            ProposedCut, page_number, cursor, trailing,
            partitioned[-1].heading_path if partitioned else "",
            partitioned[-1].card_index if partitioned else -1,
            "page_tail",
        ))
    elif trailing > _GAP_FILL_MIN and partitioned:
        prev = partitioned[-1]
        prev.height = 1.0 - prev.y

    return partitioned


def _make_exclude_cut(ProposedCut, page_number, y, height, heading_path, card_index, label):
    """Build a synthetic ``exclude`` cut for a gap sliver."""
    return ProposedCut(
        temp_id=f"x_p{page_number}_y{int(round(y * 1000)):04d}",
        page_number=page_number,
        x=0.0,
        y=max(0.0, y),
        width=1.0,
        height=max(0.0, min(1.0 - y, height)),
        absolute_y=0.0,
        absolute_height=0.0,
        section_type="exclude",
        section_order=0,
        content_type=label,
        suitability_score=0.0,
        suitability_label="excluded",
        heading_path=heading_path,
        card_index=card_index,
        text_preview="",
    )
