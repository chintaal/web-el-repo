"""
Tree Assembler — Deterministic Stack-Based Topic Tree Builder
==============================================================
Converts a flat list of TaggedBlock (BIO-tagged) into a recursive
TopicNode tree.

Algorithm:
  Maintain a stack tracking the current heading hierarchy.
  Iterate over tagged blocks:
    - B-H{n} → pop stack to find parent at level < n, create child node
    - B-BODY / I-BODY / B-LIST etc. → attach as ContentBlock to current node
    - HEADER / FOOTER / PAGE_NUMBER / EXCLUDE → skip

This is pure deterministic Python — no ML, no LLM.  Structural integrity
is guaranteed by the stack invariant: the stack always forms a valid
ancestor chain from root to current heading.
"""

import logging
import re
import uuid
from typing import List

from app.modules.tb.services.topic_tree_models import (
    BlockTag,
    ContentBlock,
    ContentType,
    TaggedBlock,
    TopicNode,
)

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# Tag → heading level mapping
# ─────────────────────────────────────────────

_HEADING_TAGS = {
    BlockTag.B_H1: 1,
    BlockTag.B_H2: 2,
    BlockTag.B_H3: 3,
    BlockTag.B_H4: 4,
}

# Tags that produce no content (skip entirely)
_SKIP_TAGS = {
    BlockTag.HEADER,
    BlockTag.FOOTER,
    BlockTag.PAGE_NUMBER,
    BlockTag.EXCLUDE,
}

# Tag → ContentType mapping for leaf content
_CONTENT_TYPE_MAP = {
    BlockTag.B_BODY: ContentType.PARAGRAPH,
    BlockTag.I_BODY: ContentType.PARAGRAPH,
    BlockTag.B_LIST: ContentType.LIST_ITEM,
    BlockTag.I_LIST: ContentType.LIST_ITEM,
    BlockTag.B_FORMULA: ContentType.FORMULA,
    BlockTag.I_FORMULA: ContentType.FORMULA,
    BlockTag.B_FIGURE_CAPTION: ContentType.FIGURE_CAPTION,
    BlockTag.I_FIGURE_CAPTION: ContentType.FIGURE_CAPTION,
    BlockTag.B_TABLE_CAPTION: ContentType.TABLE_CAPTION,
    BlockTag.B_EXAMPLE: ContentType.EXAMPLE,
    BlockTag.I_EXAMPLE: ContentType.EXAMPLE,
    BlockTag.B_DEFINITION: ContentType.DEFINITION,
    BlockTag.I_DEFINITION: ContentType.DEFINITION,
    BlockTag.B_THEOREM: ContentType.THEOREM,
    BlockTag.I_THEOREM: ContentType.THEOREM,
    BlockTag.B_PROOF: ContentType.PROOF,
    BlockTag.I_PROOF: ContentType.PROOF,
}


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def _make_id() -> str:
    return uuid.uuid4().hex[:12]


def _clean_title(text: str) -> str:
    """Clean heading text for use as a node title."""
    title = text.strip()
    # Remove trailing punctuation that isn't part of the heading
    title = re.sub(r'[.:;,]+$', '', title)
    return title


def _block_to_content(block: TaggedBlock, content_type: ContentType) -> ContentBlock:
    """Convert a TaggedBlock into a ContentBlock for tree attachment."""
    return ContentBlock(
        block_id=block.block_id,
        text=block.text,
        content_type=content_type,
        page_number=block.page_number,
        bounding_box=[
            block.x_left,
            block.y_top,
            block.x_right,
            block.y_bottom,
        ],
    )


# ─────────────────────────────────────────────
# Main assembler
# ─────────────────────────────────────────────

def build_topic_tree(
    tagged_blocks: List[TaggedBlock],
    book_title: str = "Textbook",
) -> TopicNode:
    """
    Build a recursive TopicNode tree from a flat list of tagged blocks.

    The root node (level 0) represents the entire book.
    Headings create child nodes; content blocks attach to the nearest
    active heading.

    Args:
        tagged_blocks: Ordered list of BIO-tagged blocks from classify_blocks().
        book_title: Title for the root node.

    Returns:
        Root TopicNode with the full hierarchy.
    """
    root = TopicNode(
        node_id=_make_id(),
        level=0,
        title=book_title,
        page_number=tagged_blocks[0].page_number if tagged_blocks else 1,
    )

    # Stack stores the ancestor chain: [root, H1, H2, ...]
    # Invariant: stack[i].level < stack[i+1].level
    stack: List[TopicNode] = [root]

    for block in tagged_blocks:
        tag = block.tag

        # Skip noise
        if tag in _SKIP_TAGS:
            continue

        # Heading → create new child node
        if tag in _HEADING_TAGS:
            level = _HEADING_TAGS[tag]
            new_node = TopicNode(
                node_id=_make_id(),
                level=level,
                title=_clean_title(block.text),
                page_number=block.page_number,
            )

            # Pop stack until we find a parent with level < this heading
            while len(stack) > 1 and stack[-1].level >= level:
                stack.pop()

            # Attach as child of current top-of-stack
            stack[-1].children.append(new_node)
            stack.append(new_node)
            continue

        # Content → attach to the current (deepest) heading node
        content_type = _CONTENT_TYPE_MAP.get(tag, ContentType.PARAGRAPH)
        content = _block_to_content(block, content_type)

        # I- tags: merge text into the previous content block if same type
        if tag.value.startswith("I-") and stack[-1].content:
            last = stack[-1].content[-1]
            if last.content_type == content_type:
                stack[-1].content[-1] = ContentBlock(
                    block_id=last.block_id,
                    text=last.text + "\n" + content.text,
                    content_type=content_type,
                    page_number=last.page_number,
                    bounding_box=[
                        min(last.bounding_box[0], content.bounding_box[0]) if last.bounding_box and content.bounding_box else 0,
                        min(last.bounding_box[1], content.bounding_box[1]) if last.bounding_box and content.bounding_box else 0,
                        max(last.bounding_box[2], content.bounding_box[2]) if last.bounding_box and content.bounding_box else 0,
                        max(last.bounding_box[3], content.bounding_box[3]) if last.bounding_box and content.bounding_box else 0,
                    ],
                )
                continue

        stack[-1].content.append(content)

    _log_tree_stats(root)
    return root


# ─────────────────────────────────────────────
# Diagnostics
# ─────────────────────────────────────────────

def _log_tree_stats(root: TopicNode) -> None:
    """Log summary statistics about the assembled tree."""
    heading_counts = {1: 0, 2: 0, 3: 0, 4: 0}
    total_content = 0
    max_depth = 0

    def _walk(node: TopicNode, depth: int):
        nonlocal total_content, max_depth
        max_depth = max(max_depth, depth)
        if node.level in heading_counts:
            heading_counts[node.level] += 1
        total_content += len(node.content)
        for child in node.children:
            _walk(child, depth + 1)

    _walk(root, 0)

    logger.info(
        "Topic tree assembled: H1=%d H2=%d H3=%d H4=%d content_blocks=%d max_depth=%d",
        heading_counts[1],
        heading_counts[2],
        heading_counts[3],
        heading_counts[4],
        total_content,
        max_depth,
    )
