"""
PDF Rendering API
=================
Endpoints for rendering PDF pages and regions as images.

Endpoints:
  GET /pdf/books/{book_id}/pages/{page_number}
      — Render a specific page as a PNG image at configurable DPI.
        Used by the PDF viewer in the frontend.

  GET /pdf/books/{book_id}/pages/{page_number}/region
      — Render a specific rectangular region of a page as a PNG image.
        Used for cut preview thumbnails.

Caching:
  All responses include Cache-Control headers (max-age=86400, immutable)
  and ETag headers so browsers can efficiently cache rendered pages.
  An ETag is the MD5 hash of the rendered PNG bytes.

Related files:
  - backend/app/modules/tb/services/pdf_processor.py — actual PDF rendering (PyMuPDF)
  - backend/app/services/storage.py                  — `ensure_local()` to download from GCS
  - backend/app/modules/tb/models/book.py             — book/file_path lookup
  - frontend/src/lib/tb/components/pdf/              — components that call these endpoints
"""
import hashlib

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from pathlib import Path

from app.database import get_db
from app.modules.tb.api.ownership import get_book_or_404, get_cut_or_404
from app.modules.tb.services.pdf_processor import PDFProcessor
from app.services.storage import ensure_local

router = APIRouter(prefix="/pdf", tags=["pdf"])


@router.get("/books/{book_id}/pages/{page_number}")
def get_page_image(
    book_id: int,
    page_number: int,
    dpi: int = None,
    db: Session = Depends(get_db),
):
    """Render a specific page as PNG image"""
    # Get book
    book = get_book_or_404(book_id, db)
    
    # Validate page number
    if page_number < 1 or page_number > book.total_pages:
        raise HTTPException(
            status_code=400,
            detail=f"Page {page_number} out of range (1-{book.total_pages})"
        )
    
    # Render page
    pdf_processor = PDFProcessor()
    try:
        local_path = ensure_local(book.file_path)
        image_data = pdf_processor.render_page(
            local_path,
            page_number,
            dpi=dpi
        )
        
        etag = hashlib.md5(image_data).hexdigest()
        return Response(
            content=image_data,
            media_type="image/png",
            headers={
                "Cache-Control": "public, max-age=86400, immutable",
                "ETag": etag,
            },
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to render page: {str(e)}")


@router.get("/books/{book_id}/pages/{page_number}/dimensions")
def get_page_dimensions(
    book_id: int,
    page_number: int,
    db: Session = Depends(get_db),
):
    """Get dimensions of a specific page"""
    # Get book
    book = get_book_or_404(book_id, db)
    
    # Validate page number
    if page_number < 1 or page_number > book.total_pages:
        raise HTTPException(
            status_code=400,
            detail=f"Page {page_number} out of range (1-{book.total_pages})"
        )
    
    # Get dimensions
    pdf_processor = PDFProcessor()
    try:
        local_path = ensure_local(book.file_path)
        width, height = pdf_processor.get_page_dimensions(
            local_path,
            page_number
        )
        
        return {
            "page_number": page_number,
            "width": width,
            "height": height,
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get dimensions: {str(e)}")


@router.get("/books/{book_id}/cuts/{cut_id}/extract")
def extract_cut_region(
    book_id: int,
    cut_id: int,
    db: Session = Depends(get_db),
):
    """Extract and render a specific cut region"""
    cut = get_cut_or_404(cut_id, db)
    if cut.book_id != book_id:
        raise HTTPException(status_code=404, detail="Cut not found")
    
    # Get book
    book = cut.book
    
    # Extract region (full cut, multi-page stitched if needed)
    pdf_processor = PDFProcessor()
    try:
        image_data = pdf_processor.extract_cut(
            ensure_local(book.file_path),
            cut.page_number,
            cut.x,
            cut.y,
            cut.width,
            cut.height,
        )
        
        etag = hashlib.md5(image_data).hexdigest()
        return Response(
            content=image_data,
            media_type="image/png",
            headers={
                "Cache-Control": "public, max-age=86400, immutable",
                "ETag": etag,
            },
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to extract region: {str(e)}")
