"""
Chapter Core Routes
=====================
CRUD, tree, exclusion, hierarchy manipulation, splitting,
downloads, preview, verification, merge-back, and export.

Detection routes → chapter_detection.py
OCR routes       → chapter_ocr.py
Shared helpers   → chapter_helpers.py
"""

import json
import logging
import zipfile
import io
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.tb.api.ownership import get_chapter_or_404, scope_chapters
from app.modules.tb.models.chapter import Chapter
from app.modules.tb.schemas.chapter import (
    ChapterCreate,
    ChapterUpdate,
    ChapterResponse,
    ChapterSplitRequest,
    SubchapterSplitRequest,
    ChapterSplitResponse,
    ChapterPromoteDemoteRequest,
    ChapterMergeRequest,
    ChapterReorderRequest,
    ChapterTreeNode,
    ChapterStats,
    ChapterVerifyRequest,
    ChapterVerifyResponse,
    ChapterMergeBackRequest,
    ChapterMergeBackResponse,
    ChapterBatchExcludeRequest,
    ChapterBatchExcludeResponse,
    ChapterIncludeOnlyRequest,
    ChapterIncludeOnlyResponse,
)
from app.modules.tb.api.chapter_helpers import get_book_or_404, chapter_to_response, splitter
from app.services.storage import ensure_local

router = APIRouter(prefix="/chapters", tags=["chapters"])
logger = logging.getLogger(__name__)


def _sync_book_chapter_count(db: Session, book_id: int) -> None:
    """Update the cached chapter_count on the book after chapter mutations."""
    from app.modules.tb.models.book import Book
    book = db.query(Book).filter(Book.id == book_id).first()
    if book:
        book.chapter_count = db.query(Chapter).filter(Chapter.book_id == book_id).count()


# ──────────────────────────────────────────
# Tree & stats
# ──────────────────────────────────────────

@router.get("/tree/{book_id}", response_model=List[ChapterTreeNode])
def get_chapter_tree(book_id: int, db: Session = Depends(get_db)):
    """
    Get the full hierarchical tree of chapters for a book.
    Returns nested JSON with children arrays.
    """
    get_book_or_404(book_id, db)
    tree = splitter.get_chapter_tree(db, book_id)
    return tree


@router.get("/stats/{book_id}", response_model=ChapterStats)
def get_chapter_stats(book_id: int, db: Session = Depends(get_db)):
    """Get summary statistics for the chapter hierarchy."""
    get_book_or_404(book_id, db)
    return splitter.get_book_chapter_stats(db, book_id)


# ──────────────────────────────────────────
# CRUD
# ──────────────────────────────────────────

@router.get("/", response_model=List[ChapterResponse])
def list_chapters(
    book_id: int = Query(...),
    level: Optional[int] = Query(None, ge=0, le=3),
    parent_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(2000, ge=1, le=10000),
    db: Session = Depends(get_db),
):
    """List chapters, optionally filtered by level or parent."""
    book = get_book_or_404(book_id, db)
    query = db.query(Chapter).filter(Chapter.book_id == book.id)
    if level is not None:
        query = query.filter(Chapter.level == level)
    if parent_id is not None:
        query = query.filter(Chapter.parent_id == parent_id)
    chapters = query.order_by(Chapter.order).offset(skip).limit(limit).all()
    return [chapter_to_response(ch) for ch in chapters]


@router.get("/{chapter_id}", response_model=ChapterResponse)
def get_chapter(chapter_id: int, db: Session = Depends(get_db)):
    chapter = get_chapter_or_404(chapter_id, db)
    return chapter_to_response(chapter)


