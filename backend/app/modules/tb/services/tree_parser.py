"""
Tree Parser — Universal Knowledge-Tree Builder (v1)
===================================================
Parses any **selectable-text** (digital, non-scanned) textbook PDF into a
hierarchical knowledge tree:

    Book
      └─ Part / Chapter            (level 0)
           └─ Section              (level 1)
                └─ Subsection      (level 2/3)
                     └─ content_blocks: paragraph | figure | table | code |
                        list_item | definition | theorem | proof | example
                        (each with page_index + normalized [x0,y0,x1,y1] bbox)

Design philosophy (why this replaces the old auto-cutter):
  The old auto-cutter reconstructed structure *bottom-up* from fragile
  font-size deltas and whitespace-valley detection, so boundaries drifted.
  This parser is *top-down*: it builds the hierarchy spine from the PDF's own
  **embedded outline / Table of Contents first** (deterministic), pinpoints
  each heading's exact position on its page, assembles a nested tree, and only
  then extracts per-section content. No LLM is used (tb core forbids LLMs).

Reused building blocks (do not duplicate):
  - chapter_detector.ChapterDetector  → embedded-outline-first spine
  - auto_cutter_page.*                → body font + running header/footer strip
  - PyMuPDF (fitz)                     → text + image extraction with geometry

Output: a plain JSON-serializable ``dict`` matching the KnowledgeTree contract
in ``schemas/tree.py``. The API layer stores it in ``book_trees.tree_json``.
"""
from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz
from rapidfuzz import fuzz

from app.modules.tb.services.auto_cutter_page import (
    collect_running_text_patterns,
    detect_body_font_size,
    detect_header_footer_bands,
)
from app.modules.tb.services.chapter_detector import ChapterDetector

logger = logging.getLogger(__name__)

PARSER_VERSION = "1.0"

# ── Tuning constants ──────────────────────────────────────────────────────
_ANCHOR_MATCH_MIN = 75          # fuzzy score to accept a heading line match
_PARA_GAP_RATIO = 1.6           # gap > body_size * ratio breaks a paragraph
_MIN_FIGURE_WIDTH = 0.05        # normalized
_MIN_FIGURE_HEIGHT = 0.03       # normalized
_MAX_CAPTION_DISTANCE = 0.08    # normalized vertical gap figure↔caption
_TEXT_GUARD_MIN_CHARS = 40      # below this (per sampled page avg) → no text

_CAPTION_RE = re.compile(
    r"^(fig(?:ure)?|plate|diagram|illustration|chart|table|tab|exhibit|"
    r"photo|image|map|scheme|panel|plot|listing|algorithm)\s*\.?\s*"
    r"(\d+(?:[.\-]\d+)*)",
    re.IGNORECASE,
)
_LIST_RE = re.compile(r"^\s*([•‣●▪\-\*]|\(?[a-z]\)|\(?\d{1,3}[.)])\s+")
_DEFN_RE = re.compile(r"^\s*(definition|theorem|lemma|corollary|proof|example|exercise|problem|remark|proposition)\b", re.IGNORECASE)
_NUMBER_RE = re.compile(r"^\s*((?:\d+\.)*\d+|[A-Z](?=\.\s)|[IVXLC]+(?=\.\s))")
_PART_RE = re.compile(r"^\s*(part|unit)\b", re.IGNORECASE)

_FRONT_MATTER_RE = re.compile(
    r"\b(preface|foreword|acknowledg|table of contents|contents|copyright|"
    r"dedication|about the author|half[\s-]?title|title page|frontispiece|"
    r"list of (figures|tables|symbols)|how to use)\b",
    re.IGNORECASE,
)
_BACK_MATTER_RE = re.compile(
    r"\b(index|glossary|bibliograph|references|appendix|appendices|"
    r"answers|solutions|further reading|colophon|endnotes)\b",
    re.IGNORECASE,
)

_MONO_HINTS = ("mono", "courier", "consol", "menlo", "inconsolata", "typewriter")
_TYPE_BY_LEVEL = {0: "chapter", 1: "section", 2: "subsection", 3: "subsection"}

# Nominal page height (points) used only as a stable scale for converting the
# body-font gap threshold into the normalized 0–1 coordinate space.
_PAGE_H_POINTS = 792.0


# ── Internal anchor structure ─────────────────────────────────────────────

@dataclass
class _Anchor:
    level: int
    title: str
    number: str
    page: int                       # 1-indexed physical page
    confidence: float
    source: str
    y: float = 0.0                  # normalized start y on page (0.0 = top)
    heading_bbox: Optional[List[float]] = None
    resolved: bool = False


