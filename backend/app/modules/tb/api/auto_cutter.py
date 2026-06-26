"""
Auto Cutter API
===============
Endpoints for the semantic textbook segmentation engine.

Flow:
  1. GET  /auto-cutter/suggest-headings/{book_id}  — get chapter tree as heading candidates
  2. POST /auto-cutter/learn-from-anchors           — train CV model from selected headings
  3. POST /auto-cutter/generate                     — run segmentation, return proposed card pairs
  4. POST /auto-cutter/accept                       — persist accepted cuts to DB
"""

import logging
from typing import List

from app.services.storage import ensure_local

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.tb.api.ownership import get_book_or_404 as _get_book_or_404
from app.modules.tb.models.chapter import Chapter
from app.modules.tb.models.cut import Cut
from app.modules.tb.schemas.auto_cutter import (
    AutoCutRequest,
    AutoCutGenerateResponse,
    ProposedCutResponse,
    AcceptCutsRequest,
    AcceptCutsResponse,
    LearnFromAnchorsRequest,
    LearnRequest,
    LearnResponse,
)
from app.modules.tb.services.auto_cutter import AutoCutter, HeadingAnchor
from app.modules.tb.services.layout_learner import LayoutLearner, RegionBBox
from app.modules.tb.services.chapter_splitter import ChapterSplitterService
from app.modules.tb.services.reliable_pipeline import (
    ChapterBoundary,
    PipelineConfig,
    ReliablePipeline,
)

router = APIRouter(prefix="/auto-cutter", tags=["auto-cutter"])
_auto_cutter = AutoCutter()
_layout_learner = LayoutLearner()
_splitter = ChapterSplitterService()
_reliable = ReliablePipeline(_auto_cutter)
logger = logging.getLogger(__name__)


def _load_chapter_boundaries(db: Session, book_id: int) -> list[ChapterBoundary]:
    """Pull confirmed chapter boundaries from the chapters table."""
    rows = (
        db.query(Chapter)
        .filter(Chapter.book_id == book_id, Chapter.level == 0)
        .order_by(Chapter.start_page)
        .all()
    )
    return [
        ChapterBoundary(
            title=row.title,
            start_page=row.start_page,
            end_page=row.end_page,
            level=row.level,
            excluded=bool(row.excluded),
        )
        for row in rows
    ]
@router.get("/suggest-headings/{book_id}")
def suggest_headings(book_id: int, db: Session = Depends(get_db)):
    """
    Return the chapter tree for a book as heading candidates.
    If no chapters exist, returns an empty list — the frontend should
    prompt the user to detect chapters first.
    """
    _get_book_or_404(book_id, db)
    tree = _splitter.get_chapter_tree(db, book_id)
    return {"book_id": book_id, "headings": tree}


@router.post("/learn", response_model=LearnResponse)
def learn_from_examples(request: LearnRequest, db: Session = Depends(get_db)):
    """
    Train the CV heading model from user-drawn regions on the PDF (Ankify-style).

    Send regions drawn on the page (e.g. "this is a question/heading", "this is answer").
    Regions with label "heading" are used as positive examples; the model learns
    their visual style and finds similar headings across the book.
    """
    book = _get_book_or_404(request.book_id, db)
    try:
        pdf_path = ensure_local(book.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="PDF file not found on disk")

    heading_examples = [e for e in request.examples if e.label == "heading"]
    if len(heading_examples) < 2:
        return LearnResponse(success=False, examples_used=0, headings_detected=0)

    positive_bboxes = [
        RegionBBox(
            page_number=e.page_number,
            x=e.x, y=e.y, width=e.width, height=e.height,
            label="heading",
        )
        for e in heading_examples
    ]

    success, examples_used = _layout_learner.train(
        book_id=request.book_id,
        pdf_path=pdf_path,
        positive_bboxes=positive_bboxes,
    )

    headings_detected = 0
    if success:
        detected = _layout_learner.detect_headings(request.book_id, pdf_path)
        headings_detected = len(detected)

    return LearnResponse(
        success=success,
        examples_used=examples_used,
        headings_detected=headings_detected,
    )


