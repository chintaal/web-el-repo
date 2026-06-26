"""
Semantic Card Generator v1
==========================
Generates one learning card (front + back text) per structural cut,
routed by semantic_type from the classifier.

High-confidence types use deterministic templates.
Prose cuts extract a learnable concept first.
Mixed-content cuts use the dominant type only.
Low-confidence cuts are marked tentative for manual review.

This module is pure text processing — no LLM calls, no image handling,
no AnkiConnect, no export formatting.
"""

import re
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


# ── Output ───────────────────────────────────────────────────────────

@dataclass
class GeneratedCard:
    """One learning card generated from a structural cut."""
    front: str                     # Question / prompt
    back: str                      # Answer / explanation
    semantic_type: str             # Which route was used
    heading_path: str              # Source heading for context
    tentative: bool = False        # True if low-confidence → needs review
    generation_notes: str = ""     # Why this route was chosen


# ── Text cleaning helpers ────────────────────────────────────────────

_MULTI_SPACE_RE = re.compile(r'[ \t]+')
_MULTI_NEWLINE_RE = re.compile(r'\n{3,}')
_PAGE_NUM_RE = re.compile(r'(?:^|\n)\s*\d{1,4}\s*(?:\n|$)')
_HEADER_FOOTER_RE = re.compile(
    r'(?:^|\n)\s*(?:Chapter\s+\d+|Part\s+\w+)\s*(?:\n|$)',
    re.IGNORECASE,
)


def _clean(text: str) -> str:
    """Normalize whitespace, strip page numbers and running headers."""
    text = _PAGE_NUM_RE.sub('\n', text)
    text = _HEADER_FOOTER_RE.sub('\n', text)
    text = _MULTI_SPACE_RE.sub(' ', text)
    text = _MULTI_NEWLINE_RE.sub('\n\n', text)
    return text.strip()


def _first_sentence(text: str) -> str:
    """Extract the first complete sentence."""
    # Look for sentence-ending punctuation followed by space/newline or end
    m = re.search(r'[^.!?]*[.!?](?:\s|$)', text)
    if m:
        return m.group(0).strip()
    # No sentence end found — take first 120 chars
    return text[:120].strip()


def _extract_term(text: str, label: str) -> str:
    """Extract the defined term from a definition block."""
    # Strip "Definition X.Y:" prefix to get the body
    body = re.sub(
        r'^(?:definition|def\.?)\s*[\d.]*\s*[.:]\s*',
        '', text, count=1, flags=re.IGNORECASE,
    ).strip()

    # Try: "A <term> is/are/occurs/refers..." — capture up to 5 words before the verb
    m = re.match(
        r'(?:an?\s+)?(\w+(?:\s+\w+){0,4}?)\s+(?:is\b|are\b|occurs?\b|refers?\b|denotes?\b|means?\b)',
        body, re.IGNORECASE,
    )
    if m:
        return m.group(1).strip().rstrip(',')

    # Try: "A term is defined as..."
    m = re.search(
        r'(?:an?\s+)(\w+(?:\s+\w+){0,4}?)\s+(?:is\s+defined\s+as|is\s+called|is\s+said\s+to\s+be|is\s+known\s+as|refers?\s+to)',
        text, re.IGNORECASE,
    )
    if m:
        return m.group(1).strip().rstrip(',')

    # Fallback: extract topic from label (e.g. "Definition 9.1" → use heading topic instead)
    return ""


def _extract_definition_body(text: str) -> str:
    """Extract the definition body, stripping the label prefix."""
    # Strip "Definition X.Y:" or "Definition X.Y."
    cleaned = re.sub(
        r'^(?:definition|def\.?)\s*[\d.]*\s*[.:]\s*',
        '', text, count=1, flags=re.IGNORECASE,
    )
    return cleaned.strip()


