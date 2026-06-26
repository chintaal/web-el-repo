"""
Classification Service — LLM-as-CRF Sequence Tagger
=====================================================
Sends batches of enriched TextBlockInfo (with font metrics, TOC match
status, and heuristic pre-scores) to an LLM for BIO-style sequence
tagging.

Pipeline:
  1. Enrich blocks with heuristic pre-signals (font ratio, TOC match, gap)
  2. Chunk blocks into windows of ~80 blocks (2-3 pages) with overlap
  3. Send each window to the LLM with a structured prompt
  4. Parse JSON tag arrays back into TaggedBlock objects
  5. Reconcile overlapping windows (majority vote)

The LLM acts as a contextual CRF — it sees the full local context
(font sizes, gaps, bold flags, TOC matches) and classifies each block
in sequence, respecting structural constraints that are hard to encode
in heuristic rules.
"""

import json
import logging
import re
from typing import Dict, List, Optional, Tuple

from app.modules.tb.services.heading_detector import (
    DocumentProfile,
    TextBlockInfo,
)
from app.modules.tb.services.topic_tree_models import BlockTag, TaggedBlock
from app.services.llm_service import LLMResponse, llm_service

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────

# How many blocks per LLM call (2-3 pages worth)
WINDOW_SIZE = 80
# Overlap between consecutive windows for reconciliation
WINDOW_OVERLAP = 10

# Valid tags the LLM may return
_VALID_TAGS = {t.value for t in BlockTag}

# Fallback tag for unparseable LLM output
_DEFAULT_TAG = BlockTag.B_BODY


# ─────────────────────────────────────────────
# Block enrichment (heuristic pre-signals)
# ─────────────────────────────────────────────

def _enrich_block(
    block: TextBlockInfo,
    index: int,
    prev_block: Optional[TextBlockInfo],
    profile: DocumentProfile,
    toc_titles: frozenset,
) -> Dict:
    """
    Convert a TextBlockInfo into the JSON payload sent to the LLM.
    Includes heuristic signals so the LLM has maximum context.
    """
    body = profile.body_font_size if profile.body_font_size > 0 else 10.0
    font_ratio = round(block.font_size / body, 2)

    # Compute gap above
    gap_above = 0.0
    if prev_block and prev_block.page_number == block.page_number:
        gap_above = round(block.y_top - prev_block.y_bottom, 4)

    # TOC fuzzy match
    toc_match = False
    if toc_titles:
        # Strip leading numbers for matching
        clean = re.sub(r'^\d+[\.\d]*\s*', '', block.text.strip()).lower().strip()
        if clean and any(
            _fuzzy_match(clean, t) for t in toc_titles
        ):
            toc_match = True

    # Truncate very long text to save tokens
    text = block.text.strip()
    if len(text) > 200:
        text = text[:197] + "..."

    return {
        "id": index,
        "text": text,
        "font_size": round(block.font_size, 1),
        "font_ratio": font_ratio,
        "is_bold": block.is_bold,
        "toc_match": toc_match,
        "gap_above": gap_above,
        "page": block.page_number,
        "y_top": round(block.y_top, 4),
        "x_left": round(block.x_left, 4),
        "width": round(block.x_right - block.x_left, 4),
    }


def _fuzzy_match(a: str, b: str) -> bool:
    """Quick fuzzy match — ratio >= 85%."""
    try:
        from rapidfuzz import fuzz

        return fuzz.ratio(a, b) >= 85
    except ImportError:
        return a == b


# ─────────────────────────────────────────────
# Prompt construction
# ─────────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are a document layout classifier for academic textbooks.
You receive an ordered array of text blocks extracted from a PDF, each with
visual metadata (font_size, font_ratio relative to body text, is_bold,
gap_above in normalised page units, toc_match indicating Table of Contents
confirmation, page number, and position).

Your task: assign exactly ONE tag to EACH block.

