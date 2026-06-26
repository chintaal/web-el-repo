"""
Caption Associator — Figure-Caption Intelligence
=================================================
Associates captions with detected figures using multi-signal scoring.

Handles captions:
  - Below image (most common)
  - Above image
  - Side-aligned
  - Split across multiple lines

Scoring signals:
  - Nearest text block distance
  - Font size difference (captions often smaller/italic)
  - Alignment consistency
  - Caption keyword presence (Figure, Fig., Table, etc.)
  - Numbering continuity
"""

import logging
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from app.modules.tb.services.figure_detector import FigureRegion
from app.modules.tb.services.heading_detector import TextBlockInfo

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Caption patterns
# ─────────────────────────────────────────────

_CAPTION_KEYWORD_RE = re.compile(
    r'^(fig(?:ure)?|plate|diagram|illustration|chart|'
    r'table|tab|exhibit|photo|image|map|drawing|sketch|graph|'
    r'scheme|panel|plot)\s*\.?\s*(\d+(?:\.\d+)*)',
    re.IGNORECASE,
)

_CAPTION_CONTINUATION_RE = re.compile(
    r'^[a-z]|^\(|^[,;:]|^—|^–',
)

# Maximum distance (normalized) between figure and candidate caption
_MAX_CAPTION_DISTANCE = 0.08

# Font size thresholds for caption detection
_CAPTION_FONT_RATIO_MIN = 0.7   # captions ≥ 70% of body size
_CAPTION_FONT_RATIO_MAX = 1.05  # captions ≤ 105% of body size


@dataclass
class CaptionCandidate:
    """A text block that might be a caption."""
    block: TextBlockInfo
    block_index: int
    is_above: bool           # True if above figure, False if below
    distance: float          # vertical distance to figure (normalized)
    keyword_score: float     # 0-1 from caption keyword matching
    font_score: float        # 0-1 from font size analysis
    alignment_score: float   # 0-1 from alignment with figure
    total_score: float = 0.0

    @property
    def text(self) -> str:
        return self.block.text


def _score_caption_keyword(text: str) -> float:
    """Score how much a text block looks like a caption based on keywords."""
    stripped = text.strip()

    # Direct caption keyword match
    if _CAPTION_KEYWORD_RE.match(stripped):
        return 1.0

    # Partial match (keyword somewhere in text)
    lower = stripped.lower()
    if any(kw in lower for kw in ('figure', 'fig.', 'table', 'plate', 'diagram')):
        return 0.6

    # Source/note lines often associated with figures
    if lower.startswith(('source:', 'note:', 'notes:')):
        return 0.3

    return 0.0


def _score_caption_font(
    block: TextBlockInfo,
    body_font_size: float,
) -> float:
    """Score based on font characteristics typical of captions."""
    if body_font_size <= 0:
        return 0.5

    ratio = block.font_size / body_font_size
    score = 0.0

    # Captions are typically slightly smaller than body text
    if _CAPTION_FONT_RATIO_MIN <= ratio <= _CAPTION_FONT_RATIO_MAX:
        score = 0.6
        # Smaller font is more caption-like
        if ratio < 0.95:
            score = 0.8
        if ratio < 0.85:
            score = 0.9

    # Italic detection via font name (common for captions)
    if block.font_name:
        fn_lower = block.font_name.lower()
        if 'italic' in fn_lower or 'oblique' in fn_lower:
            score = min(1.0, score + 0.15)

    # Bold captions are less common but exist
    if block.is_bold and ratio < 1.0:
        score = min(1.0, score + 0.05)

    return score


def _score_caption_alignment(
    block: TextBlockInfo,
    figure: FigureRegion,
) -> float:
    """Score how well a text block aligns with a figure region."""
    score = 0.0

    # Horizontal center alignment
    fig_center = (figure.x_start + figure.x_end) / 2
    block_center = (block.x_left + block.x_right) / 2
    center_diff = abs(fig_center - block_center)

    if center_diff < 0.05:
        score += 0.5
    elif center_diff < 0.10:
        score += 0.3
    elif center_diff < 0.20:
        score += 0.1

    # Left-edge alignment
    left_diff = abs(block.x_left - figure.x_start)
    if left_diff < 0.03:
        score += 0.3
    elif left_diff < 0.08:
        score += 0.15

    # Width similarity
    block_width = block.x_right - block.x_left
    if figure.width > 0:
        width_ratio = block_width / figure.width
        if 0.3 <= width_ratio <= 1.2:
            score += 0.2

    return min(1.0, score)


