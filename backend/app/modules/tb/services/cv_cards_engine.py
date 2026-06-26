"""
CV Auto Cards Maker — Engine
=============================
Computer-vision-first heading detection for textbook PDFs.

Detection uses the proven 4-tier classification from the phase-1 engine:
  Tier 1: Font ≥ 1.4× body → chapter/major (level 0 if ≥ 1.8×, else 1)
  Tier 2: Font ≥ 1.10× + (gap OR bold) + !caps + (numbered or len≥8) → section (level 1)
  Tier 3: Bold + numbered + gap → subsection (level 2)
  Tier 4: Bold + big-gap + !caps + (numbered or short<50) → subsection (level 2)

Additional features:
  - Image-based heading bottom estimation (pixel rendering scan)
  - Optional pixel-column scan (from fff legacy, for boundary corroboration)
  - Multi-line heading merge and bare-number merge
  - Cross-page content spans with coordinate alignment
  - Optional user-uploaded example guidance

All coordinates are normalised 0-1 (fraction of page height/width).
"""

import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import fitz
import numpy as np
from PIL import Image, ImageFilter

from app.modules.tb.services.auto_cutter import AutoCutter, HeadingAnchor
from app.modules.tb.services.auto_cutter_page import (
    detect_body_font_size,
    collect_running_text_patterns,
    detect_header_footer_bands,
)

logger = logging.getLogger(__name__)


# ───────────────────────────────────────────────
# Data models
# ───────────────────────────────────────────────

@dataclass
class VisualReasoning:
    """Tracks which CV signals contributed to a heading decision."""
    font_size_ratio: float = 0.0       # candidate / body font size
    is_bold: bool = False
    whitespace_above: float = 0.0      # gap above in page fraction
    whitespace_below: float = 0.0      # gap below in page fraction
    block_isolation: float = 0.0       # combined above + below gap
    horizontal_alignment: str = ""     # "left", "center", "indented"
    indentation_px: float = 0.0        # absolute left margin in pts
    bbox_width_ratio: float = 0.0      # block width / page width
    short_text: bool = False           # text length < 80 chars
    numbered_prefix: bool = False      # starts with 1.2, 3.1.1, etc.
    all_caps: bool = False             # entire text is uppercase
    color_differs: bool = False        # color ≠ body color
    matched_positive_example: bool = False
    matched_negative_example: bool = False
    signals_fired: List[str] = field(default_factory=list)
    tier: int = 0                      # which tier matched (1-4, 0=none)

    @property
    def summary(self) -> str:
        parts = []
        if self.tier > 0:
            parts.append(f"tier{self.tier}")
        parts.extend(self.signals_fired)
        return "; ".join(parts) if parts else "none"


@dataclass
class CVHeading:
    """A heading detected by the CV engine."""
    page_number: int           # 1-indexed
    y_start: float             # normalised 0-1
    y_end: float               # normalised 0-1 (bottom of heading text)
    text: str
    level: int                 # 0=chapter, 1=section, 2=subsection
    confidence: float          # 0-1
    reasoning: VisualReasoning = field(default_factory=VisualReasoning)
    font_size: float = 0.0
    is_bold: bool = False
    detection_source: str = "cv_tier"


@dataclass
class CVContentSpan:
    """Content region associated with a heading, may span pages."""
    start_page: int
    start_y: float
    end_page: int
    end_y: float
    text_preview: str = ""


@dataclass
class CVCardProposal:
    """A heading + its content span = one card proposal."""
    heading: CVHeading
    content: CVContentSpan
    card_index: int = 0


@dataclass
class VisualStyleProfile:
    """Extracted visual style from screenshot examples."""
    font_size_range: Tuple[float, float] = (0.0, 0.0)
    is_bold: Optional[bool] = None
    color: Optional[int] = None
    has_numbering: Optional[bool] = None
    typical_width_ratio: float = 0.0
    isolation_min: float = 0.0
    alignment: str = ""


@dataclass
class ExampleGuidance:
    """Combined guidance from all user screenshot examples."""
    positive_profiles: List[VisualStyleProfile] = field(default_factory=list)
    negative_profiles: List[VisualStyleProfile] = field(default_factory=list)


@dataclass
class CVHeadingCandidate:
    """Internal candidate tracked before final heading acceptance."""
    page_number: int
    y_start: float
    y_end: float
    text: str
    font_size: float
    is_bold: bool
    reasoning: VisualReasoning
    detection_source: str
    helper_candidate: object
    guidance_delta: float = 0.0


# ───────────────────────────────────────────────
# Compiled patterns
# ───────────────────────────────────────────────