# ── Public entry point ────────────────────────────────────────────────────

def parse_book_tree(
    pdf_path: str | Path,
    book_title: str,
    parser_version: str = PARSER_VERSION,
    example_headings: Optional[List[dict]] = None,
) -> dict:
    """
    Parse a PDF into a KnowledgeTree dict. The caller is responsible for
    calling ``storage.ensure_local(path)`` before invoking this.

    When ``example_headings`` (``[{page, bbox, level}]``) is supplied — the
    teach-by-example "assist" path used when auto-detection fails — the spine is
    built by learning the marked headings' typography and sweeping the book for
    matching lines, instead of the embedded-outline / TOC detector.
    """
    pdf_path = Path(pdf_path)
    warnings: List[str] = []

    with fitz.open(pdf_path) as doc:
        page_count = doc.page_count

        if not _has_selectable_text(doc):
            return _empty_tree(
                book_title, parser_version, page_count,
                status="error",
                error="PDF has no selectable text — OCR / Document-Intelligence required.",
            )

        # 1. Spine — guided (teach-by-example) when examples are supplied,
        #    otherwise embedded outline first with physical-page offset handling.
        if example_headings:
            anchors = _guided_anchors(doc, example_headings, warnings)
            det_method, det_conf = "guided", 0.5
            if not anchors:
                anchors = _fallback_anchors(doc, warnings)
                det_method, det_conf = "fallback", 0.3
        else:
            anchors, det_method, det_conf = _build_spine(pdf_path, page_count, warnings)

            # The regex/layout TOC path is brittle: when a book has no embedded
            # outline, chapter titles also appear verbatim on the contents page, so
            # the offset resolver can collapse every chapter onto the TOC pages
            # ("TOC trap"). Detect that and fall back to on-page font detection,
            # which keys off real heading typography rather than the TOC listing.
            if anchors and det_method != "embedded" and _spine_looks_bogus(anchors, page_count):
                warnings.append("regex_spine_rejected_toc_trap")
                anchors = _fallback_anchors(doc, warnings)
                det_method, det_conf = "fallback", 0.35

            if not anchors:
                anchors = _fallback_anchors(doc, warnings)
                det_method, det_conf = det_method or "fallback", det_conf or 0.3

        # 2. Anchor precision — find each heading's real position on its page.
        _resolve_anchor_positions(doc, anchors, warnings)
        anchors.sort(key=lambda a: (a.page, a.y))

        # 3. Assemble nested tree (stack-based) + keep document-ordered flat list.
        root, flat = _assemble_tree(anchors, book_title, page_count)

        # 4. Spans: display span (subtree) for UI + content window for extraction.
        content_windows = _assign_spans(flat, page_count)

        # 5. Content + figure extraction per node window.
        body_size = detect_body_font_size(doc)
        running = collect_running_text_patterns(doc)
        hf_bands = detect_header_footer_bands(doc, body_size)
        for (node, anchor), window in zip(flat, content_windows):
            node["content_blocks"] = _extract_window(
                doc, window, body_size, running, hf_bands,
                skip_bbox=anchor.heading_bbox, page_count=page_count,
            )

        # 6. Front/back matter classification.
        _classify_matter(root, "body")

    node_count = _count_nodes(root) - 1  # exclude synthetic book root
    block_count, figure_count = _count_blocks(root)

    return {
        "book_id": None,                # set by the API layer
        "title": book_title,
        "parser_version": parser_version,
        "total_pages": page_count,
        "status": "ready",
        "error": None,
        "detection_method": det_method,
        "detection_confidence": round(det_conf, 3) if det_conf is not None else None,
        "node_count": node_count,
        "block_count": block_count,
        "figure_count": figure_count,
        "warnings": warnings,
        "root": root,
    }


# ── Step 1: spine ─────────────────────────────────────────────────────────