@router.post("/", response_model=ChapterResponse)
def create_chapter(data: ChapterCreate, db: Session = Depends(get_db)):
    """Manually create a chapter."""
    get_book_or_404(data.book_id, db)

    max_order = db.query(Chapter).filter(Chapter.book_id == data.book_id).count()

    # Generate slug from title
    import re
    slug = re.sub(r'[^a-z0-9]+', '-', data.title.lower()).strip('-')

    chapter = Chapter(
        book_id=data.book_id,
        parent_id=data.parent_id,
        title=data.title,
        slug=slug,
        start_page=data.start_page,
        end_page=data.end_page,
        toc_page_number=data.toc_page_number,
        level=data.level,
        order=max_order,
        confidence=data.confidence,
        source=data.source,
        status="confirmed",
        page_count=data.end_page - data.start_page + 1,
    )
    db.add(chapter)
    db.flush()
    _sync_book_chapter_count(db, data.book_id)
    db.commit()
    db.refresh(chapter)
    return chapter_to_response(chapter)


@router.put("/batch-exclude", response_model=ChapterBatchExcludeResponse)
def batch_exclude_chapters_pre(request: ChapterBatchExcludeRequest, db: Session = Depends(get_db)):
    """Set excluded state for multiple chapters, cascading to descendants.

    Both transitions only touch the selected node(s) and their descendants.
    Ancestors keep their own direct state so the tree stays strictly binary.
    """
    direct_ids = set(request.chapter_ids)
    owned_ids = {
        row.id for row in scope_chapters(db.query(Chapter.id)).filter(Chapter.id.in_(direct_ids)).all()
    }
    missing_ids = direct_ids - owned_ids
    if missing_ids:
        raise HTTPException(
            status_code=404,
            detail=f"Chapters not found: {sorted(missing_ids)}",
        )
    all_ids = set(direct_ids)
    for cid in request.chapter_ids:
        all_ids.update(_get_descendant_ids(db, cid))

    reason = request.exclusion_reason or ("manual" if request.excluded else None)
    db.query(Chapter).filter(Chapter.id.in_(direct_ids)).update(
        {"excluded": request.excluded, "exclusion_reason": reason if request.excluded else None},
        synchronize_session="fetch",
    )
    extra_ids = all_ids - direct_ids
    if extra_ids:
        db.query(Chapter).filter(Chapter.id.in_(extra_ids)).update(
            {"excluded": request.excluded, "exclusion_reason": "inherited" if request.excluded else None},
            synchronize_session="fetch",
        )
    db.commit()
    return ChapterBatchExcludeResponse(updated=len(all_ids), excluded=request.excluded)


@router.put("/include-only", response_model=ChapterIncludeOnlyResponse)
def include_only_chapters(request: ChapterIncludeOnlyRequest, db: Session = Depends(get_db)):
    """Keep only the selected chapter subtrees included for this book."""
    get_book_or_404(request.book_id, db)

    chapters = (
        db.query(Chapter.id, Chapter.parent_id)
        .filter(Chapter.book_id == request.book_id)
        .all()
    )
    all_ids = {chapter.id for chapter in chapters}
    requested_ids = set(request.chapter_ids)
    invalid_ids = requested_ids - all_ids
    if invalid_ids:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown chapter ids for book {request.book_id}: {sorted(invalid_ids)}",
        )

    included_ids = set(requested_ids)
    for chapter_id in request.chapter_ids:
        included_ids.update(_get_descendant_ids(db, chapter_id))
    excluded_ids = all_ids - included_ids

    if all_ids:
        db.query(Chapter).filter(Chapter.book_id == request.book_id).update(
            {"excluded": True, "exclusion_reason": "manual"},
            synchronize_session="fetch",
        )
    if included_ids:
        db.query(Chapter).filter(Chapter.id.in_(included_ids)).update(
            {"excluded": False, "exclusion_reason": None},
            synchronize_session="fetch",
        )

    db.commit()
    return ChapterIncludeOnlyResponse(included=len(included_ids), excluded=len(excluded_ids))


@router.put("/{chapter_id}", response_model=ChapterResponse)
def update_chapter(chapter_id: int, updates: ChapterUpdate, db: Session = Depends(get_db)):
    chapter = get_chapter_or_404(chapter_id, db)

    update_data = updates.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(chapter, key, value)

    # Recalculate page_count if pages changed
    if "start_page" in update_data or "end_page" in update_data:
        chapter.page_count = chapter.end_page - chapter.start_page + 1

    db.commit()
    db.refresh(chapter)
    return chapter_to_response(chapter)


