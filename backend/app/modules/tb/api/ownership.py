"""Request-scoped textbook ownership helpers.

All `/tb/*` routes now resolve the authenticated learner once at router-entry.
These helpers use that cached learner to scope book/chapter/cut/card access
without forcing every route to thread the actor through its signature.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.orm import Query, Session

from app.auth.identity import get_current_learner
from app.modules.core.api.ownership import auth_disabled, current_learner_or_401
from app.modules.tb.models.book import Book
from app.modules.tb.models.card import Card
from app.modules.tb.models.chapter import Chapter
from app.modules.tb.models.cut import Cut


def scope_books(query: Query) -> Query:
    if auth_disabled():
        return query
    learner = current_learner_or_401(query.session)
    return query.filter(Book.learner_id == learner.id)


def scope_chapters(query: Query) -> Query:
    if auth_disabled():
        return query
    learner = current_learner_or_401(query.session)
    return query.join(Book, Chapter.book_id == Book.id).filter(Book.learner_id == learner.id)


def scope_cuts(query: Query) -> Query:
    if auth_disabled():
        return query
    learner = current_learner_or_401(query.session)
    return query.join(Book, Cut.book_id == Book.id).filter(Book.learner_id == learner.id)


def scope_cards(query: Query) -> Query:
    if auth_disabled():
        return query
    learner = current_learner_or_401(query.session)
    return query.join(Book, Card.book_id == Book.id).filter(Book.learner_id == learner.id)


def get_book_or_404(book_id: int, db: Session) -> Book:
    book = scope_books(db.query(Book)).filter(Book.id == book_id).first()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


def get_chapter_or_404(chapter_id: int, db: Session) -> Chapter:
    chapter = scope_chapters(db.query(Chapter)).filter(Chapter.id == chapter_id).first()
    if chapter is None:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return chapter


def get_cut_or_404(cut_id: int, db: Session) -> Cut:
    cut = scope_cuts(db.query(Cut)).filter(Cut.id == cut_id).first()
    if cut is None:
        raise HTTPException(status_code=404, detail="Cut not found")
    return cut


def get_card_or_404(card_id: int, db: Session) -> Card:
    card = scope_cards(db.query(Card)).filter(Card.id == card_id).first()
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")
    return card