def _build_spine(
    pdf_path: Path, page_count: int, warnings: List[str]
) -> Tuple[List[_Anchor], Optional[str], Optional[float]]:
    """Run ChapterDetector and convert its entries to physical-page anchors."""
    try:
        det = ChapterDetector(pdf_path).detect()
    except Exception:
        logger.exception("ChapterDetector failed; falling back to heuristic headings")
        return [], None, None

    if not det.entries:
        return [], det.method, det.confidence

    # Embedded/chapter_page/font entries are already physical pages (offset 0).
    # regex/layout/hybrid entries carry a printed→physical page_offset.
    offset_applies = det.method in ("regex", "layout", "hybrid")
    offset = det.page_offset if offset_applies else 0
    if offset_applies and offset:
        warnings.append(f"page_offset_applied:{offset}")

    anchors: List[_Anchor] = []
    for e in det.entries:
        page = max(1, min(page_count, e.page_number + offset))
        title = _clean_title(e.title)
        if not title:
            continue
        anchors.append(_Anchor(
            level=max(0, min(3, e.level)),
            title=title,
            number=_extract_number(title),
            page=page,
            confidence=e.confidence,
            source=e.source or det.method,
        ))
    return anchors, det.method, det.confidence


def _spine_looks_bogus(anchors: List[_Anchor], page_count: int) -> bool:
    """
    Heuristic quality gate for non-embedded spines. A trustworthy chapter spine
    spreads its level-0 entries across most of the book; a TOC-trapped spine
    clusters them onto a few front pages and/or repeats titles.
    """
    l0 = [a for a in anchors if a.level == 0]
    if len(l0) < 4:
        return False
    pages = [a.page for a in l0]
    if (max(pages) - min(pages)) < page_count * 0.25:
        return True
    titles = [_norm(a.title) for a in l0]
    if (len(titles) - len(set(titles))) > len(titles) * 0.25:
        return True
    return False


def _fallback_anchors(doc: fitz.Document, warnings: List[str]) -> List[_Anchor]:
    """
    Last-resort spine when no outline/TOC/chapter-pages exist: detect headings
    by typography (notably larger / bold short lines), bucketed into levels by
    font size. Guarantees a non-empty tree.
    """
    warnings.append("no_outline_used_font_heuristic")
    body_size = detect_body_font_size(doc)
    running = collect_running_text_patterns(doc)
    candidates: List[Tuple[int, float, str, float]] = []  # (page, size, text, y)

    sizes_seen: List[float] = []
    for page_idx in range(doc.page_count):
        page = doc[page_idx]
        ph = page.rect.height or 1.0
        d = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        for block in d.get("blocks", []):
            if block.get("type", 0) != 0:
                continue
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                text = "".join(s.get("text", "") for s in spans).strip()
                if not text or len(text) > 90 or len(text.split()) > 12:
                    continue
                size = max(s.get("size", 0) for s in spans)
                y = line["bbox"][1] / ph
                if y < 0.08 or y > 0.92:
                    continue
                key = re.sub(r"\d+", "#", text.lower().strip())
                if key in running:
                    continue
                if size >= body_size * 1.25:
                    candidates.append((page_idx + 1, round(size, 1), text, y))
                    sizes_seen.append(round(size, 1))

    if not candidates:
        return []

    distinct = sorted({s for s in sizes_seen}, reverse=True)[:4]
    level_of = {s: i for i, s in enumerate(distinct)}
    anchors: List[_Anchor] = []
    for page, size, text, y in candidates:
        if size not in level_of:
            continue
        title = _clean_title(text)
        anchors.append(_Anchor(
            level=min(3, level_of[size]),
            title=title,
            number=_extract_number(title),
            page=page,
            confidence=0.4,
            source="font",
            y=y,
            resolved=True,
        ))
    return anchors


# ── Step 1b: teach-by-example guided spine ────────────────────────────────

def _span_bold(span: dict) -> bool:
    """PyMuPDF bold = flags bit 4 (value 16), or a 'bold' font name."""
    if int(span.get("flags", 0)) & 16:
        return True
    return "bold" in str(span.get("font", "")).lower()


def _line_in_region(
    doc: fitz.Document, page_num: int, bbox: List[float]
) -> Optional[Tuple[float, bool, str]]:
    """Dominant (largest-font) text line whose centre falls inside a normalized
    region → ``(font_size, is_bold, text)``. Used to learn a marked heading's style."""
    page = doc[page_num - 1]
    ph = page.rect.height or 1.0
    pw = page.rect.width or 1.0
    x0, y0, x1, y1 = bbox
    best: Optional[Tuple[float, bool, str]] = None
    d = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
    for block in d.get("blocks", []):
        if block.get("type", 0) != 0:
            continue
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            if not spans:
                continue
            lb = line["bbox"]
            cx = ((lb[0] + lb[2]) / 2) / pw
            cy = ((lb[1] + lb[3]) / 2) / ph
            if not (y0 <= cy <= y1 and x0 - 0.02 <= cx <= x1 + 0.02):
                continue
            text = "".join(s.get("text", "") for s in spans).strip()
            if not text:
                continue
            size = max(s.get("size", 0) for s in spans)
            if best is None or size > best[0]:
                best = (round(size, 1), any(_span_bold(s) for s in spans), text)
    return best