def _heading_topic(heading_path: str) -> str:
    """Extract the most specific topic name from a heading path."""
    if not heading_path:
        return ""
    # Take the last segment
    parts = heading_path.split(">")
    topic = parts[-1].strip()
    # Strip leading numbers: "3.1.2 Process Creation" → "Process Creation"
    topic = re.sub(r'^\d+(?:\.\d+)*\s*', '', topic)
    return topic


def _truncate(text: str, max_len: int = 400) -> str:
    """Truncate text at a sentence boundary, not mid-word."""
    if len(text) <= max_len:
        return text
    # Find last sentence end before max_len
    chunk = text[:max_len]
    last_period = max(chunk.rfind('. '), chunk.rfind('.\n'))
    if last_period > max_len // 2:
        return chunk[:last_period + 1]
    # Fall back to word boundary
    last_space = chunk.rfind(' ')
    if last_space > max_len // 2:
        return chunk[:last_space] + '…'
    return chunk + '…'


# ── Bullet / list helpers ────────────────────────────────────────────

_BULLET_RE = re.compile(r'(?:^|\n)\s*[•–—\-∗\*◦▪▸►]\s+')
_NUMBERED_RE = re.compile(r'(?:^|\n)\s*(?:\d+[.)]\s+|\([a-z]\)\s+)')


def _extract_list_items(text: str) -> list:
    """Extract individual list items from text."""
    items = []
    # Split on bullet or number markers
    parts = re.split(r'\n\s*(?:[•–—\-∗\*◦▪▸►]\s+|\d+[.)]\s+|\([a-z]\)\s+)', text)
    # First element is text before any marker (preamble) — skip if others exist
    bullet_items = parts[1:] if len(parts) > 1 else parts
    for part in bullet_items:
        item = part.strip()
        if item and len(item) > 3:
            items.append(item)
    return items


# ── Figure / diagram helpers ─────────────────────────────────────────

_FIGURE_CAPTION_RE = re.compile(
    r'(?:figure|fig\.)\s*(\d+(?:\.\d+)*)\s*[.:]\s*(.+?)(?:\n|$)',
    re.IGNORECASE,
)


def _extract_figure_caption(text: str) -> tuple:
    """Extract (figure_number, caption_text) if present."""
    m = _FIGURE_CAPTION_RE.search(text)
    if m:
        return m.group(1), m.group(2).strip()
    return "", ""


# ── Formula helpers ──────────────────────────────────────────────────

def _extract_lead_sentence(text: str) -> str:
    """Get the prose sentence that introduces a formula."""
    lines = text.strip().split('\n')
    for line in lines:
        line = line.strip()
        if line and not re.match(r'^[^a-zA-Z]*$', line):
            if re.search(r'[a-zA-Z]{3,}', line):
                return line
    return ""


# ── Code helpers ─────────────────────────────────────────────────────

def _extract_function_name(text: str) -> str:
    """Try to extract the function/algorithm name from code."""
    m = re.search(
        r'(?:void|int|float|double|char|def|function|algorithm|procedure)\s+[*]?(\w+)',
        text, re.IGNORECASE,
    )
    return m.group(1) if m else ""


# ── Type-specific generators ─────────────────────────────────────────

def _gen_definition(text: str, label: str, heading: str) -> GeneratedCard:
    """Definition → "What is <term>?" / extracted definition."""
    cleaned = _clean(text)
    term = _extract_term(cleaned, label)
    body = _extract_definition_body(cleaned)
    topic = _heading_topic(heading)

    if term:
        front = f"What is {term}?"
    elif topic:
        front = f"Define the concept of {topic}."
    else:
        front = f"What is defined here?"

    back = _truncate(body) if body else _truncate(cleaned)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="definition",
        heading_path=heading,
        generation_notes=f"term={term!r}" if term else "term not extracted",
    )


