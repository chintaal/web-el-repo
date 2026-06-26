"""
PDF Cutter Export API
=====================
Endpoints for exporting cut regions as downloadable image files.

This router is used by the PDF Cutter workflow (as opposed to the Anki
export flow). It exports raw PNG images of each cut region, which users
can download as a ZIP file for use outside Anki, or for debugging.

Endpoints:
  POST /pdf-cutter/export-zip  — Export all (or selected) non-excluded cuts
                                  from a book as a ZIP file of PNG images.
                                  Honors excluded chapter pages automatically.

Related files:
  - backend/app/modules/tb/models/cut.py           — Cut data to export
  - backend/app/modules/tb/services/pdf_processor.py — renders PDF regions to images
  - backend/app/modules/tb/services/excluded_pages.py — page exclusion logic
  - backend/app/services/storage.py               — `ensure_local()` for GCS support
  - frontend/src/routes/tb/pdf-cutter/[id]        — frontend workflow
"""
import io
import zipfile
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List

from app.database import get_db
from app.modules.tb.api.ownership import get_book_or_404
from app.modules.tb.models.cut import Cut
from app.modules.tb.services.pdf_processor import PDFProcessor
from app.services.storage import ensure_local
from app.modules.tb.services.excluded_pages import get_excluded_pages

router = APIRouter(prefix="/pdf-cutter", tags=["pdf-cutter"])


class ExportZipRequest(BaseModel):
    book_id: int
    cut_ids: Optional[List[int]] = None  # If None, export all non-excluded cuts


@router.post("/export-zip")
def export_cuts_as_zip(
    request: ExportZipRequest,
    db: Session = Depends(get_db),
):
    """Export included cuts as a ZIP file of PNG images"""
    book = get_book_or_404(request.book_id, db)

    # Get cuts - either specific IDs or all non-excluded
    if request.cut_ids:
        cuts = (
            db.query(Cut)
            .filter(Cut.id.in_(request.cut_ids), Cut.book_id == request.book_id)
            .order_by(Cut.page_number, Cut.section_order)
            .all()
        )
    else:
        cuts = (
            db.query(Cut)
            .filter(Cut.book_id == request.book_id, Cut.section_type != "exclude")
            .order_by(Cut.page_number, Cut.section_order)
            .all()
        )

    # Filter out cuts on pages belonging to excluded chapters
    excluded_pages = get_excluded_pages(db, request.book_id)
    if excluded_pages:
        cuts = [c for c in cuts if c.page_number not in excluded_pages]

    if not cuts:
        raise HTTPException(status_code=400, detail="No cuts to export")

    pdf_processor = PDFProcessor()
    pdf_path = ensure_local(book.file_path)

    # Create ZIP in memory
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, cut in enumerate(cuts, start=1):
            try:
                image_data = pdf_processor.extract_cut(
                    pdf_path,
                    cut.page_number,
                    cut.x,
                    cut.y,
                    cut.width,
                    cut.height,
                )
                filename = f"cut_{i:03d}_page{cut.page_number}.png"
                zf.writestr(filename, image_data)
            except Exception as e:
                # Skip failed extractions but log
                print(f"Failed to extract cut {cut.id}: {e}")
                continue

    zip_buffer.seek(0)

    safe_title = "".join(c for c in book.title if c.isalnum() or c in " _-").strip()
    filename = f"{safe_title}_cuts.zip"

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/preview/{book_id}")
def preview_export(book_id: int, db: Session = Depends(get_db)):
    """Preview info about what would be exported"""
    book = get_book_or_404(book_id, db)

    total_cuts = db.query(Cut).filter(Cut.book_id == book_id).count()

    # Account for both section_type='exclude' cuts AND cuts on excluded chapter pages
    excluded_pages = get_excluded_pages(db, book_id)
    all_cuts = db.query(Cut).filter(Cut.book_id == book_id).all()
    included = sum(
        1 for c in all_cuts
        if c.section_type != "exclude" and c.page_number not in excluded_pages
    )
    excluded = total_cuts - included

    return {
        "book_id": book.id,
        "book_title": book.title,
        "total_cuts": total_cuts,
        "included_cuts": included,
        "excluded_cuts": excluded,
        "total_pages": book.total_pages,
    }
