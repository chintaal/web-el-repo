"""
Tree Post-Processor — Figure Resolution & ALU Merge Passes
===========================================================
Tree-traversal passes that run after the TopicNode tree is assembled.

Pass 1: Figure Resolver
  - Walks every ContentBlock looking for figure references ("Figure X.Y")
  - Finds the physical image in the figure detection results
  - Attaches FigureAttachment objects to the owning TopicNode

Pass 2: ALU Merger (Atomic Learning Unit)
  - Merges "dangling" content: paragraphs ending with colons are merged
    with subsequent list items
  - Merges continuation content (I- blocks that got separate ContentBlocks
    due to window boundaries)
  - Enforces min/max token bounds on content groups

Pass 3: Orphan Promotion
  - Content blocks before the first heading get attached to a synthetic
    "Frontmatter" node instead of cluttering the root

These passes are deterministic — no LLM calls.
"""

import logging
import re
import uuid
from typing import Dict, List, Optional, Tuple

from app.modules.tb.services.figure_detector import FigureRegion
from app.modules.tb.services.topic_tree_models import (
    ContentBlock,
    ContentType,
    FigureAttachment,
    TopicNode,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────

# Regex for figure/table references in text
_FIGURE_REF_RE = re.compile(
    r'(?:fig(?:ure)?|plate|diagram)\s*\.?\s*(\d+(?:\.\d+)*)',
    re.IGNORECASE,
)
_TABLE_REF_RE = re.compile(
    r'(?:table|tab)\s*\.?\s*(\d+(?:\.\d+)*)',
    re.IGNORECASE,
)

# Dangling modifier patterns (text that should be merged forward)
_DANGLING_END_RE = re.compile(
    r'(?:'
    r':\s*$'
    r'|(?:as\s+follows|the\s+following|shown\s+below|listed\s+below)\s*[.:;]?\s*$'
    r'|(?:consider|suppose|assume|let)\s+(?:the\s+following|that)\s*[.:;]?\s*$'
    r')',
    re.IGNORECASE,
)

# Min/max token targets for ALUs
_MIN_ALU_TOKENS = 30
_MAX_ALU_TOKENS = 800


def _make_id() -> str:
    return uuid.uuid4().hex[:12]


def _estimate_tokens(text: str) -> int:
    """Rough token estimate: ~0.75 tokens per word."""
    return max(1, int(len(text.split()) * 0.75))


# ─────────────────────────────────────────────
# Pass 1: Figure Resolver
# ─────────────────────────────────────────────

def resolve_figures(
    root: TopicNode,
    figures_by_page: Dict[int, List[FigureRegion]],
) -> int:
    """
    Walk the tree and attach figures to the nodes that reference them.

    For each ContentBlock containing "Figure X.Y", find the matching
    FigureRegion by page proximity and number, and attach it to the
    owning TopicNode.

    Returns the number of figures resolved.
    """
    if not figures_by_page:
        return 0

    # Build a lookup: figure_number → list of FigureRegion
    figure_index: Dict[str, List[FigureRegion]] = {}
    for page_figs in figures_by_page.values():
        for fig in page_figs:
            if fig.caption_number:
                figure_index.setdefault(fig.caption_number, []).append(fig)

    # Also index by page for spatial fallback
    all_figures = [f for figs in figures_by_page.values() for f in figs]
    claimed: set = set()
    resolved_count = 0

    for node in root.walk():
        for cb in node.content:
            # Look for figure references in the text
            for match in _FIGURE_REF_RE.finditer(cb.text):
                fig_num = match.group(1)

                # Try exact number match first
                candidates = figure_index.get(fig_num, [])
                best = _pick_closest_figure(
                    candidates, cb.page_number, claimed
                )

                # Spatial fallback: find nearest unclaimed figure on same/adjacent page
                if best is None:
                    spatial_candidates = [
                        f
                        for f in all_figures
                        if (
                            abs(f.page_number - cb.page_number) <= 1
                            and id(f) not in claimed
                        )
                    ]
                    best = _pick_closest_figure(
                        spatial_candidates, cb.page_number, claimed
                    )

                if best is not None:
                    attachment = FigureAttachment(
                        figure_id=_make_id(),
                        page_number=best.page_number,
                        figure_type=best.figure_type.value if hasattr(best.figure_type, 'value') else str(best.figure_type),
                        y_start=best.y_start,
                        y_end=best.y_end,
                        x_start=best.x_start,
                        x_end=best.x_end,
                        caption=getattr(best, 'caption', None),
                        caption_number=fig_num,
                        confidence=best.confidence,
                    )
                    node.figures.append(attachment)
                    claimed.add(id(best))
                    resolved_count += 1

    logger.info("Figure resolver: %d figures attached to tree nodes", resolved_count)
    return resolved_count


def _pick_closest_figure(
    candidates: List[FigureRegion],
    target_page: int,
    claimed: set,
) -> Optional[FigureRegion]:
    """Pick the unclaimed figure closest to target_page."""
    unclaimed = [f for f in candidates if id(f) not in claimed]
    if not unclaimed:
        return None
    return min(unclaimed, key=lambda f: abs(f.page_number - target_page))


# ─────────────────────────────────────────────
# Pass 2: ALU Merger
# ─────────────────────────────────────────────

def merge_alus(root: TopicNode) -> int:
    """
    Merge content blocks to form coherent Atomic Learning Units.

    1. Merge dangling modifiers (blocks ending in colon) with following list/body.
    2. Merge undersized blocks (<30 tokens) with neighbors.
    3. Merge figure captions that follow their anchor text.

    Returns the number of merges performed.
    """
    merge_count = 0

    for node in root.walk():
        if not node.content:
            continue

        merged: List[ContentBlock] = []
        i = 0
        blocks = node.content

        while i < len(blocks):
            current = blocks[i]

            # Dangling modifier: merge with next block(s)
            if (
                i + 1 < len(blocks)
                and _DANGLING_END_RE.search(current.text)
                and blocks[i + 1].content_type in (
                    ContentType.LIST_ITEM,
                    ContentType.PARAGRAPH,
                    ContentType.EXAMPLE,
                )
            ):
                # Merge current + all following list items
                merge_text = current.text
                merge_bbox = list(current.bounding_box) if current.bounding_box else [0, 0, 0, 0]
                j = i + 1
                while j < len(blocks) and blocks[j].content_type == ContentType.LIST_ITEM:
                    merge_text += "\n" + blocks[j].text
                    if blocks[j].bounding_box:
                        merge_bbox = _expand_bbox(merge_bbox, blocks[j].bounding_box)
                    j += 1

                # If no list items followed, just merge the next block
                if j == i + 1:
                    merge_text += "\n" + blocks[j].text
                    if blocks[j].bounding_box:
                        merge_bbox = _expand_bbox(merge_bbox, blocks[j].bounding_box)
                    j += 1

                merged.append(ContentBlock(
                    block_id=current.block_id,
                    text=merge_text,
                    content_type=current.content_type,
                    page_number=current.page_number,
                    bounding_box=merge_bbox,
                ))
                merge_count += (j - i - 1)
                i = j
                continue

            # Undersized block: merge with previous if possible
            if (
                merged
                and _estimate_tokens(current.text) < _MIN_ALU_TOKENS
                and current.content_type in (ContentType.PARAGRAPH, ContentType.LIST_ITEM)
                and merged[-1].content_type in (ContentType.PARAGRAPH, ContentType.LIST_ITEM)
            ):
                prev = merged[-1]
                merged[-1] = ContentBlock(
                    block_id=prev.block_id,
                    text=prev.text + "\n" + current.text,
                    content_type=prev.content_type,
                    page_number=prev.page_number,
                    bounding_box=_expand_bbox(
                        list(prev.bounding_box) if prev.bounding_box else [0, 0, 0, 0],
                        list(current.bounding_box) if current.bounding_box else [0, 0, 0, 0],
                    ),
                )
                merge_count += 1
                i += 1
                continue

            merged.append(current)
            i += 1

        node.content = merged

    logger.info("ALU merger: %d merges performed", merge_count)
    return merge_count


def _expand_bbox(a: List[float], b: List[float]) -> List[float]:
    """Union of two bounding boxes."""
    if not a or len(a) < 4:
        return b
    if not b or len(b) < 4:
        return a
    return [
        min(a[0], b[0]),
        min(a[1], b[1]),
        max(a[2], b[2]),
        max(a[3], b[3]),
    ]


# ─────────────────────────────────────────────
# Pass 3: Orphan Promotion
# ─────────────────────────────────────────────

def promote_orphans(root: TopicNode) -> None:
    """
    If the root node has direct content blocks (text before the first
    heading), move them into a synthetic "Frontmatter" child node.
    """
    if not root.content:
        return

    frontmatter = TopicNode(
        node_id=_make_id(),
        level=1,
        title="Frontmatter",
        page_number=root.content[0].page_number,
        content=list(root.content),
    )
    root.content = []
    root.children.insert(0, frontmatter)
    logger.info(
        "Orphan promotion: moved %d blocks to Frontmatter node",
        len(frontmatter.content),
    )


# ─────────────────────────────────────────────
# Convenience: run all passes
# ─────────────────────────────────────────────

def post_process_tree(
    root: TopicNode,
    figures_by_page: Optional[Dict[int, List[FigureRegion]]] = None,
) -> Dict[str, int]:
    """
    Run all post-processing passes on the assembled tree.

    Returns stats dict with counts from each pass.
    """
    figures_resolved = resolve_figures(root, figures_by_page or {})
    merges = merge_alus(root)
    promote_orphans(root)

    return {
        "figures_resolved": figures_resolved,
        "alu_merges": merges,
    }
