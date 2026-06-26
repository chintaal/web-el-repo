"""Chapter cut derivation.

A chapter cut is the page range owned by a single chapter — the unit of
work for downstream deck generation. We pick the most natural "chapter
level" out of the topic tree:

  * If level-1 nodes exist (the typical case), every level-1 node becomes a cut.
  * Otherwise we fall back to level-0 (parts).
  * Otherwise we fall back to level-2 nodes (a flat section structure).

Page boundaries:
  * ``start_page`` = node's heading page.
  * ``end_page``   = (next chapter's start_page − 1), clamped to page_count.
  * The very last cut runs to ``page_count``.
"""

from __future__ import annotations

from di.schemas.chapter_cuts import ChapterCut
from di.schemas.common import Span
from di.schemas.topic_tree import TopicNode
from di.utils.ids import stable_id


def build_chapter_cuts(
    topic_tree: list[TopicNode],
    *,
    page_count: int,
) -> list[ChapterCut]:
    if not topic_tree:
        return []

    chapter_level = _pick_chapter_level(topic_tree)
    chapter_nodes = _flatten_at_level(topic_tree, chapter_level)
    if not chapter_nodes:
        chapter_nodes = topic_tree[:]  # fall back to roots if no nodes at the chosen level

    chapter_nodes.sort(key=lambda n: (n.span_start.page, n.span_start.bbox.y))

    cuts: list[ChapterCut] = []
    for i, node in enumerate(chapter_nodes):
        start_page = node.span_start.page
        if i + 1 < len(chapter_nodes):
            end_page = max(start_page, chapter_nodes[i + 1].span_start.page - 1)
        else:
            end_page = max(start_page, page_count)
        end_page = min(end_page, page_count)

        end_bbox = node.span_end.bbox if node.span_end is not None else node.span_start.bbox
        cuts.append(
            ChapterCut(
                id=stable_id("cut", node.id, start_page, end_page),
                title=node.title,
                numbering=node.numbering,
                start_page=start_page,
                end_page=end_page,
                span_start=node.span_start,
                span_end=Span(page=end_page, bbox=end_bbox),
                children=_collect_descendant_ids(node),
                confidence=node.confidence,
                heading_id=node.heading_id,
            )
        )
    return cuts


# ── helpers ─────────────────────────────────────────────────────────────────


def _pick_chapter_level(tree: list[TopicNode]) -> int:
    counts: dict[int, int] = {}
    for n in _walk(tree):
        counts[n.level] = counts.get(n.level, 0) + 1
    if counts.get(1, 0) >= 2:
        return 1
    if counts.get(0, 0) >= 2:
        return 0
    if counts.get(2, 0) >= 2:
        return 2
    # As a last resort just use the most-populated level.
    return max(counts, key=counts.get) if counts else 1


def _flatten_at_level(tree: list[TopicNode], level: int) -> list[TopicNode]:
    return [n for n in _walk(tree) if n.level == level]


def _walk(tree: list[TopicNode]):
    for node in tree:
        yield node
        yield from _walk(node.children)


def _collect_descendant_ids(node: TopicNode) -> list[str]:
    out = [node.id]
    for child in node.children:
        out.extend(_collect_descendant_ids(child))
    return out
