"""
Heading Detector — Multi-Signal Scoring Engine
===============================================
Production-grade heading detection that combines:
  1. Regex structural patterns
  2. Typography features (font size, bold, caps, color)
  3. Whitespace signals (local relative comparison)
  4. Layout/alignment signals
  5. Length & punctuation constraints
  6. False-positive rejection (paragraphs, list items, citations)
  7. Contextual sequence logic (heading hierarchy consistency)
  8. Heading level inference

Architecture:
  Each detector module returns an independent 0-1 score.
  Scores are combined via weighted sum.
  Bias recall over precision: uncertain → candidate with confidence.

Output per block:
  HeadingScore(score, level, heading_type, signals)
"""

import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Data models
# ─────────────────────────────────────────────

class HeadingType(str, Enum):
    NUMBERED = "numbered"           # 1.2, 3.4.5
    CHAPTER = "chapter"             # Chapter 3
    SECTION_LABEL = "section_label" # Section 2
    FIGURE = "figure"               # Figure 1, Fig. 2
    TABLE = "table"                 # Table 4
    APPENDIX = "appendix"           # Appendix A
    ROMAN = "roman"                 # IV, III.A
    KEYWORD = "keyword"             # Introduction, Methods, RESULTS
    VISUAL = "visual"               # Detected from typography only
    UNKNOWN = "unknown"


@dataclass
class HeadingScore:
    """Result of heading scoring for a single block."""
    score: float           # 0-1 composite heading probability
    level: int             # 0=chapter, 1=section, 2=subsection, 3=topic
    heading_type: HeadingType
    signals: Dict[str, float] = field(default_factory=dict)

    @property
    def is_heading(self) -> bool:
        return self.score >= 0.35

    @property
    def is_confident(self) -> bool:
        return self.score >= 0.60


@dataclass
class TextBlockInfo:
    """
    Normalized text block for heading detection.
    Consumer must populate this from their own extraction (PyMuPDF, OCR, etc.)
    """
    text: str
    page_number: int           # 1-indexed
    y_top: float               # normalized 0-1
    y_bottom: float            # normalized 0-1
    x_left: float              # normalized 0-1
    x_right: float             # normalized 0-1
    font_size: float           # points
    is_bold: bool
    font_name: str = ""
    color: int = 0             # 0xRRGGBB
    reading_order: int = 0


@dataclass
class DocumentProfile:
    """
    Document-level statistics for relative comparison.
    Computed once per document, shared across all blocks.
    """
    body_font_size: float = 10.0
    body_font_name: str = ""
    body_color: int = 0
    median_line_gap: float = 0.012
    median_line_width: float = 0.7
    total_pages: int = 0


# ─────────────────────────────────────────────
# Compiled regex patterns
# ─────────────────────────────────────────────

# Numbered hierarchical headings
_NUMBERED_HEADING_RE = re.compile(r'^\d+(\.\d+)+')            # 1.2, 1.2.3
_SINGLE_NUMBER_TITLE_RE = re.compile(r'^\d+\s+[A-Z][A-Za-z]') # "3 Memory Management"
_BARE_NUMBER_RE = re.compile(r'^\d+(\.\d+)*\.?\s*$')           # "3.1.1" or "3.1.1."

# Chapter/section/part labels
_CHAPTER_RE = re.compile(
    r'^(chapter|chapitre|kapittel|kapitel)\s+(\d+|[ivxlc]+)\b',
    re.IGNORECASE,
)
_SECTION_RE = re.compile(r'^section\s+(\d+|[ivxlc]+)\b', re.IGNORECASE)
_PART_RE = re.compile(r'^part\s+(\d+|[ivxlc]+)\b', re.IGNORECASE)

# Figure/table/appendix labels
_FIGURE_RE = re.compile(
    r'^(fig(?:ure)?|plate|diagram|illustration)\s*\.?\s*(\d+(?:\.\d+)*)',
    re.IGNORECASE,
)
_TABLE_RE = re.compile(r'^(table|tab)\s*\.?\s*(\d+(?:\.\d+)*)', re.IGNORECASE)
_APPENDIX_RE = re.compile(r'^appendix\s+([A-Z]|\d+)', re.IGNORECASE)

