"""
Auto Cutter — Page Analysis
===========================
Stateless functions for analysing the physical structure of PDF pages:
body-font detection, header/footer band discovery, atomic block detection
(figures, tables), and whitespace valley finding.

These are pure helpers consumed by AutoCutter. They carry no instance state
and can be used or tested independently.
"""

import re
import logging
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Tuple

import fitz

logger = logging.getLogger(__name__)


@dataclass
class AtomicBlock:
    """A region that must not be split (figure, table, formula)."""

    page_number: int
    y_start: float  # normalised 0-1
    y_end: float    # normalised 0-1
    block_type: str  # "figure", "table", "formula"


# ---------------------------------------------------------------------------
# Font metrics
# ---------------------------------------------------------------------------

def detect_body_font_size(doc: fitz.Document) -> float:
    """
    Return the dominant body font size across the first ~30 pages.

    Footnote text is typically 1-2pt smaller than body and would otherwise
    pollute the mode on text-heavy pages with many references. We weight
    each font size by its character count rather than its line count, and
    we ignore sizes that contribute < 5% of the total weight. The largest
    remaining size with at least 25% support is the body baseline.
    """
    weighted: Counter = Counter()
    sample_count = min(doc.page_count, 30)
    for page_idx in range(sample_count):
        blocks = doc[page_idx].get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        for block in blocks.get("blocks", []):
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    size = span.get("size", 0)
                    text = span.get("text", "") or ""
                    if size <= 5:
                        continue
                    weighted[round(size, 1)] += max(1, len(text))
    if not weighted:
        return 10.0

    total = sum(weighted.values())
    # Drop tiny long-tail sizes so a single oversize banner can't win.
    significant = [(sz, w) for sz, w in weighted.items() if w / total >= 0.05]
    if not significant:
        return weighted.most_common(1)[0][0]

    # Pick the size with the largest character weight; ties broken toward
    # the larger size so footnotes never out-vote body text.
    significant.sort(key=lambda sw: (-sw[1], -sw[0]))
    dominant = significant[0][0]
    return dominant


