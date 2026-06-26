"""
Document Layout Analyzer
========================
Multi-stage semantic layout analysis for textbook PDFs.

Pipeline:
  Stage 1: Extract text lines with font metrics (PyMuPDF)
  Stage 2: Detect headers/footers by cross-page text repetition
  Stage 3: Score each line for heading probability (deterministic + calibration)
  Stage 4: Group consecutive body lines into paragraph blocks
  Stage 5: Merge multi-line headings
  Stage 6: Detect embedded images / figures

For digital PDFs, PyMuPDF provides exact font size, boldness, and coordinates —
far more reliable than OCR for structured textbooks.
"""

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from collections import Counter

import fitz
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class TextLine:
    """A text line extracted from the PDF with font metrics."""
    page_number: int
    y_top: float
    y_bottom: float
    x_left: float
    x_right: float
    y_top_norm: float
    y_bottom_norm: float
    x_left_norm: float
    x_right_norm: float
    text: str
    font_size: float
    is_bold: bool
    font_name: str
    color: int = 0   # dominant span color as 0xRRGGBB int (0 = black)


@dataclass
class LayoutBlock:
    """A semantic block on a page."""
    page_number: int
    y_start: float      # normalised 0-1
    y_end: float
    x_start: float
    x_end: float
    block_type: str      # heading, subheading, paragraph, figure, footer, header, page_number
    text: str
    font_size: float
    is_bold: bool
    heading_score: float = 0.0
    level: int = 0


_HEADING_PATTERNS: List[Tuple[re.Pattern, float]] = [
    (re.compile(r'^Chapter\s+\d', re.IGNORECASE), 0.25),
    (re.compile(r'^CHAPTER\s+\d', re.IGNORECASE), 0.25),
    (re.compile(r'^Part\s+[IVX\d]', re.IGNORECASE), 0.25),
    (re.compile(r'^\d+\.\d+\.\d+\s+\S'), 0.18),
    (re.compile(r'^\d+\.\d+\s+[A-Z]'), 0.20),
    (re.compile(r'^\d+\s+[A-Z][a-z]'), 0.20),
    (re.compile(
        r'^(Definition|Theorem|Lemma|Corollary|Proposition|Example|Proof|'
        r'Remark|Exercise|Problem|Summary|Appendix|Bibliography|References|'
        r'Index|Preface|Introduction|Conclusion)\b',
        re.IGNORECASE,
    ), 0.18),
]
_INTERNAL_LABEL_RE = re.compile(
    r'^(definition|example|theorem|proof|remark|exercise|problem|'
    r'lemma|corollary|proposition|note|solution)\b',
    re.IGNORECASE,
)

_PAGE_NUMBER_RE = re.compile(r'^[ivxlcdm]+$|^\d{1,4}$', re.IGNORECASE)
# Running header heuristic: line ends with a bare page number (e.g. "9.3 Paging 365")
_INLINE_PAGE_NUMBER_RE = re.compile(r'\s+\d{1,4}\s*$')