@router.delete("/book/{book_id}")
def delete_all_chapters(book_id: int, db: Session = Depends(get_db)):
    book = get_book_or_404(book_id, db)
    count = db.query(Chapter).filter(Chapter.book_id == book.id).delete()
    _sync_book_chapter_count(db, book.id)
    db.commit()
    return {"detail": f"Deleted {count} chapters"}


@router.delete("/{chapter_id}")
def delete_chapter(chapter_id: int, db: Session = Depends(get_db)):
    chapter = get_chapter_or_404(chapter_id, db)
    book_id = chapter.book_id
    db.delete(chapter)
    db.flush()
    _sync_book_chapter_count(db, book_id)
    db.commit()
    return {"detail": "Chapter deleted"}


# ──────────────────────────────────────────
# Splitting
# ──────────────────────────────────────────

@router.post("/split", response_model=ChapterSplitResponse)
def split_chapters(request: ChapterSplitRequest, db: Session = Depends(get_db)):
    """
    Phase 1: Split book PDF into separate chapter PDFs.
    split_level controls depth: 0=chapters only, 1=+sections, 2=+subsections.
    """
    book = get_book_or_404(request.book_id, db)

    total = db.query(Chapter).filter(Chapter.book_id == book.id).count()
    if total == 0:
        raise HTTPException(status_code=400, detail="No chapters detected. Run /detect first.")

    try:
        count, output_dir = splitter.split_chapters(
            db, book, request.chapter_ids, request.split_level
        )
    except ValueError as exc:
        logger.warning("split_chapters failed for book %s: %s", request.book_id, exc)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        # Bare RuntimeError (e.g. MuPDF stack overflow) must be converted here
        # so it travels through ExceptionMiddleware inside CORSMiddleware and
        # the browser receives proper CORS headers on the 500 response.
        logger.error("split_chapters RuntimeError for book %s: %s", request.book_id, exc)
        raise HTTPException(status_code=500, detail=f"PDF split failed: {exc}") from exc

    if request.chapter_ids:
        descendant_ids = set()
        for chapter_id in request.chapter_ids:
            descendant_ids.update(_get_descendant_ids(db, chapter_id))
        descendant_ids.difference_update(request.chapter_ids)

        if descendant_ids:
            descendant_chapters = (
                db.query(Chapter).filter(Chapter.id.in_(descendant_ids)).all()
            )
            for chapter in descendant_chapters:
                if chapter.split_file_path:
                    Path(chapter.split_file_path).unlink(missing_ok=True)
                chapter.split_file_path = None
                if chapter.status == "split":
                    chapter.status = "confirmed"
            db.commit()

    return ChapterSplitResponse(
        book_id=book.id,
        book_title=book.title,
        chapters_split=count,
        total_chapters=total,
        output_directory=output_dir,
    )


@router.post("/split-sub", response_model=ChapterSplitResponse)
def split_subchapters(request: SubchapterSplitRequest, db: Session = Depends(get_db)):
    """
    Phase 2: Split an already-split chapter into its sub-chapters.
    The parent chapter must have been split first.
    """
    parent = get_chapter_or_404(request.parent_chapter_id, db)

    book = get_book_or_404(parent.book_id, db)

    count, output_dir = splitter.split_subchapters(db, request.parent_chapter_id)

    total = db.query(Chapter).filter(Chapter.parent_id == parent.id).count()

    return ChapterSplitResponse(
        book_id=book.id,
        book_title=book.title,
        chapters_split=count,
        total_chapters=total,
        output_directory=output_dir,
    )


# ──────────────────────────────────────────
# Exclusion
# ──────────────────────────────────────────

def _get_descendant_ids(db: Session, chapter_id: int) -> List[int]:
    """Collect all descendant chapter IDs recursively."""
    ids: List[int] = []
    queue = [chapter_id]
    while queue:
        parent = queue.pop()
        children = db.query(Chapter.id).filter(Chapter.parent_id == parent).all()
        for (child_id,) in children:
            ids.append(child_id)
            queue.append(child_id)
    return ids


