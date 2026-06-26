"""Build structure from Docling alone — for books with no embedded outline.

Without an outline spine we lean entirely on Docling's headings.  Two problems
must be solved:

  1. *Noise* — running page-headers ("14 Chapter 1 Introduction") and recurring
     callout boxes ("KEY POINTS", "EXERCISES", "OBJECTIVES") arrive as
     ``section_header`` items but are not structure.
  2. *Missing chapters* — Docling reliably finds numbered sections ("1.2",
     "2.3.1") but often renders the chapter opener as an unnumbered heading.
     We therefore *synthesize* a chapter node for each distinct leading integer
     in the section numbering, so "1.x" sections hang under a Chapter 1 node
     even when no clean "Chapter 1" heading was detected.

The result is a clean chapter → section → subsection tree built purely from the
numbering lattice, which is the part Docling gets right.
"""

from __future__ import annotations

import re

from di.smart.model import (
    KIND_BACKMATTER,
    KIND_CHAPTER,
    KIND_FRONTMATTER,
    StructNode,
)
from di.utils.text import normalize

# Recurring callout / pedagogy boxes — never structural.
_CALLOUTS = {
    "key points", "exercises", "objectives", "summary", "preamble",
    "references", "further reading", "chapter objectives", "review questions",
    "problems", "discussion questions", "case study", "key terms",
    "learning objectives", "glossary", "contents",
}

# Running page header: "<pagenum> Chapter N …" or "Chapter N …<pagenum>".
_RUNNING_HEADER = re.compile(
    r"^\s*\d{1,4}\s+(chapter|part|section|unit)\s+\d+\b", re.IGNORECASE
)
# A bare deep-decimal-free heading that is just a number (already mostly caught).
_BARE_NUM = re.compile(r"^\s*\d{1,4}\s*$")


def clean_headings(nodes: list[StructNode]) -> list[StructNode]:
    """Drop running headers, callout boxes, and bare-number noise."""
    out: list[StructNode] = []
    for n in nodes:
        t = n.title.strip()
        norm = normalize(t)
        if not norm:
            continue
        if _RUNNING_HEADER.match(t) or _BARE_NUM.match(t):
            continue
        if norm in _CALLOUTS:
            continue
        out.append(n)
    return out


def _leading_int(numbering: str | None) -> int | None:
    if not numbering:
        return None
    m = re.match(r"^(\d+)(?:\.\d+)*$", numbering)
    return int(m.group(1)) if m else None


def synthesize_chapters(nodes: list[StructNode]) -> list[StructNode]:
    """Ensure every section's chapter exists as a level-1 node.

    For each distinct leading integer *k* present in the numbered sections, make
    sure there is a chapter node numbered "k".  Prefer an existing detected
    chapter (a real "Chapter k …" heading) for its title and page; otherwise
    synthesize one starting at the first section of that chapter.
    """
    # Index existing chapter-ish nodes by their leading integer.
    existing_chapter: dict[int, StructNode] = {}
    for n in nodes:
        if n.level == 1 and n.kind == KIND_CHAPTER:
            k = _leading_int(n.numbering) or _chapter_int_from_title(n.title)
            if k is not None and k not in existing_chapter:
                existing_chapter[k] = n

    # First section page per chapter integer.
    first_page: dict[int, int] = {}
    for n in nodes:
        k = _leading_int(n.numbering)
        if k is not None and n.level >= 2:
            first_page[k] = min(first_page.get(k, n.start_page), n.start_page)

    synthesized: list[StructNode] = []
    for k, page in sorted(first_page.items()):
        if k in existing_chapter:
            continue
        synthesized.append(
            StructNode(
                title=f"Chapter {k}",
                level=1,
                start_page=page,
                numbering=str(k),
                kind=KIND_CHAPTER,
                confidence=0.55,
                source="docling-synth",
            )
        )
    return nodes + synthesized


def build_docling_only(nodes: list[StructNode], *, page_count: int) -> list[StructNode]:
    """Clean + synthesize + return a flat node list ready for :func:`build_tree`."""
    cleaned = clean_headings(nodes)
    # Keep only nodes that carry real structural signal: numbered headings, real
    # chapters, or front/back-matter markers.  Unnumbered mid-section headings
    # (sub-topics Docling over-promotes) are dropped to avoid a noisy tree.
    structural = [
        n for n in cleaned
        if n.numbering or n.kind in (KIND_CHAPTER, KIND_FRONTMATTER, KIND_BACKMATTER)
    ]
    return synthesize_chapters(structural)


def _chapter_int_from_title(title: str) -> int | None:
    m = re.match(r"^\s*chapter\s+(\d+)\b", title, re.IGNORECASE)
    return int(m.group(1)) if m else None


def recover_chapter_titles(roots: list[StructNode], pdf_path) -> int:
    """Fill synthesized "Chapter N" titles from the book's running headers.

    Running headers read like "44 Chapter 2 ■Software processes"; we pull the
    title that trails "Chapter N" off the chapter's opening pages.  Returns the
    number of titles recovered.  Best-effort — silently no-ops without PyMuPDF.
    """
    try:
        import fitz  # type: ignore
    except ImportError:
        return 0

    synth: list[StructNode] = []

    def collect(n: StructNode) -> None:
        if n.source == "docling-synth" and n.numbering and n.numbering.isdigit():
            synth.append(n)
        for c in n.children:
            collect(c)

    for r in roots:
        collect(r)
    if not synth:
        return 0

    recovered = 0
    with fitz.open(pdf_path) as doc:
        for node in synth:
            k = int(node.numbering)
            title = _scan_running_header(doc, k, node.start_page)
            if title:
                node.title = f"Chapter {k}: {title}"
                recovered += 1
    return recovered


def _scan_running_header(doc, chapter: int, start_page: int) -> str | None:
    # Accept any run of non-alphanumeric separators (bullet glyphs vary by book)
    # between "Chapter N" and the title text.
    pat = re.compile(
        rf"chapter\s+{chapter}\b[^A-Za-z0-9]*([A-Z][A-Za-z][A-Za-z&/\- ]{{2,45}})",
        re.IGNORECASE,
    )
    # Look at the opening few pages of the chapter (1-indexed → 0-indexed).
    for p in range(start_page - 1, min(start_page + 3, doc.page_count)):
        if p < 0:
            continue
        text = doc[p].get_text("text")
        m = pat.search(text)
        if not m:
            continue
        # The capture already stops at the newline / first digit, so the running
        # header's title is intact ("Software processes", "Introduction"); just
        # tidy stray separators and collapsed whitespace.
        title = re.sub(r"\s{2,}", " ", m.group(1)).strip(" .:-·•")
        if 3 <= len(title) <= 50:
            return title
    return None
