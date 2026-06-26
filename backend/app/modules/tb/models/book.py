"""
Book ORM Model
==============
SQLAlchemy model for the `books` table.

A Book is the root entity in the data hierarchy:
  Book → Chapters (detected/manual) → Cards (flashcards)
       → Cuts (PDF regions)          → Margins (page config)

When a book is deleted, all related records are cascade-deleted
(chapters, cuts, margins, cards).

Related files:
  - backend/app/modules/tb/schemas/book.py     — Pydantic schemas for API I/O
  - backend/app/modules/tb/api/books.py        — REST endpoints for book CRUD
  - backend/app/modules/tb/services/pdf_processor.py — reads the PDF file
  - backend/app/services/storage.py            — handles file saving/retrieval
  - backend/alembic/versions/                  — DB migration history
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, BigInteger
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, index=True)
    # Owner — FK into core.learners. Required; set on upload from the
    # authenticated request, enforced at the DB level via NOT NULL + CASCADE.
    learner_id = Column(
        BigInteger,
        ForeignKey("core.learners.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    author = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    type = Column(String(50), nullable=True)  # A, B, R modules
    file_path = Column(String(512), nullable=False)
    file_name = Column(String(255), nullable=False)
    cover_image_path = Column(String(512), nullable=True)
    total_pages = Column(Integer, nullable=False, default=0)
    file_size = Column(Integer, nullable=False, default=0)
    chapter_count = Column(Integer, nullable=False, default=0, server_default="0")
    card_count = Column(Integer, nullable=False, default=0, server_default="0")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    topic = relationship("Topic", back_populates="books")
    cuts = relationship("Cut", back_populates="book", cascade="all, delete-orphan")
    margins = relationship("Margin", back_populates="book", cascade="all, delete-orphan")
    chapters = relationship("Chapter", back_populates="book", cascade="all, delete-orphan")
    cards = relationship(
        "app.modules.tb.models.card.Card",
        back_populates="book",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<Book(id={self.id}, title='{self.title}', pages={self.total_pages})>"
