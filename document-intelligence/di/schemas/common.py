"""Common geometric and confidence primitives shared across all schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Bbox(BaseModel):
    """Axis-aligned bounding box.

    Coordinates are normalized to the page (0.0 – 1.0) so they don't depend on
    rendering DPI. Origin is the top-left corner.
    """

    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    w: float = Field(..., ge=0.0, le=1.0)
    h: float = Field(..., ge=0.0, le=1.0)

    @classmethod
    def from_pixels(cls, x: float, y: float, w: float, h: float, page_w: float, page_h: float) -> "Bbox":
        if page_w <= 0 or page_h <= 0:
            return cls(x=0.0, y=0.0, w=0.0, h=0.0)
        return cls(
            x=max(0.0, min(1.0, x / page_w)),
            y=max(0.0, min(1.0, y / page_h)),
            w=max(0.0, min(1.0, w / page_w)),
            h=max(0.0, min(1.0, h / page_h)),
        )

    def overlap_ratio(self, other: "Bbox") -> float:
        """IoU between two normalized boxes."""
        ix1 = max(self.x, other.x)
        iy1 = max(self.y, other.y)
        ix2 = min(self.x + self.w, other.x + other.w)
        iy2 = min(self.y + self.h, other.y + other.h)
        if ix2 <= ix1 or iy2 <= iy1:
            return 0.0
        inter = (ix2 - ix1) * (iy2 - iy1)
        union = self.w * self.h + other.w * other.h - inter
        return inter / union if union > 0 else 0.0


class Span(BaseModel):
    """Where on the document a piece of intelligence came from."""

    page: int = Field(..., ge=1, description="1-indexed page number")
    bbox: Bbox


class ConfidenceReport(BaseModel):
    """Per-extraction-class confidence aggregated across the document."""

    overall: float = Field(0.0, ge=0.0, le=1.0)
    headings: float = Field(0.0, ge=0.0, le=1.0)
    figures: float = Field(0.0, ge=0.0, le=1.0)
    topic_tree: float = Field(0.0, ge=0.0, le=1.0)
    chapter_cuts: float = Field(0.0, ge=0.0, le=1.0)
