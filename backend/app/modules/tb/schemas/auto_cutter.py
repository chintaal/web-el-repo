from pydantic import BaseModel, Field
from typing import List, Optional


class HeadingAnchorSchema(BaseModel):
    chapter_id: Optional[int] = None
    page_number: int = Field(..., ge=1)
    y_position: float = Field(default=0.0, ge=0.0, le=1.0)
    title: str = Field(..., min_length=1, max_length=512)
    level: int = Field(default=0, ge=0, le=3)
    heading_path: str = ""
    confidence: Optional[float] = None
    font_score: Optional[float] = None
    spacing_score: Optional[float] = None
    numbering_score: Optional[float] = None
    book_consistency_score: Optional[float] = None
    detection_source: str = ""


class AutoCutRequest(BaseModel):
    book_id: int
    anchors: List[HeadingAnchorSchema] = Field(default_factory=list, min_length=0)
    protect_figures: bool = True
    protect_tables: bool = True
    use_learned_model: bool = False
    use_question_detection: bool = False
    use_auto_segment: bool = False
    use_hybrid_extraction: bool = False
    use_two_stage_cuts: bool = False
    # When True, run the unified ReliablePipeline (P0–P5 invariants).
    # Defaults to True so new callers get the safe path automatically;
    # legacy callers can set it to False to keep the old behaviour.
    use_reliable_pipeline: bool = True


class SeedExample(BaseModel):
    """User-drawn region on the PDF for calibration (page-relative, normalized 0-1)."""
    page_number: int = Field(..., ge=1)
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    width: float = Field(..., gt=0.0, le=1.0)
    height: float = Field(..., gt=0.0, le=1.0)
    label: str = Field(default="heading", pattern="^(heading|content|exclude)$")


class LearnRequest(BaseModel):
    """Train from user-drawn regions on the PDF (Ankify-style selection)."""
    book_id: int
    examples: List[SeedExample] = Field(..., min_length=2)


class LearnFromAnchorsRequest(BaseModel):
    book_id: int
    anchors: List[HeadingAnchorSchema] = Field(..., min_length=2)


class LearnResponse(BaseModel):
    success: bool
    examples_used: int
    headings_detected: int = 0


class ProposedCutResponse(BaseModel):
    temp_id: str
    page_number: int
    x: float
    y: float
    width: float
    height: float
    absolute_y: float
    absolute_height: float
    section_type: str          # front, back, exclude
    section_order: int
    content_type: str
    suitability_score: float
    suitability_label: str
    heading_path: str
    card_index: int = -1       # groups front+back(s) into one card
    keywords: List[str] = []
    text_preview: str = ""
    semantic_type: str = ""            # from semantic classifier
    semantic_confidence: float = 0.0
    mixed_content: bool = False
    front_text: str = ""               # generated card front (question)
    back_text: str = ""                # generated card back (answer)
    heading_confidence: Optional[float] = None
    heading_font_score: Optional[float] = None
    heading_spacing_score: Optional[float] = None
    heading_numbering_score: Optional[float] = None
    heading_book_consistency_score: Optional[float] = None
    heading_detection_source: str = ""
    # When region spans pages: end_page/end_y describe the end of the span.
    end_page: Optional[int] = None
    end_y: Optional[float] = None


class AutoCutGenerateResponse(BaseModel):
    book_id: int
    total_proposed: int
    card_count: int            # number of front/back pairs
    front_count: int
    back_count: int
    excluded_count: int
    recommended_count: int
    too_large_count: int
    cuts: List[ProposedCutResponse]


class AcceptCutItem(BaseModel):
    """A single proposed cut the user has accepted (possibly edited)."""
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


class AcceptCutsRequest(BaseModel):
    book_id: int
    cuts: List[AcceptCutItem] = Field(..., min_length=1)


class AcceptCutsResponse(BaseModel):
    book_id: int
    cuts_created: int
    cut_ids: List[int]
