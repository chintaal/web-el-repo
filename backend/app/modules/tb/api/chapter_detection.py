"""
Chapter Detection Routes
=========================
All detection-mode endpoints that produce a DetectionStatus response.

Modes: auto, markdown, legacy, legacy_index.
Upload-based variants accept helper PDFs or markdown files.

Document-understanding diagnostics (Docling, MinerU comparison) are exposed
via `/compare-engines`, proxied through this backend router.
"""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.modules.tb.schemas.chapter import (
    ChapterDetectRequest,
    DetectionStatus,
    DIEngineComparisonRequest,
    DIEngineComparisonResponse,
)
from app.modules.tb.api.chapter_helpers import get_book_or_404, build_detection_status, splitter

router = APIRouter(prefix="/chapters", tags=["chapters"])


@router.post("/detect", response_model=DetectionStatus)
def detect_chapters(request: ChapterDetectRequest, db: Session = Depends(get_db)):
    """
    Detect chapters in a book using configurable detection modes.

    Modes:
      auto         — Deterministic regex/layout/font pipeline (alias of legacy)
      markdown     — Parse user-provided hierarchical markdown text
      legacy       — Regex/layout/font pipeline on the main PDF
      legacy_index — Regex parser on helper index PDF
    """
    from app.modules.tb.models.book import Book

    book = get_book_or_404(request.book_id, db)

    # Resolve helper index PDF path for index-based modes
    index_pdf_path = None
    if request.mode == "legacy_index":
        if not request.index_pdf_book_id:
            raise HTTPException(
                status_code=400,
                detail="index_pdf_book_id is required for index-based detection modes",
            )
        index_book = get_book_or_404(request.index_pdf_book_id, db)
        index_pdf_path = index_book.file_path

    result = splitter.detect_chapters(
        db,
        book,
        force=request.force_redetect,
        mode=request.mode,
        markdown_text=request.markdown_text,
        index_pdf_path=index_pdf_path,
    )

    return build_detection_status(
        book,
        result,
        toc_detected=len(result.toc_pages) > 0 or len(result.entries) > 0,
        db=db,
    )


@router.post("/detect-legacy-index", response_model=DetectionStatus)
async def detect_legacy_index(
    book_id: int = Form(...),
    force_redetect: bool = Form(False),
    index_file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Upload a helper index/TOC PDF and run a regex-only parser to extract
    chapter structure. No AI / document-understanding involved.
    """
    book = get_book_or_404(book_id, db)

    if not index_file.filename or not index_file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    from app.services.storage import StorageService

    storage = StorageService()
    index_path = await storage.save_upload(index_file, subfolder="chapters/index")

    try:
        result = splitter.detect_chapters(
            db,
            book,
            force=force_redetect,
            mode="legacy_index",
            index_pdf_path=str(index_path),
        )

        return build_detection_status(
            book, result, toc_detected=len(result.entries) > 0, db=db
        )
    finally:
        try:
            Path(index_path).unlink(missing_ok=True)
        except Exception:
            pass


@router.post("/detect-from-markdown", response_model=DetectionStatus)
def detect_from_markdown(
    book_id: int = Form(...),
    force_redetect: bool = Form(False),
    markdown_text: str = Form(...),
    db: Session = Depends(get_db),
):
    """
    Detect chapters from user-provided hierarchical markdown text.

    Expected format:
      # Main Chapter Title
      ### Unit/Section Title
      * Topic bullet point

    Page numbers are automatically resolved by fuzzy-matching
    titles against the actual PDF content.
    """
    book = get_book_or_404(book_id, db)

    if not markdown_text or len(markdown_text.strip()) < 5:
        raise HTTPException(status_code=400, detail="Markdown text is too short")

    result = splitter.detect_chapters(
        db,
        book,
        force=force_redetect,
        mode="markdown",
        markdown_text=markdown_text,
    )

    return build_detection_status(
        book, result, toc_detected=len(result.entries) > 0, db=db
    )


@router.post("/detect-from-markdown-file", response_model=DetectionStatus)
async def detect_from_markdown_file(
    book_id: int = Form(...),
    force_redetect: bool = Form(False),
    markdown_file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a .md file containing the chapter structure."""
    book = get_book_or_404(book_id, db)

    content = await markdown_file.read()
    markdown_text = content.decode("utf-8")

    if len(markdown_text.strip()) < 5:
        raise HTTPException(status_code=400, detail="Uploaded markdown file is too short")

    result = splitter.detect_chapters(
        db,
        book,
        force=force_redetect,
        mode="markdown",
        markdown_text=markdown_text,
    )

    return build_detection_status(
        book, result, toc_detected=len(result.entries) > 0, db=db
    )


@router.post("/compare-engines", response_model=DIEngineComparisonResponse)
async def compare_document_intelligence_engines(
    request: DIEngineComparisonRequest,
    db: Session = Depends(get_db),
):
    """Proxy a stored book PDF to DI /compare-engines for parser diagnostics."""
    if not settings.DOCUMENT_INTELLIGENCE_URL:
        raise HTTPException(
            status_code=503,
            detail="DOCUMENT_INTELLIGENCE_URL is not configured",
        )

    book = get_book_or_404(request.book_id, db)

    from app.services.storage import ensure_local

    try:
        local_pdf_path = ensure_local(book.file_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Book PDF not found") from exc

    compare_url = f"{settings.DOCUMENT_INTELLIGENCE_URL.rstrip('/')}/compare-engines"
    _di_headers = {}
    if settings.DI_INTERNAL_SECRET:
        _di_headers["x-internal-secret"] = settings.DI_INTERNAL_SECRET
    try:
        with local_pdf_path.open("rb") as f:
            files = {
                "file": (
                    local_pdf_path.name,
                    f,
                    "application/pdf",
                )
            }
            response = httpx.post(compare_url, headers=_di_headers, files=files, timeout=180.0)
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail="DI compare request timed out",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to connect to DI service: {exc}",
        ) from exc

    if response.status_code >= 400:
        detail = response.text[:1000]
        raise HTTPException(
            status_code=502,
            detail=f"DI compare request failed ({response.status_code}): {detail}",
        )

    payload = response.json()
    return DIEngineComparisonResponse(
        book_id=book.id,
        file_name=book.file_name,
        document=payload.get("document", {}),
        engines=payload.get("engines", []),
        headings_by_engine=payload.get("headings_by_engine", {}),
        figures_by_engine=payload.get("figures_by_engine", {}),
        agreement=payload.get("agreement", {}),
    )