# Roman numeral headings
_ROMAN_RE = re.compile(
    r'^(I{1,3}|IV|V|VI{0,3}|IX|X{1,3}|XL|L|XC|C)(\.[A-Z0-9]+)*\s',
)

# Keyword headings (common section titles)
_KEYWORD_HEADINGS = {
    'abstract', 'introduction', 'background', 'motivation',
    'related work', 'literature review', 'methodology', 'methods',
    'method', 'approach', 'model', 'system', 'framework',
    'experiments', 'experimental setup', 'experimental results',
    'results', 'evaluation', 'analysis', 'discussion',
    'conclusion', 'conclusions', 'summary', 'future work',
    'acknowledgments', 'acknowledgements', 'references', 'bibliography',
    'appendix', 'notation', 'preliminaries', 'overview',
    'definition', 'definitions', 'problem statement',
    'problem formulation', 'objectives', 'scope',
    'implementation', 'design', 'architecture',
    'performance', 'comparison', 'limitations',
}

# Alphabetic heading form
_ALPHA_HEADING_RE = re.compile(r'^[A-Z][A-Za-z\s\-:]{2,80}$')

# Paragraph indicators (false positive rejection)
_SENTENCE_END_RE = re.compile(r'[.;,!]\s*$')
_CITATION_RE = re.compile(r'\[\d+\]|\(\d{4}\)|et\s+al\.')
_LIST_ITEM_RE = re.compile(r'^[\s]*[•–—\-∗*◦▪▸►]\s')
_NUMBERED_LIST_RE = re.compile(r'^\s*\(?[a-z]\)|^\s*\d+\)\s')
_EQUATION_RE = re.compile(r'[=∑∫∂∇±×÷√∞]')
_REFERENCE_LINE_RE = re.compile(
    r'^\[\d+\]|^(?:pp?\.\s*\d)|^\d+\.\s+[A-Z][a-z]+.*?,\s*[A-Z].*\d{4}',
)

# Stopwords for density calculation
_STOPWORDS = frozenset({
    'the', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'of', 'and',
    'or', 'but', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
    'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
    'could', 'should', 'may', 'might', 'can', 'shall', 'this',
    'that', 'these', 'those', 'it', 'its', 'with', 'as', 'by',
    'from', 'not', 'no', 'if', 'so', 'than', 'then', 'also',
    'very', 'more', 'most', 'all', 'each', 'every', 'some', 'any',
})


# ─────────────────────────────────────────────
# Detector modules (each returns 0-1 score)
# ─────────────────────────────────────────────