def detect_median_line_gap(doc: fitz.Document, body_size: float) -> float:
    """
    Return the median vertical gap between consecutive body-text lines
    across the first ~20 pages, expressed in points.

    Used to calibrate ``detect_whitespace_valleys`` per book — dense
    textbooks have small gaps (~1.2× font size) so the valley threshold
    must shrink, while spacious books need a larger threshold to avoid
    over-splitting.
    """
    sample_count = min(doc.page_count, 20)
    if sample_count == 0 or body_size <= 0:
        return body_size * 1.4

    gaps: List[float] = []
    for page_idx in range(sample_count):
        page = doc[page_idx]
        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        prev_bottom = None
        prev_size = None
        for block in blocks.get("blocks", []):
            if block.get("type", 0) == 1:
                prev_bottom = None
                prev_size = None
                continue
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                line_top = line["bbox"][1]
                line_bottom = line["bbox"][3]
                avg = sum(s.get("size", 0) for s in spans) / len(spans)
                if prev_bottom is not None and prev_size is not None:
                    if abs(avg - body_size) <= 1.0 and abs(prev_size - body_size) <= 1.0:
                        gap = line_top - prev_bottom
                        if 0.1 <= gap <= body_size * 4.0:
                            gaps.append(gap)
                prev_bottom = line_bottom
                prev_size = avg

    if not gaps:
        return body_size * 1.4
    gaps.sort()
    return gaps[len(gaps) // 2]


def adaptive_valley_gap_ratio(median_line_gap: float, body_size: float) -> float:
    """
    Per-book valley gap ratio used by ``detect_whitespace_valleys``.

    Targets the natural breathing room between paragraphs while clamping
    to a sane range (1.5×–3.0× body font size).
    """
    if body_size <= 0:
        return 1.8
    raw = (median_line_gap * 2.5) / body_size
    return max(1.5, min(3.0, raw))


# ---------------------------------------------------------------------------
# Running header / footer patterns
# ---------------------------------------------------------------------------

def collect_running_text_patterns(doc: fitz.Document) -> set:
    """
    Find text patterns that repeat across many pages in header/footer zones.
    Returns a set of normalised text keys to filter from heading candidates.
    """
    sample_count = min(doc.page_count, 40)
    text_counts: Counter = Counter()

    for page_idx in range(sample_count):
        page = doc[page_idx]
        page_h = page.rect.height
        if page_h <= 0:
            continue

        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        seen: set = set()

        for block in blocks.get("blocks", []):
            if block.get("type", 0) == 1:
                continue
            for line in block.get("lines", []):
                text = "".join(
                    s.get("text", "") for s in line.get("spans", [])
                ).strip()
                if not text or len(text) > 100:
                    continue
                y_norm = line["bbox"][1] / page_h
                if y_norm < 0.10 or y_norm > 0.90:
                    key = re.sub(r'\d+', '#', text.lower().strip())
                    if key not in seen:
                        seen.add(key)
                        text_counts[key] += 1

    threshold = max(3, int(sample_count * 0.20))
    return {k for k, c in text_counts.items() if c >= threshold}


# ---------------------------------------------------------------------------
# Header / footer bands
# ---------------------------------------------------------------------------

def detect_header_footer_bands(
    doc: fitz.Document,
    body_size: float,
) -> Dict[int, Tuple[float, float]]:
    """
    Sample pages to find repeating header/footer text. Returns a dict mapping
    page_number (1-indexed) → (header_bottom_norm, footer_top_norm).
    Pages without detected bands get default zero-margin values.
    """
    sample_count = min(doc.page_count, 20)
    if sample_count < 4:
        return {}

    top_texts: List[List[str]] = []
    bottom_texts: List[List[str]] = []

    for page_idx in range(sample_count):
        page = doc[page_idx]
        page_h = page.rect.height
        if page_h <= 0:
            continue

        header_zone = page_h * 0.08
        footer_zone = page_h * 0.92

        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        page_top: List[str] = []
        page_bottom: List[str] = []

        for block in blocks.get("blocks", []):
            if block.get("type", 0) == 1:
                continue
            for line in block.get("lines", []):
                text = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
                if not text:
                    continue
                line_mid = (line["bbox"][1] + line["bbox"][3]) / 2
                if line_mid < header_zone:
                    page_top.append(text)
                elif line_mid > footer_zone:
                    page_bottom.append(text)

        top_texts.append(page_top)
        bottom_texts.append(page_bottom)

    has_header = _is_repeating(top_texts)
    has_footer = _is_repeating(bottom_texts)

    hdr_bottom = 0.08 if has_header else 0.0
    ftr_top = 0.92 if has_footer else 1.0

    return {page_num: (hdr_bottom, ftr_top) for page_num in range(1, doc.page_count + 1)}


def _is_repeating(text_lists: List[List[str]]) -> bool:
    """Return True if >40% of pages share similar text in a zone."""
    if len(text_lists) < 4:
        return False
    joined = [" ".join(t).strip().lower() for t in text_lists]
    non_empty = [j for j in joined if j]
    if len(non_empty) < len(text_lists) * 0.5:
        return False
    counts = Counter(non_empty)
    most_common_count = counts.most_common(1)[0][1] if counts else 0
    return most_common_count >= len(non_empty) * 0.4


# ---------------------------------------------------------------------------
# Atomic block detection (figures, tables)
# ---------------------------------------------------------------------------

def detect_atomic_blocks(
    page: fitz.Page,
    page_number: int,
    protect_figures: bool,
    protect_tables: bool,
) -> List[AtomicBlock]:
    """Find figures and tables on a page; these regions must not be split."""
    atomics: List[AtomicBlock] = []
    page_h = page.rect.height
    if page_h <= 0:
        return atomics

    blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
    for block in blocks.get("blocks", []):
        if block.get("type", 0) == 1 and protect_figures:
            bbox = block.get("bbox", (0, 0, 0, 0))
            atomics.append(AtomicBlock(
                page_number=page_number,
                y_start=bbox[1] / page_h,
                y_end=bbox[3] / page_h,
                block_type="figure",
            ))

    if protect_tables:
        for y_start, y_end in detect_table_regions(page):
            atomics.append(AtomicBlock(
                page_number=page_number,
                y_start=y_start / page_h,
                y_end=y_end / page_h,
                block_type="table",
            ))

    return atomics


def detect_table_regions(page: fitz.Page) -> List[Tuple[float, float]]:
    """Return (y_top, y_bottom) pixel pairs for all detected tables on the page."""
    tables: List[Tuple[float, float]] = []
    try:
        found = page.find_tables()
        if found and found.tables:
            for table in found.tables:
                tables.append((table.bbox[1], table.bbox[3]))
    except Exception:
        pass
    return tables


def filter_valleys_by_atomics(
    valleys: List[float],
    atomics: List[AtomicBlock],
    page_number: int,
) -> List[float]:
    """Remove valley split points that would cut through an atomic block."""
    page_atomics = [a for a in atomics if a.page_number == page_number]
    if not page_atomics:
        return valleys
    return [v for v in valleys if not any(a.y_start <= v <= a.y_end for a in page_atomics)]


# ---------------------------------------------------------------------------
# Valley detection (content gap splitting)
# ---------------------------------------------------------------------------

def detect_whitespace_valleys(
    page: fitz.Page,
    body_size: float,
    y_start: float,
    y_end: float,
    valley_gap_ratio: float = 1.8,
) -> List[float]:
    """
    Detect content gaps >= body_size * valley_gap_ratio within a page region.
    Returns normalised y-positions of valley midpoints.
    """
    page_h = page.rect.height
    if page_h <= 0:
        return []

    abs_y_start = y_start * page_h
    abs_y_end = y_end * page_h
    min_gap = body_size * valley_gap_ratio

    blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
    regions: List[Tuple[float, float]] = []

    for block in blocks.get("blocks", []):
        if block.get("type", 0) == 1:
            bbox = block.get("bbox", (0, 0, 0, 0))
            top, bottom = bbox[1], bbox[3]
        else:
            lines = block.get("lines", [])
            if not lines:
                continue
            top = min(line["bbox"][1] for line in lines)
            bottom = max(line["bbox"][3] for line in lines)

        if bottom < abs_y_start or top > abs_y_end:
            continue
        regions.append((max(top, abs_y_start), min(bottom, abs_y_end)))

    if not regions:
        return []

    regions.sort(key=lambda r: r[0])
    merged: List[Tuple[float, float]] = [regions[0]]
    for top, bottom in regions[1:]:
        if top <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], bottom))
        else:
            merged.append((top, bottom))

    valleys: List[float] = []
    for i in range(len(merged) - 1):
        gap_start = merged[i][1]
        gap_end = merged[i + 1][0]
        if gap_end - gap_start >= min_gap:
            valleys.append((gap_start + gap_end) / 2.0 / page_h)

    return valleys


def valleys_from_layout_blocks(
    blocks: list,
    scan_start: float,
    scan_end: float,
) -> List[float]:
    """
    Derive split points from semantic LayoutBlock boundaries.
    Cuts happen only between blocks — never inside a paragraph, figure, or table.
    """
    sorted_blocks = sorted(
        (b for b in blocks if hasattr(b, 'y_end')),
        key=lambda b: b.y_start,
    )

    edges: List[float] = []
    for b in sorted_blocks:
        if b.y_end <= scan_start or b.y_start >= scan_end:
            continue
        if b.block_type in ("header", "footer", "page_number"):
            continue
        if b.y_end > scan_start and b.y_end < scan_end:
            edges.append(b.y_end)

    if not edges:
        return []

    deduped: List[float] = [edges[0]]
    for e in edges[1:]:
        if e - deduped[-1] > 0.015:
            deduped.append(e)

    return deduped
