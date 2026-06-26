"""
Knowledge-Tree API
==================
The NEW PDF tree-cutter route. Parses a selectable-text textbook PDF into a
hierarchical knowledge tree (parts → chapters → sections → content blocks with
page indexes + normalized bounding boxes), persists it as one editable JSONB
document per book, and serves it to the editor UI.

Endpoints (mounted under /tb):
  POST /tb/tree/parse/{book_id}?force=false  — parse (or return cached) tree
  GET  /tb/tree/{book_id}                    — get tree (parse on demand)
  PUT  /tb/tree/{book_id}                    — save an edited tree
  POST /tb/tree/{book_id}/draft-cuts         — derive draft Anki Cut rows

This is additive — the old auto-cutter/pdf-cutter routes are untouched.

Related files:
  - backend/app/modules/tb/services/tree_parser.py      — the parser
  - backend/app/modules/tb/services/tree_cut_drafter.py — tree → Cut rows
  - backend/app/modules/tb/models/book_tree.py          — persistence
  - backend/app/modules/tb/schemas/tree.py              — request/response models
"""
import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.database import get_db
from app.services.storage import ensure_local
from app.modules.tb.api.ownership import get_book_or_404
from app.modules.tb.models.book import Book
from app.modules.tb.models.book_tree import BookTree
from app.modules.tb.schemas.tree import (
    AiFrontsRequest,
    AiFrontsResponse,
    AssistDetectRequest,
    DeckPlan,
    DeckPrefsRequest,
    DraftCutsResponse,
    KnowledgeTree,
    TreeSaveRequest,
)
from app.modules.tb.services.tree_parser import parse_book_tree, summarize_tree

router = APIRouter(prefix="/tree", tags=["tree"])
logger = logging.getLogger(__name__)


# ── Serialization ─────────────────────────────────────────────────────────

def _serialize(row: BookTree) -> dict:
    """Merge DB-level fields (version, timestamps) into the stored tree JSON."""
    data = dict(row.tree_json or {})
    data["book_id"] = row.book_id
    data["version"] = row.version
    data["status"] = row.status
    data["error"] = row.error
    data["detection_method"] = row.detection_method
    data["detection_confidence"] = row.detection_confidence
    data["node_count"] = row.node_count
    data["block_count"] = row.block_count
    data["figure_count"] = row.figure_count
    data["gen_prefs"] = row.gen_prefs
    data["updated_at"] = row.updated_at.isoformat() if row.updated_at else None
    return data


# ── Parse / store ─────────────────────────────────────────────────────────