def _guided_anchors(
    doc: fitz.Document, examples: List[dict], warnings: List[str]
) -> List[_Anchor]:
    """
    Teach-by-example heading detection. Learns each marked example's typography
    (font size + bold) per level, then sweeps the whole book for lines matching a
    level's signature. Deterministic (no LLM) — used when auto-detection fails on
    one chapter and the user marks a few headings to bootstrap the whole book.
    """
    warnings.append("guided_detection_from_examples")
    running = collect_running_text_patterns(doc)

    # 1. Learn per-level signatures from the marked example regions.
    per_level: Dict[int, List[Tuple[float, bool]]] = {}
    for ex in examples:
        try:
            page = int(ex.get("page"))
            level = max(0, min(3, int(ex.get("level", 0))))
            bbox = [float(v) for v in (ex.get("bbox") or [])]
        except (TypeError, ValueError):
            continue
        if not (1 <= page <= doc.page_count) or len(bbox) != 4:
            continue
        info = _line_in_region(doc, page, bbox)
        if info:
            per_level.setdefault(level, []).append((info[0], info[1]))

    if not per_level:
        warnings.append("guided_no_valid_examples")
        return []

    level_sig: Dict[int, Tuple[float, bool]] = {}
    for level, infos in per_level.items():
        sizes = sorted(s for s, _ in infos)
        med = sizes[len(sizes) // 2]
        bold_required = sum(1 for _, b in infos if b) > len(infos) / 2
        level_sig[level] = (med, bold_required)
    min_sig_size = min(s for s, _ in level_sig.values())

    def match_level(size: float, is_bold: bool) -> Optional[int]:
        best_lvl, best_d = None, 1e9
        for level, (sig_size, sig_bold) in level_sig.items():
            tol = max(0.6, sig_size * 0.06)
            d = abs(size - sig_size)
            if d <= tol and (not sig_bold or is_bold) and d < best_d:
                best_lvl, best_d = level, d
        return best_lvl

    # 2. Sweep the book for matching heading lines.
    anchors: List[_Anchor] = []
    seen: set = set()
    for page_idx in range(doc.page_count):
        page = doc[page_idx]
        ph = page.rect.height or 1.0
        d = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        for block in d.get("blocks", []):
            if block.get("type", 0) != 0:
                continue
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                text = "".join(s.get("text", "") for s in spans).strip()
                if not text or len(text) > 110 or len(text.split()) > 14:
                    continue
                size = round(max(s.get("size", 0) for s in spans), 1)
                if size + 0.6 < min_sig_size:
                    continue
                y = line["bbox"][1] / ph
                if y < 0.05 or y > 0.93:
                    continue
                if re.sub(r"\d+", "#", text.lower().strip()) in running:
                    continue
                level = match_level(size, any(_span_bold(s) for s in spans))
                if level is None:
                    continue
                title = _clean_title(text)
                if not title or re.fullmatch(r"[\d.\sIVXLCivxlc]+", title):
                    continue  # bare section numbers ("1.1", "IV") aren't standalone headings
                key = (page_idx + 1, round(y, 2), _norm(title))
                if key in seen:
                    continue
                seen.add(key)
                anchors.append(_Anchor(
                    level=level, title=title, number=_extract_number(title),
                    page=page_idx + 1, confidence=0.5, source="guided",
                    y=y, resolved=True,
                ))

    if not anchors:
        warnings.append("guided_no_matches")
    return anchors


# ── Step 2: anchor precision ──────────────────────────────────────────────

def _resolve_anchor_positions(
    doc: fitz.Document, anchors: List[_Anchor], warnings: List[str]
) -> None:
    for a in anchors:
        if a.resolved:  # font-fallback anchors already have a position
            continue
        found = _find_heading_line(doc, a.title, a.page)
        if found is None:
            for dp in (1, -1, 2):
                p = a.page + dp
                if 1 <= p <= doc.page_count:
                    found = _find_heading_line(doc, a.title, p)
                    if found is not None:
                        a.page = p
                        break
        if found is not None:
            a.y, a.heading_bbox = found
            a.resolved = True
        else:
            a.y, a.heading_bbox, a.resolved = 0.0, None, False
            warnings.append(f"anchor_title_unresolved:{a.title[:48]}")


def _find_heading_line(
    doc: fitz.Document, title: str, page_num: int
) -> Optional[Tuple[float, List[float]]]:
    page = doc[page_num - 1]
    ph = page.rect.height or 1.0
    pw = page.rect.width or 1.0
    target = _norm(title)
    target_nonum = _strip_number(target)
    best_score = 0.0
    best: Optional[Tuple[float, List[float]]] = None

    d = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
    for block in d.get("blocks", []):
        if block.get("type", 0) != 0:
            continue
        for line in block.get("lines", []):
            text = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
            if not text:
                continue
            y_top = line["bbox"][1] / ph
            if y_top > 0.92:  # ignore footer band
                continue
            cand = _norm(text)
            score = max(
                fuzz.ratio(target, cand),
                fuzz.partial_ratio(target, cand),
                fuzz.ratio(target_nonum, _strip_number(cand)),
            )
            if score > best_score:
                best_score = score
                best = (
                    y_top,
                    [line["bbox"][0] / pw, line["bbox"][1] / ph,
                     line["bbox"][2] / pw, line["bbox"][3] / ph],
                )
    if best is not None and best_score >= _ANCHOR_MATCH_MIN:
        return best
    return None


# ── Step 3: tree assembly ─────────────────────────────────────────────────

def _assemble_tree(
    anchors: List[_Anchor], book_title: str, page_count: int
) -> Tuple[dict, List[Tuple[dict, _Anchor]]]:
    root = _new_node(level=-1, title=book_title, number="", node_type="book",
                     page=1, y=0.0, confidence=1.0, source="root")
    if not anchors:
        # No headings at all: one synthetic chapter over the whole book.
        synth = _Anchor(level=0, title=book_title or "Document", number="",
                        page=1, confidence=0.2, source="synthetic", y=0.0, resolved=True)
        anchors = [synth]

    stack = [root]
    flat: List[Tuple[dict, _Anchor]] = []
    for a in anchors:
        node = _new_node(level=a.level, title=a.title, number=a.number,
                         node_type=_node_type(a.level, a.title),
                         page=a.page, y=a.y, confidence=a.confidence, source=a.source)
        node["resolved"] = a.resolved
        while len(stack) > 1 and stack[-1]["level"] >= a.level:
            stack.pop()
        stack[-1]["children"].append(node)
        stack.append(node)
        flat.append((node, a))
    return root, flat


# ── Step 4: spans ─────────────────────────────────────────────────────────

def _assign_spans(
    flat: List[Tuple[dict, _Anchor]], page_count: int
) -> List[Tuple[int, float, int, float]]:
    """
    Returns, per node (document order), the *content window*
    ``(start_page, start_y, end_page, end_y)`` = [this anchor → next anchor).

    Also sets each node's *display span* (page_start..page_end) covering its
    whole subtree (this anchor → next sibling/shallower anchor) for UI scoping.
    """
    n = len(flat)
    windows: List[Tuple[int, float, int, float]] = []
    for i, (node, a) in enumerate(flat):
        # content window: next anchor of ANY level
        if i + 1 < n:
            nxt = flat[i + 1][1]
            win_end_page, win_end_y = nxt.page, nxt.y
        else:
            win_end_page, win_end_y = page_count, 1.0
        windows.append((a.page, a.y, win_end_page, win_end_y))

        # display span: next anchor at level <= this level
        disp_end_page, disp_end_y = page_count, 1.0
        for j in range(i + 1, n):
            if flat[j][1].level <= a.level:
                disp_end_page, disp_end_y = flat[j][1].page, flat[j][1].y
                break
        eff_end = disp_end_page if disp_end_y > 0.0 else max(a.page, disp_end_page - 1)
        node["page_start"] = a.page
        node["page_end"] = max(a.page, eff_end)
        node["y_start"] = round(a.y, 4)
    return windows


# ── Step 5: content extraction ────────────────────────────────────────────

def _extract_window(
    doc: fitz.Document,
    window: Tuple[int, float, int, float],
    body_size: float,
    running: set,
    hf_bands: Dict[int, Tuple[float, float]],
    skip_bbox: Optional[List[float]],
    page_count: int,
) -> List[dict]:
    start_page, start_y, end_page, end_y = window
    blocks: List[dict] = []

    for page_num in range(start_page, min(end_page, page_count) + 1):
        if page_num < 1:
            continue
        page = doc[page_num - 1]
        ph = page.rect.height or 1.0
        pw = page.rect.width or 1.0
        y_lo = start_y if page_num == start_page else 0.0
        y_hi = end_y if page_num == end_page else 1.0
        if y_hi <= y_lo:
            continue
        hdr_bottom, ftr_top = hf_bands.get(page_num, (0.0, 1.0))

        d = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        lines: List[dict] = []
        images: List[dict] = []
        for block in d.get("blocks", []):
            btype = block.get("type", 0)
            if btype == 1:  # image block
                bbox = block.get("bbox", (0, 0, 0, 0))
                y0n, y1n = bbox[1] / ph, bbox[3] / ph
                if y0n < y_lo or y0n >= y_hi:
                    continue
                images.append({
                    "bbox": [bbox[0] / pw, y0n, bbox[2] / pw, y1n],
                    "y_mid": (y0n + y1n) / 2,
                })
                continue
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                text = "".join(s.get("text", "") for s in spans)
                stripped = text.strip()
                if not stripped:
                    continue
                lb = line["bbox"]
                y_top, y_bot = lb[1] / ph, lb[3] / ph
                y_mid = (y_top + y_bot) / 2
                if y_top < y_lo or y_top >= y_hi:
                    continue
                if y_mid < hdr_bottom or y_mid > ftr_top:
                    continue
                if re.sub(r"\d+", "#", stripped.lower()) in running:
                    continue
                if skip_bbox is not None and page_num == start_page and \
                        _bbox_close(skip_bbox, [lb[0] / pw, y_top, lb[2] / pw, y_bot]):
                    continue
                lines.append({
                    "text": text,
                    "stripped": stripped,
                    "bbox": [lb[0] / pw, y_top, lb[2] / pw, y_bot],
                    "size": max(s.get("size", 0) for s in spans),
                    "mono": _is_mono(spans),
                    "y_top": y_top,
                    "y_bot": y_bot,
                })

        # Figure captions ("Figure 3.1: ...") anchor figure regions; pull them
        # out of the body stream so they aren't grouped as paragraphs.
        fig_caps = [ln for ln in lines if _line_role(ln) == "figure_caption"]
        body_lines = [ln for ln in lines if _line_role(ln) != "figure_caption"]

        blocks.extend(_group_lines(body_lines, body_size, page_num))
        blocks.extend(_emit_figures(
            page, images, fig_caps, body_lines, page_num, pw, ph, y_lo, y_hi,
        ))

    # assign sequential order + default anki flags
    for order, blk in enumerate(blocks):
        blk["order"] = order
    return blocks


def _group_lines(lines: List[dict], body_size: float, page_num: int) -> List[dict]:
    """Group consecutive text lines into semantic content blocks."""
    if not lines:
        return []
    lines.sort(key=lambda ln: (round(ln["y_top"], 3), ln["bbox"][0]))
    # Normalized vertical gap above which two lines belong to different blocks.
    gap_break_norm = (body_size * _PARA_GAP_RATIO) / _PAGE_H_POINTS

    out: List[dict] = []
    cur: List[dict] = []
    cur_role: Optional[str] = None

    def flush():
        if not cur:
            return
        role = cur_role or "paragraph"
        if role == "code":
            text = "\n".join(ln["text"].rstrip("\n") for ln in cur)
        else:
            text = _dehyphenate(" ".join(ln["stripped"] for ln in cur))
        bbox = _union_bbox([ln["bbox"] for ln in cur])
        out.append(_content_block(role, text, page_num, bbox))

    for ln in lines:
        role = _line_role(ln)
        if not cur:
            cur, cur_role = [ln], role
            continue
        prev = cur[-1]
        norm_gap = ln["y_top"] - prev["y_bot"]
        # Role transitions always break; a large vertical gap breaks paragraphs.
        if role != cur_role or norm_gap > gap_break_norm:
            flush()
            cur, cur_role = [ln], role
        else:
            cur.append(ln)
    flush()
    return out


def _emit_figures(
    page: fitz.Page,
    images: List[dict],
    fig_caps: List[dict],
    body_lines: List[dict],
    page_num: int,
    pw: float,
    ph: float,
    y_lo: float,
    y_hi: float,
) -> List[dict]:
    """
    Build figure content blocks from two signals:
      1. Embedded raster image blocks (associated with their nearest caption).
      2. Caption-anchored vector regions — the dominant case in textbooks,
         where figures are vector drawings with a "Figure X.Y" caption beneath.
         We take the band between the caption and the previous body line and
         tighten it to the actual vector-drawing bbox via page.get_drawings().
    """
    out: List[dict] = []
    consumed_caps: set = set()

    # 1. Raster images.
    for img in images:
        x0, y0, x1, y1 = img["bbox"]
        if (x1 - x0) < _MIN_FIGURE_WIDTH or (y1 - y0) < _MIN_FIGURE_HEIGHT:
            continue
        cap = _nearest_caption(img["bbox"], fig_caps)
        out.append(_figure_block(page_num, img["bbox"], cap))
        if cap is not None:
            consumed_caps.add(id(cap))

    # 2. Caption-anchored vector regions.
    drawings = None
    for cap in fig_caps:
        if id(cap) in consumed_caps:
            continue
        cap_top = cap["y_top"]
        # nearest body line bottom above the caption bounds the region top
        above = [ln["y_bot"] for ln in body_lines if ln["y_bot"] <= cap_top]
        region_top = max(above) if above else max(y_lo, cap_top - 0.30)
        region_top = max(region_top, y_lo)
        if cap_top - region_top < _MIN_FIGURE_HEIGHT:
            region_top = max(y_lo, cap_top - 0.20)

        bbox = [0.08, region_top, 0.92, cap_top]
        if drawings is None:
            drawings = _safe_drawings(page)
        rects = _drawings_in_band(drawings, region_top, cap_top, pw, ph)
        if rects:
            bbox = [
                max(0.0, min(r[0] for r in rects)),
                max(y_lo, min(r[1] for r in rects)),
                min(1.0, max(r[2] for r in rects)),
                min(cap_top, max(r[3] for r in rects)),
            ]
        if (bbox[2] - bbox[0]) < _MIN_FIGURE_WIDTH or (bbox[3] - bbox[1]) < _MIN_FIGURE_HEIGHT:
            continue
        out.append(_figure_block(page_num, bbox, cap))
    return out


def _figure_block(page_num: int, bbox: List[float], cap: Optional[dict]) -> dict:
    caption = cap["stripped"] if cap else None
    number = None
    if caption:
        m = _CAPTION_RE.match(caption)
        number = m.group(2) if m else None
    blk = _content_block("figure", caption or "", page_num, bbox)
    blk["figure_type"] = "figure"
    blk["caption"] = caption
    blk["caption_number"] = number
    return blk


def _nearest_caption(img_bbox: List[float], fig_caps: List[dict]) -> Optional[dict]:
    x0, y0, x1, y1 = img_bbox
    best: Optional[dict] = None
    best_dist = _MAX_CAPTION_DISTANCE
    for ln in fig_caps:
        if ln["y_top"] >= y1:
            dist = ln["y_top"] - y1
        elif ln["y_bot"] <= y0:
            dist = y0 - ln["y_bot"]
        else:
            dist = 0.0
        if dist <= best_dist:
            best_dist = dist
            best = ln
    return best


def _safe_drawings(page: fitz.Page) -> list:
    try:
        return page.get_drawings()
    except Exception:
        return []


def _drawings_in_band(
    drawings: list, top: float, bottom: float, pw: float, ph: float
) -> List[List[float]]:
    """Normalized bboxes of vector drawings whose vertical extent overlaps the band."""
    rects: List[List[float]] = []
    for d in drawings:
        rect = d.get("rect")
        if rect is None:
            continue
        y0n, y1n = rect.y0 / ph, rect.y1 / ph
        if y1n < top - 0.02 or y0n > bottom + 0.01:
            continue
        w = (rect.x1 - rect.x0) / pw
        h = (rect.y1 - rect.y0) / ph
        # skip hairline rules and full-page borders
        if h < 0.004 or (w > 0.95 and h < 0.01):
            continue
        rects.append([rect.x0 / pw, y0n, rect.x1 / pw, y1n])
    return rects


# ── Step 6: front/back matter ─────────────────────────────────────────────

def _classify_matter(node: dict, inherited: str) -> None:
    matter = inherited
    if node["level"] >= 0:
        title = node["title"]
        if _FRONT_MATTER_RE.search(title):
            matter = "front"
        elif _BACK_MATTER_RE.search(title):
            matter = "back"
    node["matter"] = matter
    node["excluded"] = matter in ("front", "back")
    for child in node["children"]:
        _classify_matter(child, matter)


# ── Helpers ───────────────────────────────────────────────────────────────

def _new_node(level, title, number, node_type, page, y, confidence, source) -> dict:
    return {
        "node_id": uuid.uuid4().hex[:12],
        "type": node_type,
        "level": level,
        "title": title,
        "number": number,
        "page_start": page,
        "page_end": page,
        "y_start": round(y, 4),
        "confidence": round(float(confidence), 3),
        "source": source,
        "excluded": False,
        "matter": "body",
        "content_blocks": [],
        "children": [],
    }


def _content_block(role: str, text: str, page_num: int, bbox: List[float]) -> dict:
    return {
        "block_id": uuid.uuid4().hex[:12],
        "role": role,
        "text": text[:4000],
        "page_index": page_num,
        "bbox": [round(v, 4) for v in bbox],
        "testable": role in ("paragraph", "definition", "theorem", "example"),
        "suggested_prompt": None,
        "order": 0,
    }


def _node_type(level: int, title: str) -> str:
    if _PART_RE.match(title or ""):
        return "part"
    return _TYPE_BY_LEVEL.get(level, "subsection")


def _line_role(ln: dict) -> str:
    s = ln["stripped"]
    if ln["mono"]:
        return "code"
    if _CAPTION_RE.match(s):
        return "table_caption" if re.match(r"^\s*tab", s, re.IGNORECASE) else "figure_caption"
    if _DEFN_RE.match(s):
        return "definition"
    if _LIST_RE.match(s):
        return "list_item"
    return "paragraph"


def _is_mono(spans: list) -> bool:
    fonts = [(s.get("font", "") or "").lower() for s in spans]
    if not fonts:
        return False
    mono = sum(1 for f in fonts if any(h in f for h in _MONO_HINTS))
    return mono >= max(1, len(fonts) // 2)


def _dehyphenate(text: str) -> str:
    text = re.sub(r"(\w)-\s+(\w)", r"\1\2", text)
    return re.sub(r"\s+", " ", text).strip()


def _union_bbox(bboxes: List[List[float]]) -> List[float]:
    x0 = min(b[0] for b in bboxes)
    y0 = min(b[1] for b in bboxes)
    x1 = max(b[2] for b in bboxes)
    y1 = max(b[3] for b in bboxes)
    return [x0, y0, x1, y1]


def _bbox_close(a: List[float], b: List[float], tol: float = 0.012) -> bool:
    return all(abs(a[i] - b[i]) <= tol for i in range(4))


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _strip_number(text: str) -> str:
    return re.sub(
        r"^\s*(chapter|part|section|unit|appendix)?\s*"
        r"((?:\d+\.)*\d+|[ivxlc]+|[a-z])\s*[.:\-—]?\s*",
        "", text, flags=re.IGNORECASE,
    ).strip()


def _extract_number(title: str) -> str:
    m = re.match(r"^\s*(?:chapter|part|section|unit)?\s*((?:\d+\.)*\d+)", title, re.IGNORECASE)
    return m.group(1) if m else ""


def _clean_title(text: str) -> str:
    title = re.sub(r"\s+", " ", (text or "")).strip()
    title = re.sub(r"[.\s]+$", "", title)
    return title[:300]


def _has_selectable_text(doc: fitz.Document) -> bool:
    sample = min(doc.page_count, 10)
    if sample == 0:
        return False
    total = 0
    for i in range(sample):
        total += len(doc[i].get_text().strip())
    return (total / sample) >= _TEXT_GUARD_MIN_CHARS


def summarize_tree(tree: dict) -> Dict[str, int]:
    """Recompute (node/block/figure) counts for an (edited) KnowledgeTree dict."""
    root = tree.get("root")
    if not root:
        return {"node_count": 0, "block_count": 0, "figure_count": 0}
    blocks, figures = _count_blocks(root)
    return {
        "node_count": max(0, _count_nodes(root) - 1),
        "block_count": blocks,
        "figure_count": figures,
    }


def _count_nodes(node: dict) -> int:
    return 1 + sum(_count_nodes(c) for c in node.get("children", []))


def _count_blocks(node: dict) -> Tuple[int, int]:
    blocks = len(node.get("content_blocks", []))
    figures = sum(1 for b in node.get("content_blocks", []) if b.get("role") == "figure")
    for c in node.get("children", []):
        b, f = _count_blocks(c)
        blocks += b
        figures += f
    return blocks, figures


def _empty_tree(book_title, parser_version, page_count, status, error) -> dict:
    root = _new_node(level=-1, title=book_title, number="", node_type="book",
                     page=1, y=0.0, confidence=0.0, source="root")
    root["matter"] = "body"
    return {
        "book_id": None,
        "title": book_title,
        "parser_version": parser_version,
        "total_pages": page_count,
        "status": status,
        "error": error,
        "detection_method": None,
        "detection_confidence": None,
        "node_count": 0,
        "block_count": 0,
        "figure_count": 0,
        "warnings": [],
        "root": root,
    }
