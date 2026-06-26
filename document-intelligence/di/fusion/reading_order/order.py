"""Column-aware reading order.

For two-column textbooks the naive ``(page, y, x)`` sort interleaves columns.
We split each page into "column buckets" using a simple x-midpoint heuristic
and then sort within each column.
"""

from __future__ import annotations

from di.parsers.base import RawBlock


def sort_reading_order(blocks: list[RawBlock]) -> list[RawBlock]:
    """Return ``blocks`` sorted in human reading order across all pages."""
    by_page: dict[int, list[RawBlock]] = {}
    for b in blocks:
        by_page.setdefault(b.page, []).append(b)

    ordered: list[RawBlock] = []
    for page in sorted(by_page):
        ordered.extend(_order_page(by_page[page]))
    return ordered


def _order_page(page_blocks: list[RawBlock]) -> list[RawBlock]:
    if not page_blocks:
        return []
    if len(page_blocks) <= 3:
        return sorted(page_blocks, key=lambda b: (b.bbox.y, b.bbox.x))

    # Decide whether the page is one or two columns: look at the distribution
    # of bbox centers along the x-axis.
    centers = sorted((b.bbox.x + b.bbox.w / 2) for b in page_blocks)
    median_cx = centers[len(centers) // 2]
    left = [b for b in page_blocks if (b.bbox.x + b.bbox.w / 2) < median_cx - 0.05]
    right = [b for b in page_blocks if (b.bbox.x + b.bbox.w / 2) >= median_cx - 0.05]

    # If neither bucket dominates, treat as single-column.
    if not left or not right or min(len(left), len(right)) < len(page_blocks) * 0.2:
        return sorted(page_blocks, key=lambda b: (b.bbox.y, b.bbox.x))

    return sorted(left, key=lambda b: (b.bbox.y, b.bbox.x)) + sorted(
        right, key=lambda b: (b.bbox.y, b.bbox.x)
    )
