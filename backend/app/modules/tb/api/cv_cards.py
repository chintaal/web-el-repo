"""
CV Auto Cards Maker — API Route
================================
Dedicated route for the computer-vision-first card extraction pipeline.

Flow:
  1. POST /cv-cards/upload-examples  — optional: upload positive/negative regions
  2. POST /cv-cards/detect           — detect headings using CV signals
  3. POST /cv-cards/generate         — detect + pair with content → card proposals
  4. POST /cv-cards/accept           — persist accepted cards to DB
"""

import logging
from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.tb.api.ownership import get_book_or_404 as _get_book_or_404
from app.modules.tb.models.cut import Cut
from app.modules.tb.schemas.cv_cards import (
    CVAcceptRequest,
    CVAcceptResponse,
    CVCardResponse,
    CVDetectRequest,
    CVDetectResponse,
    CVExampleRegion,
    CVGenerateRequest,
    CVGenerateResponse,
    CVHeadingResponse,
    CVUploadExamplesRequest,
    CVUploadExamplesResponse,
    CVVisualReasoningResponse,
)
from app.modules.tb.services.cv_cards_engine import (
    CVCardsEngine,
    CVHeading,
    ExampleGuidance,
)
from app.services.storage import ensure_local

router = APIRouter(prefix="/cv-cards", tags=["cv-cards"])
_engine = CVCardsEngine()
logger = logging.getLogger(__name__)

# Per-book guidance cache (in-memory; lost on restart — acceptable for guidance)
_guidance_cache: Dict[int, ExampleGuidance] = {}
def _heading_to_response(h: CVHeading) -> CVHeadingResponse:
    return CVHeadingResponse(
        page_number=h.page_number,
        y_start=h.y_start,
        y_end=h.y_end,
        text=h.text,
        level=h.level,
        confidence=h.confidence,
        font_size=h.font_size,
        is_bold=h.is_bold,
        detection_source=h.detection_source,
        reasoning=CVVisualReasoningResponse(
            font_size_ratio=h.reasoning.font_size_ratio,
            is_bold=h.reasoning.is_bold,
            whitespace_above=h.reasoning.whitespace_above,
            whitespace_below=h.reasoning.whitespace_below,
            block_isolation=h.reasoning.block_isolation,
            horizontal_alignment=h.reasoning.horizontal_alignment,
            indentation_px=h.reasoning.indentation_px,
            bbox_width_ratio=h.reasoning.bbox_width_ratio,
            short_text=h.reasoning.short_text,
            numbered_prefix=h.reasoning.numbered_prefix,
            all_caps=h.reasoning.all_caps,
            color_differs=h.reasoning.color_differs,
            matched_positive_example=h.reasoning.matched_positive_example,
            matched_negative_example=h.reasoning.matched_negative_example,
            signals_summary=h.reasoning.summary,
        ),
    )


def _level_counts(headings: List[CVHeading]) -> dict:
    counts: Dict[int, int] = {}
    for h in headings:
        counts[h.level] = counts.get(h.level, 0) + 1
    return counts


# ───────────────────────────────────────────────
# 1. Upload examples (optional)
# ───────────────────────────────────────────────

@router.post("/upload-examples", response_model=CVUploadExamplesResponse)
def upload_examples(request: CVUploadExamplesRequest, db: Session = Depends(get_db)):
    """
    Upload positive and/or negative example regions for heading guidance.

    Positive examples: regions showing valid headings (chapter, section, subsection).
    Negative examples: regions showing non-headings (bold inline, captions, labels).

    These are optional — the engine works without them for standard textbook layouts.
    """
    book = _get_book_or_404(request.book_id, db)

    try:
        pdf_path = ensure_local(book.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="PDF file not found on disk")

    positive = [
        {"page_number": r.page_number, "x": r.x, "y": r.y,
         "width": r.width, "height": r.height}
        for r in request.positive_regions
    ]
    negative = [
        {"page_number": r.page_number, "x": r.x, "y": r.y,
         "width": r.width, "height": r.height}
        for r in request.negative_regions
    ]

    guidance = _engine.build_example_guidance(
        pdf_path=pdf_path,
        positive_regions=positive or None,
        negative_regions=negative or None,
    )

    _guidance_cache[book.id] = guidance

    return CVUploadExamplesResponse(
        success=True,
        positive_profiles=len(guidance.positive_profiles),
        negative_profiles=len(guidance.negative_profiles),
    )


# ───────────────────────────────────────────────
# 2. Detect headings
# ───────────────────────────────────────────────

@router.post("/detect", response_model=CVDetectResponse)
def detect_headings(request: CVDetectRequest, db: Session = Depends(get_db)):
    """
    Detect headings using CV visual signals.

    Returns heading level, confidence, and full visual reasoning for each detection.
    """
    book = _get_book_or_404(request.book_id, db)

    try:
        pdf_path = ensure_local(book.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="PDF file not found on disk")

    guidance = _guidance_cache.get(book.id) if request.use_examples else None

    headings = _engine.detect_headings(
        pdf_path=pdf_path,
        start_page=request.start_page,
        end_page=request.end_page,
        guidance=guidance,
    )

    return CVDetectResponse(
        book_id=book.id,
        total_headings=len(headings),
        headings=[_heading_to_response(h) for h in headings],
        level_counts=_level_counts(headings),
    )


