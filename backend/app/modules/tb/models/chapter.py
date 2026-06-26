"""
Chapter ORM Model
=================
SQLAlchemy model for the `chapters` table.

Represents a detected or manually-defined hierarchical structural unit
within a book, such as a chapter, section, subsection, or topic.

Hierarchy Levels (matches detection pipeline):
  0 = Chapter / Part  (the main top-level unit; PDFs split at this level)
  1 = Section         (heading within a chapter)
  2 = Subsection      (heading within a section)
  3 = Topic           (leaf-level heading, smallest detectable unit)

Key Lifecycle States:
  processing_status: pending → splitting → split → extracting → ready | error
  status:           detected → confirmed | split
  verification_status: pending → verified | mismatch

Related files:
  - backend/app/modules/tb/schemas/chapter.py        — Pydantic schemas for API I/O
  - backend/app/modules/tb/api/chapters.py           — REST endpoints (CRUD, tree, split, merge)
  - backend/app/modules/tb/api/chapter_detection.py  — detection trigger endpoints
  - backend/app/modules/tb/services/chapter_splitter.py — PDF splitting logic
  - backend/app/modules/tb/services/chapter_detector.py — detection engine
  - backend/app/modules/tb/services/tree_assembler.py   — builds tree from flat candidates
"""
from sqlalchemy import Boolean, Column, Index, Integer, String, DateTime, Float, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Chapter(Base):
    __tablename__ = "chapters"
    __table_args__ = (
        Index("ix_chapters_book_level_order", "book_id", "level", "order"),
        Index("ix_chapters_book_parent", "book_id", "parent_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    book_id = Column(Integer, ForeignKey("books.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_id = Column(Integer, ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(512), nullable=False)
    slug = Column(String(255), nullable=True, index=True)  # URL-friendly identifier
    start_page = Column(Integer, nullable=False)  # 1-indexed physical PDF page
    end_page = Column(Integer, nullable=False)  # 1-indexed physical PDF page (inclusive)
    toc_page_number = Column(Integer, nullable=True)  # page number as listed in TOC
    level = Column(Integer, nullable=False, default=0)  # 0=chapter, 1=section, 2=subsection, 3=topic
    order = Column(Integer, nullable=False, default=0)  # global ordering within the book
    confidence = Column(Float, nullable=False, default=0.0)  # 0.0 - 1.0 detection confidence
    source = Column(String(30), nullable=False, default="detected")  # embedded | regex | layout | chapter_page | manual
    status = Column(String(20), nullable=False, default="detected")  # detected | confirmed | split
    split_file_path = Column(String(512), nullable=True)  # path to split PDF after splitting
    markdown_path = Column(String(512), nullable=True)  # path to chapter markdown file
    page_count = Column(Integer, nullable=True)  # cached page count for this chapter
    global_index = Column(Integer, nullable=True)  # sequential index across all entries at same level (1-based)
    local_index = Column(String(30), nullable=True)  # hierarchical numbering e.g. "3.2.1"
    verification_status = Column(String(20), nullable=True)  # verified | mismatch | pending | null
    excluded = Column(Boolean, nullable=False, default=False, server_default="false")
    exclusion_reason = Column(String(100), nullable=True)  # manual | auto:preface | auto:index | etc.
    topic_tree_json = Column(JSONB, nullable=True)  # hierarchical topic tree for this chapter
    notes = Column(Text, nullable=True)  # user notes for this chapter workspace
    card_count = Column(Integer, nullable=False, default=0, server_default="0")  # cached card count
    processing_status = Column(String(30), nullable=False, default="pending", server_default="pending")  # pending | splitting | split | extracting | ready | error
    processing_error = Column(Text, nullable=True)  # error message when processing_status = error
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    book = relationship("Book", back_populates="chapters")
    parent = relationship("Chapter", remote_side=[id], back_populates="children")
    children = relationship("Chapter", back_populates="parent", cascade="all, delete-orphan",
                            order_by="Chapter.order")
    cards = relationship(
        "app.modules.tb.models.card.Card",
        back_populates="chapter",
        cascade="all, delete-orphan",
    )

    @property
    def is_chapter(self) -> bool:
        return self.level == 0

    @property
    def is_section(self) -> bool:
        return self.level == 1

    @property
    def is_leaf(self) -> bool:
        return len(self.children) == 0

    def __repr__(self):
        return f"<Chapter(id={self.id}, L{self.level} '{self.title}', pp.{self.start_page}-{self.end_page}, conf={self.confidence:.2f})>"
