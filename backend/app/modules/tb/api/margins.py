"""
Margins API
===========
REST endpoints for configuring page margin exclusion zones.

Margins tell the auto-cutter and manual cut validation logic which areas
of a page to treat as non-content (e.g. running headers, footers, page
numbers, binding gutters). Cuts that overlap a margin zone are rejected.

Endpoints:
  POST  /margins/            — Create a margin configuration
  GET   /margins/            — List all margins (optionally filter by book_id)
  GET   /margins/book/{id}   — Get effective margin for a book (page-specific > book-level > global)
  PATCH /margins/{id}        — Update a margin configuration
  DELETE /margins/{id}       — Delete a margin configuration

Priority resolution (lowest id wins most specific):
  1. page-level margin: book_id matches AND page_number matches
  2. book-level margin: book_id matches AND apply_to_all_pages=True
  3. global margin:     book_id is NULL AND apply_to_all_pages=True

Related files:
  - backend/app/modules/tb/models/margin.py  — ORM model
  - backend/app/modules/tb/schemas/margin.py — Pydantic schemas
  - backend/app/modules/tb/api/cuts.py       — validates cuts against margins
  - frontend/src/lib/api/client.ts           — frontend calls
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database import get_db
from app.modules.tb.models.margin import Margin
from app.modules.tb.models.book import Book
from app.modules.tb.schemas.margin import MarginCreate, MarginUpdate, MarginResponse

router = APIRouter(prefix="/margins", tags=["margins"])


@router.post("/", response_model=MarginResponse, status_code=status.HTTP_201_CREATED)
def create_margin(margin: MarginCreate, db: Session = Depends(get_db)):
    """Create a new margin configuration"""
    # If book_id is provided, verify book exists
    if margin.book_id:
        book = db.query(Book).filter(Book.id == margin.book_id).first()
        if not book:
            raise HTTPException(status_code=404, detail="Book not found")
    
    # Create margin
    db_margin = Margin(**margin.model_dump())
    db.add(db_margin)
    db.commit()
    db.refresh(db_margin)
    
    return db_margin


@router.get("/", response_model=List[MarginResponse])
def list_margins(
    book_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """List all margin configurations, optionally filtered by book_id"""
    query = db.query(Margin)
    
    if book_id is not None:
        query = query.filter(Margin.book_id == book_id)
    
    margins = query.offset(skip).limit(limit).all()
    return margins


@router.get("/book/{book_id}", response_model=MarginResponse)
def get_book_margins(book_id: int, page_number: Optional[int] = None, db: Session = Depends(get_db)):
    """
    Get margin configuration for a book.
    If page_number is provided, returns page-specific margins if they exist,
    otherwise returns book-level margins, or global defaults.
    """
    # Try to find page-specific margins first
    if page_number:
        margin = db.query(Margin).filter(
            Margin.book_id == book_id,
            Margin.page_number == page_number
        ).first()
        if margin:
            return margin
    
    # Try to find book-level margins
    margin = db.query(Margin).filter(
        Margin.book_id == book_id,
        Margin.apply_to_all_pages.is_(True)
    ).first()
    
    if margin:
        return margin
    
    # Try to find global defaults
    margin = db.query(Margin).filter(
        Margin.book_id.is_(None),
        Margin.apply_to_all_pages.is_(True)
    ).first()
    
    if margin:
        return margin
    
    # Return zero margins if nothing found
    raise HTTPException(
        status_code=404,
        detail="No margin configuration found. Using default zero margins."
    )


@router.get("/{margin_id}", response_model=MarginResponse)
def get_margin(margin_id: int, db: Session = Depends(get_db)):
    """Get a specific margin configuration by ID"""
    margin = db.query(Margin).filter(Margin.id == margin_id).first()
    
    if not margin:
        raise HTTPException(status_code=404, detail="Margin not found")
    
    return margin


@router.put("/{margin_id}", response_model=MarginResponse)
def update_margin(
    margin_id: int,
    margin_update: MarginUpdate,
    db: Session = Depends(get_db),
):
    """Update a margin configuration"""
    margin = db.query(Margin).filter(Margin.id == margin_id).first()
    
    if not margin:
        raise HTTPException(status_code=404, detail="Margin not found")
    
    # Update fields
    update_data = margin_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(margin, field, value)
    
    db.commit()
    db.refresh(margin)
    
    return margin


@router.delete("/{margin_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_margin(margin_id: int, db: Session = Depends(get_db)):
    """Delete a margin configuration"""
    margin = db.query(Margin).filter(Margin.id == margin_id).first()
    
    if not margin:
        raise HTTPException(status_code=404, detail="Margin not found")
    
    db.delete(margin)
    db.commit()
    
    return None
