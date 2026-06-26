from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models.topic import Topic
from app.models.area import Area
from app.modules.core.api.ownership import (
    apply_learner_filter,
    auth_disabled,
    current_learner_or_401,
)
from app.modules.tb.models.book import Book
from app.modules.tb.schemas.book import BookMoveRequest
from app.schemas.topic import (
    TopicCreate,
    TopicUpdate,
    TopicResponse,
    TopicDetailResponse,
    TopicMoveRequest,
    TopicReorderRequest,
)
from app.schemas.topic import BookBrief

from app.auth.dependencies import require_current_learner

router = APIRouter(prefix="/topics", tags=["topics"], dependencies=[Depends(require_current_learner)])


def _get_area_or_404(db: Session, area_id: int) -> Area:
    area = apply_learner_filter(db.query(Area).filter(Area.id == area_id), Area, db).first()
    if not area:
        raise HTTPException(status_code=404, detail="Area not found")
    return area


def _get_topic_or_404(db: Session, topic_id: int) -> Topic:
    topic = apply_learner_filter(db.query(Topic).filter(Topic.id == topic_id), Topic, db).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    return topic


def _book_visible(book: Book, learner_id: int | None) -> bool:
    if auth_disabled():
        return True
    return book.learner_id == learner_id


@router.post("/", response_model=TopicResponse, status_code=status.HTTP_201_CREATED)
def create_topic(topic_in: TopicCreate, db: Session = Depends(get_db)):
    """Create a new topic within an area."""
    learner_id = current_learner_or_401(db).id
    _get_area_or_404(db, topic_in.area_id)

    max_order = (
        apply_learner_filter(
            db.query(Topic).filter(Topic.area_id == topic_in.area_id), Topic, db
        )
        .order_by(Topic.sort_order.desc())
        .first()
    )
    next_order = (max_order.sort_order + 1) if max_order else 0

    topic = Topic(
        learner_id=learner_id,
        area_id=topic_in.area_id,
        name=topic_in.name,
        description=topic_in.description,
        icon=topic_in.icon,
        color=topic_in.color,
        sort_order=next_order,
    )
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return topic


@router.get("/", response_model=List[TopicResponse])
def list_topics(
    area_id: int = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(500, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """List topics, optionally filtered by area."""
    query = apply_learner_filter(db.query(Topic), Topic, db)
    if area_id is not None:
        _get_area_or_404(db, area_id)
        query = query.filter(Topic.area_id == area_id)
    return query.order_by(Topic.sort_order).offset(skip).limit(limit).all()


@router.get("/{topic_id}", response_model=TopicDetailResponse)
def get_topic(topic_id: int, db: Session = Depends(get_db)):
    """Get a specific topic with its books."""
    learner_id = current_learner_or_401(db).id
    topic = _get_topic_or_404(db, topic_id)

    books_brief = [
        BookBrief(
            id=b.id,
            title=b.title,
            author=b.author,
            total_pages=b.total_pages,
            file_size=b.file_size,
        )
        for b in topic.books
        if _book_visible(b, learner_id)
    ]

    return TopicDetailResponse(
        id=topic.id,
        area_id=topic.area_id,
        name=topic.name,
        description=topic.description,
        icon=topic.icon,
        color=topic.color,
        sort_order=topic.sort_order,
        created_at=topic.created_at,
        updated_at=topic.updated_at,
        books=books_brief,
    )


@router.put("/{topic_id}", response_model=TopicResponse)
def update_topic(topic_id: int, topic_update: TopicUpdate, db: Session = Depends(get_db)):
    """Update a topic."""
    topic = _get_topic_or_404(db, topic_id)

    update_data = topic_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(topic, field, value)

    db.commit()
    db.refresh(topic)
    return topic


@router.delete("/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_topic(topic_id: int, db: Session = Depends(get_db)):
    """Delete a topic. Books in this topic become unassigned."""
    topic = _get_topic_or_404(db, topic_id)

    book_query = db.query(Book).filter(Book.topic_id == topic_id)
    if not auth_disabled():
        learner_id = current_learner_or_401(db).id
        book_query = book_query.filter(Book.learner_id == learner_id)
    book_query.update({"topic_id": None})
    db.delete(topic)
    db.commit()
    return None


@router.post("/{topic_id}/move", response_model=TopicResponse)
def move_topic(topic_id: int, req: TopicMoveRequest, db: Session = Depends(get_db)):
    """Move a topic to a different area."""
    topic = _get_topic_or_404(db, topic_id)
    _get_area_or_404(db, req.area_id)

    max_order = (
        apply_learner_filter(
            db.query(Topic).filter(Topic.area_id == req.area_id), Topic, db
        )
        .order_by(Topic.sort_order.desc())
        .first()
    )
    topic.area_id = req.area_id
    topic.sort_order = (max_order.sort_order + 1) if max_order else 0

    db.commit()
    db.refresh(topic)
    return topic


@router.post("/reorder", status_code=status.HTTP_204_NO_CONTENT)
def reorder_topics(req: TopicReorderRequest, db: Session = Depends(get_db)):
    """Reorder topics within an area."""
    _get_area_or_404(db, req.area_id)
    for idx, topic_id in enumerate(req.ordered_ids):
        topic = apply_learner_filter(
            db.query(Topic).filter(Topic.id == topic_id, Topic.area_id == req.area_id),
            Topic,
            db,
        ).first()
        if topic:
            topic.sort_order = idx
    db.commit()
    return None


@router.post("/books/{book_id}/move", response_model=dict)
def move_book_to_topic(book_id: int, req: BookMoveRequest, db: Session = Depends(get_db)):
    """Move a book to a different topic (or unassign with topic_id=None)."""
    learner_id = current_learner_or_401(db).id
    if auth_disabled():
        book = db.query(Book).filter(Book.id == book_id).first()
    else:
        book = db.query(Book).filter(Book.id == book_id, Book.learner_id == learner_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    if req.topic_id is not None:
        _get_topic_or_404(db, req.topic_id)

    book.topic_id = req.topic_id
    db.commit()
    db.refresh(book)
    return {"id": book.id, "topic_id": book.topic_id}


@router.get("/search/{query}", response_model=List[TopicResponse])
def search_topics(query: str, db: Session = Depends(get_db)):
    """Search topics by name."""
    topics = (
        apply_learner_filter(
            db.query(Topic).filter(Topic.name.ilike(f"%{query}%")), Topic, db
        )
        .order_by(Topic.sort_order)
        .all()
    )
    return topics
