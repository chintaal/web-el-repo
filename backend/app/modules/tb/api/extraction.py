"""
Page Extraction API
===================
Endpoints for the hybrid PDF text extraction engine.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.tb.api.ownership import get_book_or_404 as _get_book_or_404
from app.modules.tb.models.book import Book
from app.modules.tb.services.page_extractor import HybridPageExtractor, TextBlock, PageExtractionResult

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/extraction", tags=["extraction"])

_extractor = HybridPageExtractor()


# ── Response schemas ──────────────────────────────────────────

class TextBlockResponse(BaseModel):
    page_number: int
    reading_order: int
    text: str
    x: float
    y: float
    width: float
    height: float
    x_abs: float
    y_abs: float
    width_abs: float
    height_abs: float
    font_size: float
    is_bold: bool
    font_name: str
    color: int
    method: str
    confidence: float
    block_type: str


class PageExtractionResponse(BaseModel):
    page_number: int
    page_width: float
    page_height: float
    method: str
    confidence: float
    body_font_size: float
    total_chars: int
    text_coverage: float
    block_count: int
    blocks: List[TextBlockResponse]


class DocumentExtractionResponse(BaseModel):
    book_id: int
    total_pages: int
    native_pages: int
    ocr_pages: int
    mixed_pages: int
    body_font_size: float
    body_font_name: str
    pages: List[PageExtractionResponse]


class ExtractionSummaryResponse(BaseModel):
    book_id: int
    total_pages: int
    native_pages: int
    ocr_pages: int
    mixed_pages: int
    body_font_size: float
    total_blocks: int
    avg_confidence: float
    page_methods: Dict[int, str]


# ── Helpers ──────────────────────────────────────────────────

def _get_pdf_path(book: Book) -> Path:
    from app.services.storage import ensure_local
    try:
        return ensure_local(book.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="PDF file not found")


def _block_to_response(b: TextBlock) -> TextBlockResponse:
    return TextBlockResponse(
        page_number=b.page_number,
        reading_order=b.reading_order,
        text=b.text,
        x=round(b.x, 5),
        y=round(b.y, 5),
        width=round(b.width, 5),
        height=round(b.height, 5),
        x_abs=round(b.x_abs, 2),
        y_abs=round(b.y_abs, 2),
        width_abs=round(b.width_abs, 2),
        height_abs=round(b.height_abs, 2),
        font_size=b.font_size,
        is_bold=b.is_bold,
        font_name=b.font_name,
        color=b.color,
        method=b.method.value,
        confidence=b.confidence,
        block_type=b.block_type,
    )


def _page_to_response(pr: PageExtractionResult) -> PageExtractionResponse:
    return PageExtractionResponse(
        page_number=pr.page_number,
        page_width=round(pr.page_width, 2),
        page_height=round(pr.page_height, 2),
        method=pr.method.value,
        confidence=pr.confidence,
        body_font_size=pr.body_font_size,
        total_chars=pr.total_chars,
        text_coverage=round(pr.text_coverage, 4),
        block_count=len(pr.blocks),
        blocks=[_block_to_response(b) for b in pr.blocks],
    )


def _parse_requested_pages(raw_pages: str, *, total_pages: int) -> List[int]:
    tokens = [token.strip() for token in raw_pages.split(",") if token.strip()]
    if not tokens:
        raise HTTPException(status_code=400, detail="No page numbers provided")

    page_numbers: List[int] = []
    invalid_tokens: List[str] = []
    out_of_range: List[int] = []
    seen: set[int] = set()

    for token in tokens:
        if not token.isdigit():
            invalid_tokens.append(token)
            continue

        page_number = int(token)
        if not 1 <= page_number <= total_pages:
            out_of_range.append(page_number)
            continue

        if page_number not in seen:
            seen.add(page_number)
            page_numbers.append(page_number)

    errors: List[str] = []
    if invalid_tokens:
        errors.append(f"invalid page numbers: {', '.join(invalid_tokens)}")
    if out_of_range:
        range_values = ", ".join(str(page) for page in out_of_range)
        errors.append(f"out-of-range pages (1-{total_pages}): {range_values}")

    if errors:
        raise HTTPException(status_code=400, detail="; ".join(errors))

    return page_numbers


def _validate_page_window(
    *,
    start_page: int,
    end_page: Optional[int],
    total_pages: int,
) -> Optional[tuple[int, int]]:
    if total_pages < 1:
        raise HTTPException(status_code=400, detail="Book has no pages")
    if start_page > total_pages:
        raise HTTPException(
            status_code=400,
            detail=f"start_page {start_page} out of range (1-{total_pages})",
        )
    if end_page is None:
        return None
    if end_page < start_page:
        raise HTTPException(
            status_code=400,
            detail=f"end_page {end_page} cannot be less than start_page {start_page}",
        )
    if end_page > total_pages:
        raise HTTPException(
            status_code=400,
            detail=f"end_page {end_page} out of range (1-{total_pages})",
        )
    return (start_page, end_page)


# ── Endpoints ────────────────────────────────────────────────

@router.get("/pages/{book_id}", response_model=List[PageExtractionResponse])
def extract_pages(
    book_id: int,
    pages: str = Query(..., description="Comma-separated 1-indexed page numbers"),
    force_ocr: bool = Query(False),
    db: Session = Depends(get_db),
):
    """Extract structured text blocks from specific pages."""
    book = _get_book_or_404(book_id, db)
    pdf_path = _get_pdf_path(book)
    page_numbers = _parse_requested_pages(pages, total_pages=book.total_pages)

    results = _extractor.extract_pages(pdf_path, page_numbers, force_ocr=force_ocr)
    return [_page_to_response(results[pn]) for pn in page_numbers if pn in results]


@router.get("/summary/{book_id}", response_model=ExtractionSummaryResponse)
def extraction_summary(
    book_id: int,
    start_page: int = Query(1, ge=1),
    end_page: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
):
    """
    Quick scan: extract all pages and return summary statistics
    without full block data. Useful for assessing PDF quality.
    """
    book = _get_book_or_404(book_id, db)
    pdf_path = _get_pdf_path(book)

    page_range = _validate_page_window(
        start_page=start_page,
        end_page=end_page,
        total_pages=book.total_pages,
    )
    result = _extractor.extract_document(pdf_path, page_range=page_range)

    total_blocks = sum(len(pr.blocks) for pr in result.pages.values())
    confs = [pr.confidence for pr in result.pages.values()]
    avg_conf = sum(confs) / len(confs) if confs else 0.0
    page_methods = {pn: pr.method.value for pn, pr in result.pages.items()}

    return ExtractionSummaryResponse(
        book_id=book_id,
        total_pages=result.total_pages,
        native_pages=result.native_pages,
        ocr_pages=result.ocr_pages,
        mixed_pages=result.mixed_pages,
        body_font_size=result.body_font_size,
        total_blocks=total_blocks,
        avg_confidence=round(avg_conf, 3),
        page_methods=page_methods,
    )
