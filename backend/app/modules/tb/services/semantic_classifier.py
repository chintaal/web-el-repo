"""
Semantic Unit Classifier
========================
Classifies each structural cut into a semantic type so downstream card
generation knows *what kind of learning content* a cut contains.

This is an observability layer, not card generation.  It answers:
"Is this cut a definition? a proof? an example? mixed junk?"

Uses lightweight signals only — regex markers, formula density,
structural patterns, sentence shape.  No LLM calls.

Classifier output per unit:
  - semantic_type   : primary classification
  - confidence      : 0-1, how sure we are
  - secondary_types : other detected types (for mixed-content warnings)
  - signals         : which features fired and their scores
"""

import re
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# ── Semantic types ───────────────────────────────────────────────────

SEMANTIC_TYPES = {
    "definition",
    "example",
    "theorem",
    "proof",
    "formula",
    "diagram",
    "comparison",
    "prose",
    "list",
    "mixed",
    "reference",
    "code",
}


# ── Output dataclass ────────────────────────────────────────────────

@dataclass
class SemanticProfile:
    """Classification result for one structural unit."""
    semantic_type: str          # primary type from SEMANTIC_TYPES
    confidence: float           # 0-1
    secondary_types: List[str] = field(default_factory=list)
    signals: Dict[str, float] = field(default_factory=dict)
    mixed_warning: bool = False  # True if multiple strong types detected

    @property
    def is_mixed(self) -> bool:
        return self.mixed_warning or len(self.secondary_types) > 1


# ── Signal detectors ────────────────────────────────────────────────
# Each returns a score 0-1 for its semantic type.

# --- Definition signals ---
_DEF_START_RE = re.compile(
    r'(?:^|\n)\s*(?:definition|def\.)\s*[\d.]*\s*[.:(\[]',
    re.IGNORECASE,
)
_DEF_INLINE_RE = re.compile(
    r'\b(?:is\s+defined\s+as|we\s+define|is\s+called|is\s+said\s+to\s+be'
    r'|refers\s+to|denotes|is\s+known\s+as)\b',
    re.IGNORECASE,
)

def _score_definition(text: str, label: str) -> float:
    s = 0.0
    if _DEF_START_RE.search(text):
        s += 0.7
    if _DEF_INLINE_RE.search(text):
        s += 0.4
    if label.lower().startswith("definition"):
        s += 0.5
    return min(1.0, s)


# --- Theorem / Lemma / Corollary / Proposition signals ---
_THM_START_RE = re.compile(
    r'(?:^|\n)\s*(?:theorem|lemma|corollary|proposition|claim|conjecture'
    r'|axiom|postulate)\s*[\d.]*\s*[.:(\[]',
    re.IGNORECASE,
)

def _score_theorem(text: str, label: str) -> float:
    s = 0.0
    if _THM_START_RE.search(text):
        s += 0.7
    lbl = label.lower()
    if any(lbl.startswith(k) for k in ("theorem", "lemma", "corollary",
                                        "proposition", "claim", "conjecture",
                                        "axiom", "postulate")):
        s += 0.5
    return min(1.0, s)


# --- Proof signals ---
_PROOF_START_RE = re.compile(
    r'(?:^|\n)\s*(?:proof|solution|demonstration)[\s.:)]',
    re.IGNORECASE,
)
_PROOF_END_RE = re.compile(
    r'(?:□|■|▪|QED|Q\.E\.D\.|∎|the\s+proof\s+is\s+complete'
    r'|this\s+completes\s+the\s+proof)',
    re.IGNORECASE,
)

def _score_proof(text: str, label: str) -> float:
    s = 0.0
    if _PROOF_START_RE.search(text):
        s += 0.5
    if _PROOF_END_RE.search(text):
        s += 0.4
    if label.lower().startswith(("proof", "solution")):
        s += 0.4
    return min(1.0, s)