def _score_regex(text: str) -> Tuple[float, HeadingType, int]:
    """
    Regex structural pattern detector.
    Returns (score, heading_type, inferred_level).
    """
    stripped = text.strip()

    # Numbered hierarchical: 1.2.3
    m = _NUMBERED_HEADING_RE.match(stripped)
    if m:
        parts = m.group(0).split('.')
        level = min(len(parts) - 1, 3)
        return (0.85, HeadingType.NUMBERED, level)

    # Single number + title: "3 Memory Management"
    if _SINGLE_NUMBER_TITLE_RE.match(stripped):
        return (0.75, HeadingType.NUMBERED, 0)

    # Chapter label
    if _CHAPTER_RE.match(stripped):
        return (0.95, HeadingType.CHAPTER, 0)

    # Section label
    if _SECTION_RE.match(stripped):
        return (0.90, HeadingType.SECTION_LABEL, 1)

    # Part label
    if _PART_RE.match(stripped):
        return (0.95, HeadingType.CHAPTER, 0)

    # Figure label
    if _FIGURE_RE.match(stripped):
        return (0.80, HeadingType.FIGURE, 3)

    # Table label
    if _TABLE_RE.match(stripped):
        return (0.80, HeadingType.TABLE, 3)

    # Appendix label
    if _APPENDIX_RE.match(stripped):
        return (0.90, HeadingType.APPENDIX, 0)

    # Roman numeral heading
    if _ROMAN_RE.match(stripped):
        parts = stripped.split('.')[0].strip()
        # Simple roman can be level 0 or 1 depending on context
        return (0.70, HeadingType.ROMAN, 0)

    # Keyword heading
    text_lower = stripped.lower().rstrip(':')
    if text_lower in _KEYWORD_HEADINGS:
        return (0.65, HeadingType.KEYWORD, 1)

    # ALL CAPS short text (e.g. "METHODS", "RESULTS")
    alpha = [c for c in stripped if c.isalpha()]
    if (
        len(alpha) >= 3
        and all(c.isupper() for c in alpha)
        and len(stripped) <= 60
        and not _SENTENCE_END_RE.search(stripped)
    ):
        return (0.55, HeadingType.KEYWORD, 1)

    # Alphabetic heading form: "Related Work", "Problem Statement"
    if _ALPHA_HEADING_RE.match(stripped) and len(stripped.split()) <= 6:
        return (0.30, HeadingType.KEYWORD, 2)

    return (0.0, HeadingType.UNKNOWN, 2)


def _score_typography(
    block: TextBlockInfo,
    profile: DocumentProfile,
) -> float:
    """
    Typography feature detector.
    Scores based on font size ratio, boldness, caps, color difference.
    """
    score = 0.0
    body = profile.body_font_size
    if body <= 0:
        body = 10.0

    ratio = block.font_size / body

    # Font size signal (strongest typography signal)
    if ratio >= 1.8:
        score += 0.40
    elif ratio >= 1.4:
        score += 0.35
    elif ratio >= 1.2:
        score += 0.28
    elif ratio >= 1.1:
        score += 0.18
    elif ratio >= 1.05:
        score += 0.10

    # Bold signal
    if block.is_bold:
        score += 0.22

    # Color difference from body
    if block.color != profile.body_color:
        body_r = (profile.body_color >> 16) & 0xFF
        body_g = (profile.body_color >> 8) & 0xFF
        body_b = profile.body_color & 0xFF
        line_r = (block.color >> 16) & 0xFF
        line_g = (block.color >> 8) & 0xFF
        line_b = block.color & 0xFF
        dist = ((body_r - line_r) ** 2 + (body_g - line_g) ** 2 + (body_b - line_b) ** 2) ** 0.5
        if dist > 80:
            score += 0.20
        elif dist > 40:
            score += 0.12

    # Capitalization ratio
    alpha = [c for c in block.text if c.isalpha()]
    if alpha:
        cap_ratio = sum(1 for c in alpha if c.isupper()) / len(alpha)
        if cap_ratio >= 0.9 and len(alpha) >= 3:
            score += 0.10
        elif cap_ratio >= 0.5 and len(block.text.split()) <= 5:
            score += 0.05

    # Font family difference
    if profile.body_font_name and block.font_name:
        if block.font_name.lower() != profile.body_font_name.lower():
            # Different font family with non-trivial size → heading signal
            if ratio >= 1.05:
                score += 0.08

    return min(1.0, score)


