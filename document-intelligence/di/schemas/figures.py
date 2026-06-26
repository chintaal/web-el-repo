"""Figure and Table wire schemas."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from di.schemas.common import Span


class Figure(BaseModel):
    """An image region with an associated caption (when discoverable)."""

    id: str
    label: Optional[str] = Field(
        None, description="Detected label like 'Figure 1.2' or 'Fig. 3'"
    )
    caption: Optional[str] = None
    image_span: Span
    caption_span: Optional[Span] = None
    caption_position: Optional[str] = Field(
        None, description="'above' | 'below' | 'inside' | 'side'"
    )
    confidence: float = Field(..., ge=0.0, le=1.0)
    sources: list[str] = Field(default_factory=list)


class Table(BaseModel):
    """A tabular region. Only the bounding span is detected in Phase 1 —
    full cell-level extraction is parser-dependent and may follow later.
    """

    id: str
    label: Optional[str] = None
    caption: Optional[str] = None
    span: Span
    rows: int = 0
    cols: int = 0
    confidence: float = Field(..., ge=0.0, le=1.0)
    sources: list[str] = Field(default_factory=list)
