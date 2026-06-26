"""
Anki Export API
===============
Endpoints for generating Anki deck files (.apkg) from book cuts.

There are two deck modes:
  generate      — Single deck from specific cut IDs (or all cuts for a book)
  generate-mega — Hierarchical mega-deck organized by chapter or section,
                   with each chapter becoming a subdeck

Both endpoints return the .apkg file as a download and delete the temp
file after the response is sent (via Starlette BackgroundTask).

AnkiConnect:
  The /anki/push-to-anki endpoint sends cards directly to a locally-running
  Anki desktop application via the AnkiConnect HTTP API (port 8765).
  This requires Anki to be running with the AnkiConnect add-on installed.

Related files:
  - backend/app/modules/tb/services/anki_builder.py  — deck construction logic
  - backend/app/modules/tb/services/anki_connect.py  — AnkiConnect HTTP client
  - backend/app/modules/tb/models/cut.py              — Cut data used for deck build
  - backend/app/modules/tb/services/pdf_processor.py — renders PDF regions to images
  - frontend/src/lib/api/client.ts (exportToAnki)     — frontend trigger
"""
from pathlib import Path
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from app.database import get_db
from app.modules.tb.api.ownership import get_book_or_404
from app.modules.tb.services.pdf_processor import PDFProcessor
from app.modules.tb.services.anki_builder import AnkiBuilder
from app.modules.tb.services import anki_connect

router = APIRouter(prefix="/anki", tags=["anki"])
logger = logging.getLogger(__name__)


class GenerateDeckRequest(BaseModel):
    book_id: int
    deck_name: Optional[str] = None
    cut_ids: Optional[List[int]] = None


class GenerateMegaDeckRequest(BaseModel):
    book_id: int
    chapter_ids: Optional[List[int]] = None
    hierarchy_mode: str = "by_chapter"  # flat | by_chapter | by_section
    deck_name: Optional[str] = None


def _file_response_with_cleanup(deck_path: Path) -> FileResponse:
    """Return deck file and remove it after response is fully sent."""
    return FileResponse(
        path=deck_path,
        media_type="application/octet-stream",
        filename=deck_path.name,
        background=BackgroundTask(lambda: deck_path.unlink(missing_ok=True)),
    )


@router.post("/generate")
def generate_anki_deck(
    request: GenerateDeckRequest,
    db: Session = Depends(get_db),
):
    """Generate Anki deck from book cuts"""
    get_book_or_404(request.book_id, db)
    pdf_processor = PDFProcessor()
    anki_builder = AnkiBuilder(pdf_processor)
    
    try:
        deck_path = anki_builder.generate_deck(
            db=db,
            book_id=request.book_id,
            deck_name=request.deck_name,
            cut_ids=request.cut_ids,
        )

        return _file_response_with_cleanup(deck_path)
    
    except ValueError as e:
        logger.warning("generate_anki_deck book_id=%s failed: %s", request.book_id, e)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("generate_anki_deck book_id=%s unexpected error", request.book_id)
        raise HTTPException(status_code=500, detail=f"Failed to generate deck: {str(e)}")


@router.get("/download/{book_id}")
def download_anki_deck(
    book_id: int,
    deck_name: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Generate and download deck directly via browser navigation."""
    get_book_or_404(book_id, db)
    pdf_processor = PDFProcessor()
    anki_builder = AnkiBuilder(pdf_processor)

    try:
        deck_path = anki_builder.generate_deck(
            db=db,
            book_id=book_id,
            deck_name=deck_name,
            cut_ids=None,
        )
        return _file_response_with_cleanup(deck_path)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate deck: {str(e)}")


@router.get("/preview/{book_id}")
def preview_deck_info(book_id: int, db: Session = Depends(get_db)):
    """Preview information about the deck that would be generated"""
    from app.modules.tb.models.cut import Cut
    from app.modules.tb.services.excluded_pages import get_excluded_pages
    
    book = get_book_or_404(book_id, db)
    
    excluded_pages = get_excluded_pages(db, book_id)
    all_cuts = db.query(Cut).filter(Cut.book_id == book_id).all()
    total_cuts = len(all_cuts)
    included_cuts = sum(
        1 for c in all_cuts
        if c.section_type != "exclude" and c.page_number not in excluded_pages
    )
    
    return {
        "book_id": book.id,
        "book_title": book.title,
        "total_cuts": total_cuts,
        "included_cuts": included_cuts,
        "total_pages": book.total_pages,
        "estimated_deck_name": f"{book.title} - Anki Deck",
    }


@router.post("/generate-mega")
def generate_mega_deck(
    request: GenerateMegaDeckRequest,
    db: Session = Depends(get_db),
):
    """Generate Anki mega deck with per-chapter subdecks.

    hierarchy_mode values:
      - ``flat``       – all cards in one deck
      - ``by_chapter`` – BookTitle::ChapterTitle
      - ``by_section`` – BookTitle::ChapterTitle::SectionTitle
    """
    valid_modes = {"flat", "by_chapter", "by_section"}
    if request.hierarchy_mode not in valid_modes:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid hierarchy_mode '{request.hierarchy_mode}'. Use one of: {', '.join(valid_modes)}",
        )

    get_book_or_404(request.book_id, db)
    pdf_processor = PDFProcessor()
    anki_builder = AnkiBuilder(pdf_processor)

    try:
        deck_path = anki_builder.generate_mega_deck(
            db=db,
            book_id=request.book_id,
            chapter_ids=request.chapter_ids,
            hierarchy_mode=request.hierarchy_mode,
            deck_name=request.deck_name,
        )
        return _file_response_with_cleanup(deck_path)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate mega deck: {str(e)}")


@router.post("/push-mega")
def push_mega_deck(
    request: GenerateMegaDeckRequest,
    db: Session = Depends(get_db),
):
    """Push a mega deck directly to Anki via AnkiConnect.

    Requires Anki to be running with the AnkiConnect add-on installed.
    Returns ``{"decks": int, "notes": int}``.
    """
    valid_modes = {"flat", "by_chapter", "by_section"}
    if request.hierarchy_mode not in valid_modes:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid hierarchy_mode '{request.hierarchy_mode}'. Use one of: {', '.join(valid_modes)}",
        )

    get_book_or_404(request.book_id, db)
    pdf_processor = PDFProcessor()
    anki_builder = AnkiBuilder(pdf_processor)

    try:
        result = anki_builder.push_mega_deck(
            db=db,
            book_id=request.book_id,
            chapter_ids=request.chapter_ids,
            hierarchy_mode=request.hierarchy_mode,
            deck_name=request.deck_name,
        )
        return result
    except anki_connect.AnkiConnectError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to push mega deck: {str(e)}")
