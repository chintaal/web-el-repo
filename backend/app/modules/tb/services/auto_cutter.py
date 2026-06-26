"""
Auto Cutter Engine
==================
Semantic textbook segmentation engine that produces ready-made Anki card
pairs:  heading → front (question),  content → back (answer).

Pipeline per heading anchor:
  1. Locate the heading line on the page (font-size / bold detection)
     → create a FRONT cut covering just the heading text
  2. Segment the content below until the next heading using whitespace
     valley detection  → create one or more BACK cuts
  3. Detect page headers, footers, and page-number strips
     → mark as EXCLUDE
  4. Score each back cut for flashcard suitability

The result is a flat list of ProposedCut objects already tagged with
section_type (front / back / exclude) and section_order so the existing
Anki export pipeline can consume them directly.
"""

import re
import logging
from pathlib import Path
from collections import Counter
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Dict, TYPE_CHECKING

import fitz
import numpy as np

if TYPE_CHECKING:
    from app.modules.tb.services.layout_learner import DetectedHeading

from app.modules.tb.services.auto_cutter_page import (
    detect_body_font_size,
    collect_running_text_patterns,
    detect_header_footer_bands,
)
from app.modules.tb.services.auto_cutter_scoring import (
    auto_classify_section,
    classify_content,
    find_keywords,
    score_suitability,
)

logger = logging.getLogger(__name__)

# ── Question detection patterns ──────────────────────────────────────
# Strip leading numbered/labeled prefixes before checking content
_NUMBERED_PREFIX_RE = re.compile(r'^\s*[\(\[]?(\d{1,3}|[a-zA-Z])\s*[\.\)\]]\s+')
_LABELED_PREFIX_RE = re.compile(
    r'^\s*(Q\.?\s*\d+|Exercise\s*\d+|Problem\s*\d+|Question\s*\d+)\s*[.:\-\u2014]\s*',
    re.IGNORECASE,
)
# Directive verbs common in textbook exercises (often without a trailing ?)
_DIRECTIVE_RE = re.compile(
    r'^(define|explain|describe|compare|analyze|analyse|list|state|derive|'
    r'calculate|compute|prove|show|discuss|evaluate|identify|differentiate|'
    r'outline|illustrate|give|find|determine|obtain|write|draw|trace|'
    r'examine|justify|interpret|formulate|design|construct|summarize|'
    r'summarise|mention|name|enumerate|express)\b',
    re.IGNORECASE,
)


@dataclass
class HeadingAnchor:
    chapter_id: Optional[int]
    page_number: int          # 1-indexed
    y_position: float         # normalised 0-1 on the page
    title: str
    level: int                # 0=chapter, 1=section, 2=subsection, 3=topic
    heading_path: str = ""    # e.g. "Ch3 > 3.2 Scheduling"
    confidence: Optional[float] = None
    font_score: Optional[float] = None
    spacing_score: Optional[float] = None
    numbering_score: Optional[float] = None
    book_consistency_score: Optional[float] = None
    detection_source: str = ""


@dataclass
class ProposedCut:
    temp_id: str
    page_number: int
    x: float
    y: float
    width: float
    height: float
    absolute_y: float
    absolute_height: float
    section_type: str          # "front", "back", "exclude"
    section_order: int
    content_type: str          # definition, theorem, example, paragraph, heading, etc.
    suitability_score: float   # 0-1
    suitability_label: str     # recommended, too_large, split_further, excluded
    heading_path: str          # hierarchical path for deck tagging
    card_index: int = -1       # which card this belongs to (front and its backs share an index)
    keywords: List[str] = field(default_factory=list)
    text_preview: str = ""
    semantic_type: str = ""            # from semantic classifier: definition, theorem, proof, ...
    semantic_confidence: float = 0.0   # 0-1 classifier confidence
    mixed_content: bool = False        # True if multiple semantic types detected
    front_text: str = ""               # generated card front (question)
    back_text: str = ""                # generated card back (answer)
    heading_confidence: Optional[float] = None
    heading_font_score: Optional[float] = None
    heading_spacing_score: Optional[float] = None
    heading_numbering_score: Optional[float] = None
    heading_book_consistency_score: Optional[float] = None
    heading_detection_source: str = ""


@dataclass
class HeadingCandidate:
    page_number: int
    y_position: float
    y_end: float
    text: str
    avg_size: float
    is_bold: bool
    gap_pts: float
    style_key: Tuple[float, bool, str, float]
    font_score: float = 0.0
    spacing_score: float = 0.0
    numbering_score: float = 0.0
    book_consistency_score: float = 0.0
    confidence: float = 0.0
    level: int = 2
    detection_source: str = "heuristic"
    internal_label: bool = False
    near_top: bool = False
    extraction_confidence: float = 1.0