@router.post("/learn-from-anchors", response_model=LearnResponse)
def learn_from_anchors(request: LearnFromAnchorsRequest, db: Session = Depends(get_db)):
    """
    Train a CV heading classifier from user-selected heading anchors.

    The backend resolves each anchor to a bounding box on its page,
    auto-samples body-text negatives, trains a RandomForest classifier,
    and stores the model in memory keyed by book_id.

    After training, runs a quick detection pass to report how many
    headings the model found across the full PDF.
    """
    book = _get_book_or_404(request.book_id, db)
    try:
        pdf_path = ensure_local(book.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="PDF file not found on disk")

    anchor_dicts = [
        {
            "page_number": a.page_number,
            "title": a.title,
            "y_position": a.y_position,
        }
        for a in request.anchors
    ]

    positive_bboxes = _layout_learner.resolve_anchor_bboxes(pdf_path, anchor_dicts)
    if len(positive_bboxes) < 2:
        return LearnResponse(success=False, examples_used=0, headings_detected=0)

    success, examples_used = _layout_learner.train(
        book_id=request.book_id,
        pdf_path=pdf_path,
        positive_bboxes=positive_bboxes,
    )

    headings_detected = 0
    if success:
        detected = _layout_learner.detect_headings(request.book_id, pdf_path)
        headings_detected = len(detected)

    return LearnResponse(
        success=success,
        examples_used=examples_used,
        headings_detected=headings_detected,
    )


@router.post("/generate", response_model=AutoCutGenerateResponse)
def generate_cuts(request: AutoCutRequest, db: Session = Depends(get_db)):
    """
    Run CV-based segmentation between confirmed heading anchors.

    When ``use_learned_model`` is True and a trained model exists for this
    book, the backend auto-detects headings across the full PDF and merges
    them with the user's anchors before generating front/back/exclude cuts.
    """
    book = _get_book_or_404(request.book_id, db)
    try:
        pdf_path = ensure_local(book.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="PDF file not found on disk")

    anchors = [
        HeadingAnchor(
            chapter_id=a.chapter_id,
            page_number=a.page_number,
            y_position=a.y_position,
            title=a.title,
            level=a.level,
            heading_path=a.heading_path or a.title,
            confidence=a.confidence,
            font_score=a.font_score,
            spacing_score=a.spacing_score,
            numbering_score=a.numbering_score,
            book_consistency_score=a.book_consistency_score,
            detection_source=a.detection_source,
        )
        for a in request.anchors
    ]

    # Question-detection mode: scan text for questions, ignore heading pipeline
    if request.use_question_detection:
        anchors = _auto_cutter.detect_questions(pdf_path)
        logger.info(
            "Question detection found %d questions for book %d",
            len(anchors), request.book_id,
        )
        if not anchors:
            return AutoCutGenerateResponse(
                book_id=book.id,
                total_proposed=0, card_count=0, front_count=0,
                back_count=0, excluded_count=0, recommended_count=0,
                too_large_count=0, cuts=[],
            )

    # Auto-segment mode: detect sections by font metrics & whitespace
    if request.use_auto_segment:
        if request.use_hybrid_extraction:
            anchors = _auto_cutter.auto_detect_sections_hybrid(pdf_path)
            logger.info(
                "Hybrid auto-segment detected %d sections for book %d",
                len(anchors), request.book_id,
            )
        else:
            anchors = _auto_cutter.auto_detect_sections(pdf_path)
            logger.info(
                "Auto-segment detected %d sections for book %d",
                len(anchors), request.book_id,
            )
        if not anchors:
            return AutoCutGenerateResponse(
                book_id=book.id,
                total_proposed=0, card_count=0, front_count=0,
                back_count=0, excluded_count=0, recommended_count=0,
                too_large_count=0, cuts=[],
            )

    detected_headings = None
    layout_blocks = None
    if not request.use_question_detection and not request.use_auto_segment and request.use_learned_model and _layout_learner.has_model(request.book_id):
        detected_headings = _layout_learner.detect_headings(request.book_id, pdf_path)
        layout_blocks = _layout_learner.get_layout_blocks(request.book_id)
        logger.info(
            "Learned model detected %d headings for book %d",
            len(detected_headings), request.book_id,
        )

    use_reliable = (
        request.use_reliable_pipeline
        and not request.use_question_detection
    )

    if use_reliable:
        chapter_boundaries = _load_chapter_boundaries(db, book.id)
        # When the user passed explicit anchors we honour them; otherwise the
        # pipeline will run heuristic detection itself. We also pass the
        # learned-model output through ``detected_anchors`` so layout_learner
        # results still influence segmentation.
        anchor_input = anchors or None
        if detected_headings:
            from app.modules.tb.services.auto_cutter import HeadingAnchor as _HA
            extra = [
                _HA(
                    chapter_id=None,
                    page_number=dh.page_number,
                    y_position=dh.y_start,
                    title=dh.text,
                    level=dh.level,
                    heading_path=dh.text,
                    confidence=dh.score,
                    detection_source="layout_learner",
                )
                for dh in detected_headings
            ]
            anchor_input = list(anchor_input or []) + extra

        result = _reliable.run(
            pdf_path=pdf_path,
            chapter_boundaries=chapter_boundaries,
            toc_pages=None,
            detected_anchors=anchor_input,
            config=PipelineConfig(
                protect_figures=request.protect_figures,
                protect_tables=request.protect_tables,
                use_two_stage_cuts=request.use_two_stage_cuts,
            ),
        )
        proposed = result.cuts
        logger.info(
            "ReliablePipeline produced %d cuts for book %d (chapter_anchors=%d, figure_cards=%d, excluded_pages=%d)",
            len(proposed), book.id,
            result.chapter_anchors_used, result.figure_cards,
            len(result.excluded_pages),
        )
    else:
        if not anchors and not detected_headings:
            return AutoCutGenerateResponse(
                book_id=book.id,
                total_proposed=0,
                card_count=0,
                front_count=0,
                back_count=0,
                excluded_count=0,
                recommended_count=0,
                too_large_count=0,
                cuts=[],
            )

        proposed = _auto_cutter.generate_cuts(
            pdf_path=pdf_path,
            anchors=anchors,
            protect_figures=request.protect_figures,
            protect_tables=request.protect_tables,
            detected_headings=detected_headings,
            layout_blocks=layout_blocks,
            use_two_stage_cuts=request.use_two_stage_cuts,
        )

        from app.modules.tb.services.excluded_pages import get_excluded_pages
        excluded_pages = get_excluded_pages(db, book.id)
        if excluded_pages:
            proposed = [p for p in proposed if p.page_number not in excluded_pages]
            for idx, p in enumerate(proposed):
                p.section_order = idx

    cuts_response = []
    for p in proposed:
        end_page, end_y = AutoCutter._height_to_end_page_y(
            p.page_number, p.y, p.height
        )
        cuts_response.append(
            ProposedCutResponse(
                temp_id=p.temp_id,
                page_number=p.page_number,
                x=p.x, y=p.y, width=p.width, height=p.height,
                absolute_y=p.absolute_y,
                absolute_height=p.absolute_height,
                section_type=p.section_type,
                section_order=p.section_order,
                content_type=p.content_type,
                suitability_score=p.suitability_score,
                suitability_label=p.suitability_label,
                heading_path=p.heading_path,
                card_index=p.card_index,
                keywords=p.keywords,
                text_preview=p.text_preview,
                semantic_type=p.semantic_type,
                semantic_confidence=p.semantic_confidence,
                mixed_content=p.mixed_content,
                front_text=getattr(p, 'front_text', ''),
                back_text=getattr(p, 'back_text', ''),
                heading_confidence=getattr(p, 'heading_confidence', None),
                heading_font_score=getattr(p, 'heading_font_score', None),
                heading_spacing_score=getattr(p, 'heading_spacing_score', None),
                heading_numbering_score=getattr(p, 'heading_numbering_score', None),
                heading_book_consistency_score=getattr(p, 'heading_book_consistency_score', None),
                heading_detection_source=getattr(p, 'heading_detection_source', ''),
                end_page=end_page,
                end_y=end_y,
            )
        )

    front_count = sum(1 for c in cuts_response if c.section_type == "front")
    back_count = sum(1 for c in cuts_response if c.section_type == "back")
    excluded_count = sum(1 for c in cuts_response if c.section_type == "exclude")
    recommended = sum(1 for c in cuts_response if c.suitability_label == "recommended")
    too_large = sum(1 for c in cuts_response if c.suitability_label == "too_large")

    return AutoCutGenerateResponse(
        book_id=book.id,
        total_proposed=len(cuts_response),
        card_count=front_count,
        front_count=front_count,
        back_count=back_count,
        excluded_count=excluded_count,
        recommended_count=recommended,
        too_large_count=too_large,
        cuts=cuts_response,
    )