@router.patch("/{chapter_id}/toggle-exclude", response_model=ChapterResponse)
def toggle_chapter_exclude(chapter_id: int, db: Session = Depends(get_db)):
    """Toggle excluded state for a chapter and cascade to all descendants."""
    chapter = get_chapter_or_404(chapter_id, db)

    new_state = not chapter.excluded
    chapter.excluded = new_state
    chapter.exclusion_reason = "manual" if new_state else None

    # Cascade to all descendants
    descendant_ids = _get_descendant_ids(db, chapter_id)
    if descendant_ids:
        db.query(Chapter).filter(Chapter.id.in_(descendant_ids)).update(
            {"excluded": new_state, "exclusion_reason": "inherited" if new_state else None},
            synchronize_session="fetch",
        )

    db.commit()
    db.refresh(chapter)
    return chapter_to_response(chapter)


# PUT /batch-exclude is defined earlier (before /{chapter_id}) to prevent route shadowing.
# See batch_exclude_chapters_pre above.


# ──────────────────────────────────────────
# Hierarchy manipulation
# ──────────────────────────────────────────

@router.post("/promote", response_model=ChapterResponse)
def promote_chapter(request: ChapterPromoteDemoteRequest, db: Session = Depends(get_db)):
    """Move a chapter up one level (section -> chapter)."""
    try:
        get_chapter_or_404(request.chapter_id, db)
        ch = splitter.promote_chapter(db, request.chapter_id)
        splitter.recompute_indexes(db, ch.book_id)
        db.refresh(ch)
        return chapter_to_response(ch)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/demote", response_model=ChapterResponse)
def demote_chapter(request: ChapterPromoteDemoteRequest, db: Session = Depends(get_db)):
    """Move a chapter down one level (chapter -> section)."""
    try:
        get_chapter_or_404(request.chapter_id, db)
        ch = splitter.demote_chapter(db, request.chapter_id)
        splitter.recompute_indexes(db, ch.book_id)
        db.refresh(ch)
        return chapter_to_response(ch)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/merge", response_model=ChapterResponse)
def merge_chapters(request: ChapterMergeRequest, db: Session = Depends(get_db)):
    """Merge multiple consecutive chapters into one."""
    try:
        owned_ids = {
            row.id
            for row in scope_chapters(db.query(Chapter.id)).filter(Chapter.id.in_(request.chapter_ids)).all()
        }
        missing_ids = set(request.chapter_ids) - owned_ids
        if missing_ids:
            raise HTTPException(
                status_code=404,
                detail=f"Chapters not found: {sorted(missing_ids)}",
            )
        ch = splitter.merge_chapters(db, request.chapter_ids)
        splitter.recompute_indexes(db, ch.book_id)
        db.refresh(ch)
        return chapter_to_response(ch)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/reorder")
def reorder_chapters(request: ChapterReorderRequest, db: Session = Depends(get_db)):
    """Set a custom ordering for chapters."""
    get_book_or_404(request.book_id, db)
    splitter.reorder_chapters(db, request.book_id, request.ordered_ids)
    splitter.recompute_indexes(db, request.book_id)
    return {"detail": "Order updated"}


# ──────────────────────────────────────────
# Downloads
# ──────────────────────────────────────────