# ───────────────────────────────────────────────
# 3. Generate cards
# ───────────────────────────────────────────────

@router.post("/generate", response_model=CVGenerateResponse)
def generate_cards(request: CVGenerateRequest, db: Session = Depends(get_db)):
    """
    Full pipeline: detect headings → pair with content → return card proposals.

    Each card has a heading (front) and a content span (back) that may cross pages.
    """
    book = _get_book_or_404(request.book_id, db)

    try:
        pdf_path = ensure_local(book.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="PDF file not found on disk")

    guidance = _guidance_cache.get(book.id) if request.use_examples else None

    # Allow overriding min confidence
    if request.min_confidence is not None:
        original_threshold = _engine.MIN_CONFIDENCE
        _engine.MIN_CONFIDENCE = request.min_confidence

    try:
        proposals = _engine.generate_cards(
            pdf_path=pdf_path,
            start_page=request.start_page,
            end_page=request.end_page,
            guidance=guidance,
            protect_figures=request.protect_figures,
            protect_tables=request.protect_tables,
        )
    finally:
        if request.min_confidence is not None:
            _engine.MIN_CONFIDENCE = original_threshold

    cards: List[CVCardResponse] = []
    for i, proposal in enumerate(proposals):
        h = proposal.heading
        cards.append(CVCardResponse(
            temp_id=f"cv_{i}_front",
            card_index=proposal.card_index,
            heading_page=h.page_number,
            heading_y_start=h.y_start,
            heading_y_end=h.y_end,
            heading_text=h.text,
            heading_level=h.level,
            heading_confidence=h.confidence,
            heading_detection_source=h.detection_source,
            reasoning=CVVisualReasoningResponse(
                font_size_ratio=h.reasoning.font_size_ratio,
                is_bold=h.reasoning.is_bold,
                whitespace_above=h.reasoning.whitespace_above,
                whitespace_below=h.reasoning.whitespace_below,
                block_isolation=h.reasoning.block_isolation,
                horizontal_alignment=h.reasoning.horizontal_alignment,
                indentation_px=h.reasoning.indentation_px,
                bbox_width_ratio=h.reasoning.bbox_width_ratio,
                short_text=h.reasoning.short_text,
                numbered_prefix=h.reasoning.numbered_prefix,
                all_caps=h.reasoning.all_caps,
                color_differs=h.reasoning.color_differs,
                matched_positive_example=h.reasoning.matched_positive_example,
                matched_negative_example=h.reasoning.matched_negative_example,
                signals_summary=h.reasoning.summary,
            ),
            content_start_page=proposal.content.start_page,
            content_start_y=proposal.content.start_y,
            content_end_page=proposal.content.end_page,
            content_end_y=proposal.content.end_y,
            content_preview=proposal.content.text_preview,
            section_type="front",
            section_order=i,
            suitability_score=h.confidence,
            suitability_label="recommended" if h.confidence >= 0.7 else "review",
            heading_path=h.text,
        ))

    all_headings = [p.heading for p in proposals]

    return CVGenerateResponse(
        book_id=book.id,
        total_cards=len(cards),
        headings_detected=len(all_headings),
        cards=cards,
        level_counts=_level_counts(all_headings),
    )


# ───────────────────────────────────────────────
# 4. Accept cards
# ───────────────────────────────────────────────

@router.post("/accept", response_model=CVAcceptResponse)
def accept_cards(request: CVAcceptRequest, db: Session = Depends(get_db)):
    """
    Persist accepted CV-generated cards to the database as Cut rows.

    Compatible with the existing Anki export pipeline.
    """
    book = _get_book_or_404(request.book_id, db)

    # Replace existing cuts for this book (same pattern as auto_cutter accept)
    db.query(Cut).filter(Cut.book_id == book.id).delete(synchronize_session=False)

    db_cuts: List[Cut] = []
    for i, item in enumerate(request.cuts):
        if item.page_number > book.total_pages:
            raise HTTPException(
                status_code=400,
                detail=f"Page {item.page_number} exceeds book total pages ({book.total_pages})",
            )

        tags = item.tags
        if not tags and item.heading_path:
            tags = item.heading_path.replace(" > ", "::")

        db_cut = Cut(
            book_id=book.id,
            page_number=item.page_number,
            x=item.x,
            y=item.y,
            width=item.width,
            height=item.height,
            absolute_y=item.absolute_y,
            absolute_height=item.absolute_height,
            section_type=item.section_type,
            section_order=item.section_order if item.section_order > 0 else i,
            tags=tags,
            front_text=item.front_text[:512] if item.front_text else None,
            back_text=item.back_text[:512] if item.back_text else None,
        )
        db_cuts.append(db_cut)

    db.add_all(db_cuts)
    db.flush()
    cut_ids = [c.id for c in db_cuts]
    db.commit()

    return CVAcceptResponse(
        book_id=book.id,
        cuts_created=len(db_cuts),
        cut_ids=cut_ids,
    )