def _gen_theorem(text: str, label: str, heading: str) -> GeneratedCard:
    """Theorem/lemma → "State <theorem name>" / statement."""
    cleaned = _clean(text)
    topic = _heading_topic(heading)

    # Extract theorem name from label
    thm_name = label if label else topic
    if thm_name:
        front = f"State {thm_name}."
    else:
        front = "State the theorem described here."

    # Strip the label prefix from body
    # Handle: "Theorem 7.1: ...", "Theorem 7.1 (Name): ...", "Theorem (Name): ..."
    body = re.sub(
        r'^(?:theorem|lemma|corollary|proposition|claim|conjecture|axiom|postulate)\s*[\d.]*\s*(?:\([^)]*\)\s*)?[.:]\s*',
        '', cleaned, count=1, flags=re.IGNORECASE,
    )
    back = _truncate(body)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="theorem",
        heading_path=heading,
        generation_notes=f"thm={thm_name!r}",
    )


def _gen_proof(text: str, label: str, heading: str) -> GeneratedCard:
    """Proof → "Outline the proof of <X>" / key steps."""
    cleaned = _clean(text)
    topic = _heading_topic(heading)

    if topic:
        front = f"Outline the proof strategy for {topic}."
    elif label:
        front = f"Outline the proof of {label}."
    else:
        front = "Outline the proof strategy described here."

    # Extract key steps — first and last substantive sentences
    sentences = re.split(r'(?<=[.!?])\s+', cleaned)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]

    if len(sentences) >= 3:
        back = f"{sentences[0]}\n\n[…]\n\n{sentences[-1]}"
    elif sentences:
        back = ' '.join(sentences)
    else:
        back = _truncate(cleaned)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="proof",
        heading_path=heading,
    )


def _gen_example(text: str, label: str, heading: str) -> GeneratedCard:
    """Example → "What does <example> illustrate?" / key takeaway."""
    cleaned = _clean(text)
    topic = _heading_topic(heading)

    if label:
        front = f"What does {label} illustrate?"
    elif topic:
        front = f"Give an example of {topic}."
    else:
        front = "What concept does this example illustrate?"

    # For examples, the full context matters — give a generous excerpt
    back = _truncate(cleaned, max_len=500)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="example",
        heading_path=heading,
    )


def _gen_formula(text: str, label: str, heading: str) -> GeneratedCard:
    """Formula → "What is the formula for <X>?" / formula + context."""
    cleaned = _clean(text)
    topic = _heading_topic(heading)
    lead = _extract_lead_sentence(cleaned)

    if topic:
        front = f"What is the formula for {topic}?"
    elif lead:
        front = f"What formula expresses: {_truncate(lead, 120)}"
    else:
        front = "State the formula described here."

    back = _truncate(cleaned)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="formula",
        heading_path=heading,
    )


def _gen_diagram(text: str, label: str, heading: str) -> GeneratedCard:
    """Diagram/figure → question about what it shows / description."""
    cleaned = _clean(text)
    fig_num, caption = _extract_figure_caption(cleaned)
    topic = _heading_topic(heading)

    if fig_num and caption:
        front = f"What does Figure {fig_num} show?"
        back = caption
        # Add surrounding context if available
        remaining = cleaned.replace(f"Figure {fig_num}", "").strip()
        remaining = re.sub(r'^[.:]\s*' + re.escape(caption), '', remaining).strip()
        if remaining and len(remaining) > 20:
            back = f"{caption}\n\n{_truncate(remaining, 300)}"
    elif topic:
        front = f"Describe the diagram related to {topic}."
        back = _truncate(cleaned)
    else:
        front = "What does this diagram illustrate?"
        back = _truncate(cleaned)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="diagram",
        heading_path=heading,
        generation_notes=f"fig={fig_num!r}" if fig_num else "no figure number",
    )


def _gen_list(text: str, label: str, heading: str) -> GeneratedCard:
    """List → "What are the <N> items of <topic>?" / bullet list."""
    cleaned = _clean(text)
    items = _extract_list_items(cleaned)
    topic = _heading_topic(heading)

    n = len(items)
    if topic and n > 0:
        front = f"What are the {n} key points about {topic}?"
    elif topic:
        front = f"List the key points about {topic}."
    elif n > 0:
        front = f"List the {n} items described here."
    else:
        front = "List the key points described here."

    if items:
        back = '\n'.join(f"• {item}" for item in items[:10])  # Cap at 10
    else:
        back = _truncate(cleaned)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="list",
        heading_path=heading,
        generation_notes=f"items={n}",
    )


