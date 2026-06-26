"""Nest flat structural nodes into a tree and close their page spans.

Works identically for outline-only, docling-only, or reconciled node lists —
nesting is a pure function of each node's canonical ``level`` and reading-order
position, so every source flows through the same code.
"""

from __future__ import annotations

import re

from di.smart.model import KIND_BACKMATTER, KIND_FRONTMATTER, StructNode
from di.utils.text import normalize

_NON_PARENTING = {KIND_FRONTMATTER, KIND_BACKMATTER}

# A genuine multi-level section number: "1.1", "4.2.3" — at least one dot.
_DECIMAL_DEEP = re.compile(r"^\d+(?:\.\d+)+$")


def build_tree(flat: list[StructNode], *, page_count: int) -> list[StructNode]:
    """Nest a flat, reading-order node list and assign ``end_page`` to each."""
    ordered = sorted(flat, key=lambda n: (n.start_page, n.level))
    _close_spans(ordered, page_count)

    roots: list[StructNode] = []
    stack: list[StructNode] = []
    for node in ordered:
        node.children = []  # reset in case of re-runs
        while stack and stack[-1].level >= node.level:
            stack.pop()
        if stack:
            stack[-1].children.append(node)
        else:
            roots.append(node)
        # Front/back matter never parents real content — a stray "Bibliography"
        # must not adopt the chapters that follow it.
        if node.kind not in _NON_PARENTING:
            stack.append(node)
    return roots


def _close_spans(ordered: list[StructNode], page_count: int) -> None:
    """Assign ``end_page`` to each node.

    Content nodes close at the next same-or-shallower heading (their subtree).
    Front/back-matter leaves (Preface, Bibliography, Index …) instead close at
    the very next node of *any* level — they own no subtree, so a Preface ends
    where Chapter 1 begins rather than swallowing the rest of the book.
    """
    for i, node in enumerate(ordered):
        terminal = node.kind in _NON_PARENTING
        end = page_count
        for j in range(i + 1, len(ordered)):
            if terminal or ordered[j].level <= node.level:
                end = max(node.start_page, ordered[j].start_page - 1)
                break
        node.end_page = min(end, page_count)


def reconcile(
    outline: list[StructNode],
    docling: list[StructNode],
    *,
    max_enrich_level: int = 6,
) -> tuple[list[StructNode], int]:
    """Merge a Docling heading list into an outline spine.

    The outline owns the macro-structure (parts/chapters/sections) reliably, so
    Docling's only contribution is the *deeper numbered subsections* bookmarks
    routinely omit ("1.1.2", "4.3.1").  We therefore admit a Docling node only
    when it carries a genuine multi-level decimal number — a rule that, by
    construction, rejects the two big Docling noise sources:

      * running page-headers ("10  Chapter 1 Introduction") — depth-1 page
        numbers, no dot, and
      * ALL-CAPS sidebars / callouts ("BEOWULF CLUSTERS") — unnumbered.

    A node is still dropped when it duplicates an outline entry (same numbering,
    or same normalized title on a nearby page).  Returns ``(merged, n_added)``.
    """
    by_numbering = {n.numbering for n in outline if n.numbering}
    title_pages = [(normalize(n.title), n.start_page) for n in outline]

    merged = list(outline)
    added = 0
    for d in docling:
        if d.level > max_enrich_level:
            continue
        if not (d.numbering and _DECIMAL_DEEP.match(d.numbering)):
            continue
        if d.numbering in by_numbering:
            continue
        if _title_dupe(d, title_pages):
            continue
        d.source = "docling"
        merged.append(d)
        added += 1
        by_numbering.add(d.numbering)
        title_pages.append((normalize(d.title), d.start_page))

    return (merged, added)


def _title_dupe(node: StructNode, title_pages: list[tuple[str, int]], *, window: int = 2) -> bool:
    nt = normalize(node.title)
    if not nt:
        return True
    for title, page in title_pages:
        if title == nt and abs(page - node.start_page) <= window:
            return True
    return False