# --- Example signals ---
_EXAMPLE_START_RE = re.compile(
    r'(?:^|\n)\s*(?:example|exercise|problem|question|case\s+study'
    r'|illustration|sample)\s*[\d.]*\s*[.:(\[]',
    re.IGNORECASE,
)
_EXAMPLE_INLINE_RE = re.compile(
    r'\b(?:for\s+(?:example|instance)|consider\s+the\s+following'
    r'|suppose\s+that|let\s+us\s+consider|as\s+an\s+(?:example|illustration))\b',
    re.IGNORECASE,
)

def _score_example(text: str, label: str) -> float:
    s = 0.0
    if _EXAMPLE_START_RE.search(text):
        s += 0.7
    if _EXAMPLE_INLINE_RE.search(text):
        s += 0.3
    if label.lower().startswith(("example", "exercise", "problem")):
        s += 0.5
    return min(1.0, s)


# --- Formula signals ---
_MATH_SYMBOLS = set('∑∫∂∇≤≥≠±×÷√∞αβγδεζηθικλμνξπρσςτυφχψω'
                    'ΓΔΘΛΞΠΣΦΨΩ∈∉⊂⊃⊆⊇∪∩∧∨¬⇒⇔→←↔∀∃∅')
_EQUATION_RE = re.compile(
    r'(?:'
    r'[a-zA-Z]\s*[=<>≤≥≠]\s*[a-zA-Z0-9]'   # x = y
    r'|[a-zA-Z]\s*\([^)]+\)\s*='             # f(x) =
    r'|\b(?:lim|sup|inf|max|min|log|ln|sin|cos|tan)\b'
    r')',
)
_FRACTION_RE = re.compile(r'\d+\s*/\s*\d+')

def _score_formula(text: str, _label: str) -> float:
    chars = set(text)
    math_hits = len(chars & _MATH_SYMBOLS)
    s = min(0.5, math_hits * 0.08)

    eq_count = len(_EQUATION_RE.findall(text))
    s += min(0.3, eq_count * 0.06)

    frac_count = len(_FRACTION_RE.findall(text))
    s += min(0.15, frac_count * 0.05)

    # High density of math symbols relative to text length
    if len(text) > 0:
        density = math_hits / max(1, len(text) / 50)
        if density > 0.3:
            s += 0.2

    return min(1.0, s)


# --- Diagram / figure signals ---
_FIGURE_RE = re.compile(
    r'(?:^|\n)\s*(?:figure|fig\.)\s*\d',
    re.IGNORECASE,
)
_TABLE_RE = re.compile(
    r'(?:^|\n)\s*(?:table)\s*\d',
    re.IGNORECASE,
)

def _score_diagram(text: str, _label: str) -> float:
    s = 0.0
    if _FIGURE_RE.search(text):
        s += 0.6
    if _TABLE_RE.search(text):
        s += 0.5
    # Short text with figure reference → likely caption/diagram
    if s > 0 and len(text.strip()) < 200:
        s += 0.2
    return min(1.0, s)


# --- Comparison signals ---
_COMPARE_RE = re.compile(
    r'\b(?:compare|comparison|versus|vs\.?|differ(?:s|ence)|'
    r'advantage|disadvantage|trade-?off|pros?\s+and\s+cons?|'
    r'on\s+the\s+other\s+hand|in\s+contrast|whereas|while|unlike)\b',
    re.IGNORECASE,
)
_COMPARE_STRUCTURE_RE = re.compile(
    r'(?:\|.*\|.*\|)',  # table-like rows
)

def _score_comparison(text: str, _label: str) -> float:
    s = 0.0
    hits = len(_COMPARE_RE.findall(text))
    s += min(0.5, hits * 0.1)
    if _COMPARE_STRUCTURE_RE.search(text):
        s += 0.3
    return min(1.0, s)