def _score_whitespace(
    block: TextBlockInfo,
    prev_block: Optional[TextBlockInfo],
    next_block: Optional[TextBlockInfo],
    profile: DocumentProfile,
) -> float:
    """
    Whitespace structure detector.
    Uses local relative comparison against neighbors.
    """
    score = 0.0
    median_gap = profile.median_line_gap
    if median_gap <= 0:
        median_gap = 0.012

    # Gap above
    if prev_block is not None:
        gap_above = block.y_top - prev_block.y_bottom
        if gap_above > 0:
            gap_ratio = gap_above / median_gap
            if gap_ratio > 5.0:
                score += 0.35
            elif gap_ratio > 3.0:
                score += 0.28
            elif gap_ratio > 2.0:
                score += 0.20
            elif gap_ratio > 1.5:
                score += 0.12
            elif gap_ratio > 1.2:
                score += 0.06
    else:
        # First block on page — slight boost (could be chapter start)
        score += 0.08

    # Gap below
    if next_block is not None:
        gap_below = next_block.y_top - block.y_bottom
        if gap_below > 0:
            gap_ratio_below = gap_below / median_gap
            if gap_ratio_below > 3.0:
                score += 0.18
            elif gap_ratio_below > 2.0:
                score += 0.12
            elif gap_ratio_below > 1.5:
                score += 0.06

    # Block isolation (combined above + below)
    if prev_block is not None and next_block is not None:
        gap_above = block.y_top - prev_block.y_bottom
        gap_below = next_block.y_top - block.y_bottom
        if gap_above > 0 and gap_below > 0:
            isolation = (gap_above + gap_below) / (2 * median_gap)
            if isolation > 4.0:
                score += 0.10

    return min(1.0, score)


def _score_layout(
    block: TextBlockInfo,
    profile: DocumentProfile,
) -> float:
    """
    Layout position and alignment detector.
    """
    score = 0.0
    width = block.x_right - block.x_left

    # Centered text (significantly narrower than body text, centered)
    if profile.median_line_width > 0.3:
        center_x = (block.x_left + block.x_right) / 2
        if (
            0.35 < center_x < 0.65
            and width < profile.median_line_width * 0.7
        ):
            score += 0.15

    # Left-aligned with different indentation from body
    if block.x_left < 0.05:
        score += 0.05  # flush left is common for headings

    # Indented headings (subsection-style)
    if 0.05 < block.x_left < 0.15 and width < 0.6:
        score += 0.08

    return min(1.0, score)


def _score_length(text: str) -> float:
    """
    Length and punctuation constraint detector.
    Headings: short, low punctuation, low stopword density.
    """
    stripped = text.strip()
    words = stripped.split()
    word_count = len(words)

    score = 0.0

    # Length bonus/penalty
    if word_count <= 3:
        score += 0.20
    elif word_count <= 6:
        score += 0.15
    elif word_count <= 10:
        score += 0.08
    elif word_count <= 15:
        score += 0.0
    else:
        # Penalty for long lines
        score -= 0.10 * min(3, (word_count - 15) / 5)

    # Punctuation density (headings rarely have commas, periods mid-text)
    punct_chars = sum(1 for c in stripped if c in '.,;:!?')
    if len(stripped) > 0:
        punct_density = punct_chars / len(stripped)
        if punct_density < 0.01:
            score += 0.10
        elif punct_density < 0.03:
            score += 0.05
        elif punct_density > 0.08:
            score -= 0.15

    # Stopword density
    if words:
        lower_words = [w.lower().strip('.,;:!?()[]') for w in words]
        stopword_count = sum(1 for w in lower_words if w in _STOPWORDS)
        stopword_ratio = stopword_count / len(words)
        if stopword_ratio < 0.2:
            score += 0.08
        elif stopword_ratio > 0.5:
            score -= 0.10

    # Sentence-ending punctuation penalty
    if _SENTENCE_END_RE.search(stripped):
        score -= 0.15

    return max(-0.30, min(1.0, score))