Valid tags (BIO scheme):
  B-H1        — start of a Level-1 heading (Chapter)
  B-H2        — start of a Level-2 heading (Section, e.g. "2.3 Memory")
  B-H3        — start of a Level-3 heading (Subsection)
  B-H4        — start of a Level-4 heading (deeper)
  B-BODY      — start of a new paragraph
  I-BODY      — continuation of the current paragraph
  B-LIST      — start of a list item
  I-LIST      — continuation of a list item
  B-FORMULA   — start of a standalone formula / equation
  I-FORMULA   — continuation of a formula
  B-FIGURE_CAPTION — start of a figure caption (e.g. "Figure 2.3: ...")
  I-FIGURE_CAPTION — continuation of a figure caption
  B-TABLE_CAPTION  — start of a table caption
  B-EXAMPLE   — start of an example block
  I-EXAMPLE   — continuation of an example
  B-DEFINITION — start of a definition block
  I-DEFINITION — continuation of a definition
  B-THEOREM   — start of a theorem/lemma/corollary
  I-THEOREM   — continuation of a theorem
  B-PROOF     — start of a proof
  I-PROOF     — continuation of a proof
  HEADER      — running page header
  FOOTER      — running page footer
  PAGE_NUMBER — isolated page number
  EXCLUDE     — junk / noise to discard

Rules:
1. A block with toc_match=true and large font_ratio (>1.1) is almost certainly a heading.
2. "Figure X.Y" or "Fig. X.Y" at the start → B-FIGURE_CAPTION, never a heading.
3. "Table X.Y" at the start → B-TABLE_CAPTION.
4. "Example X.Y", "Definition X.Y", "Theorem X.Y", "Proof" → use the corresponding B- tag.
5. Text ending with a colon ":" followed by list items → the colon block is B-BODY, next items are B-LIST / I-LIST.
6. Consecutive headings with no body between them are structurally invalid — reconsider.
7. Very short blocks (<5 chars) at page top/bottom are likely HEADER, FOOTER, or PAGE_NUMBER.
8. Heading levels must be consistent: H2 should appear under H1, H3 under H2.