# --- List signals ---
_LIST_BULLET_RE = re.compile(r'(?:^|\n)\s*[•–—\-∗\*◦▪▸►]\s+\S')
_LIST_NUMBERED_RE = re.compile(r'(?:^|\n)\s*(?:\d+[.)]\s+|\([a-z]\)\s+)')

def _score_list(text: str, _label: str) -> float:
    bullet_count = len(_LIST_BULLET_RE.findall(text))
    num_count = len(_LIST_NUMBERED_RE.findall(text))
    total = bullet_count + num_count
    if total == 0:
        return 0.0
    lines = text.strip().split('\n')
    line_count = max(1, len(lines))
    ratio = total / line_count
    s = min(0.8, total * 0.12) + min(0.2, ratio * 0.5)
    return min(1.0, s)


# --- Code / algorithm signals ---
_CODE_RE = re.compile(
    r'(?:^|\n)\s*(?:algorithm|procedure|function|def |class |'
    r'if\s*\(|for\s*\(|while\s*\(|return\s|int\s|void\s|'
    r'pthread_|printf|scanf|malloc|free\(|#include|import\s)',
    re.IGNORECASE,
)
_INDENT_RE = re.compile(r'(?:^|\n)(?: {4,}|\t+)\S')

def _score_code(text: str, label: str) -> float:
    s = 0.0
    code_hits = len(_CODE_RE.findall(text))
    s += min(0.5, code_hits * 0.1)
    indent_hits = len(_INDENT_RE.findall(text))
    s += min(0.3, indent_hits * 0.05)
    if label.lower().startswith(("algorithm", "procedure")):
        s += 0.4
    return min(1.0, s)


# --- Reference / bibliography signals ---
_REF_RE = re.compile(
    r'\[(?:[A-Z][a-z]+(?:\s+(?:et\s+al|and\s+[A-Z]))?[^\]]*(?:\(\d{4}\))?'
    r')\]',
)
_BIBLIO_RE = re.compile(
    r'(?:^|\n)\s*\[.+?\]\s+[A-Z]',
)

def _score_reference(text: str, _label: str) -> float:
    s = 0.0
    ref_count = len(_REF_RE.findall(text))
    s += min(0.5, ref_count * 0.12)
    bib_count = len(_BIBLIO_RE.findall(text))
    s += min(0.5, bib_count * 0.12)
    # Dense references: lots of years
    year_count = len(re.findall(r'\(\d{4}\)', text))
    s += min(0.3, year_count * 0.06)
    return min(1.0, s)


# --- Prose concept (default / fallback) ---
_CONCEPT_MARKERS = re.compile(
    r'\b(?:important(?:ly)?|key\s+(?:concept|idea|point)|'
    r'fundamental|essential|crucial|note\s+that|'
    r'observe\s+that|recall\s+that|in\s+general|'
    r'the\s+main\s+(?:idea|point|concept))\b',
    re.IGNORECASE,
)

def _score_prose(text: str, _label: str) -> float:
    """Prose is the default — scores based on narrative sentence structure."""
    lines = text.strip().split('\n')
    if not lines:
        return 0.0
    # Sentences ending with period
    period_lines = sum(1 for l in lines if l.rstrip().endswith('.'))
    ratio = period_lines / max(1, len(lines))
    s = min(0.4, ratio * 0.5)

    if _CONCEPT_MARKERS.search(text):
        s += 0.15

    # Long flowing text without special markers → likely prose
    if len(text) > 100 and not any([
        _DEF_START_RE.search(text),
        _THM_START_RE.search(text),
        _PROOF_START_RE.search(text),
        _EXAMPLE_START_RE.search(text),
    ]):
        s += 0.2

    return min(1.0, s)


# ── Scorer registry ─────────────────────────────────────────────────