def _score_false_positive_rejection(text: str) -> float:
    """
    Returns a negative penalty (0 to -1) for false positive indicators.
    """
    penalty = 0.0
    stripped = text.strip()

    # List items
    if _LIST_ITEM_RE.match(stripped):
        penalty -= 0.40

    # Numbered list items: (a), 1)
    if _NUMBERED_LIST_RE.match(stripped):
        penalty -= 0.35

    # Citation lines
    if _CITATION_RE.search(stripped):
        penalty -= 0.25

    # Reference/bibliography entries
    if _REFERENCE_LINE_RE.match(stripped):
        penalty -= 0.50

    # Equation-heavy lines
    eq_count = len(_EQUATION_RE.findall(stripped))
    if eq_count >= 3:
        penalty -= 0.30
    elif eq_count >= 1:
        penalty -= 0.10

    # Very long lines (paragraph first lines)
    if len(stripped) > 120:
        penalty -= 0.25
    elif len(stripped) > 80:
        penalty -= 0.10

    # Lines that look like full sentences (contain verbs + subject)
    words = stripped.split()
    if len(words) > 8 and _SENTENCE_END_RE.search(stripped):
        penalty -= 0.20

    # Bare number with no title
    if _BARE_NUMBER_RE.match(stripped):
        penalty -= 0.10

    return max(-1.0, penalty)


def _score_context(
    block: TextBlockInfo,
    all_blocks: List[TextBlockInfo],
    block_index: int,
    preliminary_scores: List[float],
) -> float:
    """
    Contextual sequence detector.
    Boosts confidence when heading patterns are consistent with sequence.
    """
    score = 0.0
    text = block.text.strip()

    # Extract numbering if present
    num_path = _extract_number_path(text)
    if not num_path:
        return score

    # Look at nearby blocks for sequence continuity
    # Check previous headings for sequential numbering
    for i in range(max(0, block_index - 10), block_index):
        if preliminary_scores[i] < 0.30:
            continue
        prev_path = _extract_number_path(all_blocks[i].text.strip())
        if not prev_path:
            continue

        # Same parent, sequential child: 1.2 → 1.3
        if (
            len(prev_path) == len(num_path)
            and prev_path[:-1] == num_path[:-1]
            and num_path[-1] == prev_path[-1] + 1
        ):
            score += 0.25
            break

        # Parent → child: 1 → 1.1
        if (
            len(num_path) == len(prev_path) + 1
            and num_path[:len(prev_path)] == prev_path
        ):
            score += 0.20
            break

    # Check subsequent blocks for sequential continuation
    for i in range(block_index + 1, min(len(all_blocks), block_index + 10)):
        if preliminary_scores[i] < 0.30:
            continue
        next_path = _extract_number_path(all_blocks[i].text.strip())
        if not next_path:
            continue

        if (
            len(next_path) == len(num_path)
            and next_path[:-1] == num_path[:-1]
            and next_path[-1] == num_path[-1] + 1
        ):
            score += 0.20
            break

    # Figure/Table sequence continuity
    fig_match = _FIGURE_RE.match(text)
    table_match = _TABLE_RE.match(text)
    label_re = _FIGURE_RE if fig_match else (_TABLE_RE if table_match else None)

    if label_re:
        current_num = fig_match.group(2) if fig_match else table_match.group(2)
        try:
            current_val = float(current_num.split('.')[0])
        except (ValueError, IndexError):
            current_val = None

        if current_val is not None:
            for i in range(max(0, block_index - 20), block_index):
                prev_match = label_re.match(all_blocks[i].text.strip())
                if prev_match:
                    try:
                        prev_val = float(prev_match.group(2).split('.')[0])
                        if current_val == prev_val + 1:
                            score += 0.15
                            break
                    except (ValueError, IndexError):
                        pass

    return min(0.50, score)


def _extract_number_path(text: str) -> Optional[Tuple[int, ...]]:
    """Extract hierarchical number path: '3.2.1 Title' → (3, 2, 1)."""
    m = re.match(r'^(\d+(?:\.\d+)*)', text.strip())
    if not m:
        # Try chapter label
        cm = _CHAPTER_RE.match(text.strip())
        if cm:
            num_str = cm.group(2)
            try:
                return (int(num_str),)
            except ValueError:
                return None
        return None
    parts = m.group(1).split('.')
    try:
        return tuple(int(p) for p in parts)
    except ValueError:
        return None


