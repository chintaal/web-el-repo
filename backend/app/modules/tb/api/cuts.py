"""
Cuts API
========
REST endpoints for creating, reading, updating, and deleting PDF region cuts.

A cut is a rectangular region on a PDF page that maps to one side of an
Anki flashcard (front / back / exclude). This module is the CRUD layer —
business logic for *generating* cuts lives in the auto_cutter and cv_cards APIs.

Endpoints:
  POST   /cuts/              — Create a new cut (validates against page margins)
  GET    /cuts/book/{id}     — List all cuts for a book (optionally by page)
  GET    /cuts/{id}          — Get a single cut
  PATCH  /cuts/{id}          — Update a cut's geometry or metadata
  DELETE /cuts/{id}          — Delete a single cut
  POST   /cuts/batch-update  — Batch update multiple cuts in one request

Margin Validation:
  On create, the backend checks whether the cut overlaps with any configured
  margin zones (page-level > book-level > global). If it does, a 400 error
  is returned. This keeps cut data clean and prevents Anki cards from
  accidentally including running headers/footers.

Related files:
  - backend/app/modules/tb/models/cut.py      — ORM model
  - backend/app/modules/tb/schemas/cut.py     — Pydantic request/response schemas
  - backend/app/modules/tb/models/margin.py   — used for margin validation
  - backend/app/modules/tb/api/auto_cutter.py — uses cuts.py via /auto-cutter/accept
  - frontend/src/lib/tb/stores/cutStore.ts    — frontend state for all cuts
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.modules.tb.api.ownership import (
    get_book_or_404,
    get_cut_or_404,
    scope_books,
    scope_cuts,
)
from app.modules.tb.models.cut import Cut
from app.modules.tb.schemas.cut import CutCreate, CutUpdate, CutResponse, CutBatchUpdateRequest

router = APIRouter(prefix="/cuts", tags=["cuts"])


@router.post("/", response_model=CutResponse, status_code=status.HTTP_201_CREATED)
def create_cut(cut: CutCreate, db: Session = Depends(get_db)):
    """Create a new cut with automatic section type assignment and margin validation"""
    from app.modules.tb.models.margin import Margin
    
    # Verify book exists
    book = get_book_or_404(cut.book_id, db)
    
    # Verify page number is valid
    if cut.page_number > book.total_pages:
        raise HTTPException(
            status_code=400,
            detail=f"Page {cut.page_number} exceeds book's total pages ({book.total_pages})"
        )
    
    # Check for margin configuration and validate cut doesn't overlap margins
    margin = db.query(Margin).filter(
        Margin.book_id == cut.book_id,
        Margin.page_number == cut.page_number
    ).first()
    
    if not margin:
        # Try book-level margins
        margin = db.query(Margin).filter(
            Margin.book_id == cut.book_id,
            Margin.apply_to_all_pages.is_(True)
        ).first()
    
    if not margin:
        # Try global margins
        margin = db.query(Margin).filter(
            Margin.book_id.is_(None),
            Margin.apply_to_all_pages.is_(True)
        ).first()
    
    # Validate cut against margins if they exist
    if margin:
        cut_right = cut.x + cut.width
        cut_bottom = cut.y + cut.height
        
        # Check if cut overlaps with margins
        if (cut.x < margin.left or 
            cut_right > (1.0 - margin.right) or
            cut.y < margin.top or 
            cut_bottom > (1.0 - margin.bottom)):
            raise HTTPException(
                status_code=400,
                detail=f"Cut overlaps with page margins (top={margin.top}, bottom={margin.bottom}, left={margin.left}, right={margin.right})"
            )
    
    # Get the current max section_order for this page
    max_order = db.query(Cut.section_order).filter(
        Cut.book_id == cut.book_id,
        Cut.page_number == cut.page_number
    ).order_by(Cut.section_order.desc()).first()
    
    # Calculate next order and section type
    next_order = (max_order[0] + 1) if max_order else 0
    
    # Alternate section types: front -> back -> front -> back ...
    # User can manually set to 'exclude' if needed
    if cut.section_type not in ['front', 'back', 'exclude']:
        cut.section_type = 'front' if next_order % 2 == 0 else 'back'
    
    # Create cut with the calculated order
    cut_data = cut.model_dump()
    cut_data['section_order'] = next_order
    
    db_cut = Cut(**cut_data)
    db.add(db_cut)
    db.commit()
    db.refresh(db_cut)
    
    return db_cut


@router.get("/", response_model=List[CutResponse])
def list_cuts(
    book_id: int = None,
    page_number: int = None,
    skip: int = 0,
    limit: int = 0,
    db: Session = Depends(get_db),
):
    """List cuts with optional filtering by book_id or page_number, ordered by section_order.

    Pass limit=0 (default) to return all matching cuts.
    """
    query = scope_cuts(db.query(Cut))
    
    if book_id:
        book = get_book_or_404(book_id, db)
        query = query.filter(Cut.book_id == book.id)
    
    if page_number:
        query = query.filter(Cut.page_number == page_number)
    
    query = query.order_by(Cut.page_number, Cut.section_order).offset(skip)
    if limit > 0:
        query = query.limit(limit)
    return query.all()


@router.get("/{cut_id}", response_model=CutResponse)
def get_cut(cut_id: int, db: Session = Depends(get_db)):
    """Get a specific cut by ID"""
    return get_cut_or_404(cut_id, db)


@router.put("/batch", response_model=List[CutResponse])
def update_cuts_batch(request: CutBatchUpdateRequest, db: Session = Depends(get_db)):
    """Update multiple cuts in a single transaction with optional version checking.
    
    If expected_version is provided for an item, the update will only apply
    if the cut's current version matches. This prevents overwrite collisions
    in multi-client scenarios. The version is auto-incremented on each update.
    """
    cut_ids = [item.id for item in request.items]
    cuts_by_id = {
        cut.id: cut
        for cut in scope_cuts(db.query(Cut)).filter(Cut.id.in_(cut_ids)).all()
    }
    
    missing = set(cut_ids) - set(cuts_by_id.keys())
    if missing:
        raise HTTPException(
            status_code=404,
            detail=f"Cuts not found: {sorted(missing)}"
        )
    
    updated = []
    for item in request.items:
        cut = cuts_by_id[item.id]
        
        # Version check if requested
        if item.expected_version is not None and cut.version != item.expected_version:
            raise HTTPException(
                status_code=409,
                detail=f"Cut {item.id} version conflict: expected {item.expected_version}, got {cut.version}"
            )
        
        update_data = item.updates.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(cut, field, value)
        
        # Auto-increment version
        cut.version = (cut.version or 1) + 1
        updated.append(cut)
    
    db.commit()
    for cut in updated:
        db.refresh(cut)
    
    return updated


@router.put("/{cut_id}", response_model=CutResponse)
def update_cut(
    cut_id: int,
    cut_update: CutUpdate,
    db: Session = Depends(get_db),
):
    """Update a cut"""
    cut = get_cut_or_404(cut_id, db)
    
    # Update fields
    update_data = cut_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(cut, field, value)
    
    # Auto-increment version
    cut.version = (cut.version or 1) + 1
    
    db.commit()
    db.refresh(cut)
    
    return cut


@router.delete("/{cut_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cut(cut_id: int, db: Session = Depends(get_db)):
    """Delete a cut"""
    cut = get_cut_or_404(cut_id, db)
    
    db.delete(cut)
    db.commit()
    
    return None


@router.post("/batch", response_model=List[CutResponse], status_code=status.HTTP_201_CREATED)
def create_cuts_batch(cuts: List[CutCreate], db: Session = Depends(get_db)):
    """Create multiple cuts in a single transaction for better performance"""
    if not cuts:
        raise HTTPException(status_code=400, detail="No cuts provided")
    
    # Verify all cuts belong to valid books and pages
    book_ids = set(cut.book_id for cut in cuts)
    books = {
        book.id: book
        for book in scope_books(db.query(Book)).filter(Book.id.in_(book_ids)).all()
    }
    
    if len(books) != len(book_ids):
        raise HTTPException(status_code=404, detail="One or more books not found")
    
    # Create all cuts
    db_cuts = []
    for cut_data in cuts:
        # Verify page number is valid
        book = books[cut_data.book_id]
        if cut_data.page_number > book.total_pages:
            raise HTTPException(
                status_code=400,
                detail=f"Page {cut_data.page_number} exceeds book's total pages ({book.total_pages})"
            )
        
        # section_order is already set by the frontend
        db_cut = Cut(**cut_data.model_dump())
        db_cuts.append(db_cut)
    
    # ORM-managed insert keeps objects persistent and id-populated after flush.
    db.add_all(db_cuts)
    db.flush()
    db.commit()
    
    return db_cuts


@router.delete("/book/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_all_cuts_for_book(book_id: int, db: Session = Depends(get_db)):
    """Delete all cuts for a specific book"""
    book = get_book_or_404(book_id, db)
    db.query(Cut).filter(Cut.book_id == book.id).delete()
    db.commit()
    
    return None
