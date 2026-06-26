"""Shared utility: build the set of page numbers belonging to excluded chapters."""

from collections import defaultdict

from sqlalchemy.orm import Session

from app.modules.tb.models.chapter import Chapter


def get_excluded_pages(db: Session, book_id: int) -> set[int]:
    """Return pages whose deepest covering chapter is excluded.

    Parent and child chapters can both carry a direct Included/Excluded state, so
    the effective page state needs to follow the most specific node. We paint the
    tree top-down and let descendants overwrite their ancestors.
    """
    rows = (
        db.query(
            Chapter.id,
            Chapter.parent_id,
            Chapter.start_page,
            Chapter.end_page,
            Chapter.excluded,
        )
        .filter(Chapter.book_id == book_id)
        .order_by(Chapter.order)
        .all()
    )
    if not rows:
        return set()

    children_by_parent = defaultdict(list)
    known_ids = {row.id for row in rows}
    for row in rows:
        children_by_parent[row.parent_id].append(row)

    page_state: dict[int, bool] = {}

    def paint(nodes: list) -> None:
        for node in nodes:
            for page in range(node.start_page, node.end_page + 1):
                page_state[page] = node.excluded
            paint(children_by_parent.get(node.id, []))

    root_nodes = [row for row in rows if row.parent_id not in known_ids]
    paint(root_nodes)
    return {page for page, excluded in page_state.items() if excluded}
