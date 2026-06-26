"""
Margin ORM Model
================
SQLAlchemy model for the `page_margins` table.

Margins define exclusion zones along the edges of PDF pages so that
page headers, footers, and binding gutters are automatically excluded
when cuts are created.

Margin values are stored as normalized fractions [0.0, 1.0] of the
page dimension. For example, `top=0.1` means the top 10% of each
page is considered margin.

Margins can be scoped in priority order:
  1. Page-level:  specific (book_id, page_number) pair — highest priority
  2. Book-level:  book_id with apply_to_all_pages=True
  3. Global-level: no book_id, apply_to_all_pages=True — lowest priority

Related files:
  - backend/app/modules/tb/schemas/margin.py — Pydantic schemas for API I/O
  - backend/app/modules/tb/api/margins.py   — REST endpoints (CRUD)
  - backend/app/modules/tb/api/cuts.py      — margin validation on cut create
"""
from sqlalchemy import Column, Integer, Float, ForeignKey, DateTime, Boolean, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Margin(Base):
    __tablename__ = "page_margins"

    id = Column(Integer, primary_key=True, index=True)
    book_id = Column(Integer, ForeignKey("books.id", ondelete="CASCADE"), nullable=True)
    
    # Margin values as percentages (0.0 to 1.0)
    top = Column(Float, default=0.0, nullable=False)
    bottom = Column(Float, default=0.0, nullable=False)
    left = Column(Float, default=0.0, nullable=False)
    right = Column(Float, default=0.0, nullable=False)
    
    # Whether to apply to all pages or specific pages
    apply_to_all_pages = Column(Boolean, default=True, nullable=False)
    
    # Optional: specific page number (null means all pages)
    page_number = Column(Integer, nullable=True)
    
    # Optional name for easy identification
    name = Column(String(100), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    book = relationship("Book", back_populates="margins")

    def __repr__(self):
        scope = f"book_id={self.book_id}" if self.book_id else "global"
        return f"<Margin(id={self.id}, {scope}, t={self.top}, b={self.bottom}, l={self.left}, r={self.right})>"