def _parse_and_store(book: Book, db: Session) -> BookTree:
    """Run the parser for a book and upsert its BookTree row."""
    try:
        local_path = ensure_local(book.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Book PDF file not found")

    try:
        tree = parse_book_tree(local_path, book.title)
    except Exception as exc:  # noqa: BLE001 — surface a clean error, persist it
        logger.exception("Tree parse failed for book %s", book.id)
        tree = {
            "book_id": book.id, "title": book.title, "parser_version": "1.0",
            "total_pages": book.total_pages, "status": "error",
            "error": f"Parser error: {exc}", "detection_method": None,
            "detection_confidence": None, "node_count": 0, "block_count": 0,
            "figure_count": 0, "warnings": [], "root": None,
        }

    tree["book_id"] = book.id
    return _upsert(db, book.id, tree)


def _upsert(db: Session, book_id: int, tree: dict) -> BookTree:
    counts = summarize_tree(tree)
    row = db.query(BookTree).filter(BookTree.book_id == book_id).first()
    if row is None:
        row = BookTree(book_id=book_id, tree_json=tree)
        db.add(row)
    else:
        row.tree_json = tree
        row.version += 1
    row.parser_version = tree.get("parser_version", "1.0")
    row.status = tree.get("status", "ready")
    row.error = tree.get("error")
    row.detection_method = tree.get("detection_method")
    row.detection_confidence = tree.get("detection_confidence")
    row.node_count = counts["node_count"]
    row.block_count = counts["block_count"]
    row.figure_count = counts["figure_count"]
    db.commit()
    db.refresh(row)
    return row


# ── Endpoints ─────────────────────────────────────────────────────────────

@router.post("/parse/{book_id}", response_model=KnowledgeTree)
def parse_tree(
    book_id: int,
    force: bool = Query(False, description="Re-parse even if a tree already exists"),
    db: Session = Depends(get_db),
):
    """Parse the book into a knowledge tree (or return the cached one)."""
    book = get_book_or_404(book_id, db)
    existing = db.query(BookTree).filter(BookTree.book_id == book_id).first()
    if existing is not None and not force and existing.status == "ready":
        return _serialize(existing)
    row = _parse_and_store(book, db)
    return _serialize(row)


@router.get("/{book_id}", response_model=KnowledgeTree)
def get_tree(book_id: int, db: Session = Depends(get_db)):
    """
    Return the persisted tree. Parsing is an explicit (potentially slow)
    operation, so this returns 404 when no tree exists yet — the UI shows a
    "Parse this book" action that POSTs to /parse.
    """
    get_book_or_404(book_id, db)
    row = db.query(BookTree).filter(BookTree.book_id == book_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="No tree yet — parse the book first")
    return _serialize(row)


@router.get("/{book_id}/page-lines/{page}")
def page_lines(book_id: int, page: int, db: Session = Depends(get_db)):
    """
    Normalized text-line bounding boxes for one page (1-indexed), used by the
    editor canvas for snap-to-text-line precision. Deterministic, no LLM.
    """
    book = get_book_or_404(book_id, db)
    try:
        local_path = ensure_local(book.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Book PDF file not found")

    import fitz  # local import keeps the parse/get/save paths import-light

    lines: list[list[float]] = []
    with fitz.open(local_path) as doc:
        if page < 1 or page > doc.page_count:
            raise HTTPException(status_code=404, detail="Page out of range")
        pg = doc[page - 1]
        ph = pg.rect.height or 1.0
        pw = pg.rect.width or 1.0
        d = pg.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        for block in d.get("blocks", []):
            if block.get("type", 0) != 0:  # text blocks only
                continue
            for line in block.get("lines", []):
                txt = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
                if not txt:
                    continue
                b = line["bbox"]
                lines.append([
                    round(b[0] / pw, 5), round(b[1] / ph, 5),
                    round(b[2] / pw, 5), round(b[3] / ph, 5),
                ])
    return {"page": page, "lines": lines}


@router.put("/{book_id}", response_model=KnowledgeTree)
def save_tree(book_id: int, payload: TreeSaveRequest, db: Session = Depends(get_db)):
    """Save an edited tree (optimistic-locked on version)."""
    get_book_or_404(book_id, db)
    row = db.query(BookTree).filter(BookTree.book_id == book_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="No tree to update — parse first")

    if payload.expected_version is not None and payload.expected_version != row.version:
        raise HTTPException(
            status_code=409,
            detail=f"Version conflict (server={row.version}, client={payload.expected_version})",
        )

    tree = payload.tree.model_dump()
    tree["book_id"] = book_id
    counts = summarize_tree(tree)

    row.tree_json = tree
    row.version += 1
    row.status = "ready"
    row.error = None
    row.node_count = counts["node_count"]
    row.block_count = counts["block_count"]
    row.figure_count = counts["figure_count"]
    db.commit()
    db.refresh(row)
    return _serialize(row)


def _require_tree(book_id: int, db: Session) -> BookTree:
    get_book_or_404(book_id, db)
    row = db.query(BookTree).filter(BookTree.book_id == book_id).first()
    if row is None or not row.tree_json:
        raise HTTPException(status_code=404, detail="No tree yet — parse the book first")
    return row


def _prefs(payload: Optional[DeckPrefsRequest]):
    from app.modules.tb.services.tree_cut_drafter import DeckPrefs
    return DeckPrefs.from_dict(payload.model_dump() if payload else None)


@router.post("/{book_id}/deck-plan", response_model=DeckPlan)
def deck_plan(
    book_id: int,
    payload: Optional[DeckPrefsRequest] = None,
    db: Session = Depends(get_db),
):
    """Dry-run projection of the cards/subdecks the given prefs would produce
    (no DB writes) — powers the deck-builder's live preview."""
    row = _require_tree(book_id, db)
    from app.modules.tb.services.tree_cut_drafter import plan_cards_from_tree, summarize_plan

    cards = plan_cards_from_tree(row.tree_json, _prefs(payload))
    return DeckPlan(**summarize_plan(cards))


@router.post("/{book_id}/draft-cuts", response_model=DraftCutsResponse)
def draft_cuts(
    book_id: int,
    payload: Optional[DeckPrefsRequest] = None,
    replace: bool = Query(True, description="Delete prior tree-cutter cuts first"),
    db: Session = Depends(get_db),
):
    """Generate draft Anki Cut rows from the saved tree's content blocks, applying
    the deck-builder prefs (card types, front mode, subdeck level)."""
    row = _require_tree(book_id, db)
    # Imported lazily to keep parse/get/save paths free of the Cut dependency.
    from app.modules.tb.services.tree_cut_drafter import (
        draft_cuts_from_tree, plan_cards_from_tree, summarize_plan,
    )

    prefs = _prefs(payload)
    created, replaced = draft_cuts_from_tree(db, book_id, row.tree_json, replace=replace, prefs=prefs)
    row.gen_prefs = prefs.to_dict()
    db.commit()

    plan = DeckPlan(**summarize_plan(plan_cards_from_tree(row.tree_json, prefs)))
    return DraftCutsResponse(book_id=book_id, created=created, replaced=replaced, plan=plan)


@router.post("/{book_id}/generate-deck")
def generate_deck(
    book_id: int,
    payload: Optional[DeckPrefsRequest] = None,
    db: Session = Depends(get_db),
):
    """Draft cuts from the tree with the given prefs, build a hierarchical Anki
    deck (subdecks from the tree path), and stream back the .apkg file."""
    book = get_book_or_404(book_id, db)
    row = db.query(BookTree).filter(BookTree.book_id == book_id).first()
    if row is None or not row.tree_json:
        raise HTTPException(status_code=404, detail="No tree yet — parse the book first")

    from app.modules.tb.services.tree_cut_drafter import draft_cuts_from_tree
    from app.modules.tb.services.anki_builder import AnkiBuilder
    from app.modules.tb.services.pdf_processor import PDFProcessor

    prefs = _prefs(payload)
    created, _ = draft_cuts_from_tree(db, book_id, row.tree_json, replace=True, prefs=prefs)
    row.gen_prefs = prefs.to_dict()
    db.commit()

    if created == 0:
        raise HTTPException(
            status_code=400,
            detail="No cards to generate — enable card types or mark blocks testable.",
        )

    deck_name = (payload.deck_name if payload else None) or row.tree_json.get("title") or book.title
    try:
        deck_path = AnkiBuilder(PDFProcessor()).generate_mega_deck(
            db=db, book_id=book_id, hierarchy_mode="tree", deck_name=deck_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        logger.exception("Tree deck generation failed for book %s", book_id)
        raise HTTPException(status_code=500, detail=f"Failed to generate deck: {exc}")

    return FileResponse(
        path=deck_path,
        media_type="application/octet-stream",
        filename=Path(deck_path).name,
        background=BackgroundTask(lambda: Path(deck_path).unlink(missing_ok=True)),
    )


@router.post("/{book_id}/assist-detect", response_model=KnowledgeTree)
def assist_detect(book_id: int, payload: AssistDetectRequest, db: Session = Depends(get_db)):
    """
    Teach-by-example detection: the user marks a few headings (page + bbox +
    level) on one chapter; the parser learns their typography and re-parses the
    whole book. Deterministic (no LLM). Replaces the current tree.
    """
    book = get_book_or_404(book_id, db)
    if not payload.examples:
        raise HTTPException(status_code=422, detail="Provide at least one example heading")
    try:
        local_path = ensure_local(book.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Book PDF file not found")

    examples = [e.model_dump() for e in payload.examples]
    try:
        tree = parse_book_tree(local_path, book.title, example_headings=examples)
    except Exception as exc:  # noqa: BLE001
        logger.exception("assist-detect failed for book %s", book_id)
        raise HTTPException(status_code=500, detail=f"Guided detection failed: {exc}")

    tree["book_id"] = book.id
    row = _upsert(db, book.id, tree)
    return _serialize(row)


@router.post("/{book_id}/ai-fronts", response_model=AiFrontsResponse)
async def ai_fronts(book_id: int, payload: AiFrontsRequest, db: Session = Depends(get_db)):
    """
    Opt-in: generate pretesting-optimized front cues for testable text blocks via
    the core AI router (LiteLLM). Returns {block_id: front}; the client applies
    them to the tree (block.suggested_prompt) so the drafter uses them. tb parsing
    stays deterministic — this is never invoked automatically.
    """
    row = _require_tree(book_id, db)
    root = (row.tree_json or {}).get("root")
    if not root:
        raise HTTPException(status_code=400, detail="Tree has no content")

    wanted = set(payload.block_ids or [])
    items: list[dict] = []  # {block_id, heading, text}

    def walk(node: dict):
        if node.get("excluded"):
            return
        title = node.get("title", "")
        for b in node.get("content_blocks", []) or []:
            if b.get("role") not in ("paragraph", "definition", "theorem", "example"):
                continue
            if not b.get("testable", False):
                continue
            text = (b.get("text") or "").strip()
            if len(text) < 40:
                continue
            if wanted and b.get("block_id") not in wanted:
                continue
            items.append({"block_id": b.get("block_id"), "heading": title, "text": text[:800]})
        for c in node.get("children", []) or []:
            walk(c)

    walk(root)
    items = items[:80]  # bound cost / latency
    if not items:
        return AiFrontsResponse(generated=0, fronts={}, error="No eligible testable blocks")

    raise HTTPException(
        status_code=503,
        detail="AI front generation is not available in this build",
    )
