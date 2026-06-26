"""
Tree → Draft Anki Cuts (deck builder)
=====================================
Derives draft ``Cut`` rows from a parsed knowledge tree so the existing Anki
export pipeline (`anki_builder.py`, `pdf_cutter` export-zip) can turn them into
flashcards — no new export code required.

Productive-failure / pretesting model (the user's intent):
  The front is a short recall *cue* that makes the learner strain for ~2 minutes;
  the back is the **large** highlighted PDF region (shown in spatial context),
  plus its clean text. Cards are NOT atomic facts — backs are whole passages.

The deck builder is preference-driven (`DeckPrefs`):
  • card_types     — which kinds of cards to emit:
        - "pretesting_region": one card per *testable* text block
              front = recall cue (front_mode), back = the block's region + text.
        - "figure":            one card per figure block
              front = caption cue, back = the figure image region.
        - "heading_qa":        one card per node with content
              front = "What is <heading>?", back = the section's opening region.
  • front_mode     — how the pretesting cue reads: "heading" (just the heading)
                     or "heuristic" (heading + first-line lead). LLM mode is Phase 3.
  • subdeck_level  — how the tree path maps onto Anki subdecks:
        flat | chapter (top level) | section (2 levels) | full (whole path).

Each emitted cut carries, in ``extra_metadata``:
  • ``deck_path``  — the "::"-joined subdeck path (drives subdeck grouping in
                     `anki_builder.generate_mega_deck(hierarchy_mode="tree")`).
  • ``card_index`` — pairs a front with its back deterministically
                     (see `anki_builder._pair_cuts_into_cards`).
All rows are tagged ``origin_module="tree-cutter"`` so re-drafting replaces them
without touching manually-drawn or auto-cutter cuts.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.modules.tb.models.cut import Cut

logger = logging.getLogger(__name__)

ORIGIN = "tree-cutter"

_MIN_TEXT = 40
_MAX_TEXT = 1500
_TEXT_ROLES = {"paragraph", "definition", "theorem", "example"}

CARD_TYPES = ("pretesting_region", "figure", "heading_qa")
SUBDECK_LEVELS = ("flat", "chapter", "section", "full")
FRONT_MODES = ("heading", "heuristic")  # "llm" arrives in Phase 3

# A negligible front region — the prompt text carries the front, not an image.
_PROMPT_BBOX = [0.05, 0.05, 0.06, 0.06]


# ── Preferences ─────────────────────────────────────────────────────────────

@dataclass
class DeckPrefs:
    card_types: List[str] = field(default_factory=lambda: ["pretesting_region", "figure"])
    front_mode: str = "heuristic"
    subdeck_level: str = "chapter"

    @classmethod
    def from_dict(cls, d: Optional[dict]) -> "DeckPrefs":
        d = d or {}
        types = [t for t in (d.get("card_types") or []) if t in CARD_TYPES]
        if not types:
            types = ["pretesting_region", "figure"]
        front = d.get("front_mode") if d.get("front_mode") in FRONT_MODES else "heuristic"
        level = d.get("subdeck_level") if d.get("subdeck_level") in SUBDECK_LEVELS else "chapter"
        return cls(card_types=types, front_mode=front, subdeck_level=level)

    def to_dict(self) -> dict:
        return {"card_types": self.card_types, "front_mode": self.front_mode, "subdeck_level": self.subdeck_level}


# ── Planned card (pure; no DB) ──────────────────────────────────────────────

@dataclass
class PlannedCard:
    card_type: str
    deck_path: str
    front: dict
    back: dict


def plan_cards_from_tree(tree: dict, prefs: DeckPrefs) -> List[PlannedCard]:
    """Walk the tree and produce the ordered list of cards the prefs imply.

    Pure function — no DB writes. Used by both the dry-run plan endpoint and the
    persisting drafter so the projection always matches what gets generated.
    """
    cards: List[PlannedCard] = []
    root = tree.get("root")
    if not root:
        return cards

    def visit(node: dict, path: List[str], is_root: bool):
        if node.get("excluded"):
            return  # front/back matter — skip node and its subtree
        title = (node.get("title") or "").strip()
        deck_path = _deck_path(path, prefs.subdeck_level)
        blocks = node.get("content_blocks", []) or []

        for block in blocks:
            card = _block_card(block, title, prefs, deck_path)
            if card is not None:
                cards.append(card)

        if not is_root and "heading_qa" in prefs.card_types and title:
            hq = _heading_card(title, blocks, deck_path)
            if hq is not None:
                cards.append(hq)

        for child in node.get("children", []) or []:
            visit(child, path + [(child.get("title") or "").strip()], False)

    # Root is the book node (its title is the book, not a subdeck). Process its
    # own lead-in blocks at the root deck, then recurse into the chapters.
    visit(root, [], True)
    return cards


def summarize_plan(cards: List[PlannedCard]) -> dict:
    """Compact projection for the deck-builder UI."""
    by_type: Dict[str, int] = {}
    by_deck: Dict[str, int] = {}
    for c in cards:
        by_type[c.card_type] = by_type.get(c.card_type, 0) + 1
        by_deck[c.deck_path] = by_deck.get(c.deck_path, 0) + 1
    subdecks = sorted(
        ({"name": k or "(book root)", "cards": v} for k, v in by_deck.items()),
        key=lambda s: (-s["cards"], s["name"]),
    )
    sample = None
    for c in cards:
        sample = {
            "card_type": c.card_type,
            "deck_path": c.deck_path or "(book root)",
            "front_text": c.front.get("front_text"),
            "back_text": c.back.get("back_text"),
            "back_page": c.back.get("page"),
            "back_bbox": c.back.get("bbox"),
        }
        break
    return {
        "total_cards": len(cards),
        "by_type": by_type,
        "subdecks": subdecks,
        "sample": sample,
    }


# ── Persisting drafter ──────────────────────────────────────────────────────

def draft_cuts_from_tree(
    db: Session,
    book_id: int,
    tree: dict,
    replace: bool = True,
    prefs: Optional[DeckPrefs] = None,
) -> Tuple[int, int]:
    """Generate draft Cut rows from a tree. Returns (created_cards, replaced_cuts)."""
    prefs = prefs or DeckPrefs()
    cards = plan_cards_from_tree(tree, prefs)

    replaced = 0
    if replace:
        replaced = (
            db.query(Cut)
            .filter(Cut.book_id == book_id, Cut.origin_module == ORIGIN)
            .delete(synchronize_session=False)
        )

    rows: List[Cut] = []
    order = _next_section_order(db, book_id)
    for idx, card in enumerate(cards):
        rows.append(_cut(book_id, "front", order, card, idx))
        order += 1
        rows.append(_cut(book_id, "back", order, card, idx))
        order += 1

    if rows:
        db.add_all(rows)
    db.commit()
    return len(cards), replaced


# ── Card construction ───────────────────────────────────────────────────────

def _block_card(block: dict, title: str, prefs: DeckPrefs, deck_path: str) -> Optional[PlannedCard]:
    role = block.get("role")
    bbox = block.get("bbox") or []
    if len(bbox) != 4:
        return None
    page = int(block.get("page_index", 1))
    text = (block.get("text") or "").strip()

    if role == "figure":
        if "figure" not in prefs.card_types:
            return None
        front_text = _figure_prompt(block)
        back_text = block.get("caption") or None
        card_type = "figure"
    elif role in _TEXT_ROLES:
        if "pretesting_region" not in prefs.card_types:
            return None
        if not block.get("testable", False):
            return None  # respect the per-block "testable" toggle from the editor
        if not (_MIN_TEXT <= len(text) <= _MAX_TEXT):
            return None
        front_text = _front_for_mode(title, text, block, prefs.front_mode)
        back_text = text[:500]  # Cut.back_text is varchar(512); the region image carries the full passage
        card_type = "pretesting_region"
    else:
        return None

    label = block.get("caption_number") or None
    meta_base = {"node_title": title, "block_id": block.get("block_id"), "role": role}
    front = {
        "page": page, "bbox": list(_PROMPT_BBOX),
        "front_text": front_text[:500], "back_text": None,
        "label": label, "meta": {**meta_base, "kind": "prompt"},
    }
    back = {
        "page": page, "bbox": bbox,
        "front_text": None, "back_text": back_text,
        "label": label, "meta": {**meta_base, "kind": "answer"},
    }
    return PlannedCard(card_type=card_type, deck_path=deck_path, front=front, back=back)


def _heading_card(title: str, blocks: list, deck_path: str) -> Optional[PlannedCard]:
    """Recall-by-title card: front = 'What is <heading>?', back = the section opener."""
    first = next((b for b in blocks if len(b.get("bbox") or []) == 4), None)
    if first is None:
        return None
    page = int(first.get("page_index", 1))
    back_text = (first.get("text") or "").strip()[:500] or None  # Cut.back_text is varchar(512)
    meta_base = {"node_title": title, "block_id": first.get("block_id"), "role": "heading"}
    front = {
        "page": page, "bbox": list(_PROMPT_BBOX),
        "front_text": f"What is “{title}”? Recall the key idea before revealing it."[:500],
        "back_text": None, "label": None, "meta": {**meta_base, "kind": "prompt"},
    }
    back = {
        "page": page, "bbox": first["bbox"],
        "front_text": None, "back_text": back_text,
        "label": None, "meta": {**meta_base, "kind": "answer"},
    }
    return PlannedCard(card_type="heading_qa", deck_path=deck_path, front=front, back=back)


def _cut(book_id: int, section_type: str, order: int, card: PlannedCard, card_index: int) -> Cut:
    spec = card.front if section_type == "front" else card.back
    x0, y0, x1, y1 = spec["bbox"]
    meta = dict(spec.get("meta") or {})
    meta["card_index"] = card_index
    meta["card_type"] = card.card_type
    if card.deck_path:
        meta["deck_path"] = card.deck_path
    return Cut(
        book_id=book_id,
        page_number=spec["page"],
        x=round(max(0.0, x0), 4),
        y=round(max(0.0, y0), 4),
        width=round(max(0.001, x1 - x0), 4),
        height=round(max(0.001, y1 - y0), 4),
        section_type=section_type,
        section_order=order,
        card_type="basic",
        front_text=spec.get("front_text"),
        back_text=spec.get("back_text"),
        label=spec.get("label"),
        origin_module=ORIGIN,
        extra_metadata=meta,
    )


# ── Deck-path + prompt helpers ──────────────────────────────────────────────

def _sanitize_deck(name: str) -> str:
    """Anki uses '::' as the subdeck separator — strip it from titles."""
    return re.sub(r"\s+", " ", (name or "").replace("::", "-")).strip()[:80] or "Untitled"


def _deck_path(path: List[str], level: str) -> str:
    parts = [_sanitize_deck(p) for p in path if p and p.strip()]
    if level == "flat" or not parts:
        return ""
    if level == "chapter":
        parts = parts[:1]
    elif level == "section":
        parts = parts[:2]
    # "full" → keep the entire path
    return "::".join(parts)


def _front_for_mode(title: str, text: str, block: dict, mode: str) -> str:
    suggested = (block.get("suggested_prompt") or "").strip()
    if suggested:
        return suggested  # an authored / Phase-3 AI prompt always wins
    label = title.strip() or "this section"
    if mode == "heading":
        return f"Recall everything you can about “{label}”, then reveal."
    # heuristic (default): heading + first-line lead
    lead = " ".join(text.split()[:7])
    return f"Recall from “{label}”. Continue/explain: “{lead}…”"


def _figure_prompt(block: dict) -> str:
    num = block.get("caption_number")
    cap = (block.get("caption") or "").strip()
    cap = re.sub(r"^(fig(?:ure)?|table)\s*\.?\s*[\d.\-]*\s*[:.\-]?\s*", "", cap, flags=re.IGNORECASE)
    head = f"Figure {num}" if num else "this figure"
    if cap:
        return f"Recall what {head} shows: {cap[:160]}"
    return f"Recall what {head} shows."


def _next_section_order(db: Session, book_id: int) -> int:
    row = (
        db.query(Cut.section_order)
        .filter(Cut.book_id == book_id)
        .order_by(Cut.section_order.desc())
        .first()
    )
    return (row[0] + 1) if row and row[0] is not None else 0