def _gen_comparison(text: str, label: str, heading: str) -> GeneratedCard:
    """Comparison → "Compare <X> vs <Y>" / key differences."""
    cleaned = _clean(text)
    topic = _heading_topic(heading)

    if topic:
        front = f"What are the key differences in {topic}?"
    else:
        front = "Compare the approaches described here."

    back = _truncate(cleaned, max_len=500)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="comparison",
        heading_path=heading,
    )


def _gen_code(text: str, label: str, heading: str) -> GeneratedCard:
    """Code/algorithm → "What does <function> do?" / explanation."""
    cleaned = _clean(text)
    func_name = _extract_function_name(cleaned)
    topic = _heading_topic(heading)

    if func_name:
        front = f"What does {func_name}() do?"
    elif label:
        front = f"Explain {label}."
    elif topic:
        front = f"Explain the algorithm for {topic}."
    else:
        front = "What does this code do?"

    back = _truncate(cleaned, max_len=500)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="code",
        heading_path=heading,
        generation_notes=f"func={func_name!r}" if func_name else "",
    )


def _gen_reference(text: str, label: str, heading: str) -> GeneratedCard:
    """Reference/bibliography → skip or minimal card."""
    cleaned = _clean(text)
    topic = _heading_topic(heading)

    front = f"Key references for {topic}." if topic else "Key references."
    back = _truncate(cleaned, max_len=300)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="reference",
        heading_path=heading,
        tentative=True,
        generation_notes="reference — low study value, marked tentative",
    )


def _gen_prose(text: str, label: str, heading: str) -> GeneratedCard:
    """
    Prose concept — extract the main learnable idea first, then
    generate one atomic card around it.

    Strategy:
    1. Use heading_path as the topic anchor
    2. Find the "key sentence" — the one that teaches the core concept
    3. Front = question about that concept
    4. Back = key sentence + supporting context
    """
    cleaned = _clean(text)
    topic = _heading_topic(heading)

    # Concept extraction: find the most information-dense sentence
    key_sentence = _find_key_sentence(cleaned)

    if topic:
        front = f"Explain the key concept of {topic}."
    else:
        # Use first sentence as context clue
        first = _first_sentence(cleaned)
        front = f"What is the main idea? (Context: {_truncate(first, 80)})"

    if key_sentence and key_sentence != cleaned:
        back = f"{key_sentence}\n\n{_truncate(cleaned, 300)}"
    else:
        back = _truncate(cleaned, 400)

    return GeneratedCard(
        front=front,
        back=back,
        semantic_type="prose",
        heading_path=heading,
    )


# ── Prose concept extraction ────────────────────────────────────────

_CONCEPT_SIGNAL_RE = re.compile(
    r'\b(?:is\s+(?:a|an|the)\b|'
    r'defined?\s+as|refers?\s+to|means?\s+that|'
    r'consists?\s+of|involves?|requires?|'
    r'allows?|enables?|provides?|ensures?|prevents?|'
    r'is\s+used\s+(?:to|for)|'
    r'the\s+(?:main|key|primary|fundamental|basic|essential)\b|'
    r'important(?:ly)?|must\s+be|should\s+be)\b',
    re.IGNORECASE,
)