@router.get("/download/{chapter_id}")
def download_chapter_pdf(chapter_id: int, db: Session = Depends(get_db)):
    chapter = get_chapter_or_404(chapter_id, db)
    if not chapter.split_file_path:
        raise HTTPException(status_code=400, detail="Chapter not split yet. Run /split first.")

    file_path = Path(ensure_local(chapter.split_file_path))
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Split file not found on disk")

    return Response(
        content=file_path.read_bytes(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{file_path.name}"'},
    )


@router.get("/download-all/{book_id}")
def download_all_chapters_zip(
    book_id: int,
    level: Optional[int] = Query(None, ge=0, le=3),
    db: Session = Depends(get_db),
):
    """Download split chapter PDFs as a ZIP. Optionally filter by level."""
    book = get_book_or_404(book_id, db)
    query = db.query(Chapter).filter(
        Chapter.book_id == book_id,
        Chapter.split_file_path.isnot(None),
        Chapter.excluded == False,  # noqa: E712
    )
    if level is not None:
        query = query.filter(Chapter.level == level)
    chapters = query.order_by(Chapter.order).all()

    if not chapters:
        raise HTTPException(status_code=400, detail="No split chapters found.")

    buf = io.BytesIO()
    files_added = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for ch in chapters:
            local_path = ensure_local(ch.split_file_path)
            file_path = Path(local_path)
            if file_path.exists():
                zf.write(file_path, file_path.name)
                files_added += 1

    if files_added == 0:
        raise HTTPException(status_code=404, detail="Split files not found on disk")

    buf.seek(0)
    safe_title = book.title[:50].replace(" ", "_")
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{safe_title}_chapters.zip"'},
    )


# ──────────────────────────────────────────
# Preview
# ──────────────────────────────────────────

@router.get("/preview/{chapter_id}/page")
def preview_chapter_page(
    chapter_id: int,
    dpi: int = Query(100, ge=50, le=300),
    db: Session = Depends(get_db),
):
    chapter = get_chapter_or_404(chapter_id, db)

    book = get_book_or_404(chapter.book_id, db)
    img_data = splitter.get_chapter_preview_page(book, chapter, dpi=dpi)
    return Response(content=img_data, media_type="image/png")


# ──────────────────────────────────────────
# Verification
# ──────────────────────────────────────────

@router.post("/verify", response_model=ChapterVerifyResponse)
def verify_chapter_splits(request: ChapterVerifyRequest, db: Session = Depends(get_db)):
    """
    Verify that split chapter PDFs match expected boundaries.
    Checks page counts and fuzzy-matches first page text against chapter title.
    """
    book = get_book_or_404(request.book_id, db)
    results = splitter.verify_splits(db, book, request.chapter_ids)

    verified = sum(1 for r in results if r["status"] == "verified")
    mismatched = sum(1 for r in results if r["status"] == "mismatch")
    errors = sum(1 for r in results if r["status"] == "error")

    return ChapterVerifyResponse(
        book_id=book.id,
        verified=verified,
        mismatched=mismatched,
        errors=errors,
        results=results,
    )


# ──────────────────────────────────────────
# Re-merge split PDFs
# ──────────────────────────────────────────

@router.post("/merge-pdfs", response_model=ChapterMergeBackResponse)
def merge_split_pdfs(request: ChapterMergeBackRequest, db: Session = Depends(get_db)):
    """
    Merge multiple split chapter PDFs back into a single combined PDF.
    Useful for re-combining chapters after review.
    """
    try:
        owned_ids = {
            row.id
            for row in scope_chapters(db.query(Chapter.id)).filter(Chapter.id.in_(request.chapter_ids)).all()
        }
        missing_ids = set(request.chapter_ids) - owned_ids
        if missing_ids:
            raise HTTPException(
                status_code=404,
                detail=f"Chapters not found: {sorted(missing_ids)}",
            )
        result = splitter.merge_split_pdfs(db, request.chapter_ids, request.output_name)
        return ChapterMergeBackResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/merge-pdfs/download")
