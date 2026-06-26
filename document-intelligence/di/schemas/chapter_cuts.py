"""Chapter-cut wire schema — page ranges suitable for downstream deck generation."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from di.schemas.common import Span


class ChapterCut(BaseModel):
    """Where a chapter starts and ends in the document.

    Chapter cuts are the primary input to deck/card generation, so they must
    be page-accurate and gap-free across the document.
    """

    id: str
    title: str
    numbering: Optional[str] = None
    start_page: int = Field(..., ge=1)
    end_page: int = Field(..., ge=1)
    span_start: Span
    span_end: Span
    children: list[str] = Field(
        default_factory=list, description="Topic tree node ids belonging to this chapter."
    )
    confidence: float = Field(..., ge=0.0, le=1.0)
    heading_id: Optional[str] = None
