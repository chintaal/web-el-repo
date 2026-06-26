"""Build a recursive topic tree from a flat list of fused headings.

Algorithm:
  * Walk headings in reading order.
  * Each heading becomes a :class:`TopicNode` whose ``span_start`` is its own
    span and whose ``span_end`` becomes the span of the next heading at the
    same-or-higher level. The terminal node closes at the end of the document.
  * Parenting uses the heading's ``level`` — a stack tracks the current
    ancestors and pops when a same/higher-level heading appears.
  * Node IDs are the stable heading hashes (guaranteed unique). The human-
    readable numbering (e.g. "1.2.3") is available via ``TopicNode.numbering``.

The result is a forest (multiple roots when the document doesn't have a
single top-level Part/Title heading).
"""

from __future__ import annotations

from di.schemas.common import Span
from di.schemas.headings import Heading
from di.schemas.topic_tree import TopicNode


def build_topic_tree(
    headings: list[Heading],
    *,
    page_count: int,
) -> list[TopicNode]:
    if not headings:
        return []

    sorted_h = sorted(headings, key=lambda h: (h.span.page, h.span.bbox.y, h.span.bbox.x))

    nodes = [_to_node(h) for h in sorted_h]
    _close_spans(nodes, page_count)

    roots: list[TopicNode] = []
    stack: list[TopicNode] = []
    for node in nodes:
        while stack and stack[-1].level >= node.level:
            stack.pop()
        if stack:
            stack[-1].children.append(node)
        else:
            roots.append(node)
        stack.append(node)
    return roots


def _to_node(h: Heading) -> TopicNode:
    # Always use the stable heading hash for the node ID to guarantee uniqueness.
    # Two headings can share the same canonical numbering (e.g., "01") when a
    # document has repeated section numbers across parts, which previously caused
    # duplicate-key errors in the frontend's keyed {#each} block.
    return TopicNode(
        id=h.id,
        title=h.title,
        numbering=h.numbering,
        level=h.level,
        span_start=h.span,
        span_end=None,
        children=[],
        confidence=h.confidence,
        heading_id=h.id,
    )


def _close_spans(nodes: list[TopicNode], page_count: int) -> None:
    """Set ``span_end`` for each node to the start of the next same/higher heading."""
    for i, node in enumerate(nodes):
        end_span = None
        for j in range(i + 1, len(nodes)):
            if nodes[j].level <= node.level:
                end_span = nodes[j].span_start
                break
        if end_span is None:
            end_page = max(node.span_start.page, page_count)
            end_span = Span(page=end_page, bbox=node.span_start.bbox)
        node.span_end = end_span
