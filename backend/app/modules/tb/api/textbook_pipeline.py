"""
API Router — Textbook Pipeline
===============================
Endpoints for the full intelligent textbook-to-Anki pipeline.
"""

import logging
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.tb.api.ownership import get_book_or_404
from app.modules.tb.models.book import Book
from app.services.storage import ensure_local
from app.modules.tb.services.textbook_pipeline import TextbookPipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/textbook-pipeline", tags=["textbook-pipeline"])


# ─────────────────────────────────────────────
# Request / Response schemas
# ─────────────────────────────────────────────

class HeadingScoreResponse(BaseModel):
    text: str
    page_number: int
    y_top: float
    score: float
    level: int
    heading_type: str
    signals: dict = {}


class FigureResponse(BaseModel):
    page_number: int
    y_start: float
    y_end: float
    x_start: float
    x_end: float
    figure_type: str
    confidence: float
    caption: str = ""
    nearest_heading: str = ""
    chapter: str = ""


class ChapterNodeResponse(BaseModel):
    title: str
    level: int
    page_number: int
    confidence: float
    heading_type: str
    local_index: str = ""
    deck_name: str = ""
    children: List["ChapterNodeResponse"] = []


ChapterNodeResponse.model_rebuild()


class DeckResponse(BaseModel):
    name: str
    text_card_count: int
    image_card_count: int
    total_cards: int
    parent: Optional[str] = None


class PipelineResponse(BaseModel):
    total_headings: int
    total_figures: int
    total_text_cards: int
    total_image_cards: int
    chapters: List[ChapterNodeResponse]
    figures: List[FigureResponse]
    decks: List[DeckResponse]
    body_font_size: float
    median_line_gap: float
    total_pages: int


class HeadingsOnlyResponse(BaseModel):
    headings: List[HeadingScoreResponse]
    body_font_size: float
    total_blocks: int


class FiguresOnlyResponse(BaseModel):
    figures: List[FigureResponse]
    total_figures: int


# ─────────────────────────────────────────────
# Helper to resolve book PDF path
# ─────────────────────────────────────────────

def _get_book_path(book_id: int, db: Session) -> Path:
    book = get_book_or_404(book_id, db)
    if not book.file_path:
        raise HTTPException(status_code=400, detail=f"Book {book_id} has no file")
    local_path = ensure_local(book.file_path)
    if not local_path.exists():
        raise HTTPException(status_code=404, detail=f"PDF file not found: {book.file_path}")
    return local_path


def _chapter_node_to_response(node) -> ChapterNodeResponse:
    return ChapterNodeResponse(
        title=node.title,
        level=node.level,
        page_number=node.page_number,
        confidence=node.confidence,
        heading_type=node.heading_type,
        local_index=node.local_index,
        deck_name=node.deck_name,
        children=[_chapter_node_to_response(c) for c in node.children],
    )


# ─────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────

@router.get("/process/{book_id}", response_model=PipelineResponse)
def run_full_pipeline(
    book_id: int,
    start_page: int = Query(1, ge=1),
    end_page: Optional[int] = Query(None, ge=1),
    heading_threshold: float = Query(0.35, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
):
    """
    Run the full 7-stage textbook pipeline.
    Returns chapters, figures, decks, and statistics.
    """
    pdf_path = _get_book_path(book_id, db)
    book = get_book_or_404(book_id, db)

    pipeline = TextbookPipeline()
    result = pipeline.process(
        pdf_path=pdf_path,
        book_title=book.title or "Textbook",
        start_page=start_page,
        end_page=end_page,
        heading_threshold=heading_threshold,
    )

    # Convert to response
    chapters_resp = [_chapter_node_to_response(c) for c in result.chapters]

    figures_resp = []
    for page_figs in result.figures.values():
        for fig in page_figs:
            figures_resp.append(FigureResponse(
                page_number=fig.page_number,
                y_start=fig.y_start,
                y_end=fig.y_end,
                x_start=fig.x_start,
                x_end=fig.x_end,
                figure_type=fig.figure_type.value,
                confidence=fig.confidence,
                caption=fig.caption,
                nearest_heading=fig.nearest_heading,
                chapter=fig.chapter,
            ))

    decks_resp = [
        DeckResponse(
            name=d.name,
            text_card_count=len(d.text_cards),
            image_card_count=len(d.image_cards),
            total_cards=d.total_cards,
            parent=d.parent,
        )
        for d in result.decks
    ]

    return PipelineResponse(
        total_headings=result.total_headings,
        total_figures=result.total_figures,
        total_text_cards=result.total_text_cards,
        total_image_cards=result.total_image_cards,
        chapters=chapters_resp,
        figures=figures_resp,
        decks=decks_resp,
        body_font_size=result.profile.body_font_size,
        median_line_gap=result.profile.median_line_gap,
        total_pages=result.profile.total_pages,
    )


@router.get("/headings/{book_id}", response_model=HeadingsOnlyResponse)
def detect_headings_only(
    book_id: int,
    start_page: int = Query(1, ge=1),
    end_page: Optional[int] = Query(None, ge=1),
    heading_threshold: float = Query(0.35, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
):
    """
    Run heading detection only (stages 1-2).
    Returns scored headings with signal breakdown.
    """
    pdf_path = _get_book_path(book_id, db)

    pipeline = TextbookPipeline()
    blocks, scores, profile = pipeline.process_headings_only(
        pdf_path=pdf_path,
        start_page=start_page,
        end_page=end_page,
        heading_threshold=heading_threshold,
    )

    headings = []
    for block, hs in zip(blocks, scores):
        if hs.score >= heading_threshold:
            headings.append(HeadingScoreResponse(
                text=block.text.strip()[:200],
                page_number=block.page_number,
                y_top=block.y_top,
                score=hs.score,
                level=hs.level,
                heading_type=hs.heading_type.value,
                signals=hs.signals,
            ))

    return HeadingsOnlyResponse(
        headings=headings,
        body_font_size=profile.body_font_size,
        total_blocks=len(blocks),
    )


@router.get("/figures/{book_id}", response_model=FiguresOnlyResponse)
def detect_figures_only(
    book_id: int,
    start_page: int = Query(1, ge=1),
    end_page: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
):
    """
    Run figure detection only (stages 1, 3-4).
    Returns figures with captions.
    """
    pdf_path = _get_book_path(book_id, db)

    pipeline = TextbookPipeline()
    all_figures = pipeline.process_figures_only(
        pdf_path=pdf_path,
        start_page=start_page,
        end_page=end_page,
    )

    figures_resp = []
    for page_figs in all_figures.values():
        for fig in page_figs:
            figures_resp.append(FigureResponse(
                page_number=fig.page_number,
                y_start=fig.y_start,
                y_end=fig.y_end,
                x_start=fig.x_start,
                x_end=fig.x_end,
                figure_type=fig.figure_type.value,
                confidence=fig.confidence,
                caption=fig.caption,
                nearest_heading=fig.nearest_heading,
                chapter=fig.chapter,
            ))

    return FiguresOnlyResponse(
        figures=figures_resp,
        total_figures=len(figures_resp),
    )
