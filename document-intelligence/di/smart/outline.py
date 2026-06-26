"""Embedded PDF outline (bookmarks) extraction — the structural spine.

Most published textbooks ship a full bookmark tree: correct hierarchy, clean
titles, and *physical* page numbers (already resolved — no logical→physical
offset guessing).  When present this is by far the highest-quality signal we
have, so the smart pipeline treats it as the spine and only enriches it with
Docling where it is thin.

We do three things the raw ``get_toc`` does not:
  * scrub NUL bytes / whitespace (Postgres rejects NULs; see chapter_detector),
  * re-level every entry canonically via :mod:`di.smart.levels` so a book whose
    outline starts at "PART" and one that starts at "Chapter" both come out
    with chapters at level 1, and
  * tag front/back matter so callers can exclude it from card generation.
"""

from __future__ import annotations

import re
from pathlib import Path

from di.smart.levels import classify
from di.smart.model import StructNode

try:  # PyMuPDF is the one hard dependency of this module.
    import fitz  # type: ignore
except ImportError:  # pragma: no cover
    fitz = None  # type: ignore


def extract_outline(pdf_path: Path) -> tuple[list[StructNode], int]:
    """Return ``(flat_nodes_in_reading_order, page_count)``.

    ``flat_nodes`` is *flat* (no children wired yet) — :mod:`di.smart.tree`
    handles nesting and end-page closing uniformly for every source.  Returns
    an empty list when the PDF has no usable outline.
    """
    if fitz is None:
        raise RuntimeError("PyMuPDF (fitz) is required for outline extraction")

    with fitz.open(pdf_path) as doc:
        page_count = doc.page_count
        toc = doc.get_toc(simple=False)

    if not toc:
        return ([], page_count)

    raw = _normalize_raw(toc)
    nodes: list[StructNode] = []
    for raw_level, title, page in raw:
        # raw_level is 1-based outline depth; classify() takes 0-based fallback.
        canonical, numbering, kind = classify(title, fallback_level=raw_level - 1)
        nodes.append(
            StructNode(
                title=title,
                level=canonical,
                start_page=max(1, min(page, page_count)),
                numbering=numbering,
                kind=kind,
                confidence=0.95,
                source="outline",
            )
        )
    return (nodes, page_count)


def _normalize_raw(toc: list) -> list[tuple[int, str, int]]:
    """Clean titles and resolve page numbers from ``get_toc(simple=False)``."""
    out: list[tuple[int, str, int]] = []
    for entry in toc:
        # simple=False yields [level, title, page, dest_dict]
        level = int(entry[0]) if entry else 1
        title = _clean_title(entry[1] if len(entry) > 1 else "")
        page = _resolve_page(entry)
        if not title or page < 1:
            continue
        out.append((max(1, level), title, page))
    return out


def _clean_title(title: str) -> str:
    # Strip NUL bytes (Postgres-hostile) and collapse internal whitespace.
    return re.sub(r"\s+", " ", (title or "").replace(chr(0), "")).strip()


def _resolve_page(entry: list) -> int:
    """Pull a 1-indexed physical page from a TOC entry.

    Prefer the explicit page field; fall back to the destination dict's ``page``
    (0-indexed there) when the field is missing or ``-1``.
    """
    page = int(entry[2]) if len(entry) > 2 and entry[2] else -1
    if page >= 1:
        return page
    if len(entry) > 3 and isinstance(entry[3], dict):
        dest_page = entry[3].get("page")
        if isinstance(dest_page, int) and dest_page >= 0:
            return dest_page + 1
    return -1


def outline_quality(nodes: list[StructNode]) -> tuple[float, list[str]]:
    """Heuristic 0–1 score for how trustworthy an outline is, plus notes.

    A strong outline has many entries spanning multiple canonical levels and a
    healthy share of recognisable chapters/sections.  A weak one (e.g. only a
    handful of flat bookmarks) should defer to Docling.
    """
    notes: list[str] = []
    if not nodes:
        return (0.0, ["no embedded outline"])

    content = [n for n in nodes if n.kind not in ("frontmatter", "backmatter")]
    levels = {n.level for n in content}
    n_chapters = sum(1 for n in content if n.level == 1)

    score = 0.0
    if len(content) >= 8:
        score += 0.4
    elif len(content) >= 3:
        score += 0.2
    if len(levels) >= 2:
        score += 0.3
    if n_chapters >= 2:
        score += 0.3

    notes.append(f"{len(nodes)} outline entries, {len(content)} content, "
                 f"{n_chapters} chapters, levels={sorted(levels)}")
    return (min(1.0, score), notes)
