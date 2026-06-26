"""Topic tree + chapter cuts derivation."""

from __future__ import annotations

from di.schemas.common import Bbox, Span
from di.schemas.headings import Heading
from di.semantics.chapter_cuts.cutter import build_chapter_cuts
from di.semantics.topic_tree.builder import build_topic_tree


def _h(title, page, level, numbering=None):
    return Heading(
        id=f"h-{page}-{level}-{title}",
        level=level,
        title=title,
        numbering=numbering,
        span=Span(page=page, bbox=Bbox(x=0.1, y=0.1, w=0.5, h=0.05)),
        confidence=0.9,
        sources=["docling"],
    )


def test_topic_tree_nests_by_level():
    headings = [
        _h("1 Functions", 1, 1, "1"),
        _h("1.1 Domain", 2, 2, "1.1"),
        _h("1.2 Range", 5, 2, "1.2"),
        _h("2 Limits", 8, 1, "2"),
        _h("2.1 Definition", 9, 2, "2.1"),
    ]
    tree = build_topic_tree(headings, page_count=20)

    assert [n.title for n in tree] == ["1 Functions", "2 Limits"]
    assert [c.title for c in tree[0].children] == ["1.1 Domain", "1.2 Range"]
    assert tree[0].span_end.page == 8  # closes at start of next chapter
    assert tree[1].span_end.page == 20


def test_chapter_cuts_cover_pages_gaplessly():
    headings = [
        _h("Chapter 1", 1, 1),
        _h("Chapter 2", 30, 1),
        _h("Chapter 3", 70, 1),
    ]
    tree = build_topic_tree(headings, page_count=100)
    cuts = build_chapter_cuts(tree, page_count=100)

    assert [(c.start_page, c.end_page) for c in cuts] == [(1, 29), (30, 69), (70, 100)]
    assert all(c.confidence > 0 for c in cuts)