_HEADING_NUM_RE = re.compile(r'^\d+\.\d+')
_CHAPTER_LABEL_RE = re.compile(r'^(chapter|part)\s+[ivx\d]+\b', re.IGNORECASE)
_BARE_NUM_RE = re.compile(r'^\d+(\.\d+)*\.?\s*$')
_PAGE_NUMBER_RE = re.compile(r'^[ivxlcdm]+$|^\d{1,4}$', re.IGNORECASE)
_CAPTION_RE = re.compile(r'^(figure|fig\.|table|tab\.|exhibit)\s+\d', re.IGNORECASE)
_BULLET_CHARS = set('•–—-∗*◦▪▸►')
_TRAILING_SENTENCE_PUNCT_RE = re.compile(r'[.;,]\s*$')


class CVCardsEngine:
    """
    4-tier heading detection engine.

    Based on the proven phase-1 logic with image-based heading bottom
    estimation and optional fff-style pixel-column scan.
    """

    # Minimum confidence filter (can be overridden per-request via API)
    MIN_CONFIDENCE = 0.50

    # Page zones to skip
    HEADER_ZONE = 0.045
    FOOTER_ZONE = 0.94

    def __init__(self):
        self._auto_helper = AutoCutter()

    # ───────────────────────────────────────────────
    # Public API
    # ───────────────────────────────────────────────

    def detect_headings(
        self,
        pdf_path: Path,
        start_page: int = 1,
        end_page: Optional[int] = None,
        guidance: Optional[ExampleGuidance] = None,
    ) -> List[CVHeading]:
        """
        Detect headings using 4-tier classification.

        Returns List[CVHeading] sorted by (page_number, y_start).
        """
        with fitz.open(pdf_path) as doc:
            total = doc.page_count
            ep = min(end_page or total, total)

            body_size = detect_body_font_size(doc)
            if body_size <= 0:
                body_size = 10.0

            running = collect_running_text_patterns(doc)

            # 4-tier detection
            merged = self._detect_sections_tiered(
                doc, start_page, ep, body_size, running, guidance,
            )

            # Filter by MIN_CONFIDENCE
            merged = [h for h in merged if h.confidence >= self.MIN_CONFIDENCE]

            # Image-based heading bottom refinement
            for h in merged:
                refined_bottom = self._find_heading_bottom(doc, h, body_size)
                if refined_bottom > h.y_end:
                    h.y_end = refined_bottom

        return sorted(merged, key=lambda h: (h.page_number, h.y_start))

    def generate_cards(
        self,
        pdf_path: Path,
        headings: Optional[List[CVHeading]] = None,
        start_page: int = 1,
        end_page: Optional[int] = None,
        guidance: Optional[ExampleGuidance] = None,
        protect_figures: bool = True,
        protect_tables: bool = True,
    ) -> List[CVCardProposal]:
        """
        Detect headings → pair with content → produce card proposals.
        Content spans from heading bottom to next heading top (or end of range).
        """
        if headings is None:
            headings = self.detect_headings(
                pdf_path, start_page, end_page, guidance,
            )

        if not headings:
            return []

        proposals: List[CVCardProposal] = []

        with fitz.open(pdf_path) as doc:
            total_pages = doc.page_count
            body_size = detect_body_font_size(doc)
            if body_size <= 0:
                body_size = 10.0
            header_footer = detect_header_footer_bands(doc, body_size)

            for i, heading in enumerate(headings):
                if i + 1 < len(headings):
                    next_h = headings[i + 1]
                    content_end_page = next_h.page_number
                    content_end_y = next_h.y_start
                else:
                    content_end_page = min(end_page or total_pages, total_pages)
                    content_end_y = 1.0
                    band = header_footer.get(content_end_page)
                    if band:
                        content_end_y = min(content_end_y, band[1])

                text_preview = self._extract_text_in_region(
                    doc,
                    heading.page_number, heading.y_end,
                    content_end_page, content_end_y,
                    header_footer=header_footer,
                )

                proposals.append(CVCardProposal(
                    heading=heading,
                    content=CVContentSpan(
                        start_page=heading.page_number,
                        start_y=heading.y_end,
                        end_page=content_end_page,
                        end_y=content_end_y,
                        text_preview=text_preview[:300].strip(),
                    ),
                    card_index=i,
                ))

        return proposals

    def build_example_guidance(
        self,
        pdf_path: Path,
        positive_regions: Optional[List[Dict]] = None,
        negative_regions: Optional[List[Dict]] = None,
    ) -> ExampleGuidance:
        """Build guidance from user-uploaded example regions on the PDF."""
        guidance = ExampleGuidance()

        with fitz.open(pdf_path) as doc:
            body_size = detect_body_font_size(doc)
            if body_size <= 0:
                body_size = 10.0

            if positive_regions:
                for region in positive_regions:
                    profile = self._extract_style_from_region(doc, region, body_size)
                    if profile:
                        guidance.positive_profiles.append(profile)

            if negative_regions:
                for region in negative_regions:
                    profile = self._extract_style_from_region(doc, region, body_size)
                    if profile:
                        guidance.negative_profiles.append(profile)

        logger.info(
            "Built example guidance: %d positive, %d negative profiles",
            len(guidance.positive_profiles), len(guidance.negative_profiles),
        )
        return guidance

    # ───────────────────────────────────────────────
    # Core: 4-tier heading detection
    # ───────────────────────────────────────────────

    def _detect_sections_tiered(
        self,
        doc: fitz.Document,
        start_page: int,
        end_page: int,
        body_size: float,
        running: Set[str],
        guidance: Optional[ExampleGuidance],
    ) -> List[CVHeading]:
        """
        Collect broad visual candidates, then let the stricter heading
        scorer choose only real structural headings.

        Gap thresholds scale with body font size:
          normal gap = body_size × 1.2    (e.g. 12pt body → 14.4pt gap)
          big gap    = body_size × 2.0    (e.g. 12pt body → 24pt gap)
        """
        gap_threshold = body_size * 1.2
        big_gap_threshold = body_size * 2.0
        header_footer = detect_header_footer_bands(doc, body_size)

        candidates: List[CVHeadingCandidate] = []

        for page_idx in range(start_page - 1, end_page):
            page = doc[page_idx]
            page_num = page_idx + 1
            page_h = page.rect.height
            page_w = page.rect.width
            if page_h <= 0 or page_w <= 0:
                continue

            blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
            lines: List[Tuple[Tuple[float, float, float, float], List[dict], str]] = []
            for block in blocks.get("blocks", []):
                if block.get("type", 0) == 1:  # image block
                    continue

                for line_data in block.get("lines", []):
                    spans = line_data.get("spans", [])
                    if not spans:
                        continue

                    text_spans = [s for s in spans if s.get("text", "").strip()]
                    if not text_spans:
                        continue

                    text = "".join(s.get("text", "") for s in spans).strip()
                    if not text or len(text) < 2:
                        continue
                    lines.append((line_data["bbox"], text_spans, text))

            for idx, (bbox, text_spans, text) in enumerate(lines):
                y_top, y_bottom = bbox[1], bbox[3]
                y_top_norm = y_top / page_h
                y_bottom_norm = y_bottom / page_h

                sizes = [s.get("size", 0) for s in text_spans]
                avg_size = sum(sizes) / len(sizes) if sizes else 0
                if avg_size <= 0:
                    continue

                prev_bottom = lines[idx - 1][0][3] if idx > 0 else 0.0
                next_top = lines[idx + 1][0][1] if idx + 1 < len(lines) else page_h
                gap_above = max(0.0, y_top - prev_bottom)
                gap_below = max(0.0, next_top - y_bottom)
                has_gap = gap_above >= gap_threshold
                has_big_gap = gap_above >= big_gap_threshold

                x_left = bbox[0]
                width_ratio = (bbox[2] - bbox[0]) / page_w
                text_key = self._normalise_text_key(text)

                header_band, footer_band = header_footer.get(page_num, (0.0, 1.0))
                effective_header = max(self.HEADER_ZONE, header_band)
                effective_footer = min(self.FOOTER_ZONE, footer_band)
                in_header_band = y_top_norm <= effective_header + 0.003
                in_footer_band = y_bottom_norm >= effective_footer - 0.003

                if in_footer_band:
                    continue

                if in_header_band and text_key in running:
                    continue

                if _PAGE_NUMBER_RE.match(text.strip()) and len(text.strip()) < 6:
                    continue
                if _CAPTION_RE.match(text):
                    continue
                if text[0] in _BULLET_CHARS:
                    continue

                stripped_alnum = text.strip('.… ')
                if not stripped_alnum or stripped_alnum.isdigit():
                    continue
                if len(text) > 180:
                    continue

                bold_chars = sum(
                    len(s.get("text", ""))
                    for s in text_spans
                    if "bold" in s.get("font", "").lower()
                    or (s.get("flags", 0) & (1 << 4))
                )
                total_chars = sum(len(s.get("text", "")) for s in text_spans)
                is_bold = (bold_chars / total_chars > 0.6) if total_chars > 0 else False

                is_numbered = bool(_HEADING_NUM_RE.match(text))
                is_chapter = bool(_CHAPTER_LABEL_RE.match(text))
                words = text.split()
                has_heavy_caps = sum(
                    1 for w in words if len(w) >= 2 and w.isupper()
                ) >= 3

                alpha_chars = [c for c in text if c.isalpha()]
                all_caps = (
                    len(alpha_chars) > 3
                    and all(c.isupper() for c in alpha_chars)
                )

                size_ratio = avg_size / body_size if body_size > 0 else 1.0

                if avg_size < body_size * 1.10 and text_key in running:
                    continue
                if avg_size < body_size * 0.92 and not (is_bold or is_numbered or is_chapter):
                    continue
                if self._looks_like_inline_paragraph(
                    text=text,
                    size_ratio=size_ratio,
                    width_ratio=width_ratio,
                    gap_above=gap_above,
                    gap_below=gap_below,
                    body_size=body_size,
                    is_bold=is_bold,
                    is_numbered=is_numbered,
                    is_chapter=is_chapter,
                ):
                    continue
                if in_header_band and not (
                    is_numbered or is_chapter or size_ratio >= 1.45
                ):
                    continue

                candidate_cue = (
                    size_ratio >= 1.02
                    or is_bold
                    or is_numbered
                    or is_chapter
                    or has_gap
                    or gap_below >= body_size * 0.9
                )
                if not candidate_cue:
                    continue

                alignment = self._classify_alignment(x_left / page_w, width_ratio)
                ends_like_sentence = self._ends_like_sentence(text)

                reasoning = VisualReasoning(
                    font_size_ratio=round(size_ratio, 3),
                    is_bold=is_bold,
                    whitespace_above=round(gap_above / page_h, 4),
                    whitespace_below=round(gap_below / page_h, 4),
                    block_isolation=round((gap_above + gap_below) / page_h, 4),
                    horizontal_alignment=alignment,
                    indentation_px=x_left,
                    bbox_width_ratio=round(width_ratio, 3),
                    short_text=len(text) < 80,
                    numbered_prefix=is_numbered or is_chapter,
                    all_caps=all_caps,
                )

                tier = 0

                if avg_size >= body_size * 1.45 and not ends_like_sentence:
                    tier = 1
                    reasoning.signals_fired.append(f"font_ratio={size_ratio:.2f}")
                    if is_bold:
                        reasoning.signals_fired.append("bold")
                    if has_gap:
                        reasoning.signals_fired.append("gap_above")

                elif (
                    avg_size >= body_size * 1.10
                    and (has_gap or gap_below >= body_size * 0.9 or is_bold)
                    and not all_caps
                    and (is_numbered or is_chapter or (len(words) <= 14 and not ends_like_sentence))
                ):
                    tier = 2
                    reasoning.signals_fired.append(f"font_ratio={size_ratio:.2f}")
                    if is_bold:
                        reasoning.signals_fired.append("bold")
                    if has_gap:
                        reasoning.signals_fired.append("gap_above")
                    if gap_below >= body_size * 0.9:
                        reasoning.signals_fired.append("gap_below")
                    if is_numbered:
                        reasoning.signals_fired.append("numbered")
                    if is_chapter:
                        reasoning.signals_fired.append("chapter_label")

                elif is_bold and (is_numbered or is_chapter) and (has_gap or gap_below >= body_size * 0.9):
                    tier = 3
                    reasoning.signals_fired.append("bold")
                    reasoning.signals_fired.append(
                        "numbered" if is_numbered else "chapter_label"
                    )
                    reasoning.signals_fired.append("isolated")

                elif (
                    is_bold
                    and has_big_gap
                    and not all_caps
                    and not ends_like_sentence
                    and (is_numbered or len(text) < 70)
                ):
                    tier = 4
                    reasoning.signals_fired.append("bold")
                    reasoning.signals_fired.append("big_gap")
                    if is_numbered:
                        reasoning.signals_fired.append("numbered")
                    else:
                        reasoning.signals_fired.append(f"short({len(text)})")

                if tier == 0 and (
                    is_numbered
                    or is_chapter
                    or (is_bold and not ends_like_sentence)
                    or size_ratio >= 1.08
                ):
                    reasoning.signals_fired.append("style_candidate")

                reasoning.tier = tier

                guidance_delta = 0.0
                if guidance:
                    guidance_delta = self._apply_guidance_to_line(
                        avg_size, is_bold, guidance, body_size,
                    )
                    if guidance_delta > 0:
                        reasoning.matched_positive_example = True
                        reasoning.signals_fired.append(
                            f"positive_example(+{guidance_delta:.2f})"
                        )
                    elif guidance_delta < 0:
                        reasoning.matched_negative_example = True
                        reasoning.signals_fired.append(
                            f"negative_example({guidance_delta:.2f})"
                        )

                helper_candidate = self._auto_helper._make_heading_candidate(
                    page_number=page_num,
                    y_position=y_top_norm,
                    y_end=y_bottom_norm,
                    x_left=x_left / page_w,
                    text=text,
                    avg_size=avg_size,
                    is_bold=is_bold,
                    gap_pts=gap_above,
                    body_size=body_size,
                    is_all_caps=all_caps,
                    has_heavy_caps=has_heavy_caps,
                    near_top=effective_header <= y_top_norm <= 0.14,
                    detection_source=f"cv_tier{tier}" if tier > 0 else "cv_style_candidate",
                )

                candidates.append(CVHeadingCandidate(
                    page_number=page_num,
                    y_start=y_top_norm,
                    y_end=y_bottom_norm,
                    text=text,
                    font_size=avg_size,
                    is_bold=is_bold,
                    reasoning=reasoning,
                    detection_source=f"cv_tier{tier}" if tier > 0 else "cv_style_candidate",
                    helper_candidate=helper_candidate,
                    guidance_delta=guidance_delta,
                ))

        if not candidates:
            return []

        anchors = self._auto_helper._finalise_heading_candidates(
            [c.helper_candidate for c in candidates],
            body_size,
        )
        anchors = self._augment_with_strong_cv_fallbacks(anchors, candidates)

        headings: List[CVHeading] = []
        for anchor in anchors:
            matched = self._match_candidate_to_anchor(candidates, anchor.page_number, anchor.y_position, anchor.title)
            if matched is None:
                continue

            confidence = anchor.confidence or 0.0
            if matched.guidance_delta:
                confidence = max(0.0, min(1.0, confidence + matched.guidance_delta))

            reasoning = matched.reasoning
            self._append_helper_signals(reasoning, anchor)

            detection_source = matched.detection_source
            if matched.reasoning.tier == 0:
                detection_source = "cv_style_consistency"

            headings.append(CVHeading(
                page_number=anchor.page_number,
                y_start=anchor.y_position,
                y_end=matched.y_end,
                text=anchor.title,
                level=anchor.level,
                confidence=round(confidence, 3),
                reasoning=reasoning,
                font_size=matched.font_size,
                is_bold=matched.is_bold,
                detection_source=detection_source,
            ))

        return headings

    # ───────────────────────────────────────────────
    # Multi-line heading merge
    # ───────────────────────────────────────────────

    def _merge_multiline_headings(
        self,
        headings: List[CVHeading],
        body_size: float,
    ) -> List[CVHeading]:
        """
        Merge consecutive heading lines on same page, same level, close together.
        """
        if len(headings) < 2:
            return headings

        merged: List[CVHeading] = [headings[0]]

        for h in headings[1:]:
            prev = merged[-1]

            if (
                h.page_number == prev.page_number
                and h.level == prev.level
                and abs(h.font_size - prev.font_size) < 2.0
            ):
                gap = h.y_start - prev.y_end
                if gap < 0.025:  # ~2.5% of page height
                    prev.y_end = h.y_end
                    prev.text = prev.text + " " + h.text
                    prev.confidence = max(prev.confidence, h.confidence)
                    prev.reasoning.signals_fired.append("multi_line_merge")
                    continue

            merged.append(h)

        return merged

    # ───────────────────────────────────────────────
    # Bare number merge
    # ───────────────────────────────────────────────

    def _merge_bare_numbers(
        self,
        headings: List[CVHeading],
    ) -> List[CVHeading]:
        """
        If a heading is just a bare number (e.g. "3.1") and the next
        heading on the same page is close below, merge them.
        """
        if len(headings) < 2:
            return headings

        merged: List[CVHeading] = []
        skip_next = False

        for i, h in enumerate(headings):
            if skip_next:
                skip_next = False
                continue

            if i + 1 < len(headings) and _BARE_NUM_RE.match(h.text.strip()):
                next_h = headings[i + 1]
                if (
                    next_h.page_number == h.page_number
                    and next_h.y_start - h.y_end < 0.03
                ):
                    h.text = h.text.strip() + " " + next_h.text
                    h.y_end = next_h.y_end
                    h.confidence = max(h.confidence, next_h.confidence)
                    h.reasoning.signals_fired.append("bare_num_merge")
                    skip_next = True

            merged.append(h)

        return merged

    # ───────────────────────────────────────────────
    # Image-based heading bottom estimation
    # ───────────────────────────────────────────────

    def _find_heading_bottom(
        self,
        doc: fitz.Document,
        heading: CVHeading,
        body_size: float,
    ) -> float:
        """
        Estimate the true bottom of a heading using text blocks and pixel scan.
        Returns normalised y for the heading bottom.
        """
        page_idx = heading.page_number - 1
        if page_idx < 0 or page_idx >= doc.page_count:
            return heading.y_end

        page = doc[page_idx]
        page_h = page.rect.height

        # Text-based: look for text blocks that overlap the heading line
        heading_top_abs = heading.y_start * page_h
        heading_bottom_abs = heading.y_end * page_h
        scan_limit = heading_bottom_abs + body_size * 3
        best_text_bottom = heading_bottom_abs

        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        for block in blocks.get("blocks", []):
            if block.get("type", 0) == 1:
                continue
            for line_data in block.get("lines", []):
                bbox = line_data["bbox"]
                line_top, line_bottom = bbox[1], bbox[3]
                if (
                    abs(line_top - heading_top_abs) < body_size * 0.5
                    and line_bottom > best_text_bottom
                    and line_bottom < scan_limit
                ):
                    best_text_bottom = line_bottom

        text_bottom_norm = best_text_bottom / page_h

        # Image-based refinement: render heading area, scan for whitespace
        image_bottom = self._estimate_heading_bottom_from_image(
            page, heading.y_start, text_bottom_norm, page_h,
        )

        return max(text_bottom_norm, image_bottom)

    def _estimate_heading_bottom_from_image(
        self,
        page: fitz.Page,
        y_start_norm: float,
        y_text_bottom_norm: float,
        page_h: float,
    ) -> float:
        """
        Render heading area as pixmap, scan downward to find where
        content transitions to whitespace.
        """
        try:
            margin = 0.02
            y_start = max(0, y_start_norm - margin) * page_h
            y_end = min(1.0, y_text_bottom_norm + margin * 3) * page_h

            clip = fitz.Rect(0, y_start, page.rect.width, y_end)
            zoom = 2
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat, clip=clip)

            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            gray = np.array(img.convert("L"))

            # Scan from expected text bottom downward
            offset_y = max(0, y_start_norm - margin)
            text_bottom_px = int(
                (y_text_bottom_norm - offset_y) * page_h * zoom
            )
            text_bottom_px = min(text_bottom_px, gray.shape[0] - 1)

            threshold = 240
            for row_idx in range(text_bottom_px, gray.shape[0]):
                row = gray[row_idx, :]
                if np.min(row) >= threshold:
                    actual_bottom = offset_y + (row_idx / zoom) / page_h
                    return min(actual_bottom, 1.0)

            return y_text_bottom_norm

        except Exception:
            logger.debug("Image-based heading bottom estimation failed")
            return y_text_bottom_norm

    # ───────────────────────────────────────────────
    # Pixel-column scan (fff legacy inspired)
    # ───────────────────────────────────────────────

    def detect_section_boundaries_pixel(
        self,
        pdf_path: Path,
        page_number: int,
        strip_x_start: float = 0.07,
        strip_x_end: float = 0.09,
        filter_size: int = 27,
    ) -> List[float]:
        """
        fff-style pixel column scan: render thin vertical strip,
        apply min filter, detect black-to-white transitions.

        Returns normalised y positions of detected section boundaries.
        """
        try:
            with fitz.open(pdf_path) as doc:
                page_idx = page_number - 1
                if page_idx < 0 or page_idx >= doc.page_count:
                    return []

                page = doc[page_idx]
                zoom = 2
                mat = fitz.Matrix(zoom, zoom)
                pix = page.get_pixmap(matrix=mat)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

                w, h = img.size
                x_start_px = int(strip_x_start * w)
                x_end_px = int(strip_x_end * w)

                strip = img.crop((x_start_px, 0, x_end_px, h))
                strip = strip.filter(ImageFilter.MinFilter(filter_size))

                strip_w, strip_h = strip.size
                mid_x = strip_w // 2

                boundaries: List[float] = []
                prev_is_black = False

                # Convert full image to grayscale for row-level refinement
                full_gray = np.array(img.convert("L"))

                for y_px in range(strip_h):
                    px = strip.getpixel((mid_x, y_px))
                    is_black = px[0] < 50 and px[1] < 50 and px[2] < 50

                    if is_black and not prev_is_black:
                        # Refine: scan full-width rows upward for whitespace
                        refined_y = y_px
                        while refined_y > 0:
                            row = full_gray[refined_y, :]
                            if np.min(row) > 127:
                                break
                            refined_y -= 1

                        y_norm = refined_y / h
                        if self.HEADER_ZONE < y_norm < self.FOOTER_ZONE:
                            boundaries.append(round(y_norm, 4))

                    prev_is_black = is_black

                # Deduplicate close boundaries
                if boundaries:
                    deduped = [boundaries[0]]
                    for b in boundaries[1:]:
                        if b - deduped[-1] > 0.02:
                            deduped.append(b)
                    return deduped

                return boundaries

        except Exception:
            logger.debug("Pixel column scan failed for page %d", page_number)
            return []

    # ───────────────────────────────────────────────
    # Text extraction (cross-page)
    # ───────────────────────────────────────────────

    def _extract_text_in_region(
        self,
        doc: fitz.Document,
        start_page: int,
        start_y: float,
        end_page: int,
        end_y: float,
        header_footer: Optional[Dict[int, Tuple[float, float]]] = None,
    ) -> str:
        """Extract text from a region that may span multiple pages."""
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
            page_lines: List[str] = []
            blocks = page.get_text("dict", clip=clip, flags=fitz.TEXT_PRESERVE_WHITESPACE)
            header_band, footer_band = (0.0, 1.0)
            if header_footer:
                header_band, footer_band = header_footer.get(pn, (0.0, 1.0))

            for block in blocks.get("blocks", []):
                if block.get("type", 0) == 1:
                    continue
                for line_data in block.get("lines", []):
                    bbox = line_data.get("bbox", (0, 0, 0, 0))
                    line_top = bbox[1] / page_h if page_h > 0 else 0.0
                    line_bottom = bbox[3] / page_h if page_h > 0 else 0.0
                    if line_bottom <= header_band + 0.002 or line_top >= footer_band - 0.002:
                        continue
                    text = "".join(
                        span.get("text", "") for span in line_data.get("spans", [])
                    ).strip()
                    if text:
                        page_lines.append(text)
            if page_lines:
                parts.append("\n".join(page_lines))
        return "\n".join(parts)

    # ───────────────────────────────────────────────
    # Example guidance helpers
    # ───────────────────────────────────────────────

    def _apply_guidance_to_line(
        self,
        font_size: float,
        is_bold: bool,
        guidance: ExampleGuidance,
        body_size: float,
    ) -> float:
        """Check a candidate against positive/negative style profiles."""
        delta = 0.0

        for profile in guidance.positive_profiles:
            score = self._match_profile(font_size, is_bold, profile)
            if score > 0.6:
                delta += 0.15 * score
                break

        for profile in guidance.negative_profiles:
            score = self._match_profile(font_size, is_bold, profile)
            if score > 0.6:
                delta -= 0.20 * score
                break

        return round(delta, 3)

    @staticmethod
    def _match_profile(
        font_size: float,
        is_bold: bool,
        profile: VisualStyleProfile,
    ) -> float:
        """Score how well font properties match a style profile (0-1)."""
        matches = 0
        checks = 0

        if profile.font_size_range != (0.0, 0.0):
            checks += 1
            low, high = profile.font_size_range
            if low <= font_size <= high:
                matches += 1

        if profile.is_bold is not None:
            checks += 1
            if is_bold == profile.is_bold:
                matches += 1

        if checks == 0:
            return 0.0
        return matches / checks

    def _extract_style_from_region(
        self,
        doc: fitz.Document,
        region: Dict,
        body_size: float,
    ) -> Optional[VisualStyleProfile]:
        """Extract a visual style profile from a PDF region."""
        page_num = region.get("page_number", 1)
        page_idx = page_num - 1
        if page_idx < 0 or page_idx >= doc.page_count:
            return None

        page = doc[page_idx]
        page_h = page.rect.height
        page_w = page.rect.width

        x = region.get("x", 0) * page_w
        y = region.get("y", 0) * page_h
        w = region.get("width", 1) * page_w
        h = region.get("height", 0.1) * page_h

        clip = fitz.Rect(x, y, x + w, y + h)
        blocks = page.get_text("dict", clip=clip, flags=fitz.TEXT_PRESERVE_WHITESPACE)

        sizes: List[float] = []
        bold_count = 0
        total_spans = 0
        colors: Counter = Counter()

        for block in blocks.get("blocks", []):
            if block.get("type", 0) == 1:
                continue
            for line_data in block.get("lines", []):
                for span in line_data.get("spans", []):
                    text = span.get("text", "").strip()
                    if not text:
                        continue
                    sizes.append(span.get("size", 0))
                    if "bold" in span.get("font", "").lower() or (span.get("flags", 0) & (1 << 4)):
                        bold_count += 1
                    total_spans += 1
                    colors[span.get("color", 0)] += len(text)

        if not sizes:
            return None

        return VisualStyleProfile(
            font_size_range=(min(sizes), max(sizes)),
            is_bold=(bold_count > total_spans * 0.5) if total_spans > 0 else None,
            color=colors.most_common(1)[0][0] if colors else None,
            typical_width_ratio=region.get("width", 1),
        )

    # ───────────────────────────────────────────────
    # Coordinate helpers
    # ───────────────────────────────────────────────

    @staticmethod
    def _to_absolute_y(
        page_number: int, y_norm: float, page_heights: List[float],
    ) -> float:
        """Convert (page, normalised_y) to absolute y in a stacked document."""
        abs_y = sum(
            page_heights[i] for i in range(page_number - 1) if i < len(page_heights)
        )
        if page_number - 1 < len(page_heights):
            abs_y += y_norm * page_heights[page_number - 1]
        return abs_y

    @staticmethod
    def _compute_normalised_height(
        start_page: int, start_y: float, end_page: int, end_y: float,
    ) -> float:
        """Compute height in page-units for a span that may cross pages."""
        if start_page == end_page:
            return end_y - start_y
        return (1.0 - start_y) + (end_page - start_page - 1) + end_y

    @staticmethod
    def _normalise_text_key(text: str) -> str:
        return re.sub(r'\d+', '#', text.lower().strip())

    @staticmethod
    def _classify_alignment(x_left_norm: float, width_ratio: float) -> str:
        if 0.16 <= x_left_norm <= 0.42 and width_ratio < 0.60:
            return "center"
        if x_left_norm > 0.24:
            return "indented"
        return "left"

    @staticmethod
    def _ends_like_sentence(text: str) -> bool:
        return bool(_TRAILING_SENTENCE_PUNCT_RE.search(text.strip()))

    def _looks_like_inline_paragraph(
        self,
        text: str,
        size_ratio: float,
        width_ratio: float,
        gap_above: float,
        gap_below: float,
        body_size: float,
        is_bold: bool,
        is_numbered: bool,
        is_chapter: bool,
    ) -> bool:
        if is_numbered or is_chapter:
            return False
        if len(text) < 12:
            return False
        if not self._ends_like_sentence(text):
            return False
        if width_ratio < 0.38:
            return False
        if size_ratio >= 1.32 and not is_bold:
            return False
        compact_above = gap_above < body_size * 1.0
        compact_below = gap_below < body_size * 1.1
        if compact_above and compact_below:
            return True
        return size_ratio <= 1.10 and width_ratio >= 0.60

    @staticmethod
    def _append_helper_signals(reasoning: VisualReasoning, anchor) -> None:
        extras = [
            ("font_score", anchor.font_score),
            ("spacing_score", anchor.spacing_score),
            ("numbering_score", anchor.numbering_score),
            ("book_style", anchor.book_consistency_score),
        ]
        for label, value in extras:
            if value is None:
                continue
            token = f"{label}={value:.2f}"
            if token not in reasoning.signals_fired:
                reasoning.signals_fired.append(token)

    def _augment_with_strong_cv_fallbacks(
        self,
        anchors: List[HeadingAnchor],
        candidates: List[CVHeadingCandidate],
    ) -> List[HeadingAnchor]:
        augmented = list(anchors)

        for candidate in sorted(candidates, key=lambda item: (item.page_number, item.y_start)):
            if any(
                existing.page_number == candidate.page_number
                and abs(existing.y_position - candidate.y_start) < 0.045
                for existing in augmented
            ):
                continue

            helper = candidate.helper_candidate
            font_score = getattr(helper, "font_score", 0.0) or 0.0
            spacing_score = getattr(helper, "spacing_score", 0.0) or 0.0
            numbering_score = getattr(helper, "numbering_score", 0.0) or 0.0
            book_score = getattr(helper, "book_consistency_score", 0.0) or 0.0
            base_confidence = getattr(helper, "confidence", 0.0) or 0.0
            word_count = len(candidate.text.split())

            numbered_fallback = numbering_score >= 0.90 and spacing_score >= 0.30
            visual_fallback = (
                candidate.reasoning.tier in (1, 2, 4)
                and font_score >= 0.78
                and spacing_score >= 0.82
                and word_count <= 10
                and not candidate.reasoning.all_caps
            )
            consistent_subsection = (
                candidate.reasoning.tier in (2, 4)
                and font_score >= 0.76
                and spacing_score >= 0.90
                and book_score >= 0.45
                and word_count <= 6
                and not self._ends_like_sentence(candidate.text)
            )

            if not (numbered_fallback or visual_fallback or consistent_subsection):
                continue

            confidence = max(
                base_confidence,
                0.80 if numbered_fallback else 0.78,
            )

            augmented.append(HeadingAnchor(
                chapter_id=None,
                page_number=candidate.page_number,
                y_position=candidate.y_start,
                title=candidate.text,
                level=getattr(helper, "level", 2),
                heading_path=candidate.text,
                confidence=round(confidence, 3),
                font_score=round(font_score, 3),
                spacing_score=round(spacing_score, 3),
                numbering_score=round(numbering_score, 3),
                book_consistency_score=round(book_score, 3),
                detection_source=candidate.detection_source,
            ))

        augmented.sort(key=lambda anchor: (anchor.page_number, anchor.y_position))
        augmented = self._auto_helper._merge_heading_anchors(augmented)
        augmented = self._auto_helper._merge_bare_number_titles(
            augmented,
            [candidate.helper_candidate for candidate in candidates],
        )
        return self._enforce_cv_heading_hierarchy(augmented)

    def _enforce_cv_heading_hierarchy(
        self,
        headings: List[HeadingAnchor],
    ) -> List[HeadingAnchor]:
        cleaned: List[HeadingAnchor] = []
        seen_number_paths: set[Tuple[int, ...]] = set()

        for heading in headings:
            number_path = self._auto_helper._extract_heading_number_path(heading.title)
            if number_path:
                if len(number_path) > 1:
                    number_path = number_path[:3]
                    if len(number_path) >= 3 and number_path[:-1] not in seen_number_paths:
                        if (heading.confidence or 0.0) < 0.90:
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
                (heading.confidence or 0.0) >= 0.78
                and (heading.font_score or 0.0) >= 0.76
                and (heading.spacing_score or 0.0) >= 0.72
            ):
                heading.level = min(heading.level, 2)
                cleaned.append(heading)

        return cleaned

    @staticmethod
    def _match_candidate_to_anchor(
        candidates: List[CVHeadingCandidate],
        page_number: int,
        y_position: float,
        title: str,
    ) -> Optional[CVHeadingCandidate]:
        matches = [
            candidate for candidate in candidates
            if candidate.page_number == page_number
            and abs(candidate.y_start - y_position) < 0.06
        ]
        if not matches:
            return None

        title_lower = title.lower().strip()
        return min(
            matches,
            key=lambda candidate: (
                abs(candidate.y_start - y_position),
                0 if candidate.text.lower().strip() in title_lower or title_lower.startswith(candidate.text.lower().strip()) else 1,
                -candidate.font_size,
            ),
        )
