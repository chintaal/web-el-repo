"""Heading-numbering parsers.

We support the most common textbook patterns:

  * Decimal:        ``1``, ``1.1``, ``1.1.2``     → depth = #dots + 1
  * Chapter prefix: ``Chapter 1``, ``Ch. 4``      → depth = 1
  * Part prefix:    ``Part I``, ``Part 2``        → depth = 0
  * Appendix:       ``Appendix A``, ``A.1``       → depth = 1 / 2
  * Roman:          ``I``, ``II``, ``IV``         → depth = 1
  * Letter:         ``A.``, ``B.``                → depth = 2 (assumed sub-section)
  * Lowercase enum: ``(i)``, ``a)``, ``i.``       → depth = 3
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

DECIMAL = re.compile(r"^(\d+(?:\.\d+){0,7})\b[\.\)]?\s*")
CHAPTER = re.compile(r"^(?:chapter|ch\.?|chap\.?)\s+(\d+)\b", re.IGNORECASE)
PART = re.compile(r"^part\s+([ivxlcdm\d]+)\b", re.IGNORECASE)
APPENDIX = re.compile(r"^appendix\s+([A-Z](?:\.\d+)?)\b", re.IGNORECASE)
ROMAN = re.compile(r"^([IVX]{1,5})[\.\)]\s+", re.IGNORECASE)
LETTER = re.compile(r"^([A-Z])[\.\)]\s+")
LOWER_ENUM = re.compile(r"^(\(?[a-z]\)|\([ivx]+\))\s+")


@dataclass
class Numbering:
    token: str
    depth: int  # 0=part, 1=chapter, 2=section, 3=subsection, ...
    canonical: str  # e.g. "1.2.3" — used for tree id


def parse(text: str) -> Optional[Numbering]:
    """Extract the leading numbering token from a heading title."""
    if not text:
        return None
    s = text.strip()

    if (m := PART.match(s)):
        return Numbering(token=m.group(0).strip(), depth=0, canonical=f"part-{m.group(1).lower()}")

    if (m := CHAPTER.match(s)):
        return Numbering(token=m.group(0).strip(), depth=1, canonical=m.group(1))

    if (m := APPENDIX.match(s)):
        ref = m.group(1)
        depth = 1 if "." not in ref else 1 + ref.count(".")
        return Numbering(token=m.group(0).strip(), depth=depth, canonical=f"app-{ref.lower()}")

    if (m := DECIMAL.match(s)):
        ref = m.group(1)
        return Numbering(token=ref, depth=ref.count(".") + 1, canonical=ref)

    if (m := ROMAN.match(s)):
        return Numbering(token=m.group(1).upper(), depth=1, canonical=m.group(1).lower())

    if (m := LETTER.match(s)):
        return Numbering(token=m.group(1), depth=2, canonical=f"sec-{m.group(1).lower()}")

    if (m := LOWER_ENUM.match(s)):
        return Numbering(token=m.group(1), depth=3, canonical=f"item-{m.group(1).lower()}")

    return None


def strip_numbering(text: str) -> str:
    """Return the heading text with its leading numbering token removed."""
    n = parse(text)
    if n is None:
        return text.strip()
    return text.strip()[len(n.token) :].lstrip(":.) \t-—–")