class DocumentLayoutAnalyzer:
    """
    Multi-stage semantic layout analyzer for textbook PDFs.
    Uses PyMuPDF text extraction for font metrics + deterministic scoring.
    """

    HEADING_THRESHOLD = 0.38
    MAJOR_HEADING_THRESHOLD = 0.55
    HEADER_ZONE = 0.12          # wider zone to capture running headers at various margins
    FOOTER_ZONE = 0.88          # wider zone to capture running footers at various margins
    FONT_SIZE_TOLERANCE = 0.6   # points
    ALIGNMENT_TOLERANCE = 0.05  # normalised page width
    GAP_MERGE_FACTOR = 2.0      # max gap / median for paragraph merge

    def __init__(self):
        self._body_font_size: float = 10.0
        self._body_font_name: str = ""
        self._median_line_gap: float = 0.012
        self._header_y_keys: Set[int] = set()
        self._footer_y_keys: Set[int] = set()
        self._calibrated_sizes: Optional[List[float]] = None
        self._calibrated_bold: Optional[bool] = None
        self._calibrated_colors: Optional[List[int]] = None   # 0xRRGGBB heading colors
        self._body_color: int = 0                             # most common text color

    def set_heading_calibration(
        self,
        heading_font_sizes: List[float],
        heading_is_bold: Optional[bool] = None,
        heading_colors: Optional[List[int]] = None,
    ) -> None:
        """Set heading detection parameters extracted from user calibration."""
        self._calibrated_sizes = heading_font_sizes if heading_font_sizes else None
        self._calibrated_bold = heading_is_bold
        self._calibrated_colors = heading_colors if heading_colors else None

    # ── Public API ────────────────────────────────────────────

    def analyze_document(
        self,
        pdf_path: Path,
        page_range: Optional[Tuple[int, int]] = None,
    ) -> Dict[int, List[LayoutBlock]]:
        """
        Full multi-stage layout analysis.
        Returns ``{page_number: [LayoutBlock, ...]}`` sorted by y position.
        """
        with fitz.open(pdf_path) as doc:
            start = (page_range[0] - 1) if page_range else 0
            end = page_range[1] if page_range else doc.page_count
            start = max(0, start)
            end = min(doc.page_count, end)

            all_lines = self._extract_lines(doc, start, end)
            if not all_lines:
                return {}

            self._detect_body_font(all_lines)
            self._compute_median_line_gap(all_lines)
            self._detect_headers_footers(all_lines)

            result: Dict[int, List[LayoutBlock]] = {}
            for page_num in sorted(all_lines.keys()):
                page_idx = page_num - 1
                blocks = self._classify_page(all_lines[page_num])

                # Merge same-line blocks and multi-line headings
                blocks = self._merge_same_line_blocks(blocks)
                blocks = self._merge_consecutive_headings(blocks)

                # Add embedded images from PyMuPDF
                if page_idx < doc.page_count:
                    page = doc[page_idx]
                    figures = self._detect_figures(page, page_num)
                    blocks.extend(figures)

                blocks.sort(key=lambda b: b.y_start)
                result[page_num] = blocks

        logger.info(
            "Layout analysis complete: %d pages, body=%.1fpt '%s', median_gap=%.4f",
            len(result), self._body_font_size, self._body_font_name,
            self._median_line_gap,
        )
        return result

    # ── Stage 1: Text extraction ──────────────────────────────

    def _extract_lines(
        self, doc: fitz.Document, start: int, end: int
    ) -> Dict[int, List[TextLine]]:
        result: Dict[int, List[TextLine]] = {}

        for page_idx in range(start, end):
            page = doc[page_idx]
            page_h = page.rect.height
            page_w = page.rect.width
            if page_h <= 0 or page_w <= 0:
                continue

            page_num = page_idx + 1
            lines: List[TextLine] = []
            blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)

            for block in blocks.get("blocks", []):
                if block.get("type", 0) == 1:
                    continue
                for line in block.get("lines", []):
                    spans = line.get("spans", [])
                    if not spans:
                        continue
                    text = "".join(s.get("text", "") for s in spans).strip()
                    if not text:
                        continue

                    bbox = line["bbox"]

                    # Weighted font size by span length
                    total_len = sum(len(s.get("text", "")) for s in spans) or 1
                    w_size = sum(
                        s.get("size", 0) * len(s.get("text", ""))
                        for s in spans
                    ) / total_len

                    # Dominant span for bold / font name / color
                    is_bold = False
                    dominant_font = ""
                    dominant_color = 0
                    max_span_len = 0
                    for s in spans:
                        slen = len(s.get("text", ""))
                        if slen > max_span_len:
                            max_span_len = slen
                            dominant_font = s.get("font", "")
                            flags = s.get("flags", 0)
                            is_bold = bool(flags & (1 << 4))
                            dominant_color = s.get("color", 0) or 0

                    if not is_bold and dominant_font:
                        fn_lower = dominant_font.lower()
                        is_bold = any(
                            w in fn_lower
                            for w in ("bold", "heavy", "black", "demibold", "semibold")
                        )

                    lines.append(TextLine(
                        page_number=page_num,
                        y_top=bbox[1],
                        y_bottom=bbox[3],
                        x_left=bbox[0],
                        x_right=bbox[2],
                        y_top_norm=bbox[1] / page_h,
                        y_bottom_norm=bbox[3] / page_h,
                        x_left_norm=bbox[0] / page_w,
                        x_right_norm=bbox[2] / page_w,
                        text=text,
                        font_size=round(w_size, 1),
                        is_bold=is_bold,
                        font_name=dominant_font,
                        color=dominant_color,
                    ))

            lines.sort(key=lambda l: (l.y_top_norm, l.x_left_norm))
            if lines:
                result[page_num] = lines

        return result

    # ── Body font detection ───────────────────────────────────

    def _detect_body_font(self, all_lines: Dict[int, List[TextLine]]) -> None:
        size_counts: Counter = Counter()
        font_counts: Counter = Counter()
        color_counts: Counter = Counter()
        for lines in all_lines.values():
            for line in lines:
                weight = len(line.text)
                size_counts[line.font_size] += weight
                if line.font_name:
                    font_counts[line.font_name] += weight
                color_counts[line.color] += weight

        if size_counts:
            self._body_font_size = size_counts.most_common(1)[0][0]
        if font_counts:
            self._body_font_name = font_counts.most_common(1)[0][0]
        if color_counts:
            self._body_color = color_counts.most_common(1)[0][0]

    def _compute_median_line_gap(self, all_lines: Dict[int, List[TextLine]]) -> None:
        gaps: List[float] = []
        for lines in all_lines.values():
            for i in range(1, len(lines)):
                gap = lines[i].y_top_norm - lines[i - 1].y_bottom_norm
                if 0 < gap < 0.08:
                    gaps.append(gap)
        self._median_line_gap = float(np.median(gaps)) if gaps else 0.012

    # ── Stage 2: Header / footer detection ────────────────────

    def _detect_headers_footers(self, all_lines: Dict[int, List[TextLine]]) -> None:
        self._header_y_keys = set()
        self._footer_y_keys = set()

        if len(all_lines) < 3:
            return

        total_pages = len(all_lines)
        # Lower threshold so per-chapter/section running headers are detected
        # even when they only appear on ~15 % of pages (one chapter's worth).
        min_pages = max(2, int(total_pages * 0.15))

        # Text-based repetition detection
        header_texts: Dict[str, List[float]] = {}
        footer_texts: Dict[str, List[float]] = {}

        for lines in all_lines.values():
            for line in lines:
                clean = re.sub(r'\d+', '#', line.text.strip().lower())
                if len(clean) < 2:
                    continue
                if line.y_top_norm < self.HEADER_ZONE:
                    header_texts.setdefault(clean, []).append(line.y_top_norm)
                elif line.y_bottom_norm > self.FOOTER_ZONE:
                    footer_texts.setdefault(clean, []).append(line.y_top_norm)

        for text, ys in header_texts.items():
            if len(ys) >= min_pages:
                self._header_y_keys.add(int(round(float(np.median(ys)), 3) * 1000))

        for text, ys in footer_texts.items():
            if len(ys) >= min_pages:
                self._footer_y_keys.add(int(round(float(np.median(ys)), 3) * 1000))

        # Position-based detection: if text appears at consistent Y across
        # many pages (even with different content), mark that Y as header/footer.
        # Textbook running headers change per section but keep the same Y.
        header_y_per_page: Dict[int, List[float]] = {}
        footer_y_per_page: Dict[int, List[float]] = {}
        for page_num, lines in all_lines.items():
            for line in lines:
                if line.y_top_norm < self.HEADER_ZONE:
                    header_y_per_page.setdefault(page_num, []).append(line.y_top_norm)
                elif line.y_bottom_norm > self.FOOTER_ZONE:
                    footer_y_per_page.setdefault(page_num, []).append(line.y_top_norm)

        if len(header_y_per_page) >= min_pages:
            all_ys = [y for ys in header_y_per_page.values() for y in ys]
            if all_ys:
                self._header_y_keys.add(int(round(float(np.median(all_ys)), 3) * 1000))

        if len(footer_y_per_page) >= min_pages:
            all_ys = [y for ys in footer_y_per_page.values() for y in ys]
            if all_ys:
                self._footer_y_keys.add(int(round(float(np.median(all_ys)), 3) * 1000))

    def _is_header_footer(self, line: TextLine) -> Optional[str]:
        if line.y_top_norm < self.HEADER_ZONE:
            y_key = int(round(line.y_top_norm, 3) * 1000)
            if self._header_y_keys:
                for hk in self._header_y_keys:
                    # Wider tolerance (0.020) to handle slight per-page variation
                    if abs(y_key - hk) < 20:
                        return "header"
            if _PAGE_NUMBER_RE.match(line.text.strip()):
                return "page_number"
            # Fallback pattern: "Section Title 365" – text ending with a bare page
            # number is almost certainly a running header, not a real section heading.
            stripped = line.text.strip()
            if _INLINE_PAGE_NUMBER_RE.search(stripped) and any(c.isalpha() for c in stripped):
                return "header"

        if line.y_bottom_norm > self.FOOTER_ZONE:
            y_key = int(round(line.y_top_norm, 3) * 1000)
            if self._footer_y_keys:
                for fk in self._footer_y_keys:
                    if abs(y_key - fk) < 20:
                        return "footer"
            if _PAGE_NUMBER_RE.match(line.text.strip()):
                return "page_number"

        return None

    # ── Stage 3: Heading scoring ──────────────────────────────

    @staticmethod
    def _color_is_dark(color: int) -> bool:
        """Return True if an 0xRRGGBB color is near-black (body text)."""
        r = (color >> 16) & 0xFF
        g = (color >> 8) & 0xFF
        b = color & 0xFF
        # Luminance approximation; body text is typically <40 on all channels
        return r < 50 and g < 50 and b < 50

    @staticmethod
    def _color_distance(c1: int, c2: int) -> float:
        """Euclidean distance in RGB space (0–441 range)."""
        r1, g1, b1 = (c1 >> 16) & 0xFF, (c1 >> 8) & 0xFF, c1 & 0xFF
        r2, g2, b2 = (c2 >> 16) & 0xFF, (c2 >> 8) & 0xFF, c2 & 0xFF
        return ((r1 - r2) ** 2 + (g1 - g2) ** 2 + (b1 - b2) ** 2) ** 0.5

    def _score_heading(
        self,
        line: TextLine,
        prev_line: Optional[TextLine],
        next_line: Optional[TextLine],
    ) -> float:
        """
        Heading probability based on font metrics, color, whitespace, and patterns.

        Core signals (visual — high weight):
          calibration size+bold+color match  0 – 0.70 (combined)
          font_size ratio vs body            0 – 0.35
          boldness                           0 | 0.20
          non-body color                     0 – 0.25

        Supporting signals (lower weight):
          whitespace above                   0 – 0.22
          text length                        0 – 0.08
          numbering/keyword pattern          0 – 0.12  (reduced; fires on running headers)
        """
        score = 0.0
        stripped = line.text.strip()

        # ── Visual signal 1: Font size ratio ──────────────────────────────────
        if self._body_font_size > 0:
            ratio = line.font_size / self._body_font_size
            if ratio > 1.8:
                score += 0.35
            elif ratio > 1.4:
                score += 0.30
            elif ratio > 1.2:
                score += 0.25
            elif ratio > 1.1:
                score += 0.18
            elif ratio > 1.05:
                score += 0.10

        # ── Visual signal 2: Boldness ──────────────────────────────────────────
        if line.is_bold:
            score += 0.20

        # ── Visual signal 3: Non-body color ───────────────────────────────────
        # If a line is rendered in a non-black color it is almost certainly a
        # styled heading, not body text or a running header (which share body color).
        line_is_dark = self._color_is_dark(line.color)
        body_is_dark = self._color_is_dark(self._body_color)
        if not line_is_dark and body_is_dark:
            # Colored text in a book with black body text → very strong heading signal
            score += 0.25
        elif not line_is_dark and not body_is_dark:
            # Both colored: useful only if this line's color differs from body color
            if self._color_distance(line.color, self._body_color) > 40:
                score += 0.15

        # ── Visual signal 4: Calibration match (size + bold + color) ──────────
        # When the user has drawn calibration examples, match on the exact visual
        # fingerprint they demonstrated: font size, bold flag, and color.
        # This is the strongest possible signal — all three matching = +0.45.
        if self._calibrated_sizes:
            size_match = any(
                abs(line.font_size - cs) < 1.5 and abs(cs - self._body_font_size) > 0.5
                for cs in self._calibrated_sizes
            )
            if size_match:
                cal_bonus = 0.30  # size alone
                # Bold matches calibration
                if self._calibrated_bold is not None and line.is_bold == self._calibrated_bold:
                    cal_bonus += 0.08
                # Color matches one of the calibrated heading colors
                if self._calibrated_colors:
                    for cc in self._calibrated_colors:
                        if self._color_distance(line.color, cc) < 40:
                            cal_bonus += 0.07
                            break
                score += cal_bonus

        # ── Supporting signal: Whitespace above ───────────────────────────────
        if prev_line is not None and self._median_line_gap > 0:
            gap = line.y_top_norm - prev_line.y_bottom_norm
            gap_ratio = gap / self._median_line_gap
            if gap_ratio > 5.0:
                score += 0.22
            elif gap_ratio > 3.0:
                score += 0.18
            elif gap_ratio > 2.0:
                score += 0.12
            elif gap_ratio > 1.5:
                score += 0.08
        elif prev_line is None:
            score += 0.05

        # ── Supporting signal: Short text ─────────────────────────────────────
        text_len = len(stripped)
        if text_len < 40:
            score += 0.08
        elif text_len < 70:
            score += 0.04

        # ── Supporting signal: Numbering / keyword patterns ───────────────────
        # Reduced from 0.25 → 0.12 because section-numbered running headers also
        # match these patterns. Only useful as a tie-breaker after visual signals.
        for pattern, bonus in _HEADING_PATTERNS:
            if pattern.match(stripped):
                score += bonus * 0.5   # half weight
                break

        # Internal textbook labels are semantic blocks, not navigation headings.
        # Only exceptionally strong visual evidence should let them through.
        if _INTERNAL_LABEL_RE.match(stripped):
            ratio = (line.font_size / self._body_font_size) if self._body_font_size > 0 else 1.0
            if not (ratio >= 1.8 and line.is_bold):
                score = min(score, self.HEADING_THRESHOLD - 0.06)

        # ── Running-header suppression ─────────────────────────────────────────
        if self._header_y_keys and line.y_top_norm < self.HEADER_ZONE:
            score -= 0.55
        elif self._footer_y_keys and line.y_bottom_norm > self.FOOTER_ZONE:
            score -= 0.40

        return min(1.0, max(0.0, score))

    def _estimate_level(self, line: TextLine) -> int:
        if self._body_font_size <= 0:
            return 1
        ratio = line.font_size / self._body_font_size
        stripped = line.text.strip()
        if re.match(r'^Chapter\s', stripped, re.IGNORECASE) or re.match(r'^Part\s', stripped, re.IGNORECASE):
            return 0
        if re.match(r'^\d+\.\d+\.\d+', stripped):
            return 3
        if re.match(r'^\d+\.\d+', stripped):
            return 2
        if ratio > 1.8:
            return 0
        if ratio > 1.3:
            return 1
        if ratio > 1.1:
            return 2
        return 3

    # ── Stage 4-5: Page classification ────────────────────────

    def _classify_page(self, lines: List[TextLine]) -> List[LayoutBlock]:
        if not lines:
            return []

        blocks: List[LayoutBlock] = []
        body_lines: List[TextLine] = []

        for i, line in enumerate(lines):
            prev = lines[i - 1] if i > 0 else None
            next_ = lines[i + 1] if i < len(lines) - 1 else None

            # Header / footer / page number detection
            hf = self._is_header_footer(line)
            if hf:
                if body_lines:
                    blocks.extend(self._group_paragraphs(body_lines))
                    body_lines = []
                blocks.append(LayoutBlock(
                    page_number=line.page_number,
                    y_start=line.y_top_norm,
                    y_end=line.y_bottom_norm,
                    x_start=line.x_left_norm,
                    x_end=line.x_right_norm,
                    block_type=hf,
                    text=line.text,
                    font_size=line.font_size,
                    is_bold=line.is_bold,
                ))
                continue

            # Standalone page numbers anywhere
            stripped = line.text.strip()
            if _PAGE_NUMBER_RE.match(stripped) and len(stripped) <= 4:
                if body_lines:
                    blocks.extend(self._group_paragraphs(body_lines))
                    body_lines = []
                blocks.append(LayoutBlock(
                    page_number=line.page_number,
                    y_start=line.y_top_norm,
                    y_end=line.y_bottom_norm,
                    x_start=line.x_left_norm,
                    x_end=line.x_right_norm,
                    block_type="page_number",
                    text=stripped,
                    font_size=line.font_size,
                    is_bold=line.is_bold,
                ))
                continue

            # Heading scoring
            h_score = self._score_heading(line, prev, next_)
            if h_score >= self.HEADING_THRESHOLD:
                if body_lines:
                    blocks.extend(self._group_paragraphs(body_lines))
                    body_lines = []
                level = self._estimate_level(line)
                btype = "heading" if h_score >= self.MAJOR_HEADING_THRESHOLD else "subheading"
                blocks.append(LayoutBlock(
                    page_number=line.page_number,
                    y_start=line.y_top_norm,
                    y_end=line.y_bottom_norm,
                    x_start=line.x_left_norm,
                    x_end=line.x_right_norm,
                    block_type=btype,
                    text=line.text,
                    font_size=line.font_size,
                    is_bold=line.is_bold,
                    heading_score=round(h_score, 3),
                    level=level,
                ))
            else:
                body_lines.append(line)

        if body_lines:
            blocks.extend(self._group_paragraphs(body_lines))

        return blocks

    # ── Paragraph grouping ────────────────────────────────────

    def _group_paragraphs(self, lines: List[TextLine]) -> List[LayoutBlock]:
        """
        Group consecutive body lines into paragraph blocks.
        Lines merge if they share font size, alignment, and spacing.
        """
        if not lines:
            return []

        groups: List[List[TextLine]] = [[lines[0]]]

        for line in lines[1:]:
            prev = groups[-1][-1]
            same_font = abs(line.font_size - prev.font_size) < self.FONT_SIZE_TOLERANCE
            same_align = abs(line.x_left_norm - prev.x_left_norm) < self.ALIGNMENT_TOLERANCE
            gap = line.y_top_norm - prev.y_bottom_norm
            normal_gap = (
                gap < self._median_line_gap * self.GAP_MERGE_FACTOR
                if self._median_line_gap > 0
                else gap < 0.03
            )

            if same_font and same_align and normal_gap and gap >= -0.005:
                groups[-1].append(line)
            else:
                groups.append([line])

        blocks: List[LayoutBlock] = []
        for group in groups:
            text = " ".join(l.text for l in group)
            blocks.append(LayoutBlock(
                page_number=group[0].page_number,
                y_start=group[0].y_top_norm,
                y_end=group[-1].y_bottom_norm,
                x_start=min(l.x_left_norm for l in group),
                x_end=max(l.x_right_norm for l in group),
                block_type="paragraph",
                text=text[:500],
                font_size=group[0].font_size,
                is_bold=group[0].is_bold,
            ))

        return blocks

    # ── Same-line block merge ────────────────────────────────

    @staticmethod
    def _merge_same_line_blocks(blocks: List[LayoutBlock]) -> List[LayoutBlock]:
        """
        Merge blocks at the same y-position on the same page.
        Handles PyMuPDF splitting "3.1 Process Concept" into separate entries
        for "3.1" and "Process Concept" at the same y.
        """
        if len(blocks) < 2:
            return blocks

        merged: List[LayoutBlock] = [blocks[0]]
        for blk in blocks[1:]:
            prev = merged[-1]
            same_y = abs(blk.y_start - prev.y_start) < 0.005
            same_type = blk.block_type == prev.block_type
            if same_y and same_type and blk.page_number == prev.page_number:
                merged[-1] = LayoutBlock(
                    page_number=prev.page_number,
                    y_start=min(prev.y_start, blk.y_start),
                    y_end=max(prev.y_end, blk.y_end),
                    x_start=min(prev.x_start, blk.x_start),
                    x_end=max(prev.x_end, blk.x_end),
                    block_type=prev.block_type,
                    text=(prev.text + " " + blk.text).strip()[:500],
                    font_size=max(prev.font_size, blk.font_size),
                    is_bold=prev.is_bold or blk.is_bold,
                    heading_score=max(prev.heading_score, blk.heading_score),
                    level=min(prev.level, blk.level),
                )
            else:
                merged.append(blk)
        return merged

    # ── Multi-line heading merge ──────────────────────────────

    def _merge_consecutive_headings(self, blocks: List[LayoutBlock]) -> List[LayoutBlock]:
        """
        Merge:
        1. Consecutive heading blocks with matching font → one heading
        2. A heading followed by a same-y-position paragraph → absorb title text
           (handles "3.1.1" + "The Process" on the same visual line)
        """
        if not blocks:
            return blocks

        merged: List[LayoutBlock] = [blocks[0]]

        for blk in blocks[1:]:
            prev = merged[-1]

            # Same visual line: heading + paragraph at same y → merge into heading
            same_y = abs(blk.y_start - prev.y_start) < 0.005
            if (
                prev.block_type in ("heading", "subheading")
                and blk.block_type == "paragraph"
                and same_y
                and abs(blk.font_size - prev.font_size) < self.FONT_SIZE_TOLERANCE
            ):
                merged[-1] = LayoutBlock(
                    page_number=prev.page_number,
                    y_start=prev.y_start,
                    y_end=max(prev.y_end, blk.y_end),
                    x_start=min(prev.x_start, blk.x_start),
                    x_end=max(prev.x_end, blk.x_end),
                    block_type=prev.block_type,
                    text=(prev.text + " " + blk.text).strip()[:500],
                    font_size=prev.font_size,
                    is_bold=prev.is_bold or blk.is_bold,
                    heading_score=prev.heading_score,
                    level=prev.level,
                )
                continue

            # Consecutive headings with same font → merge
            both_heading = (
                prev.block_type in ("heading", "subheading")
                and blk.block_type in ("heading", "subheading")
            )
            same_font = abs(blk.font_size - prev.font_size) < self.FONT_SIZE_TOLERANCE
            close = (blk.y_start - prev.y_end) < self._median_line_gap * 2.5

            if both_heading and same_font and close:
                merged[-1] = LayoutBlock(
                    page_number=prev.page_number,
                    y_start=prev.y_start,
                    y_end=blk.y_end,
                    x_start=min(prev.x_start, blk.x_start),
                    x_end=max(prev.x_end, blk.x_end),
                    block_type=prev.block_type,
                    text=(prev.text + " " + blk.text)[:500],
                    font_size=prev.font_size,
                    is_bold=prev.is_bold or blk.is_bold,
                    heading_score=max(prev.heading_score, blk.heading_score),
                    level=min(prev.level, blk.level),
                )
            else:
                merged.append(blk)

        return merged

    # ── Figure detection (PyMuPDF image blocks) ───────────────

    def _detect_figures(self, page: fitz.Page, page_num: int) -> List[LayoutBlock]:
        page_h = page.rect.height
        page_w = page.rect.width
        if page_h <= 0 or page_w <= 0:
            return []

        figures: List[LayoutBlock] = []
        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)

        for block in blocks.get("blocks", []):
            if block.get("type", 0) != 1:
                continue
            bbox = block.get("bbox", (0, 0, 0, 0))
            h_norm = (bbox[3] - bbox[1]) / page_h
            if h_norm < 0.02:
                continue
            figures.append(LayoutBlock(
                page_number=page_num,
                y_start=bbox[1] / page_h,
                y_end=bbox[3] / page_h,
                x_start=bbox[0] / page_w,
                x_end=bbox[2] / page_w,
                block_type="figure",
                text="[figure]",
                font_size=0,
                is_bold=False,
            ))

        return figures

    # ── Convenience ───────────────────────────────────────────

    @property
    def body_font_size(self) -> float:
        return self._body_font_size

    @property
    def body_font_name(self) -> str:
        return self._body_font_name