def _infer_level(
    text: str,
    heading_type: HeadingType,
    regex_level: int,
    font_ratio: float,
) -> int:
    """
    Infer heading level from numbering and typography.
    Priority: numbering > font size > heading type default.
    """
    stripped = text.strip()

    # Numbering-based level (highest priority)
    num_path = _extract_number_path(stripped)
    if num_path:
        if len(num_path) == 1:
            return 0
        elif len(num_path) == 2:
            return 1
        elif len(num_path) == 3:
            return 2
        else:
            return 3

    # Chapter/Part labels
    if heading_type in (HeadingType.CHAPTER, HeadingType.APPENDIX):
        return 0

    if heading_type == HeadingType.SECTION_LABEL:
        return 1

    # Figure/Table are leaf-level
    if heading_type in (HeadingType.FIGURE, HeadingType.TABLE):
        return 3

    # Typography-based level
    if font_ratio >= 1.8:
        return 0
    elif font_ratio >= 1.4:
        return 1
    elif font_ratio >= 1.2:
        return 2
    else:
        return min(regex_level, 3)


# ─────────────────────────────────────────────
# Weights for score combination
# ─────────────────────────────────────────────

_WEIGHTS = {
    'regex': 0.28,
    'typography': 0.25,
    'whitespace': 0.18,
    'layout': 0.06,
    'length': 0.10,
    'rejection': 0.13,  # negative penalty weight
}

# Context boost is additive (not weighted with main score)
_CONTEXT_WEIGHT = 1.0


# ─────────────────────────────────────────────
# Main scoring function
# ─────────────────────────────────────────────

def score_heading(
    block: TextBlockInfo,
    prev_block: Optional[TextBlockInfo],
    next_block: Optional[TextBlockInfo],
    profile: DocumentProfile,
) -> HeadingScore:
    """
    Score a single block for heading probability.
    Does NOT use contextual sequence logic (single-block scoring).
    For context-aware scoring, use score_headings_batch().
    """
    regex_score, heading_type, regex_level = _score_regex(block.text)
    typo_score = _score_typography(block, profile)
    ws_score = _score_whitespace(block, prev_block, next_block, profile)
    layout_score = _score_layout(block, profile)
    length_score = _score_length(block.text)
    rejection_score = _score_false_positive_rejection(block.text)

    # Weighted combination
    composite = (
        _WEIGHTS['regex'] * regex_score
        + _WEIGHTS['typography'] * typo_score
        + _WEIGHTS['whitespace'] * ws_score
        + _WEIGHTS['layout'] * layout_score
        + _WEIGHTS['length'] * length_score
        + _WEIGHTS['rejection'] * rejection_score
    )

    composite = max(0.0, min(1.0, composite))

    # Level inference
    font_ratio = block.font_size / profile.body_font_size if profile.body_font_size > 0 else 1.0
    level = _infer_level(block.text, heading_type, regex_level, font_ratio)

    signals = {
        'regex': round(regex_score, 3),
        'typography': round(typo_score, 3),
        'whitespace': round(ws_score, 3),
        'layout': round(layout_score, 3),
        'length': round(length_score, 3),
        'rejection': round(rejection_score, 3),
    }

    return HeadingScore(
        score=round(composite, 3),
        level=level,
        heading_type=heading_type,
        signals=signals,
    )


def score_headings_batch(
    blocks: List[TextBlockInfo],
    profile: DocumentProfile,
) -> List[HeadingScore]:
    """
    Score all blocks with contextual sequence awareness.
    Two-pass: first pass computes preliminary scores, second pass adds context.
    """
    if not blocks:
        return []

    n = len(blocks)

    # Pass 1: Independent scoring
    preliminary: List[HeadingScore] = []
    for i, block in enumerate(blocks):
        prev_b = blocks[i - 1] if i > 0 else None
        next_b = blocks[i + 1] if i + 1 < n else None

        # Skip cross-page neighbor comparison
        if prev_b and prev_b.page_number != block.page_number:
            prev_b = None
        if next_b and next_b.page_number != block.page_number:
            next_b = None

        preliminary.append(score_heading(block, prev_b, next_b, profile))

    # Pass 2: Contextual sequence boost
    prelim_scores = [h.score for h in preliminary]
    for i, block in enumerate(blocks):
        ctx_score = _score_context(block, blocks, i, prelim_scores)
        if ctx_score > 0:
            preliminary[i].score = min(1.0, round(preliminary[i].score + ctx_score * _CONTEXT_WEIGHT, 3))
            preliminary[i].signals['context'] = round(ctx_score, 3)

    # Pass 3: Local page memory — boost blocks that share visual style with
    # already-confirmed headings on earlier pages
    _apply_page_memory(blocks, preliminary, profile)

    return preliminary