def _find_key_sentence(text: str) -> str:
    """
    Find the most information-dense sentence in a prose block.

    Heuristic ranking:
    1. Concept-signal keywords ("is a", "refers to", "the main", etc.)
    2. Sentence length (prefer medium-length, 15-60 words)
    3. Position (earlier sentences slightly preferred)
    """
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 15]

    if not sentences:
        return text[:200].strip()

    best_idx = 0
    best_score = -1

    for i, sent in enumerate(sentences):
        score = 0.0

        # Concept signals
        signals = len(_CONCEPT_SIGNAL_RE.findall(sent))
        score += min(3.0, signals * 0.8)

        # Prefer medium-length sentences (15-60 words)
        word_count = len(sent.split())
        if 15 <= word_count <= 60:
            score += 1.5
        elif 10 <= word_count <= 80:
            score += 0.8

        # Slight position bonus for earlier sentences
        position_bonus = max(0, 1.0 - (i / max(1, len(sentences))) * 0.5)
        score += position_bonus

        if score > best_score:
            best_score = score
            best_idx = i

    return sentences[best_idx]


# ── Router ───────────────────────────────────────────────────────────

_GENERATORS = {
    "definition":  _gen_definition,
    "theorem":     _gen_theorem,
    "proof":       _gen_proof,
    "example":     _gen_example,
    "formula":     _gen_formula,
    "diagram":     _gen_diagram,
    "list":        _gen_list,
    "comparison":  _gen_comparison,
    "code":        _gen_code,
    "reference":   _gen_reference,
    "prose":       _gen_prose,
}

# Confidence threshold below which output is marked tentative
_TENTATIVE_THRESHOLD = 0.4


def generate_card(
    text: str,
    semantic_type: str,
    semantic_confidence: float = 0.5,
    mixed_content: bool = False,
    label: str = "",
    heading_path: str = "",
) -> GeneratedCard:
    """
    Generate one learning card from a cut's text and semantic profile.

    Routes to a type-specific generator based on semantic_type.
    Low-confidence or mixed-content cuts get appropriate handling.

    Args:
        text: Full text of the structural unit.
        semantic_type: Primary classification from semantic classifier.
        semantic_confidence: 0-1 confidence from classifier.
        mixed_content: True if multiple semantic types detected.
        label: Labeled block label (e.g. "Definition 1.1").
        heading_path: Parent heading path for topic context.

    Returns:
        GeneratedCard with front/back text and metadata.
    """
    if not text or not text.strip():
        return GeneratedCard(
            front="[Empty cut]",
            back="[No content extracted]",
            semantic_type=semantic_type or "prose",
            heading_path=heading_path,
            tentative=True,
            generation_notes="empty text",
        )

    # Route to generator
    gen_fn = _GENERATORS.get(semantic_type, _gen_prose)
    card = gen_fn(text, label, heading_path)

    # Confidence handling
    if semantic_confidence < _TENTATIVE_THRESHOLD:
        card.tentative = True
        if not card.generation_notes:
            card.generation_notes = f"low confidence ({semantic_confidence:.2f})"
        else:
            card.generation_notes += f" | low confidence ({semantic_confidence:.2f})"

    # Mixed-content note
    if mixed_content:
        card.generation_notes = (
            (card.generation_notes + " | " if card.generation_notes else "")
            + "mixed content — used dominant type only"
        )

    return card


def generate_cards_for_cuts(cuts: list) -> list:
    """
    Batch generate cards for a list of ProposedCut objects.
    Only processes 'back' cuts (fronts are headings, not card content).

    Returns list of (cut, GeneratedCard) tuples for back cuts only.
    """
    results = []
    for cut in cuts:
        section_type = getattr(cut, 'section_type', '')
        if section_type != 'back':
            continue

        text = getattr(cut, 'text_preview', '') or ''
        # Prefer full text if available
        full_text = getattr(cut, 'full_text', None)
        if full_text:
            text = full_text

        card = generate_card(
            text=text,
            semantic_type=getattr(cut, 'semantic_type', 'prose'),
            semantic_confidence=getattr(cut, 'semantic_confidence', 0.5),
            mixed_content=getattr(cut, 'mixed_content', False),
            label=getattr(cut, 'label', ''),
            heading_path=getattr(cut, 'heading_path', ''),
        )
        results.append((cut, card))

    return results
