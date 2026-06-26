"""
Chapter OCR Routes
====================
OCR status checking and text extraction for scanned/image-based pages.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.tb.api.chapter_helpers import get_book_or_404

router = APIRouter(prefix="/chapters", tags=["chapters"])


@router.get("/ocr/status/{book_id}")
def ocr_status(book_id: int, db: Session = Depends(get_db)):
    """
    Check OCR availability and whether the book appears to be scanned.
    """
    from app.modules.tb.services.ocr_service import get_available_backends, detect_scanned_pages

    book = get_book_or_404(book_id, db)
    from app.services.storage import ensure_local
    pdf_path = ensure_local(book.file_path)
    backends = get_available_backends()

    is_scanned, ratio = detect_scanned_pages(pdf_path)
    return {
        "book_id": book_id,
        "is_scanned": is_scanned,
        "image_page_ratio": round(ratio, 2),
        "available_backends": backends,
        "ocr_recommended": is_scanned and len(backends) > 1,
    }


@router.post("/ocr/extract/{book_id}")
def ocr_extract_text(
    book_id: int,
    pages: Optional[List[int]] = Query(None),
    backend: str = Query("auto"),
    db: Session = Depends(get_db),
):
    """
    Extract text from specific pages using OCR.
    Pages are 0-based. If no pages specified, extracts from pages with little text.
    """
    from app.modules.tb.services.ocr_service import extract_text_ocr, is_image_page
    import fitz as _fitz

    book = get_book_or_404(book_id, db)
    from app.services.storage import ensure_local
    pdf_path = ensure_local(book.file_path)

    if pages is None:
        # Auto-detect image pages
        doc = _fitz.open(str(pdf_path))
        try:
            pages = [i for i in range(len(doc)) if is_image_page(doc[i])]
        finally:
            doc.close()

    if not pages:
        return {"book_id": book_id, "pages": {}, "message": "No image-based pages found"}

    try:
        result = extract_text_ocr(pdf_path, pages, backend=backend)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "book_id": book_id,
        "backend": backend,
        "pages_processed": len(result),
        "pages": {str(k): v[:500] for k, v in result.items()},  # Truncate for preview
    }
