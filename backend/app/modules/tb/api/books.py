"""
Books API
=========
REST endpoints for uploading, browsing, and managing books (PDF files).

Endpoints:
  POST /books/           — Upload a new PDF book (multipart/form-data)
  GET  /books/           — List all books (optionally filtered by topic)
  GET  /books/{id}       — Get a single book with full detail (cut count, etc.)
  PATCH /books/{id}      — Update book metadata (title, author, topic, etc.)
  DELETE /books/{id}     — Delete a book and all its related data (cascade)

Book Upload Flow:
  1. Validate file type (.pdf) and size (<= MAX_UPLOAD_SIZE)
  2. Sanitize the filename to prevent path traversal
  3. Save to local storage (+ GCS in production) via StorageService
  4. Extract page count via PDFProcessor
  5. Insert row into the `books` table
  6. Return BookResponse to the frontend

Related files:
  - backend/app/modules/tb/models/book.py        — ORM model
  - backend/app/modules/tb/schemas/book.py       — Pydantic request/response schemas
  - backend/app/services/storage.py              — file save/retrieve logic
  - backend/app/modules/tb/services/pdf_processor.py — page count extraction
  - frontend/src/lib/api/client.ts               — frontend API calls
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from typing import Annotated, List, Optional
from pathlib import Path
import re

from app.auth.actor import Actor
from app.auth.dependencies import require_auth
from app.auth.identity import resolve_learner
from app.database import get_db
from app.modules.tb.models.book import Book
from app.modules.tb.schemas.book import BookUpdate, BookResponse, BookDetailResponse
from app.modules.tb.services.pdf_processor import PDFProcessor
from app.services.storage import StorageService
from app.config import settings

router = APIRouter(prefix="/books", tags=["books"])

# Sanitize filenames: allow only alphanumeric, dots, hyphens, underscores, spaces
_SAFE_FILENAME_RE = re.compile(r'[^\w\s.\-]', re.UNICODE)


def _sanitize_filename(name: str) -> str:
    """Remove potentially dangerous characters from a filename."""
    return _SAFE_FILENAME_RE.sub('_', name).strip()


@router.post("/", response_model=BookResponse, status_code=status.HTTP_201_CREATED)
async def upload_book(
    actor: Annotated[Actor, Depends(require_auth)],
    db: Session = Depends(get_db),
    file: UploadFile = File(...),
    title: str = None,
    author: str = None,
    description: str = None,
    book_type: str = None,
    topic_id: int = None,
    notes: str = None,
):
    """Upload a new PDF book"""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    if file.size and file.size > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {settings.MAX_UPLOAD_SIZE // (1024 * 1024)}MB",
        )

    safe_filename = _sanitize_filename(file.filename)
    learner = resolve_learner(actor, db)

    # Initialize services
    storage = StorageService()
    pdf_processor = PDFProcessor()

    # Save file
    file_path = await storage.save_upload(file, subfolder="books")

    try:
        # Get PDF metadata
        page_count = pdf_processor.get_page_count(file_path)
        file_size = storage.get_file_size(file_path)

        # Create book record — bind to the authenticated learner
        book = Book(
            learner_id=learner.id,
            title=title or safe_filename,
            author=author,
            description=description,
            type=book_type,
            topic_id=topic_id,
            file_path=str(file_path),
            file_name=safe_filename,
            total_pages=page_count,
            file_size=file_size,
            notes=notes,
        )
        db.add(book)
        db.commit()
        db.refresh(book)

        return book

    except Exception as e:
        # Cleanup on error
        storage.delete_file(file_path)
        raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(e)}")


from sqlalchemy import or_

@router.get("/", response_model=List[BookResponse])
def list_books(
    actor: Annotated[Actor, Depends(require_auth)],
    skip: int = 0,
    limit: int = 100,
    book_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List books owned by the authenticated user, plus legacy public books."""
    learner = resolve_learner(actor, db)
    if settings.auth_disabled:
        query = db.query(Book)
    else:
        # Filter: (own books) OR (legacy public books with no owner)
        query = db.query(Book).filter(
            or_(Book.learner_id == learner.id, Book.learner_id == None)
        )

    if book_type:
        query = query.filter(Book.type == book_type)

    return query.offset(skip).limit(limit).all()


@router.get("/{book_id}", response_model=BookDetailResponse)
def get_book(
    book_id: int,
    actor: Annotated[Actor, Depends(require_auth)],
    db: Session = Depends(get_db),
):
    """Get a specific book. Returns 404 if not found or not owned by caller."""
    if settings.auth_disabled:
        book = db.query(Book).filter(Book.id == book_id).first()
    else:
        learner = resolve_learner(actor, db)
        book = (
            db.query(Book)
            .filter(Book.id == book_id, Book.learner_id == learner.id)
            .first()
        )

    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    book_dict = book.__dict__
    book_dict["cuts_count"] = len(book.cuts)

    return book_dict


@router.put("/{book_id}", response_model=BookResponse)
def update_book(
    book_id: int,
    book_update: BookUpdate,
    actor: Annotated[Actor, Depends(require_auth)],
    db: Session = Depends(get_db),
):
    """Update book metadata. Ownership enforced."""
    if settings.auth_disabled:
        book = db.query(Book).filter(Book.id == book_id).first()
    else:
        learner = resolve_learner(actor, db)
        book = (
            db.query(Book)
            .filter(Book.id == book_id, Book.learner_id == learner.id)
            .first()
        )

    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    update_data = book_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(book, field, value)

    db.commit()
    db.refresh(book)

    return book


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(
    book_id: int,
    actor: Annotated[Actor, Depends(require_auth)],
    db: Session = Depends(get_db),
):
    """Delete a book and its associated file. Ownership enforced."""
    if settings.auth_disabled:
        book = db.query(Book).filter(Book.id == book_id).first()
    else:
        learner = resolve_learner(actor, db)
        book = (
            db.query(Book)
            .filter(Book.id == book_id, Book.learner_id == learner.id)
            .first()
        )

    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    # Delete file
    storage = StorageService()
    storage.delete_file(Path(book.file_path))
    # Delete database record (cascades to cuts)
    db.delete(book)
    db.commit()
    
    return None
