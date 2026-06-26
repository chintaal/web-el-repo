"""
Cards API — CRUD for flashcards within chapters.

Cards are the persistent content entities created from chapter workspaces.
Each card belongs to exactly one chapter (and transitively to a book).
"""

import logging
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.tb.api.ownership import (
    get_book_or_404,
    get_card_or_404,
    get_chapter_or_404,
    scope_cards,
)
from app.modules.tb.models.book import Book
from app.modules.tb.models.chapter import Chapter
from app.modules.tb.models.card import Card
from app.modules.tb.schemas.card import CardCreate, CardUpdate, CardResponse

router = APIRouter(prefix="/cards", tags=["cards"])
logger = logging.getLogger(__name__)


def _sync_counts(db: Session, chapter_id: int) -> None:
    """Update cached card_count on chapter and book after card mutations."""
    chapter = db.query(Chapter).filter(Chapter.id == chapter_id).first()
    if not chapter:
        return
    chapter.card_count = db.query(Card).filter(Card.chapter_id == chapter_id).count()
    book = db.query(Book).filter(Book.id == chapter.book_id).first()
    if book:
        book.card_count = db.query(Card).filter(Card.book_id == book.id).count()


def _generate_card_name(chapter: Chapter, book: Book, position: int) -> str:
    """Generate a card name using the naming hierarchy:
    nearest heading (chapter title) > book title + page range.
    """
    if chapter.title:
        return f"{chapter.title} - Card {position}"
    return f"{book.title} - pp.{chapter.start_page}-{chapter.end_page} - Card {position}"


# ──────────────────────────────────────────
# CRUD
# ──────────────────────────────────────────


@router.post("/", response_model=CardResponse, status_code=201)
def create_card(data: CardCreate, db: Session = Depends(get_db)):
    """Create a new card within a chapter."""
    chapter = get_chapter_or_404(data.chapter_id, db)
    book = get_book_or_404(data.book_id, db)
    if chapter.book_id != data.book_id:
        raise HTTPException(status_code=400, detail="Chapter does not belong to this book")

    card = Card(
        book_id=data.book_id,
        chapter_id=data.chapter_id,
        card_name=data.card_name,
        front=data.front,
        back=data.back,
        image_path=data.image_path,
        card_type=data.card_type,
        source_reference=data.source_reference,
        topic_key=data.topic_key,
        difficulty=data.difficulty,
        order=data.order,
    )
    db.add(card)
    db.flush()
    _sync_counts(db, data.chapter_id)
    db.commit()
    db.refresh(card)
    return card


@router.get("/", response_model=List[CardResponse])
def list_cards(
    book_id: Optional[int] = Query(None),
    chapter_id: Optional[int] = Query(None),
    card_type: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(5000, ge=1, le=10000),
    db: Session = Depends(get_db),
):
    """List cards, optionally filtered by book, chapter, or card_type."""
    query = scope_cards(db.query(Card))
    if book_id is not None:
        book = get_book_or_404(book_id, db)
        query = query.filter(Card.book_id == book.id)
    if chapter_id is not None:
        chapter = get_chapter_or_404(chapter_id, db)
        query = query.filter(Card.chapter_id == chapter.id)
    if card_type is not None:
        query = query.filter(Card.card_type == card_type)
    return query.order_by(Card.order, Card.id).offset(skip).limit(limit).all()


@router.get("/chapter/{chapter_id}", response_model=List[CardResponse])
def list_chapter_cards(
    chapter_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(2000, ge=1, le=10000),
    db: Session = Depends(get_db),
):
    """List all cards for a specific chapter."""
    chapter = get_chapter_or_404(chapter_id, db)
    return (
        db.query(Card)
        .filter(Card.chapter_id == chapter.id)
        .order_by(Card.order, Card.id)
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{card_id}", response_model=CardResponse)
def get_card(card_id: int, db: Session = Depends(get_db)):
    """Get a single card by ID."""
    return get_card_or_404(card_id, db)


@router.put("/{card_id}", response_model=CardResponse)
def update_card(card_id: int, updates: CardUpdate, db: Session = Depends(get_db)):
    """Update a card's content."""
    card = get_card_or_404(card_id, db)

    update_data = updates.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(card, field, value)

    db.commit()
    db.refresh(card)
    return card


@router.delete("/{card_id}", status_code=204)
def delete_card(card_id: int, db: Session = Depends(get_db)):
    """Delete a card and update cached counts."""
    card = get_card_or_404(card_id, db)

    chapter_id = card.chapter_id
    db.delete(card)
    db.flush()
    _sync_counts(db, chapter_id)
    db.commit()


@router.delete("/chapter/{chapter_id}", status_code=204)
def delete_chapter_cards(chapter_id: int, db: Session = Depends(get_db)):
    """Delete all cards for a chapter."""
    chapter = get_chapter_or_404(chapter_id, db)

    db.query(Card).filter(Card.chapter_id == chapter_id).delete()
    db.flush()
    _sync_counts(db, chapter_id)
    db.commit()