def download_merged_pdf(
    chapter_ids: str = Query(..., description="Comma-separated chapter IDs"),
    db: Session = Depends(get_db),
):
    """Merge and download split chapter PDFs as a single PDF."""
    ids = [int(x.strip()) for x in chapter_ids.split(",") if x.strip().isdigit()]
    if len(ids) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 chapter IDs")

    try:
        owned_ids = {
            row.id for row in scope_chapters(db.query(Chapter.id)).filter(Chapter.id.in_(ids)).all()
        }
        missing_ids = set(ids) - owned_ids
        if missing_ids:
            raise HTTPException(
                status_code=404,
                detail=f"Chapters not found: {sorted(missing_ids)}",
            )
        result = splitter.merge_split_pdfs(db, ids)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    file_path = Path(result["output_path"])
    return Response(
        content=file_path.read_bytes(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{file_path.name}"'},
    )


# ──────────────────────────────────────────
# Export hierarchy
# ──────────────────────────────────────────

@router.get("/export/{book_id}")
def export_hierarchy_json(book_id: int, db: Session = Depends(get_db)):
    """
    Export the full chapter hierarchy as a JSON metadata file.
    Includes all chapter info, numbering, page ranges, and nested structure.
    """
    get_book_or_404(book_id, db)
    try:
        data = splitter.export_hierarchy(db, book_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    content = json.dumps(data, indent=2, ensure_ascii=False)
    return Response(
        content=content.encode("utf-8"),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="book_{book_id}_hierarchy.json"'},
    )


# ──────────────────────────────────────────
# Chapter workspace routes
# ──────────────────────────────────────────


@router.put("/{chapter_id}/topic-tree", response_model=ChapterResponse)
def update_topic_tree(chapter_id: int, body: dict, db: Session = Depends(get_db)):
    """Replace the chapter's topic tree JSON.

    Expected body: the full topic_tree_json object.
    Each node should have a stable ``key`` (UUID string) for card traceability.
    """
    chapter = get_chapter_or_404(chapter_id, db)

    chapter.topic_tree_json = body
    db.commit()
    db.refresh(chapter)
    return chapter_to_response(chapter)


@router.put("/{chapter_id}/processing-status", response_model=ChapterResponse)
def update_processing_status(
    chapter_id: int,
    body: dict,
    db: Session = Depends(get_db),
):
    """Update chapter processing status.

    Body: { "processing_status": "ready", "processing_error": null }
    Valid statuses: pending, splitting, split, extracting, ready, error
    """
    VALID_STATUSES = {"pending", "splitting", "split", "extracting", "ready", "error"}
    chapter = get_chapter_or_404(chapter_id, db)

    new_status = body.get("processing_status")
    if new_status and new_status not in VALID_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid processing_status. Must be one of: {', '.join(sorted(VALID_STATUSES))}",
        )

    if new_status:
        chapter.processing_status = new_status
    if "processing_error" in body:
        chapter.processing_error = body["processing_error"]

    db.commit()
    db.refresh(chapter)
    return chapter_to_response(chapter)


@router.get("/{chapter_id}/workspace-summary")
def get_chapter_workspace_summary(chapter_id: int, db: Session = Depends(get_db)):
    """Get a rich summary of a chapter workspace: chapter details, card count, topic node count."""
    from app.modules.tb.models.card import Card

    chapter = get_chapter_or_404(chapter_id, db)

    card_count = db.query(Card).filter(Card.chapter_id == chapter_id).count()
    topic_count = 0
    if chapter.topic_tree_json:
        topic_count = _count_topic_nodes(chapter.topic_tree_json)

    return {
        "chapter_id": chapter.id,
        "title": chapter.title,
        "slug": chapter.slug,
        "page_range": f"{chapter.start_page}-{chapter.end_page}",
        "page_count": chapter.page_count or (chapter.end_page - chapter.start_page + 1),
        "level": chapter.level,
        "processing_status": chapter.processing_status,
        "processing_error": chapter.processing_error,
        "card_count": card_count,
        "topic_node_count": topic_count,
        "has_notes": bool(chapter.notes),
        "has_split_file": bool(chapter.split_file_path),
        "has_markdown": bool(chapter.markdown_path),
    }


def _count_topic_nodes(tree) -> int:
    """Recursively count nodes in a topic tree JSON structure."""
    if isinstance(tree, list):
        return sum(_count_topic_nodes(item) for item in tree)
    if isinstance(tree, dict):
        count = 1
        children = tree.get("children", [])
        if isinstance(children, list):
            count += sum(_count_topic_nodes(child) for child in children)
        return count
    return 0
