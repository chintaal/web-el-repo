"""
Schemas for the CV Auto Cards Maker pipeline.
"""

from pydantic import BaseModel, Field
from typing import List, Optional


# ── Request schemas ──────────────────────────────

class CVExampleRegion(BaseModel):
    """A user-drawn region on a PDF page for positive/negative heading guidance."""
    page_number: int = Field(..., ge=1)
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    width: float = Field(..., gt=0.0, le=1.0)
    height: float = Field(..., gt=0.0, le=1.0)


class CVUploadExamplesRequest(BaseModel):
    """Upload positive/negative example regions for heading guidance."""
    book_id: int
    positive_regions: List[CVExampleRegion] = Field(default_factory=list)
    negative_regions: List[CVExampleRegion] = Field(default_factory=list)


class CVDetectRequest(BaseModel):
    """Request heading detection from the CV engine."""
    book_id: int
    start_page: int = Field(default=1, ge=1)
    end_page: Optional[int] = Field(default=None, ge=1)
    use_examples: bool = Field(
        default=False,
        description="Use previously uploaded positive/negative examples as guidance.",
    )


class CVGenerateRequest(BaseModel):
    """Request full card generation from the CV engine."""
    book_id: int
    start_page: int = Field(default=1, ge=1)
    end_page: Optional[int] = Field(default=None, ge=1)
    use_examples: bool = Field(default=False)
    protect_figures: bool = True
    protect_tables: bool = True
    min_confidence: Optional[float] = Field(
        default=None, ge=0.0, le=1.0,
        description="Override minimum heading confidence threshold.",
    )


class CVAcceptCutItem(BaseModel):
    """A single proposed card the user has accepted (possibly edited)."""
    temp_id: str
    page_number: int = Field(..., ge=1)
    x: float = Field(..., ge=0.0)
    y: float = Field(..., ge=0.0)
    width: float = Field(..., gt=0.0)
    height: float = Field(..., gt=0.0)
    absolute_y: Optional[float] = None
    absolute_height: Optional[float] = None
    section_type: str = Field(default="front", pattern="^(front|back|exclude)$")
    section_order: int = Field(default=0, ge=0)
    tags: Optional[str] = None
    heading_path: str = ""
    front_text: Optional[str] = None
    back_text: Optional[str] = None


class CVAcceptRequest(BaseModel):
    """Accept finalized cards for DB persistence."""
    book_id: int
    cuts: List[CVAcceptCutItem] = Field(..., min_length=1)


# ── Response schemas ─────────────────────────────

class CVVisualReasoningResponse(BaseModel):
    """Visual reasoning trace for a heading detection."""
    font_size_ratio: float = 0.0
    is_bold: bool = False
    whitespace_above: float = 0.0
    whitespace_below: float = 0.0
    block_isolation: float = 0.0
    horizontal_alignment: str = ""
    indentation_px: float = 0.0
    bbox_width_ratio: float = 0.0
    short_text: bool = False
    numbered_prefix: bool = False
    all_caps: bool = False
    color_differs: bool = False
    matched_positive_example: bool = False
    matched_negative_example: bool = False
    signals_summary: str = ""


class CVHeadingResponse(BaseModel):
    """A single detected heading with full reasoning."""
    page_number: int
    y_start: float
    y_end: float
    text: str
    level: int
    confidence: float
    font_size: float = 0.0
    is_bold: bool = False
    detection_source: str = "cv_engine"
    reasoning: CVVisualReasoningResponse


class CVDetectResponse(BaseModel):
    """Response for heading detection."""
    book_id: int
    total_headings: int
    headings: List[CVHeadingResponse]
    level_counts: dict = Field(default_factory=dict)


class CVCardResponse(BaseModel):
    """A proposed card (heading + content span)."""
    temp_id: str
    card_index: int

    # Heading (front)
    heading_page: int
    heading_y_start: float
    heading_y_end: float
    heading_text: str
    heading_level: int
    heading_confidence: float
    heading_detection_source: str = "cv_engine"
    reasoning: CVVisualReasoningResponse

    # Content span (back) — may cross pages
    content_start_page: int
    content_start_y: float
    content_end_page: int
    content_end_y: float
    content_preview: str = ""

    # For compatibility with the existing accept flow
    section_type: str = "front"
    section_order: int = 0
    suitability_score: float = 0.0
    suitability_label: str = "recommended"
    heading_path: str = ""


class CVGenerateResponse(BaseModel):
    """Response for full card generation."""
    book_id: int
    total_cards: int
    headings_detected: int
    cards: List[CVCardResponse]
    level_counts: dict = Field(default_factory=dict)


class CVUploadExamplesResponse(BaseModel):
    """Response after uploading positive/negative examples."""
    success: bool
    positive_profiles: int = 0
    negative_profiles: int = 0


class CVAcceptResponse(BaseModel):
    """Response after accepting cards."""
    book_id: int
    cuts_created: int
    cut_ids: List[int]