def _apply_page_memory(
    blocks: List[TextBlockInfo],
    scores: List[HeadingScore],
    profile: DocumentProfile,
) -> None:
    """
    Local page memory: heading patterns detected on earlier pages
    improve later page inference.

    Tracks confirmed heading styles (font_size, bold, numbering) and
    boosts later blocks matching those styles.
    """
    # Collect confirmed heading styles from high-confidence detections
    confirmed_styles: List[Tuple[float, bool, HeadingType]] = []
    body = profile.body_font_size if profile.body_font_size > 0 else 10.0

    for i, (block, hs) in enumerate(zip(blocks, scores)):
        if hs.score >= 0.55:
            style = (round(block.font_size / body, 2), block.is_bold, hs.heading_type)
            if style not in confirmed_styles:
                confirmed_styles.append(style)

    if not confirmed_styles:
        return

    # Boost uncertain blocks matching confirmed styles
    for i, (block, hs) in enumerate(zip(blocks, scores)):
        if hs.score >= 0.55 or hs.score < 0.20:
            continue  # already confident or too weak

        block_ratio = round(block.font_size / body, 2)
        for style_ratio, style_bold, style_type in confirmed_styles:
            ratio_match = abs(block_ratio - style_ratio) < 0.08
            bold_match = block.is_bold == style_bold
            if ratio_match and bold_match:
                boost = 0.12
                hs.score = min(1.0, round(hs.score + boost, 3))
                hs.signals['page_memory'] = round(boost, 3)
                break


# ─────────────────────────────────────────────
# Convenience: extract from PyMuPDF document
# ─────────────────────────────────────────────

def build_profile_from_blocks(blocks: List[TextBlockInfo]) -> DocumentProfile:
    """Build a DocumentProfile from a list of TextBlockInfo."""
    if not blocks:
        return DocumentProfile()

    # Body font size: most common (weighted by text length)
    size_counter: Counter = Counter()
    font_counter: Counter = Counter()
    color_counter: Counter = Counter()
    for b in blocks:
        weight = len(b.text)
        size_counter[round(b.font_size, 1)] += weight
        if b.font_name:
            font_counter[b.font_name] += weight
        color_counter[b.color] += weight

    body_size = size_counter.most_common(1)[0][0] if size_counter else 10.0
    body_font = font_counter.most_common(1)[0][0] if font_counter else ""
    body_color = color_counter.most_common(1)[0][0] if color_counter else 0

    # Median line gap
    gaps = []
    for i in range(1, len(blocks)):
        if blocks[i].page_number != blocks[i - 1].page_number:
            continue
        gap = blocks[i].y_top - blocks[i - 1].y_bottom
        if 0 < gap < 0.08:
            gaps.append(gap)

    import numpy as np
    median_gap = float(np.median(gaps)) if gaps else 0.012

    # Median line width
    widths = [b.x_right - b.x_left for b in blocks if (b.x_right - b.x_left) > 0.1]
    median_width = float(np.median(widths)) if widths else 0.7

    total_pages = max(b.page_number for b in blocks) if blocks else 0

    return DocumentProfile(
        body_font_size=body_size,
        body_font_name=body_font,
        body_color=body_color,
        median_line_gap=median_gap,
        median_line_width=median_width,
        total_pages=total_pages,
    )
