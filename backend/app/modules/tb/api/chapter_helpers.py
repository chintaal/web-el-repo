"""
Shared helpers for chapter route modules.

These are thin response-construction utilities, not business logic.
Business logic stays in ChapterSplitterService.
"""

import logging
from typing import Any

from sqlalchemy.orm import Session

from app.modules.tb.models.book import Book
from app.modules.tb.models.chapter import Chapter
from app.modules.tb.api.ownership import get_book_or_404
from app.modules.tb.schemas.chapter import ChapterResponse, DetectionStatus
from app.modules.tb.services.chapter_splitter import ChapterSplitterService

splitter = ChapterSplitterService()
logger = logging.getLogger(__name__)

LEVEL_LABELS = {0: "chapter", 1: "section", 2: "subsection", 3: "topic"}


def chapter_to_response(ch: Chapter) -> ChapterResponse:
    return ChapterResponse.model_validate(ch)


def build_detection_status(
    book: Book, result: Any, *, toc_detected: bool, db: Session
) -> DetectionStatus:
    """
    Build the standard DetectionStatus response from a detection result.
    All 5 detection routes share this exact response shape.
    """
    chapters = (
        db.query(Chapter)
        .filter(Chapter.book_id == book.id)
        .order_by(Chapter.order)
        .all()
    )

    level_stats: dict[str, int] = {}
    for ch in chapters:
        label = LEVEL_LABELS.get(ch.level, f"level_{ch.level}")
        level_stats[label] = level_stats.get(label, 0) + 1

    return DetectionStatus(
        book_id=book.id,
        book_title=book.title,
        total_pages=book.total_pages,
        toc_detected=toc_detected,
        toc_pages=result.toc_pages,
        chapters_detected=len(chapters),
        page_offset=result.page_offset,
        detection_method=result.method,
        overall_confidence=result.confidence,
        level_stats=level_stats,
        chapters=[chapter_to_response(ch) for ch in chapters],
    )
