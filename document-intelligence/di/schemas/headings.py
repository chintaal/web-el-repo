"""Heading wire schema."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from di.schemas.common import Span


class Heading(BaseModel):
    """A structural heading identified in the document.

    `level` is normalized: 0 = part/book, 1 = chapter, 2 = section, 3 = subsection, ...
    The original parser-native level is intentionally not exposed.
    """

    id: str
    level: int = Field(..., ge=0, le=8)
    title: str
    numbering: Optional[str] = Field(
        None, description="Detected numbering token, e.g. '1', '1.2', 'A.', '(i)'"
    )
    span: Span
    confidence: float = Field(..., ge=0.0, le=1.0)
    sources: list[str] = Field(
        default_factory=list,
        description="Which engines independently identified this heading.",
    )