class AutoCutter:
    """
    Produces Ankify-ready front/back card pairs from heading anchors.
    Optionally uses a trained LayoutLearner model to auto-detect headings.
    """

    MIN_CUT_HEIGHT_NORM = 0.02
    MAX_CUT_HEIGHT_NORM = 0.85
    VALLEY_GAP_RATIO = 1.8

    # Heading number pattern: requires dot-separated, e.g. "9.1", "3.2.1"
    # Single numbers like "1." are list items, not section headings.
    _HEADING_NUM_RE = re.compile(r'^\d+\.\d+')
    # Bare section number with no title text: "3.1.1" or "3.1.1."
    _BARE_NUM_RE = re.compile(r'^\d+\.\d+(\.\d+)*\.?\s*$')
    _SECTION_NUM_TITLE_RE = re.compile(r'^\d+\.\d+(\.\d+)*\.?\s+\S')
    _CHAPTER_LABEL_RE = re.compile(r'^(chapter|part)\s+[ivx\d]+\b', re.IGNORECASE)
    _CHAPTER_NUM_TITLE_RE = re.compile(r'^\d+\s+[A-Z][A-Za-z]')
    # Figure / table captions → never headings
    _CAPTION_RE = re.compile(r'^(figure|fig\.|table|exhibit)\s+\d', re.IGNORECASE)
    # Internal semantic labels are valid cuts but not headings by default.
    _INTERNAL_LABEL_RE = re.compile(
        r'^(definition|example|theorem|proof|remark|exercise|problem|'
        r'lemma|corollary|proposition|note|solution)\b',
        re.IGNORECASE,
    )
    # Bullet / list-item openers
    _BULLET_CHARS = set('•–—-∗*◦▪▸►')
    HEADING_THRESHOLD = 0.85
    HEADING_CANDIDATE_THRESHOLD = 0.65

    def __init__(self):
        self._body_size_cache: Dict[str, float] = {}

    # ──────────────────────────────────────────
    # Robust zero-config section detection
    # ──────────────────────────────────────────

    def auto_detect_sections(self, pdf_path: Path) -> List[HeadingAnchor]:
        """
        Detect section headings using font metrics and whitespace gaps only.
        No ML, no calibration, no user input needed.

        Phase 1 uses the existing tiered heuristics.
        Phase 2 does a style-support refinement: it finds the dominant
        heading styles (font size / bold / numbering) and promotes any
        remaining lines that share those styles but were just below
        the original thresholds.
        """
        candidates: List[HeadingCandidate] = []

        with fitz.open(pdf_path) as doc:
            body_size = detect_body_font_size(doc)
            if body_size <= 0:
                body_size = 10.0

            running = collect_running_text_patterns(doc)

            for page_idx in range(doc.page_count):
                page = doc[page_idx]
                page_num = page_idx + 1
                page_h = page.rect.height
                if page_h <= 0:
                    continue

                blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
                prev_bottom = 0.0

                for block in blocks.get("blocks", []):
                    if block.get("type", 0) == 1:   # image block
                        continue
                    for line in block.get("lines", []):
                        spans = line.get("spans", [])
                        if not spans:
                            continue

                        text = "".join(s.get("text", "") for s in spans).strip()
                        if not text:
                            prev_bottom = line["bbox"][3]
                            continue

                        bbox = line["bbox"]
                        y_top, y_bottom = bbox[1], bbox[3]
                        y_norm = y_top / page_h

                        # Skip header / footer zones (slightly relaxed top bound so
                        # chapter-start headings just below the running header are
                        # still considered).
                        if y_norm < 0.04 or y_norm > 0.94:
                            prev_bottom = y_bottom
                            continue

                        # Skip running headers / footers
                        # Only filter body-sized text — actual section headings
                        # use a larger font and must not be suppressed even when
                        # their text matches a running header pattern.
                        text_spans = [s for s in spans if s.get("text", "").strip()]
                        if not text_spans:
                            prev_bottom = y_bottom
                            continue
                        sizes = [s.get("size", 0) for s in text_spans]
                        avg_size = sum(sizes) / len(sizes) if sizes else 0

                        if avg_size < body_size * 1.10:
                            text_key = re.sub(r'\d+', '#', text.lower().strip())
                            if text_key in running:
                                prev_bottom = y_bottom
                                continue

                        # Headings are short
                        if len(text) > 150 or len(text) < 2:
                            prev_bottom = y_bottom
                            continue

                        # Skip figure / table captions
                        if self._CAPTION_RE.match(text):
                            prev_bottom = y_bottom
                            continue

                        # Skip bullet / list items
                        if text[0] in self._BULLET_CHARS:
                            prev_bottom = y_bottom
                            continue

                        # Skip non-word tokens (ellipsis, symbols, digit-only)
                        stripped_alnum = text.strip('.… ')
                        if not stripped_alnum or stripped_alnum.isdigit():
                            prev_bottom = y_bottom
                            continue

                        # --- Remaining font metrics ---
                        is_bold = any(s.get("flags", 0) & (1 << 4) for s in text_spans)

                        # Skip lines with font smaller than body text
                        if avg_size < body_size * 0.90:
                            prev_bottom = y_bottom
                            continue

                        # Whitespace gap above this line
                        gap_pts = (y_top - prev_bottom) if prev_bottom > 0 else body_size * 2
                        is_all_caps = text.upper() == text and text.lower() != text
                        # Detect box/sidebar titles: ≥3 all-caps words
                        words = text.split()
                        has_heavy_caps = sum(
                            1 for w in words if len(w) >= 2 and w.isupper()
                        ) >= 3

                        candidates.append(self._make_heading_candidate(
                            page_number=page_num,
                            y_position=y_norm,
                            y_end=y_bottom / page_h,
                            x_left=bbox[0] / page.rect.width if page.rect.width > 0 else 0.0,
                            text=text,
                            avg_size=avg_size,
                            is_bold=is_bold,
                            gap_pts=gap_pts,
                            body_size=body_size,
                            is_all_caps=is_all_caps,
                            has_heavy_caps=has_heavy_caps,
                            near_top=0.035 <= y_norm <= 0.12,
                            detection_source="heuristic",
                        ))

                        prev_bottom = y_bottom

        headings = self._finalise_heading_candidates(candidates, body_size)

        logger.info(
            "Auto-detected %d section headings in '%s' (body_size=%.1f)",
            len(headings), pdf_path.name, body_size,
        )
        return headings

    # ──────────────────────────────────────────
    # Hybrid extraction-powered section detection
    # ──────────────────────────────────────────

    def auto_detect_sections_hybrid(self, pdf_path: Path) -> List[HeadingAnchor]:
        """
        Detect section headings using the hybrid page extractor.

        Uses the HybridPageExtractor to get structured TextBlocks with full
        font metadata (works for both native-text and scanned pages), then
        applies the same tiered heading heuristics on the unified blocks.

        Advantages over the base auto_detect_sections:
        - Automatically handles scanned/OCR pages
        - Consistent TextBlock representation regardless of source
        - Per-block extraction confidence available for downstream use
        """
        from app.modules.tb.services.page_extractor import (
            HybridPageExtractor,
            ExtractionMethod,
        )

        extractor = HybridPageExtractor()
        doc_result = extractor.extract_document(pdf_path)

        body_size = doc_result.body_font_size
        if body_size <= 0:
            body_size = 10.0

        # Collect running text patterns from header/footer zones
        running_keys: set = set()
        zone_texts: Counter = Counter()
        for page_result in doc_result.pages.values():
            for block in page_result.blocks:
                if block.y < 0.10 or block.y > 0.90:
                    key = re.sub(r'\d+', '#', block.text.lower().strip())
                    zone_texts[key] += 1
        sample_count = len(doc_result.pages)
        threshold = max(3, int(sample_count * 0.20))
        running_keys = {k for k, c in zone_texts.items() if c >= threshold}

        candidates: List[HeadingCandidate] = []

        for page_num in sorted(doc_result.pages.keys()):
            page_result = doc_result.pages[page_num]
            prev_bottom_norm = 0.0

            for block in page_result.blocks:
                text = block.text.strip()
                if not text:
                    prev_bottom_norm = block.y + block.height
                    continue

                y_norm = block.y

                # Skip header / footer zones
                if y_norm < 0.04 or y_norm > 0.94:
                    prev_bottom_norm = block.y + block.height
                    continue

                # Skip running headers (only for body-sized text)
                avg_size = block.font_size
                if avg_size < body_size * 1.10:
                    text_key = re.sub(r'\d+', '#', text.lower().strip())
                    if text_key in running_keys:
                        prev_bottom_norm = block.y + block.height
                        continue

                # Length filters
                if len(text) > 150 or len(text) < 2:
                    prev_bottom_norm = block.y + block.height
                    continue

                # Skip figure/table captions
                if self._CAPTION_RE.match(text):
                    prev_bottom_norm = block.y + block.height
                    continue

                # Skip bullets
                if text[0] in self._BULLET_CHARS:
                    prev_bottom_norm = block.y + block.height
                    continue

                # Skip non-word tokens
                stripped_alnum = text.strip('.… ')
                if not stripped_alnum or stripped_alnum.isdigit():
                    prev_bottom_norm = block.y + block.height
                    continue

                is_bold = block.is_bold

                # Skip lines with font smaller than body text
                if avg_size < body_size * 0.90:
                    prev_bottom_norm = block.y + block.height
                    continue

                # Whitespace gap above this line
                gap_norm = (y_norm - prev_bottom_norm) if prev_bottom_norm > 0 else 0.05
                gap_pts = gap_norm * page_result.page_height

                is_all_caps = text.upper() == text and text.lower() != text
                words = text.split()
                has_heavy_caps = sum(
                    1 for w in words if len(w) >= 2 and w.isupper()
                ) >= 3

                candidate = self._make_heading_candidate(
                    page_number=page_num,
                    y_position=y_norm,
                    y_end=min(1.0, block.y + block.height),
                    x_left=getattr(block, "x", 0.0),
                    text=text,
                    avg_size=avg_size,
                    is_bold=is_bold,
                    gap_pts=gap_pts,
                    body_size=body_size,
                    is_all_caps=is_all_caps,
                    has_heavy_caps=has_heavy_caps,
                    near_top=0.035 <= y_norm <= 0.12,
                    detection_source="hybrid",
                    extraction_confidence=block.confidence if block.method != ExtractionMethod.NATIVE else 1.0,
                )
                candidates.append(candidate)

                prev_bottom_norm = block.y + block.height

        headings = self._finalise_heading_candidates(candidates, body_size)

        logger.info(
            "Hybrid-detected %d section headings in '%s' (body=%.1f, native=%d, ocr=%d)",
            len(headings), pdf_path.name, body_size,
            doc_result.native_pages, doc_result.ocr_pages,
        )
        return headings

    # ──────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────

    def detect_questions(
        self,
        pdf_path: Path,
        start_page: int = 1,
        end_page: Optional[int] = None,
    ) -> List[HeadingAnchor]:
        """
        Scan the PDF for question lines and return them as HeadingAnchor objects.
        Each detected question becomes a card front; the content between consecutive
        questions becomes the card back.

        Detection heuristics (any one triggers a question):
        - Line contains "?"
        - Line starts with a directive verb (explain / define / describe / …)
        - Line matches a labeled exercise format (Q1:, Exercise 3:, Problem 2.)
        """
        questions: List[HeadingAnchor] = []

        with fitz.open(pdf_path) as doc:
            total = doc.page_count
            ep = min(end_page or total, total)
            body_size = detect_body_font_size(doc)
            if body_size <= 0:
                body_size = 10.0
            running = collect_running_text_patterns(doc)

            for page_idx in range(start_page - 1, ep):
                page = doc[page_idx]
                page_num = page_idx + 1
                page_h = page.rect.height
                if page_h <= 0:
                    continue

                blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)

                for block in blocks.get("blocks", []):
                    if block.get("type", 0) == 1:  # image block
                        continue

                    for line in block.get("lines", []):
                        spans = line.get("spans", [])
                        if not spans:
                            continue

                        bbox = line["bbox"]
                        y_norm = bbox[1] / page_h

                        # Skip header/footer zones
                        if y_norm < 0.06 or y_norm > 0.92:
                            continue

                        line_text = "".join(s.get("text", "") for s in spans).strip()
                        if not line_text:
                            continue

                        # Skip running headers/footers and tiny body fragments
                        text_key = re.sub(r'\d+', '#', line_text.lower().strip())
                        if text_key in running:
                            continue

                        sizes = [s.get("size", 0) for s in spans if s.get("text", "").strip()]
                        avg_size = sum(sizes) / len(sizes) if sizes else 0
                        if avg_size > 0 and avg_size < body_size * 0.88:
                            continue

                        if self._CAPTION_RE.match(line_text):
                            continue

                        if self._is_question(line_text):
                            # Skip duplicates very close together on the same page
                            if (questions
                                    and questions[-1].page_number == page_num
                                    and abs(questions[-1].y_position - y_norm) < 0.03):
                                continue
                            questions.append(HeadingAnchor(
                                chapter_id=None,
                                page_number=page_num,
                                y_position=y_norm,
                                title=line_text[:300],
                                level=2,
                                heading_path=line_text[:300],
                            ))
                        elif (questions
                              and questions[-1].page_number == page_num
                              and 0.0 < (y_norm - questions[-1].y_position) < 0.045
                              and len(line_text) < 180
                              and line_text[0].isalnum()
                              and not self._is_question_label_only(line_text)):
                            # Merge wrapped question line with previous detected question.
                            q = questions[-1]
                            q.title = (q.title.rstrip(" :;") + " " + line_text).strip()[:300]
                            q.heading_path = q.title

        logger.info(
            "Question detection: found %d questions in '%s'",
            len(questions), pdf_path.name,
        )
        return questions

    @staticmethod
    def _is_question(text: str) -> bool:
        """Return True if this text line looks like a question or exercise prompt."""
        stripped = text.strip()
        if len(stripped) < 10:
            return False

        # Any question mark in the line → it's a question
        if '?' in stripped:
            return True

        # Strip leading numbered/labeled prefix before checking opener word
        clean = _LABELED_PREFIX_RE.sub("", _NUMBERED_PREFIX_RE.sub("", stripped, count=1), count=1).strip()
        if not clean:
            return False

        # Labeled exercise marker alone is sufficient (Q1:, Exercise 3:, Problem 2.)
        if _LABELED_PREFIX_RE.match(stripped):
            return True

        # Directive verb at start of (possibly de-prefixed) text
        if _DIRECTIVE_RE.match(clean):
            return True

        return False

    @staticmethod
    def _is_question_label_only(text: str) -> bool:
        """True for bare labels like 'Question 3' / 'Q.2' without prompt text."""
        t = text.strip()
        if re.match(r'^(q\.?\s*\d+|question\s*\d+|exercise\s*\d+|problem\s*\d+)\.?$', t, re.IGNORECASE):
            return True
        return False

    def generate_cuts(
        self,
        pdf_path: Path,
        anchors: List[HeadingAnchor],
        page_heights_px: Optional[List[float]] = None,
        protect_figures: bool = True,
        protect_tables: bool = True,
        detected_headings: Optional[List["DetectedHeading"]] = None,
        layout_blocks: Optional[Dict[int, list]] = None,
        use_two_stage_cuts: bool = False,
    ) -> List[ProposedCut]:
        """
        Generate front/back card pairs.

        If ``detected_headings`` is provided (from LayoutLearner), they are
        merged with ``anchors``: user anchors always take precedence, and
        detected headings fill pages the user did not explicitly select.

        If ``layout_blocks`` is provided (semantic LayoutBlocks keyed by
        page number), content segmentation respects paragraph boundaries
        and never cuts inside a paragraph.

        If ``use_two_stage_cuts`` is True, content within each heading span
        is segmented using the two-stage boundary engine (Stage A: structural
        proposals via labeled blocks + valleys; Stage B: semantic correction
        to prevent cutting inside examples, proofs, or lists).
        """
        if detected_headings:
            anchors = self._merge_detected_with_anchors(anchors, detected_headings)

        if not anchors:
            return []

        sorted_anchors = sorted(anchors, key=lambda a: (a.page_number, a.y_position))
        all_cuts: List[ProposedCut] = []
        global_order = 0
        card_index = 0

        with fitz.open(pdf_path) as doc:
            body_size = detect_body_font_size(doc)
            if body_size <= 0:
                body_size = 10.0

            total_pages = doc.page_count

            if page_heights_px is None:
                page_heights_px = [doc[pi].rect.height for pi in range(total_pages)]

            header_footer = detect_header_footer_bands(doc, body_size)

            for i, anchor in enumerate(sorted_anchors):
                if i + 1 < len(sorted_anchors):
                    next_anchor = sorted_anchors[i + 1]
                    end_page = next_anchor.page_number
                    end_y = next_anchor.y_position
                else:
                    end_page = total_pages
                    end_y = 1.0

                heading_cut, content_cuts = self._build_card_pair(
                    doc,
                    anchor=anchor,
                    end_page=end_page,
                    end_y=end_y,
                    body_size=body_size,
                    page_heights_px=page_heights_px,
                    protect_figures=protect_figures,
                    protect_tables=protect_tables,
                    card_index=card_index,
                    order_start=global_order,
                    cut_id_prefix=f"s{i}",
                    header_footer=header_footer,
                    layout_blocks=layout_blocks,
                    use_two_stage_cuts=use_two_stage_cuts,
                )

                if heading_cut:
                    all_cuts.append(heading_cut)
                    global_order += 1

                for cc in content_cuts:
                    all_cuts.append(cc)
                    global_order += 1

                card_index += 1

        return all_cuts

    # ──────────────────────────────────────────
    # Merge detected headings with user anchors
    # ──────────────────────────────────────────

    @staticmethod
    def _merge_detected_with_anchors(
        anchors: List[HeadingAnchor],
        detected: List["DetectedHeading"],
    ) -> List[HeadingAnchor]:
        """
        Combine user-provided anchors with ML-detected headings.
        User anchors always win; detected headings are added only where
        no user anchor is close on the same page.
        """

        existing = {(a.page_number, round(a.y_position, 2)) for a in anchors}

        merged = list(anchors)
        for dh in detected:
            key = (dh.page_number, round(dh.y_start, 2))
            too_close = any(
                a.page_number == dh.page_number and abs(a.y_position - dh.y_start) < 0.05
                for a in anchors
            )
            if key not in existing and not too_close:
                merged.append(HeadingAnchor(
                    chapter_id=None,
                    page_number=dh.page_number,
                    y_position=dh.y_start,
                title=dh.text,
                level=dh.level,
                heading_path=dh.text,
                confidence=dh.score,
                detection_source="layout_learner",
            ))

        return merged

    # ──────────────────────────────────────────
    # Card pair builder
    # ──────────────────────────────────────────

    def _build_card_pair(
        self,
        doc: fitz.Document,
        anchor: HeadingAnchor,
        end_page: int,
        end_y: float,
        body_size: float,
        page_heights_px: List[float],
        protect_figures: bool,
        protect_tables: bool,
        card_index: int,
        order_start: int,
        cut_id_prefix: str,
        header_footer: Dict[int, Tuple[float, float]],
        layout_blocks: Optional[Dict[int, list]] = None,
        use_two_stage_cuts: bool = False,
    ) -> Tuple[Optional[ProposedCut], List[ProposedCut]]:
        """
        For one heading anchor, produce:
          - 1 FRONT cut (the heading line)
          - 1+ BACK cuts (the content below, split at valleys)
        Content inside header/footer bands is auto-excluded.
        """

        heading_path = anchor.heading_path or anchor.title
        start_page = anchor.page_number
        start_y = anchor.y_position

        # Use layout block y_end for heading bottom if available
        heading_bottom = None
        if layout_blocks:
            page_blocks = layout_blocks.get(start_page, [])
            for blk in page_blocks:
                if hasattr(blk, 'block_type') and blk.block_type in ("heading", "subheading"):
                    if abs(blk.y_start - start_y) < 0.03:
                        heading_bottom = blk.y_end + 0.005
                        break

        if heading_bottom is None:
            heading_bottom = self._find_heading_bottom(
                doc, start_page, start_y, body_size
            )

        front_height = heading_bottom - start_y
        if front_height < 0.005:
            front_height = 0.04

        abs_y_front = self._to_absolute_y(start_page, start_y, page_heights_px)
        abs_h_front = front_height * page_heights_px[start_page - 1] if start_page - 1 < len(page_heights_px) else 0

        front_cut = ProposedCut(
            temp_id=f"{cut_id_prefix}_front",
            page_number=start_page,
            x=0.0,
            y=start_y,
            width=1.0,
            height=front_height,
            absolute_y=abs_y_front,
            absolute_height=abs_h_front,
            section_type="front",
            section_order=order_start,
            content_type="heading",
            suitability_score=0.9,
            suitability_label="recommended",
            heading_path=heading_path,
            card_index=card_index,
            keywords=[],
            text_preview=anchor.title,
            heading_confidence=anchor.confidence,
            heading_font_score=anchor.font_score,
            heading_spacing_score=anchor.spacing_score,
            heading_numbering_score=anchor.numbering_score,
            heading_book_consistency_score=anchor.book_consistency_score,
            heading_detection_source=anchor.detection_source,
        )

        content_start_y = heading_bottom
        content_start_page = start_page

        back_cuts = self._segment_content(
            doc,
            start_page=content_start_page,
            start_y=content_start_y,
            end_page=end_page,
            end_y=end_y,
            body_size=body_size,
            heading_path=heading_path,
            page_heights_px=page_heights_px,
            protect_figures=protect_figures,
            protect_tables=protect_tables,
            card_index=card_index,
            order_start=order_start + 1,
            cut_id_prefix=cut_id_prefix,
            header_footer=header_footer,
            layout_blocks=layout_blocks,
            use_two_stage_cuts=use_two_stage_cuts,
        )

        return front_cut, back_cuts

    # ──────────────────────────────────────────
    # Heading line detection
    # ──────────────────────────────────────────

    def _find_heading_bottom(
        self,
        doc: fitz.Document,
        page_number: int,
        y_start_norm: float,
        body_size: float,
    ) -> float:
        """
        Given a heading's top y-position, find where the heading text ends.
        Looks for the first line at or below y_start that has a larger or
        bold font, then returns its bottom edge.
        """
        page_idx = page_number - 1
        if page_idx < 0 or page_idx >= doc.page_count:
            return min(1.0, y_start_norm + 0.04)

        page = doc[page_idx]
        page_h = page.rect.height
        if page_h <= 0:
            return min(1.0, y_start_norm + 0.04)

        abs_y_start = y_start_norm * page_h
        heading_threshold = body_size * 1.05

        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        best_bottom = abs_y_start + body_size * 2.2

        for block in blocks.get("blocks", []):
            if block.get("type", 0) == 1:
                continue
            for line in block.get("lines", []):
                line_top = line["bbox"][1]
                line_bottom = line["bbox"][3]

                if line_top < abs_y_start - 2:
                    continue
                if line_top > abs_y_start + body_size * 4:
                    break

                sizes = [s.get("size", 0) for s in line.get("spans", [])]
                is_bold = any(s.get("flags", 0) & (1 << 4) for s in line.get("spans", []))
                avg_size = sum(sizes) / len(sizes) if sizes else 0

                if avg_size >= heading_threshold or is_bold:
                    best_bottom = max(best_bottom, line_bottom)

        text_bottom_norm = min(1.0, (best_bottom + body_size * 0.20) / page_h)

        image_bottom_norm = self._estimate_heading_bottom_from_image(
            page=page,
            y_start_norm=y_start_norm,
            body_size=body_size,
        )

        if image_bottom_norm is not None:
            # Prefer image-derived bottom when sane; it tracks variable heading heights better.
            max_reasonable = min(1.0, y_start_norm + 0.28)
            if y_start_norm + 0.004 <= image_bottom_norm <= max_reasonable:
                return image_bottom_norm

        return text_bottom_norm

    def _estimate_heading_bottom_from_image(
        self,
        page: fitz.Page,
        y_start_norm: float,
        body_size: float,
    ) -> Optional[float]:
        """
        Estimate heading bottom using rendered pixel rows.
        This adapts to varying font/heading sizes and multi-line headings.
        """
        page_h = page.rect.height
        if page_h <= 0:
            return None

        body_norm = max(0.004, body_size / page_h)
        band_top = max(0.0, y_start_norm - body_norm * 0.35)
        band_bottom = min(1.0, y_start_norm + max(body_norm * 7.0, 0.11))
        if band_bottom <= band_top + 0.002:
            return None

        clip = fitz.Rect(
            page.rect.width * 0.03,
            page.rect.height * band_top,
            page.rect.width * 0.97,
            page.rect.height * band_bottom,
        )

        try:
            zoom = 2.6
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)
        except Exception:
            return None

        h = pix.height
        w = pix.width
        n = pix.n
        if h <= 0 or w <= 0:
            return None

        arr = np.frombuffer(pix.samples, dtype=np.uint8)
        if arr.size != h * w * n:
            return None
        arr = arr.reshape((h, w, n))

        if n >= 3:
            gray = arr[:, :, :3].mean(axis=2)
        else:
            gray = arr[:, :, 0].astype(np.float32)

        p70 = float(np.percentile(gray, 70))
        p85 = float(np.percentile(gray, 85))
        mean = float(gray.mean())
        std = float(gray.std())
        adaptive = min(232.0, max(150.0, mean - std * 0.30))
        threshold = min(p85, max(p70, adaptive))
        ink = gray < threshold
        if ink.size == 0:
            return None

        row_density = ink.mean(axis=1)
        ink_ratio = float(ink.mean())
        row_threshold = max(0.0015, min(0.010, ink_ratio * 0.90))
        text_rows = row_density > row_threshold
        if not text_rows.any():
            return None

        body_px = max(4, int(body_size * zoom))
        gap_limit = max(2, int(body_px * 0.45))
        tail_padding = max(1, int(body_px * 0.20))

        y_hint_frac = (y_start_norm - band_top) / max(1e-6, (band_bottom - band_top))
        y_hint = int(min(h - 1, max(0, round(y_hint_frac * (h - 1)))))
        search_start = max(0, y_hint - int(body_px * 0.35))
        search_end = min(h, y_hint + int(body_px * 3.6))

        local = np.where(text_rows[search_start:search_end])[0]
        if local.size > 0:
            start_idx = int(search_start + local[0])
        else:
            start_candidates = np.where(text_rows)[0]
            if start_candidates.size == 0:
                return None
            start_idx = int(start_candidates[0])

        last_ink = start_idx
        gap = 0
        for idx in range(start_idx, h):
            if text_rows[idx]:
                last_ink = idx
                gap = 0
            else:
                gap += 1
                if gap > gap_limit:
                    break

        bottom_row = min(h - 1, last_ink + tail_padding)
        frac = bottom_row / max(1, h - 1)
        return band_top + frac * (band_bottom - band_top)

    # ──────────────────────────────────────────
    # Content segmentation (back cuts)
    # ──────────────────────────────────────────

    def _segment_content(
        self,
        doc: fitz.Document,
        start_page: int,
        start_y: float,
        end_page: int,
        end_y: float,
        body_size: float,
        heading_path: str,
        page_heights_px: List[float],
        protect_figures: bool,
        protect_tables: bool,
        card_index: int,
        order_start: int,
        cut_id_prefix: str,
        header_footer: Dict[int, Tuple[float, float]],
        layout_blocks: Optional[Dict[int, list]] = None,
        use_two_stage_cuts: bool = False,
    ) -> List[ProposedCut]:

        # ── Two-stage boundary engine ──
        if use_two_stage_cuts:
            return self._segment_content_two_stage(
                doc=doc,
                start_page=start_page,
                start_y=start_y,
                end_page=end_page,
                end_y=end_y,
                body_size=body_size,
                heading_path=heading_path,
                page_heights_px=page_heights_px,
                protect_figures=protect_figures,
                protect_tables=protect_tables,
                card_index=card_index,
                order_start=order_start,
                cut_id_prefix=cut_id_prefix,
                header_footer=header_footer,
            )

        # Legacy: one contiguous back region per card.
        # Boundaries = only section start and end so regions span pages and are not divided.
        boundaries: List[Tuple[int, float]] = [(start_page, start_y), (end_page, end_y)]

        cuts: List[ProposedCut] = []
        order = order_start

        for j in range(len(boundaries) - 1):
            p_start, y_s = boundaries[j]
            p_end, y_e = boundaries[j + 1]

            height_norm = self._compute_normalised_height(p_start, y_s, p_end, y_e)
            if height_norm < self.MIN_CUT_HEIGHT_NORM:
                continue

            abs_y = self._to_absolute_y(p_start, y_s, page_heights_px)
            abs_h = self._to_absolute_y(p_end, y_e, page_heights_px) - abs_y

            text = self._extract_text_in_region(doc, p_start, y_s, p_end, y_e)

            section_type, should_exclude = auto_classify_section(
                text, height_norm, p_start, y_s, y_s + height_norm, header_footer
            )

            if should_exclude:
                cuts.append(ProposedCut(
                    temp_id=f"{cut_id_prefix}_x{j}",
                    page_number=p_start,
                    x=0.0, y=y_s, width=1.0, height=height_norm,
                    absolute_y=abs_y, absolute_height=abs_h,
                    section_type="exclude",
                    section_order=order,
                    content_type="excluded",
                    suitability_score=0.0,
                    suitability_label="excluded",
                    heading_path=heading_path,
                    card_index=card_index,
                    text_preview=text[:100].strip(),
                ))
                order += 1
                continue

            content_type = classify_content(text, heading_path)
            keywords_found = find_keywords(text)
            score, label = score_suitability(text, height_norm, content_type, keywords_found, heading_path)

            cuts.append(ProposedCut(
                temp_id=f"{cut_id_prefix}_b{j}",
                page_number=p_start,
                x=0.0, y=y_s, width=1.0, height=height_norm,
                absolute_y=abs_y, absolute_height=abs_h,
                section_type="back",
                section_order=order,
                content_type=content_type,
                suitability_score=round(score, 2),
                suitability_label=label,
                heading_path=heading_path,
                card_index=card_index,
                keywords=keywords_found,
                text_preview=text[:200].strip(),
            ))
            order += 1

        return cuts

    # ──────────────────────────────────────────
    # Two-stage content segmentation
    # ──────────────────────────────────────────

    def _segment_content_two_stage(
        self,
        doc: fitz.Document,
        start_page: int,
        start_y: float,
        end_page: int,
        end_y: float,
        body_size: float,
        heading_path: str,
        page_heights_px: List[float],
        protect_figures: bool,
        protect_tables: bool,
        card_index: int,
        order_start: int,
        cut_id_prefix: str,
        header_footer: Dict[int, Tuple[float, float]],
    ) -> List[ProposedCut]:
        """
        Segment content using the two-stage boundary engine.
        Stage A: structural proposals (labeled blocks, valleys).
        Stage B: semantic correction (proof spans, continuation merge, etc.).
        """
        from app.modules.tb.services.auto_cutter_boundaries import two_stage_segment

        units = two_stage_segment(
            doc=doc,
            page_start=start_page,
            y_start=start_y,
            page_end=end_page,
            y_end=end_y,
            body_size=body_size,
            heading_path=heading_path,
            protect_figures=protect_figures,
            protect_tables=protect_tables,
            valley_gap_ratio=self.VALLEY_GAP_RATIO,
        )

        cuts: List[ProposedCut] = []
        order = order_start

        for j, unit in enumerate(units):
            p_start = unit.page_start
            y_s = unit.y_start
            p_end = unit.page_end
            y_e = unit.y_end

            height_norm = self._compute_normalised_height(p_start, y_s, p_end, y_e)
            if height_norm < self.MIN_CUT_HEIGHT_NORM:
                continue

            abs_y = self._to_absolute_y(p_start, y_s, page_heights_px)
            abs_h = self._to_absolute_y(p_end, y_e, page_heights_px) - abs_y

            text = unit.text

            section_type, should_exclude = auto_classify_section(
                text, height_norm, p_start, y_s, y_s + height_norm, header_footer
            )

            if should_exclude:
                cuts.append(ProposedCut(
                    temp_id=f"{cut_id_prefix}_x{j}",
                    page_number=p_start,
                    x=0.0, y=y_s, width=1.0, height=height_norm,
                    absolute_y=abs_y, absolute_height=abs_h,
                    section_type="exclude",
                    section_order=order,
                    content_type="excluded",
                    suitability_score=0.0,
                    suitability_label="excluded",
                    heading_path=heading_path,
                    card_index=card_index,
                    text_preview=text[:100].strip(),
                ))
                order += 1
                continue

            # Use labeled block type if available, otherwise classify from text
            if unit.label:
                content_type = unit.label.split()[0].lower() if unit.label else "paragraph"
            else:
                content_type = classify_content(text, heading_path)

            # Semantic classification (observability layer)
            from app.modules.tb.services.semantic_classifier import classify_unit as sem_classify
            sem_profile = sem_classify(text, label=unit.label, heading_path=heading_path)

            keywords_found = find_keywords(text)
            score, label = score_suitability(
                text, height_norm, content_type, keywords_found, heading_path
            )

            # Card generation (v1): produce front/back text from semantic profile
            from app.modules.tb.services.card_generator import generate_card as gen_card
            card = gen_card(
                text=text,
                semantic_type=sem_profile.semantic_type,
                semantic_confidence=sem_profile.confidence,
                mixed_content=sem_profile.mixed_warning,
                label=unit.label or "",
                heading_path=heading_path,
            )

            cuts.append(ProposedCut(
                temp_id=f"{cut_id_prefix}_b{j}",
                page_number=p_start,
                x=0.0, y=y_s, width=1.0, height=height_norm,
                absolute_y=abs_y, absolute_height=abs_h,
                section_type="back",
                section_order=order,
                content_type=content_type,
                suitability_score=round(score, 2),
                suitability_label=label,
                heading_path=heading_path,
                card_index=card_index,
                keywords=keywords_found,
                text_preview=text[:200].strip(),
                semantic_type=sem_profile.semantic_type,
                semantic_confidence=sem_profile.confidence,
                mixed_content=sem_profile.mixed_warning,
                front_text=card.front[:512],
                back_text=card.back[:512],
            ))
            order += 1

        return cuts

    # ──────────────────────────────────────────
    # Text extraction
    # ──────────────────────────────────────────

    def _extract_text_in_region(
        self,
        doc: fitz.Document,
        start_page: int,
        start_y: float,
        end_page: int,
        end_y: float,
    ) -> str:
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

    # ──────────────────────────────────────────
    # Coordinate helpers
    # ──────────────────────────────────────────

    def _to_absolute_y(self, page_number: int, y_norm: float, page_heights_px: List[float]) -> float:
        abs_y = sum(page_heights_px[i] for i in range(page_number - 1) if i < len(page_heights_px))
        if page_number - 1 < len(page_heights_px):
            abs_y += y_norm * page_heights_px[page_number - 1]
        return abs_y

    def _compute_normalised_height(self, start_page: int, start_y: float, end_page: int, end_y: float) -> float:
        if start_page == end_page:
            return end_y - start_y
        return (1.0 - start_y) + (end_page - start_page - 1) + end_y

    @staticmethod
    def _height_to_end_page_y(
        start_page: int, start_y: float, height_norm: float
    ) -> Tuple[int, float]:
        """
        Convert (start_page, start_y, height_norm) to (end_page, end_y).
        height_norm is in "page units" (1 = one full page).
        """
        if height_norm <= 0:
            return start_page, start_y
        on_first = min(height_norm, 1.0 - start_y)
        if height_norm <= on_first:
            return start_page, start_y + height_norm
        remaining = height_norm - on_first
        full_pages = int(remaining)
        end_y_frac = remaining - full_pages
        if end_y_frac < 1e-6 and full_pages >= 1:
            # Region ends at page boundary: last full page is the end
            return start_page + full_pages, 1.0
        end_page = start_page + 1 + full_pages
        end_y = max(0.0, min(1.0, end_y_frac))
        if end_y_frac >= 1.0 - 1e-6:
            end_page += 1
            end_y = 0.0
        return end_page, end_y

    def _deduplicate_boundaries(self, boundaries: List[Tuple[int, float]]) -> List[Tuple[int, float]]:
        if len(boundaries) <= 2:
            return boundaries
        result = [boundaries[0]]
        for b in boundaries[1:]:
            if b[0] == result[-1][0] and abs(b[1] - result[-1][1]) < 0.02:
                continue
            result.append(b)
        return result

    # Page-boundary span: don't split content that flows across pages
    PAGE_TOP_ZONE = 0.12   # treat as top margin/header
    PAGE_BOTTOM_ZONE = 0.88  # treat as continuation from previous page

    def _drop_page_boundary_splits(
        self,
        boundaries: List[Tuple[int, float]],
        start_page: int,
        end_page: int,
    ) -> List[Tuple[int, float]]:
        """
        Remove boundaries that would split a single logical region at a page break.
        If the previous boundary is near the bottom of page P and the next is near
        the top of page P+1 (header zone), drop the top-of-page boundary so the
        segment spans from P to the next real boundary on P+1.
        """
        if len(boundaries) <= 2:
            return boundaries

        keep: List[Tuple[int, float]] = [boundaries[0]]
        for i in range(1, len(boundaries) - 1):
            p_cur, y_cur = boundaries[i]
            p_prev, y_prev = keep[-1]

            # Is this boundary at the start of a new page in the header zone?
            if p_cur > p_prev and p_cur == p_prev + 1 and y_cur < self.PAGE_TOP_ZONE:
                if y_prev >= self.PAGE_BOTTOM_ZONE:
                    # Content flows from bottom of prev page; don't split at page top
                    continue
            keep.append(boundaries[i])

        keep.append(boundaries[-1])
        return keep

    def _make_heading_candidate(
        self,
        page_number: int,
        y_position: float,
        y_end: float,
        x_left: float,
        text: str,
        avg_size: float,
        is_bold: bool,
        gap_pts: float,
        body_size: float,
        is_all_caps: bool,
        has_heavy_caps: bool,
        near_top: bool,
        detection_source: str,
        extraction_confidence: float = 1.0,
    ) -> HeadingCandidate:
        numbering_score = self._score_heading_numbering(text)
        font_score = self._score_heading_font(
            avg_size=avg_size,
            body_size=body_size,
            is_bold=is_bold,
            is_all_caps=is_all_caps,
            has_heavy_caps=has_heavy_caps,
        )
        spacing_score = self._score_heading_spacing(gap_pts=gap_pts, body_size=body_size, near_top=near_top)
        alignment_bucket = round(max(0.0, min(1.0, x_left)) / 0.04) * 0.04
        style_key = (
            round(avg_size, 1),
            bool(is_bold),
            "numbered" if numbering_score >= 0.85 else "plain",
            round(alignment_bucket, 2),
        )
        return HeadingCandidate(
            page_number=page_number,
            y_position=y_position,
            y_end=y_end,
            text=text[:300],
            avg_size=avg_size,
            is_bold=is_bold,
            gap_pts=gap_pts,
            style_key=style_key,
            font_score=font_score,
            spacing_score=spacing_score,
            numbering_score=numbering_score,
            level=self._estimate_heading_level(text, avg_size, body_size),
            detection_source=detection_source,
            internal_label=bool(self._INTERNAL_LABEL_RE.match(text.strip())),
            near_top=near_top,
            extraction_confidence=extraction_confidence,
        )

    def _finalise_heading_candidates(
        self,
        candidates: List[HeadingCandidate],
        body_size: float,
    ) -> List[HeadingAnchor]:
        if not candidates:
            return []

        style_counts: Counter = Counter(c.style_key for c in candidates)
        total_candidates = max(1, len(candidates))

        accepted: List[HeadingAnchor] = []
        for cand in candidates:
            cand.book_consistency_score = self._score_heading_consistency(
                style_count=style_counts[cand.style_key],
                total_candidates=total_candidates,
                numbering_score=cand.numbering_score,
                font_score=cand.font_score,
            )
            cand.confidence = self._score_heading_confidence(cand)

            if cand.confidence < self.HEADING_THRESHOLD:
                continue

            accepted.append(HeadingAnchor(
                chapter_id=None,
                page_number=cand.page_number,
                y_position=cand.y_position,
                title=cand.text,
                level=cand.level,
                heading_path=cand.text,
                confidence=round(cand.confidence, 3),
                font_score=round(cand.font_score, 3),
                spacing_score=round(cand.spacing_score, 3),
                numbering_score=round(cand.numbering_score, 3),
                book_consistency_score=round(cand.book_consistency_score, 3),
                detection_source=cand.detection_source,
            ))

        if not accepted:
            return []

        accepted.sort(key=lambda h: (h.page_number, h.y_position))
        accepted = self._merge_heading_anchors(accepted)
        accepted = self._merge_bare_number_titles(accepted, candidates)
        accepted = self._enforce_heading_hierarchy(accepted)
        return accepted

    def _merge_heading_anchors(self, headings: List[HeadingAnchor]) -> List[HeadingAnchor]:
        if not headings:
            return []

        merged: List[HeadingAnchor] = [headings[0]]
        for heading in headings[1:]:
            prev = merged[-1]
            if (
                heading.page_number == prev.page_number
                and abs(heading.y_position - prev.y_position) < 0.045
            ):
                prev.title = (prev.title + " " + heading.title).strip()[:300]
                prev.heading_path = prev.title
                prev.level = min(prev.level, heading.level)
                prev.confidence = max(prev.confidence or 0.0, heading.confidence or 0.0)
                prev.font_score = max(prev.font_score or 0.0, heading.font_score or 0.0)
                prev.spacing_score = max(prev.spacing_score or 0.0, heading.spacing_score or 0.0)
                prev.numbering_score = max(prev.numbering_score or 0.0, heading.numbering_score or 0.0)
                prev.book_consistency_score = max(
                    prev.book_consistency_score or 0.0,
                    heading.book_consistency_score or 0.0,
                )
            else:
                merged.append(heading)
        return merged

    def _merge_bare_number_titles(
        self,
        headings: List[HeadingAnchor],
        candidates: List[HeadingCandidate],
    ) -> List[HeadingAnchor]:
        if not headings:
            return []

        by_page: Dict[int, List[HeadingCandidate]] = {}
        for cand in candidates:
            by_page.setdefault(cand.page_number, []).append(cand)
        for page_candidates in by_page.values():
            page_candidates.sort(key=lambda c: c.y_position)

        for heading in headings:
            if not self._BARE_NUM_RE.match(heading.title.strip()):
                continue
            page_candidates = by_page.get(heading.page_number, [])
            for cand in page_candidates:
                if cand.y_position <= heading.y_position:
                    continue
                if cand.y_position - heading.y_position > 0.06:
                    break
                if len(cand.text) >= 120:
                    continue
                heading.title = (heading.title + " " + cand.text).strip()[:300]
                heading.heading_path = heading.title
                break
        return headings

    def _score_heading_font(
        self,
        avg_size: float,
        body_size: float,
        is_bold: bool,
        is_all_caps: bool,
        has_heavy_caps: bool,
    ) -> float:
        if body_size <= 0:
            return 0.0

        ratio = avg_size / body_size
        if ratio >= 1.8:
            score = 1.0
        elif ratio >= 1.55:
            score = 0.92
        elif ratio >= 1.35:
            score = 0.84
        elif ratio >= 1.2:
            score = 0.72
        elif ratio >= 1.12:
            score = 0.60
        elif ratio >= 1.05:
            score = 0.46
        else:
            score = 0.28 if is_bold else 0.0

        if is_bold:
            score = min(1.0, score + 0.12)

        if is_all_caps and has_heavy_caps:
            score *= 0.70

        return round(max(0.0, min(1.0, score)), 3)

    def _score_heading_spacing(self, gap_pts: float, body_size: float, near_top: bool) -> float:
        if body_size <= 0:
            return 0.0

        ratio = gap_pts / body_size
        if ratio >= 4.0:
            score = 1.0
        elif ratio >= 3.0:
            score = 0.88
        elif ratio >= 2.2:
            score = 0.74
        elif ratio >= 1.5:
            score = 0.58
        elif ratio >= 1.1:
            score = 0.42
        else:
            score = 0.18 if near_top else 0.0
        return round(max(0.0, min(1.0, score)), 3)

    def _score_heading_numbering(self, text: str) -> float:
        stripped = text.strip()
        if self._CHAPTER_LABEL_RE.match(stripped):
            return 1.0
        if self._SECTION_NUM_TITLE_RE.match(stripped):
            return 0.95
        if self._BARE_NUM_RE.match(stripped):
            return 0.88
        if self._CHAPTER_NUM_TITLE_RE.match(stripped) and len(stripped.split()) <= 10:
            return 0.76
        return 0.0

    def _score_heading_consistency(
        self,
        style_count: int,
        total_candidates: int,
        numbering_score: float,
        font_score: float,
    ) -> float:
        if style_count >= 8:
            score = 0.92
        elif style_count >= 5:
            score = 0.82
        elif style_count >= 3:
            score = 0.70
        elif style_count >= 2:
            score = 0.56
        else:
            score = 0.34

        frequency = style_count / max(1, total_candidates)
        if frequency > 0.18:
            score *= 0.30 if numbering_score < 0.85 else 0.52
        elif frequency > 0.12:
            score *= 0.48 if numbering_score < 0.85 else 0.68
        elif frequency > 0.08:
            score *= 0.70

        if numbering_score < 0.85 and font_score < 0.60:
            score *= 0.85

        return round(max(0.0, min(1.0, score)), 3)

    def _score_heading_confidence(self, candidate: HeadingCandidate) -> float:
        confidence = (
            candidate.font_score * 0.32
            + candidate.spacing_score * 0.20
            + candidate.numbering_score * 0.28
            + candidate.book_consistency_score * 0.20
        )

        strong_numbered = (
            candidate.numbering_score >= 0.90
            and candidate.font_score >= 0.40
            and candidate.spacing_score >= 0.30
        )
        strong_visual = candidate.font_score >= 0.88 and candidate.spacing_score >= 0.45
        consistent_visual = (
            not candidate.internal_label
            and candidate.font_score >= 0.68
            and candidate.spacing_score >= 0.65
            and candidate.book_consistency_score >= 0.68
        )

        if strong_numbered:
            confidence += 0.16
        if strong_visual:
            confidence += 0.10
        if consistent_visual:
            confidence += 0.16
        if candidate.near_top and candidate.numbering_score >= 0.90 and candidate.font_score >= 0.45:
            confidence += 0.05

        if candidate.internal_label:
            if not (
                candidate.font_score >= 0.95
                and candidate.spacing_score >= 0.85
                and candidate.book_consistency_score >= 0.75
            ):
                confidence = min(confidence, self.HEADING_CANDIDATE_THRESHOLD - 0.01)

        if candidate.extraction_confidence < 0.60 and not (
            strong_visual or (candidate.numbering_score >= 0.90 and candidate.font_score >= 0.75)
        ):
            confidence = min(confidence, self.HEADING_CANDIDATE_THRESHOLD - 0.01)

        if candidate.numbering_score < 0.75 and not (
            candidate.font_score >= 0.92
            and candidate.spacing_score >= 0.70
            and candidate.book_consistency_score >= 0.65
        ):
            confidence = min(confidence, self.HEADING_CANDIDATE_THRESHOLD - 0.01)

        if not (strong_numbered or strong_visual or consistent_visual):
            confidence = min(confidence, self.HEADING_THRESHOLD - 0.01)

        return round(max(0.0, min(1.0, confidence)), 3)

    def _estimate_heading_level(self, text: str, avg_size: float, body_size: float) -> int:
        stripped = text.strip()
        if self._CHAPTER_LABEL_RE.match(stripped):
            return 0
        if self._SECTION_NUM_TITLE_RE.match(stripped) or self._BARE_NUM_RE.match(stripped):
            dots = stripped.split()[0].count(".")
            return min(2, max(1, dots))
        if body_size > 0:
            ratio = avg_size / body_size
            if ratio >= 1.75:
                return 0
            if ratio >= 1.35:
                return 1
        return 2

    def _extract_heading_number_path(self, text: str) -> Optional[Tuple[int, ...]]:
        stripped = text.strip()

        chapter_match = re.match(r'^(chapter|part)\s+(\d+)\b', stripped, re.IGNORECASE)
        if chapter_match:
            return (int(chapter_match.group(2)),)

        section_match = re.match(r'^(\d+(?:\.\d+)*)\.?\b', stripped)
        if section_match:
            raw = section_match.group(1).strip(".")
            parts = tuple(int(part) for part in raw.split(".") if part.isdigit())
            if parts:
                return parts

        chapter_title_match = re.match(r'^(\d+)\s+[A-Z]', stripped)
        if chapter_title_match:
            return (int(chapter_title_match.group(1)),)

        return None

    def _enforce_heading_hierarchy(self, headings: List[HeadingAnchor]) -> List[HeadingAnchor]:
        if not headings:
            return []

        cleaned: List[HeadingAnchor] = []
        seen_number_paths: set[Tuple[int, ...]] = set()

        for heading in headings:
            number_path = self._extract_heading_number_path(heading.title)
            if number_path:
                if len(number_path) > 1:
                    number_path = number_path[:3]
                    if len(number_path) >= 3 and number_path[:-1] not in seen_number_paths:
                        if (heading.confidence or 0.0) < 0.93:
                            continue
                    if len(number_path) == 2:
                        heading.level = 1
                    else:
                        heading.level = min(2, len(number_path) - 1)
                else:
                    heading.level = 0
                seen_number_paths.add(number_path)
                cleaned.append(heading)
                continue

            if (
                (heading.confidence or 0.0) >= 0.92
                and (heading.font_score or 0.0) >= 0.88
                and (heading.spacing_score or 0.0) >= 0.70
                and (heading.book_consistency_score or 0.0) >= 0.65
            ):
                cleaned.append(heading)

        return cleaned