@router.post("/accept", response_model=AcceptCutsResponse)
def accept_cuts(request: AcceptCutsRequest, db: Session = Depends(get_db)):
    """
    Persist accepted (and possibly user-edited) proposed cuts to the database.
    The section_type (front/back/exclude) comes directly from the proposed
    cuts so the Anki export pipeline can pair them correctly.
    """
    book = _get_book_or_404(request.book_id, db)

    # Replace existing cuts for this book with the newly accepted set.
    # Without this, repeated saves keep appending rows and export time grows each run.
    db.query(Cut).filter(Cut.book_id == book.id).delete(synchronize_session=False)

    db_cuts: List[Cut] = []
    for i, item in enumerate(request.cuts):
        if item.page_number > book.total_pages:
            raise HTTPException(
                status_code=400,
                detail=f"Page {item.page_number} exceeds book total pages ({book.total_pages})"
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

    # Use ORM-managed persistence so instances remain attached to this session.
    # bulk_save_objects bypasses normal unit-of-work tracking and makes refresh invalid.
    db.add_all(db_cuts)
    db.flush()
    cut_ids = [c.id for c in db_cuts]
    db.commit()

    return AcceptCutsResponse(
        book_id=book.id,
        cuts_created=len(db_cuts),
        cut_ids=cut_ids,
    )
