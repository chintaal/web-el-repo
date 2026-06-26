"""
BookTree ORM Model
==================
SQLAlchemy model for the `book_trees` table.

A BookTree is the **knowledge tree** produced by the new tree-cutter parser
(`tb/services/tree_parser.py`) for a single book. Unlike the old auto-cutter,
the tree is built top-down from the PDF's own embedded outline / Table of
Contents, then enriched with per-section content blocks (paragraphs, figures,
tables, code) that each carry a `page_index` and a normalized bounding box.

The full tree is stored as a single JSONB document (`tree_json`) — it is the
editable source of truth. The frontend loads it, lets the user edit it
(rename / re-parent / split / merge nodes, edit content blocks), and saves it
back via `PUT /tb/tree/{book_id}`. Draft Anki cuts are derived from this tree
on demand by `tb/services/tree_cut_drafter.py`.

There is exactly **one** BookTree row per book (`book_id` is unique).

Related files:
  - backend/app/modules/tb/services/tree_parser.py     — produces the tree
  - backend/app/modules/tb/services/tree_cut_drafter.py — tree → draft Cut rows
  - backend/app/modules/tb/schemas/tree.py             — Pydantic API I/O
  - backend/app/modules/tb/api/tree.py                 — REST endpoints
"""
from sqlalchemy import Column, Integer, Float, ForeignKey, DateTime, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class BookTree(Base):
    __tablename__ = "book_trees"

    id = Column(Integer, primary_key=True, index=True)
    # One tree per book — uniqueness enforced at the DB level.
    book_id = Column(
        Integer,
        ForeignKey("books.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # The serialized knowledge tree (KnowledgeTree schema). This is the
    # editable document — the frontend reads and writes it wholesale.
    tree_json = Column(JSONB, nullable=False)

    parser_version = Column(String(20), nullable=False, default="1.0")

    # Cached counts (recomputed on parse and on save) for cheap UI badges.
    node_count = Column(Integer, nullable=False, default=0)
    block_count = Column(Integer, nullable=False, default=0)
    figure_count = Column(Integer, nullable=False, default=0)

    # parsing | ready | error
    status = Column(String(20), nullable=False, default="ready")
    error = Column(Text, nullable=True)

    # Diagnostics from the detection stage (for the UI diagnostics panel).
    detection_method = Column(String(30), nullable=True)
    detection_confidence = Column(Float, nullable=True)

    # Optimistic-lock version for concurrent edits from the editor UI.
    version = Column(Integer, nullable=False, default=1)

    # Last-used deck-builder preferences (card_types / front_mode / subdeck_level)
    # so the UI re-opens with the same settings. See tree_cut_drafter.DeckPrefs.
    gen_prefs = Column(JSONB, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    book = relationship("Book")

    def __repr__(self):
        return f"<BookTree(id={self.id}, book_id={self.book_id}, nodes={self.node_count})>"
