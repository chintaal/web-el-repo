"""
Auto Cutter — Content Classification & Suitability Scoring
===========================================================
Stateless functions that decide what type of content a text region contains
and whether it makes a good Anki flashcard back.

These are pure helpers consumed by AutoCutter. They carry no instance state
and can be used or tested independently.
"""

import re
from typing import Dict, List, Tuple

# ---------------------------------------------------------------------------
# Keyword sets (used by classify_content and score_suitability)
# ---------------------------------------------------------------------------

SUITABILITY_KEYWORDS = {
    "definition", "define", "defined", "theorem", "lemma", "corollary",
    "proof", "algorithm", "example", "formula", "note", "important",
    "key", "principle", "axiom", "postulate", "property", "rule",
    "observation", "remark", "recall", "summary",
}

HEADING_KEYWORDS = {
    "definition", "theorem", "lemma", "corollary", "proof", "example",
    "algorithm", "exercise", "problem", "solution", "remark", "note",
    "proposition", "claim", "fact", "observation",
}

EXCLUDE_PATTERNS = [
    re.compile(r"^\s*page\s+\d+\s*$", re.IGNORECASE),
    re.compile(r"^\s*\d+\s*$"),
    re.compile(r"^\s*chapter\s+\d+\s*$", re.IGNORECASE),
    re.compile(r"^\s*—\s*\d+\s*—\s*$"),
]


# ---------------------------------------------------------------------------
# Section exclusion
# ---------------------------------------------------------------------------

def auto_classify_section(
    text: str,
    height_norm: float,
    page_number: int,
    y_start: float,
    y_end: float,
    header_footer: Dict[int, Tuple[float, float]],
) -> Tuple[str, bool]:
    """
    Decide if a segment should be excluded.
    Returns (content_type, should_exclude).
    """
    stripped = text.strip()

    if not stripped:
        return "blank", True

    if len(stripped) < 5 and stripped.isdigit():
        return "page_number", True

    for pat in EXCLUDE_PATTERNS:
        if pat.match(stripped):
            return "page_number", True

    hf = header_footer.get(page_number)
    if hf:
        hdr_bottom, ftr_top = hf
        if y_end <= hdr_bottom + 0.01:
            return "header", True
        if y_start >= ftr_top - 0.01:
            return "footer", True

    if height_norm < 0.015 and len(stripped) < 10:
        return "trivial", True

    return "content", False


# ---------------------------------------------------------------------------
# Content type classification
# ---------------------------------------------------------------------------

def classify_content(text: str, heading_path: str) -> str:
    """Map a text region to a content type (definition, theorem, formula, paragraph…)."""
    text_lower = text.lower().strip()
    heading_lower = heading_path.lower()

    for kw in HEADING_KEYWORDS:
        if kw in heading_lower:
            return kw
    for kw in HEADING_KEYWORDS:
        if text_lower.startswith(kw) or f"\n{kw}" in text_lower:
            return kw

    if re.search(r'[∑∫∂∇≤≥≠±×÷√∞αβγδεθλμπσφψω]', text) and len(text) < 300:
        return "formula"

    return "paragraph"


# ---------------------------------------------------------------------------
# Keyword extraction & suitability scoring
# ---------------------------------------------------------------------------

def find_keywords(text: str) -> List[str]:
    """Extract suitability keywords present in the text."""
    text_lower = text.lower()
    return [kw for kw in SUITABILITY_KEYWORDS if kw in text_lower]


def score_suitability(
    text: str,
    height_norm: float,
    content_type: str,
    keywords: List[str],
    heading_path: str,
) -> Tuple[float, str]:
    """
    Score a back cut for flashcard usefulness (0–1).
    Returns (score, label) where label is: recommended | too_large | split_further.
    """
    score = 0.0

    high_value = {"definition", "theorem", "lemma", "corollary",
                  "formula", "example", "algorithm", "proposition"}
    if content_type in high_value:
        score += 0.3

    text_len = len(text.strip())
    if text_len < 300:
        score += 0.25
    elif text_len < 600:
        score += 0.15
    elif text_len < 1000:
        score += 0.05

    if keywords:
        score += min(0.2, len(keywords) * 0.05)

    heading_lower = heading_path.lower()
    if any(kw in heading_lower for kw in high_value):
        score += 0.15

    if 0.02 <= height_norm <= 0.5:
        score += 0.1

    score = min(1.0, score)

    if score >= 0.5:
        return score, "recommended"
    if text_len > 1200 or height_norm > 0.7:
        return score, "too_large"
    return score, "split_further"
