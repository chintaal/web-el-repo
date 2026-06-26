"""Small text-normalization helpers."""

from __future__ import annotations

import re

_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Collapse internal whitespace, trim, and lowercase for fuzzy compare."""
    return _WS.sub(" ", text or "").strip().lower()


def normalize_title(text: str) -> str:
    """Same as :func:`normalize` but preserves case for display."""
    return _WS.sub(" ", text or "").strip()