Respond with a JSON array of strings — one tag per block, same order.
Example: ["B-H2", "B-BODY", "I-BODY", "B-LIST", "I-LIST"]
"""


def _build_user_prompt(enriched_blocks: List[Dict]) -> str:
    """Build the user-message payload from enriched blocks."""
    return json.dumps(enriched_blocks, ensure_ascii=False)


# ─────────────────────────────────────────────
# Window chunking
# ─────────────────────────────────────────────

def _chunk_windows(
    blocks: List[Dict],
    window_size: int = WINDOW_SIZE,
    overlap: int = WINDOW_OVERLAP,
) -> List[Tuple[int, int]]:
    """
    Return (start, end) index pairs for overlapping windows.
    """
    n = len(blocks)
    if n <= window_size:
        return [(0, n)]

    windows = []
    start = 0
    while start < n:
        end = min(start + window_size, n)
        windows.append((start, end))
        if end >= n:
            break
        start = end - overlap
    return windows


# ─────────────────────────────────────────────
# Tag parsing & reconciliation
# ─────────────────────────────────────────────

def _parse_tags(raw: str, expected_count: int) -> List[BlockTag]:
    """Parse the LLM JSON response into a list of BlockTag enums."""
    text = raw.strip()
    # Strip markdown fences
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text[: text.rfind("```")]
        text = text.strip()

    tags_raw = json.loads(text)
    if not isinstance(tags_raw, list):
        raise ValueError(f"Expected JSON array, got {type(tags_raw).__name__}")

    tags: List[BlockTag] = []
    for t in tags_raw:
        t_str = str(t).strip().upper()
        # Normalise common variants
        t_str = t_str.replace("B_", "B-").replace("I_", "I-")
        if t_str in _VALID_TAGS:
            tags.append(BlockTag(t_str))
        else:
            logger.warning("Unknown tag from LLM: %r → defaulting to B-BODY", t)
            tags.append(_DEFAULT_TAG)

    # Pad or truncate to match expected count
    if len(tags) < expected_count:
        tags.extend([_DEFAULT_TAG] * (expected_count - len(tags)))
    elif len(tags) > expected_count:
        tags = tags[:expected_count]

    return tags


def _reconcile_overlaps(
    windows: List[Tuple[int, int]],
    window_tags: List[List[BlockTag]],
    total_blocks: int,
) -> List[BlockTag]:
    """
    Merge overlapping windows using majority vote in overlap regions.
    """
    # Collect all tags per block index
    tag_votes: Dict[int, List[BlockTag]] = {i: [] for i in range(total_blocks)}

    for (start, end), tags in zip(windows, window_tags):
        for offset, tag in enumerate(tags):
            block_idx = start + offset
            if block_idx < total_blocks:
                tag_votes[block_idx].append(tag)

    # Majority vote
    result: List[BlockTag] = []
    for i in range(total_blocks):
        votes = tag_votes[i]
        if not votes:
            result.append(_DEFAULT_TAG)
        elif len(votes) == 1:
            result.append(votes[0])
        else:
            # Most common tag wins
            from collections import Counter

            counter = Counter(votes)
            result.append(counter.most_common(1)[0][0])

    return result


# ─────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────

async def classify_blocks(
    blocks: List[TextBlockInfo],
    profile: DocumentProfile,
    toc_titles: Optional[frozenset] = None,
    model: Optional[str] = None,
    window_size: int = WINDOW_SIZE,
    window_overlap: int = WINDOW_OVERLAP,
) -> Tuple[List[TaggedBlock], Dict]:
    """
    Classify a sequence of TextBlockInfo into BIO-tagged blocks.

    Returns:
        (tagged_blocks, stats) where stats includes LLM call count,
        token usage, and cost.
    """
    if toc_titles is None:
        toc_titles = frozenset()

    # Step 1: Enrich all blocks
    enriched: List[Dict] = []
    for i, block in enumerate(blocks):
        prev = blocks[i - 1] if i > 0 else None
        enriched.append(_enrich_block(block, i, prev, profile, toc_titles))

    # Step 2: Chunk into windows
    windows = _chunk_windows(enriched, window_size, window_overlap)
    logger.info(
        "Classifying %d blocks in %d LLM window(s) (size=%d, overlap=%d)",
        len(blocks),
        len(windows),
        window_size,
        window_overlap,
    )

    # Step 3: Call LLM for each window
    window_tags: List[List[BlockTag]] = []
    total_tokens = 0
    total_cost = 0.0

    for win_idx, (start, end) in enumerate(windows):
        window_blocks = enriched[start:end]
        prompt = _build_user_prompt(window_blocks)

        try:
            resp: LLMResponse = await llm_service.complete(
                prompt,
                system=_SYSTEM_PROMPT,
                model=model,
                temperature=0.05,
                max_tokens=max(2048, len(window_blocks) * 30),
            )
            tags = _parse_tags(resp.content, len(window_blocks))
            total_tokens += resp.total_tokens
            total_cost += resp.cost_usd

            logger.debug(
                "Window %d/%d: %d blocks → %d tags (%.0fms, %d tokens)",
                win_idx + 1,
                len(windows),
                len(window_blocks),
                len(tags),
                resp.latency_ms,
                resp.total_tokens,
            )
        except Exception as exc:
            logger.error(
                "LLM classification failed for window %d/%d: %s — falling back to B-BODY",
                win_idx + 1,
                len(windows),
                exc,
            )
            tags = [_DEFAULT_TAG] * len(window_blocks)

        window_tags.append(tags)

    # Step 4: Reconcile overlaps
    final_tags = _reconcile_overlaps(windows, window_tags, len(blocks))

    # Step 5: Build TaggedBlock list
    tagged: List[TaggedBlock] = []
    for i, (block, tag) in enumerate(zip(blocks, final_tags)):
        tagged.append(TaggedBlock(
            block_id=str(i),
            text=block.text.strip(),
            tag=tag,
            page_number=block.page_number,
            y_top=block.y_top,
            y_bottom=block.y_bottom,
            x_left=block.x_left,
            x_right=block.x_right,
            font_size=block.font_size,
            is_bold=block.is_bold,
            confidence=1.0 if tag != _DEFAULT_TAG else 0.5,
        ))

    stats = {
        "llm_calls": len(windows),
        "total_tokens": total_tokens,
        "cost_usd": round(total_cost, 6),
        "blocks_classified": len(tagged),
        "window_size": window_size,
    }

    logger.info(
        "Classification complete: %d blocks, %d LLM calls, %d tokens, $%.4f",
        len(tagged),
        stats["llm_calls"],
        total_tokens,
        total_cost,
    )

    return tagged, stats
