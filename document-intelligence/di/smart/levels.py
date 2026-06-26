"""Canonical level + role classification for a heading title.

This is the normalization layer that makes the extractor robust across books
whose PDF outlines nest things differently.  In one textbook the outline's
top level is "PART", in another it's "Chapter"; relying on the raw outline
depth therefore mislabels chapters as parts (or vice-versa).  We instead derive
a *canonical* level from the heading text itself, falling back to the source's
relative depth only when the text carries no signal.

The single source of numbering truth is :mod:`di.utils.numbering`, extended
here with word-number Parts ("PART ONE") and a few front/back-matter cues that
numbering alone can't see.
"""

from __future__ import annotations

import re
from typing import Optional

from di.smart.model import (
    KIND_BACKMATTER,
    KIND_CHAPTER,
    KIND_FRONTMATTER,
    KIND_OTHER,
    KIND_PART,
    KIND_SECTION,
    KIND_SUBSECTION,
)
from di.utils.numbering import parse as parse_numbering

# "PART ONE", "PART TWO", "UNIT III", "MODULE 2", "Part I: …"
_PART = re.compile(
    r"^\s*(part|unit|module|book|volume)\s+"
    r"([ivxlcdm]+|\d+|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|thirteen|fourteen|fifteen)\b",
    re.IGNORECASE,
)
_CHAPTER = re.compile(r"^\s*(chapter|chap\.?|ch\.?|lecture|lesson)\s+\d+\b", re.IGNORECASE)
_APPENDIX = re.compile(r"^\s*appendix\b", re.IGNORECASE)

# Front-matter / back-matter titles that should never be treated as chapters.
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


def classify(title: str, *, fallback_level: Optional[int] = None) -> tuple[int, Optional[str], str]:
    """Return ``(canonical_level, numbering_token, kind)`` for a heading title.

    ``fallback_level`` (the source's own relative depth, 0-based) is used only
    when the title carries no numbering or structural keyword.
    """
    t = (title or "").strip()
    if not t:
        return (max(0, fallback_level or 0), None, KIND_OTHER)

    # Front/back matter: tag the role but *keep the source's own depth*.  These
    # are structural leaves — "Bibliographical Notes" sits inside a chapter,
    # "Index" sits at the top — so forcing them to level 0 would wrongly let
    # them parent the chapters that follow.
    fb = max(0, fallback_level if fallback_level is not None else 0)
    if _FRONT.match(t):
        return (fb, None, KIND_FRONTMATTER)
    if _BACK.match(t):
        return (fb, None, KIND_BACKMATTER)

    if _PART.match(t):
        return (0, None, KIND_PART)

    if _CHAPTER.match(t):
        num = parse_numbering(t)
        return (1, num.canonical if num else None, KIND_CHAPTER)

    if _APPENDIX.match(t):
        num = parse_numbering(t)
        depth = num.canonical.count(".") + 1 if (num and num.canonical) else 1
        return (1, num.canonical if num else None, KIND_BACKMATTER)

    # Pure decimal numbering drives depth precisely: "4"→1, "4.1"→2, "4.1.2"→3.
    num = parse_numbering(t)
    if num is not None and num.canonical and re.fullmatch(r"\d+(?:\.\d+)*", num.canonical):
        depth = num.canonical.count(".") + 1
        kind = {1: KIND_CHAPTER, 2: KIND_SECTION}.get(depth, KIND_SUBSECTION)
        return (depth, num.canonical, kind)

    # No textual signal — trust the source's relative nesting.
    lvl = max(0, fallback_level if fallback_level is not None else 2)
    kind = {0: KIND_PART, 1: KIND_CHAPTER, 2: KIND_SECTION}.get(lvl, KIND_SUBSECTION)
    return (lvl, num.canonical if num else None, kind)