def associate_captions(
    figures: List[FigureRegion],
    text_blocks: List[TextBlockInfo],
    body_font_size: float = 10.0,
) -> List[FigureRegion]:
    """
    Associate captions with figures on a single page.

    For each figure, scores all nearby text blocks and picks the best
    caption candidate. Handles both above-figure and below-figure captions.

    Returns figures with caption field populated.
    """
    if not figures or not text_blocks:
        return figures

    # Sort text blocks by y position
    sorted_blocks = sorted(text_blocks, key=lambda b: b.y_top)

    for figure in figures:
        best_candidate: Optional[CaptionCandidate] = None
        best_score = 0.0

        for idx, block in enumerate(sorted_blocks):
            # Must be on the same page
            if block.page_number != figure.page_number:
                continue

            # Determine if above or below figure
            block_center_y = (block.y_top + block.y_bottom) / 2
            fig_center_y = (figure.y_start + figure.y_end) / 2

            if block_center_y < fig_center_y:
                # Above figure
                distance = figure.y_start - block.y_bottom
                is_above = True
            else:
                # Below figure
                distance = block.y_top - figure.y_end
                is_above = False

            # Skip distant blocks
            if distance > _MAX_CAPTION_DISTANCE or distance < -0.01:
                continue

            # Skip blocks that are inside the figure
            if block.y_top >= figure.y_start and block.y_bottom <= figure.y_end:
                continue

            # Score this candidate
            keyword_score = _score_caption_keyword(block.text)
            font_score = _score_caption_font(block, body_font_size)
            align_score = _score_caption_alignment(block, figure)

            # Distance score (closer = better)
            abs_distance = max(0, distance)
            distance_score = max(0, 1.0 - abs_distance / _MAX_CAPTION_DISTANCE)

            # Weighted total
            total = (
                keyword_score * 0.40
                + font_score * 0.15
                + align_score * 0.15
                + distance_score * 0.30
            )

            # Below-figure captions are more common
            if not is_above:
                total *= 1.05

            # Strong keyword match overrides distance concerns
            if keyword_score >= 0.8 and abs_distance < _MAX_CAPTION_DISTANCE:
                total = max(total, 0.70)

            candidate = CaptionCandidate(
                block=block,
                block_index=idx,
                is_above=is_above,
                distance=distance,
                keyword_score=keyword_score,
                font_score=font_score,
                alignment_score=align_score,
                total_score=total,
            )

            if total > best_score:
                best_score = total
                best_candidate = candidate

        if best_candidate and best_score >= 0.30:
            caption_text = best_candidate.text.strip()

            # Try to merge continuation lines
            caption_text = _merge_caption_lines(
                best_candidate, sorted_blocks, body_font_size,
            )

            figure.caption = caption_text
            figure.caption_above = best_candidate.is_above

    return figures


def _merge_caption_lines(
    caption_candidate: CaptionCandidate,
    sorted_blocks: List[TextBlockInfo],
    body_font_size: float,
) -> str:
    """
    Merge multi-line captions by looking at subsequent blocks
    with similar font and close spacing.
    """
    result = caption_candidate.text.strip()
    idx = caption_candidate.block_index
    ref_block = caption_candidate.block

    # Only merge downward (continuation lines below)
    for next_idx in range(idx + 1, min(idx + 5, len(sorted_blocks))):
        next_block = sorted_blocks[next_idx]

        # Must be same page
        if next_block.page_number != ref_block.page_number:
            break

        # Must be close vertically
        gap = next_block.y_top - ref_block.y_bottom
        if gap > 0.02 or gap < -0.005:
            break

        # Must have similar font
        if abs(next_block.font_size - ref_block.font_size) > 1.5:
            break

        # Must look like continuation
        next_text = next_block.text.strip()
        if not next_text:
            break

        # Stop if next line looks like a new heading or caption
        if _CAPTION_KEYWORD_RE.match(next_text):
            break

        # Stop if next line is much bolder or bigger (new section)
        if next_block.is_bold and not ref_block.is_bold:
            break

        result = result + " " + next_text
        ref_block = next_block

    return result


def associate_captions_document(
    all_figures: Dict[int, List[FigureRegion]],
    all_blocks: Dict[int, List[TextBlockInfo]],
    body_font_size: float = 10.0,
) -> Dict[int, List[FigureRegion]]:
    """
    Associate captions for all figures across a document.
    """
    result: Dict[int, List[FigureRegion]] = {}

    for page_num, figures in all_figures.items():
        page_blocks = all_blocks.get(page_num, [])
        result[page_num] = associate_captions(figures, page_blocks, body_font_size)

    return result


def associate_context(
    all_figures: Dict[int, List[FigureRegion]],
    all_blocks: Dict[int, List[TextBlockInfo]],
    heading_map: Optional[Dict[int, List[Tuple[str, float]]]] = None,
    chapter_map: Optional[Dict[int, str]] = None,
) -> Dict[int, List[FigureRegion]]:
    """
    Enrich figures with semantic context:
      - nearest_heading: closest heading above the figure
      - chapter: chapter this page belongs to
      - semantic_context: surrounding text for card generation
    """
    for page_num, figures in all_figures.items():
        page_blocks = all_blocks.get(page_num, [])

        for figure in figures:
            # Find nearest heading above
            if heading_map and page_num in heading_map:
                headings = heading_map[page_num]
                best_heading = ""
                best_dist = float('inf')
                for h_text, h_y in headings:
                    if h_y < figure.y_start:
                        dist = figure.y_start - h_y
                        if dist < best_dist:
                            best_dist = dist
                            best_heading = h_text
                # Also check previous pages for headings
                if not best_heading:
                    for prev_page in range(page_num - 1, max(0, page_num - 5), -1):
                        if prev_page in heading_map:
                            for h_text, h_y in reversed(heading_map[prev_page]):
                                best_heading = h_text
                                break
                            if best_heading:
                                break
                figure.nearest_heading = best_heading

            # Set chapter
            if chapter_map and page_num in chapter_map:
                figure.chapter = chapter_map[page_num]

            # Extract semantic context (text around the figure)
            context_parts: List[str] = []
            for block in page_blocks:
                if block.page_number != page_num:
                    continue
                # Get text blocks near the figure
                dist = min(
                    abs(block.y_bottom - figure.y_start),
                    abs(block.y_top - figure.y_end),
                )
                if dist < 0.15:
                    context_parts.append(block.text.strip())

            figure.semantic_context = " ".join(context_parts)[:500]

    return all_figures
