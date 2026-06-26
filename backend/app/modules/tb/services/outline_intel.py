"""Canonical level + role classification for embedded-outline entries.

Self-contained (no document-intelligence import — the backend runs in a
container without that package).  Ports the numbering-driven leveling proven in
``di.smart`` so the embedded PDF outline yields a correctly-nested tree instead
of the gap-compressed approximation the old regex/indentation heuristic gave.

Backend level convention (matches the Chapter model):
    0 = Chapter / Part   (PDF split boundary)
    1 = Section
    2 = Subsection
    3 = Topic (deeper decimals collapse here)

A heading's level is derived from its *numbering* first ("4.1.2" → depth 3),
not from how deeply the PDF happened to bookmark it — so a book whose outline
starts at "PART" and one that starts at "Chapter" both put chapters at level 0.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Front-matter / back-matter titles — tagged so callers can exclude them from
# card generation; never treated as numbered chapters.
ROLE_CONTENT = "content"
ROLE_FRONT = "frontmatter"
ROLE_BACK = "backmatter"

_PART = re.compile(
    r"^\s*(part|unit|module|book|volume)\s+"
    r"([ivxlcdm]+|\d+|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|thirteen|fourteen|fifteen)\b",
    re.IGNORECASE,
)
_CHAPTER = re.compile(r"^\s*(chapter|chap\.?|ch\.?|lecture|lesson)\s+\d+\b", re.IGNORECASE)
_APPENDIX = re.compile(r"^\s*appendix\b", re.IGNORECASE)
_DECIMAL = re.compile(r"^\s*(\d+(?:\.\d+){0,7})\b")

_FRONT = re.compile(
    r"^\s*(cover|title\s*page|copyright|dedication|foreword|preface|"
    r"acknowledge?ments?|about\s+the\s+authors?|table\s+of\s+contents|contents|"
    r"list\s+of\s+(figures|tables)|frontispiece|half[\s-]?title|"
    r"how\s+to\s+use\s+this\s+book|to\s+the\s+(student|instructor|reader))\b",
    re.IGNORECASE,
)
_BACK = re.compile(
    r"^\s*(index|bibliography|glossary|references|further\s+reading|"
    r"answers?\s+to|solutions?\s+to|credits|colophon|about\s+the\s+author)\b",
    re.IGNORECASE,
)


@dataclass
class OutlineClass:
    level: int          # backend convention: 0=chapter/part, 1=section, …
    role: str           # ROLE_CONTENT | ROLE_FRONT | ROLE_BACK
    numbering: str | None


def classify_outline_entry(title: str, *, fallback_level: int = 0) -> OutlineClass:
    """Classify one outline title into backend (level, role, numbering).

    ``fallback_level`` is the outline's own 0-based relative depth, used only
    when the title carries no numbering or structural keyword.
    """
    t = (title or "").strip()
    if not t:
        return OutlineClass(max(0, fallback_level), ROLE_CONTENT, None)

    # Front/back matter: keep the source's depth (these are structural leaves —
    # a per-chapter "Bibliography" must not be promoted to level 0 and adopt the
    # chapters after it), but tag the role for downstream exclusion.
    if _FRONT.match(t):
        return OutlineClass(max(0, fallback_level), ROLE_FRONT, None)
    if _BACK.match(t):
        return OutlineClass(max(0, fallback_level), ROLE_BACK, None)

    if _PART.match(t):
        return OutlineClass(0, ROLE_CONTENT, None)

    if _CHAPTER.match(t):
        num = re.search(r"\d+", t)
        return OutlineClass(0, ROLE_CONTENT, num.group(0) if num else None)

    if _APPENDIX.match(t):
        return OutlineClass(0, ROLE_BACK, None)

    m = _DECIMAL.match(t)
    if m:
        ref = m.group(1)
        depth = ref.count(".")          # "4"→0, "4.1"→1, "4.1.2"→2
        return OutlineClass(min(3, depth), ROLE_CONTENT, ref)

    # No textual signal — trust the outline's own relative depth, capped.
    return OutlineClass(min(3, max(0, fallback_level)), ROLE_CONTENT, None)