_SCORERS = {
    "definition":  _score_definition,
    "theorem":     _score_theorem,
    "proof":       _score_proof,
    "example":     _score_example,
    "formula":     _score_formula,
    "diagram":     _score_diagram,
    "comparison":  _score_comparison,
    "list":        _score_list,
    "code":        _score_code,
    "reference":   _score_reference,
    "prose":       _score_prose,
}

# Types that take priority when they appear (even at lower scores)
_PRIORITY_TYPES = {"definition", "theorem", "proof", "example"}

# Minimum score to count as a secondary type
_SECONDARY_THRESHOLD = 0.25

# Minimum score for a confident primary classification
_PRIMARY_THRESHOLD = 0.35


# ── Main classifier ─────────────────────────────────────────────────

def classify_unit(text: str, label: str = "", heading_path: str = "") -> SemanticProfile:
    """
    Classify a text region into a semantic type.

    Args:
        text: Full extracted text of the structural unit.
        label: Labeled block label (e.g. "Definition 1.1"), empty for unlabeled.
        heading_path: Parent heading path (e.g. "3.1 Processes > 3.1.1 Overview").

    Returns:
        SemanticProfile with type, confidence, secondary types, signal scores.
    """
    if not text or not text.strip():
        return SemanticProfile(
            semantic_type="prose",
            confidence=0.0,
            signals={},
        )

    # Augment label from heading_path if label is empty
    effective_label = label
    if not effective_label and heading_path:
        effective_label = heading_path.split(">")[-1].strip() if ">" in heading_path else heading_path

    # Score all types
    scores: Dict[str, float] = {}
    for stype, scorer in _SCORERS.items():
        scores[stype] = scorer(text, effective_label)

    # Find primary type
    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))

    # Check priority types — boost them if above a lower threshold
    for stype in _PRIORITY_TYPES:
        if scores[stype] >= _SECONDARY_THRESHOLD and ranked[0][1] - scores[stype] < 0.15:
            # Promote priority type if it's close to the top scorer
            primary = stype
            primary_score = scores[stype]
            break
    else:
        primary = ranked[0][0]
        primary_score = ranked[0][1]

    # If nothing scored above threshold, default to prose
    if primary_score < _PRIMARY_THRESHOLD:
        # Check if prose itself scored meaningfully
        if scores["prose"] >= 0.2:
            primary = "prose"
            primary_score = scores["prose"]
        else:
            primary = "prose"
            primary_score = max(0.1, scores.get("prose", 0.1))

    # Collect secondary types
    secondaries = [
        stype for stype, score in scores.items()
        if stype != primary and score >= _SECONDARY_THRESHOLD
    ]

    # Mixed-content warning: two or more types above threshold with
    # the second being at least 60% as strong as primary
    mixed = False
    if secondaries:
        second_best = max(scores[s] for s in secondaries)
        if second_best >= primary_score * 0.6:
            mixed = True

    # Build confidence: based on how dominant the primary signal is
    if primary_score >= 0.7:
        confidence = 0.9
    elif primary_score >= 0.5:
        confidence = 0.7
    elif primary_score >= _PRIMARY_THRESHOLD:
        confidence = 0.5
    else:
        confidence = 0.3

    # Reduce confidence if mixed
    if mixed:
        confidence *= 0.8

    return SemanticProfile(
        semantic_type=primary,
        confidence=round(confidence, 2),
        secondary_types=sorted(secondaries),
        signals={k: round(v, 3) for k, v in scores.items() if v > 0},
        mixed_warning=mixed,
    )


# ── Batch classifier ────────────────────────────────────────────────

def classify_units(
    units: list,
    heading_path: str = "",
) -> List[SemanticProfile]:
    """
    Classify a list of StructuralUnit objects.
    Accepts any object with .text, .label, .heading_path attributes.
    """
    profiles = []
    for unit in units:
        text = getattr(unit, "text", "")
        label = getattr(unit, "label", "")
        hp = getattr(unit, "heading_path", heading_path)
        profiles.append(classify_unit(text, label, hp))
    return profiles
