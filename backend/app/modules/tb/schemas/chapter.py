from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List, Dict, Any


# ──────────────────────────────────────────
# TOC Detection
# ──────────────────────────────────────────

class TOCEntry(BaseModel):
    title: str
    page_number: int
    level: int = 0
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    source: str = ""


class TOCDetectionResult(BaseModel):
    book_id: int
    toc_pages: List[int]
    entries: List[TOCEntry]
    page_offset: int = 0
    detection_method: str
    overall_confidence: float = Field(ge=0.0, le=1.0)
    level_stats: Dict[str, int] = {}


# ──────────────────────────────────────────
# Chapter CRUD
# ──────────────────────────────────────────

class ChapterBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=512)
    start_page: int = Field(..., ge=1)
    end_page: int = Field(..., ge=1)
    level: int = Field(default=0, ge=0, le=3)


class ChapterCreate(ChapterBase):
    book_id: int
    parent_id: Optional[int] = None
    toc_page_number: Optional[int] = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source: str = "manual"


class ChapterUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=512)
    start_page: Optional[int] = Field(None, ge=1)
    end_page: Optional[int] = Field(None, ge=1)
    level: Optional[int] = Field(None, ge=0, le=3)
    parent_id: Optional[int] = None
    status: Optional[str] = None
    excluded: Optional[bool] = None
    exclusion_reason: Optional[str] = Field(None, max_length=100)
    slug: Optional[str] = Field(None, max_length=255)
    markdown_path: Optional[str] = Field(None, max_length=512)
    topic_tree_json: Optional[dict] = None
    notes: Optional[str] = None
    processing_status: Optional[str] = Field(None, max_length=30)
    processing_error: Optional[str] = None


class ChapterResponse(ChapterBase):
    id: int
    book_id: int
    parent_id: Optional[int] = None
    toc_page_number: Optional[int] = None
    order: int
    confidence: float
    source: str = "detected"
    status: str
    split_file_path: Optional[str] = None
    markdown_path: Optional[str] = None
    page_count: Optional[int] = None
    global_index: Optional[int] = None
    local_index: Optional[str] = None
    verification_status: Optional[str] = None
    excluded: bool = False
    exclusion_reason: Optional[str] = None
    slug: Optional[str] = None
    topic_tree_json: Optional[dict] = None
    notes: Optional[str] = None
    card_count: int = 0
    processing_status: str = "pending"
    processing_error: Optional[str] = None
    level_label: str = "chapter"
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}

    def model_post_init(self, __context: Any) -> None:
        labels = {0: "chapter", 1: "section", 2: "subsection", 3: "topic"}
        object.__setattr__(self, "level_label", labels.get(self.level, "topic"))
        if self.page_count is None:
            object.__setattr__(self, "page_count", self.end_page - self.start_page + 1)


# ──────────────────────────────────────────
# Tree node (recursive)
# ──────────────────────────────────────────

class ChapterTreeNode(BaseModel):
    id: int
    book_id: int
    parent_id: Optional[int] = None
    title: str
    start_page: int
    end_page: int
    toc_page_number: Optional[int] = None
    level: int
    level_label: str = "chapter"
    order: int
    confidence: float
    source: str = "detected"
    status: str
    split_file_path: Optional[str] = None
    markdown_path: Optional[str] = None
    page_count: int = 0
    global_index: Optional[int] = None
    local_index: Optional[str] = None
    verification_status: Optional[str] = None
    excluded: bool = False
    exclusion_reason: Optional[str] = None
    slug: Optional[str] = None
    topic_tree_json: Optional[dict] = None
    notes: Optional[str] = None
    card_count: int = 0
    processing_status: str = "pending"
    processing_error: Optional[str] = None
    children: List["ChapterTreeNode"] = []
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


# ──────────────────────────────────────────
# Requests / Responses
# ──────────────────────────────────────────

class ChapterDetectRequest(BaseModel):
    book_id: int
    force_redetect: bool = False
    mode: str = Field(default="legacy", pattern=r"^(auto|markdown|legacy|legacy_index)$")
    markdown_text: Optional[str] = Field(None, max_length=50000)
    index_pdf_book_id: Optional[int] = None  # Book ID of uploaded helper PDF


class ChapterSplitRequest(BaseModel):
    book_id: int
    chapter_ids: Optional[List[int]] = None
    split_level: int = Field(default=0, ge=0, le=3)


class SubchapterSplitRequest(BaseModel):
    parent_chapter_id: int


class ChapterSplitResponse(BaseModel):
    book_id: int
    book_title: str
    chapters_split: int
    total_chapters: int
    output_directory: str


class ChapterPromoteDemoteRequest(BaseModel):
    chapter_id: int


class ChapterMergeRequest(BaseModel):
    chapter_ids: List[int] = Field(..., min_length=2)


class ChapterReorderRequest(BaseModel):
    book_id: int
    ordered_ids: List[int]


class DetectionStatus(BaseModel):
    book_id: int
    book_title: str
    total_pages: int
    toc_detected: bool
    toc_pages: List[int]
    chapters_detected: int
    page_offset: int
    detection_method: str
    overall_confidence: float
    level_stats: Dict[str, int] = {}
    chapters: List[ChapterResponse]


class DIEngineComparisonRequest(BaseModel):
    """Request payload for Docling vs MinerU diagnostics."""

    book_id: int


class DIEngineComparisonResponse(BaseModel):
    """Backend-normalized response from DI /compare-engines."""

    book_id: int
    file_name: str
    document: Dict[str, Any]
    engines: List[Dict[str, Any]]
    headings_by_engine: Dict[str, List[Dict[str, Any]]] = {}
    figures_by_engine: Dict[str, List[Dict[str, Any]]] = {}
    agreement: Dict[str, float] = {}


class ChapterStats(BaseModel):
    total: int
    by_level: Dict[str, int] = {}
    split_count: int = 0
    excluded_count: int = 0
    avg_confidence: float = 0.0
    avg_pages_per_chapter: float = 0.0
    max_depth: int = 0


class ChapterVerifyRequest(BaseModel):
    book_id: int
    chapter_ids: Optional[List[int]] = None  # None = verify all split chapters


class ChapterVerifyResult(BaseModel):
    chapter_id: int
    title: str
    status: str  # verified | mismatch | error
    expected_pages: int
    actual_pages: Optional[int] = None
    first_page_match: Optional[float] = None  # fuzzy match confidence
    detail: str = ""


class ChapterVerifyResponse(BaseModel):
    book_id: int
    verified: int
    mismatched: int
    errors: int
    results: List[ChapterVerifyResult]


class ChapterMergeBackRequest(BaseModel):
    """Re-merge split chapters back into a combined PDF."""
    chapter_ids: List[int] = Field(..., min_length=2)
    output_name: Optional[str] = None


class ChapterBatchExcludeRequest(BaseModel):
    """Batch exclude/include chapters."""
    chapter_ids: List[int] = Field(..., min_length=1)
    excluded: bool = True
    exclusion_reason: Optional[str] = Field(None, max_length=100)


class ChapterBatchExcludeResponse(BaseModel):
    updated: int
    excluded: bool


class ChapterIncludeOnlyRequest(BaseModel):
    """Keep only the selected chapter subtrees included for a book."""
    book_id: int
    chapter_ids: List[int] = Field(default_factory=list)


class ChapterIncludeOnlyResponse(BaseModel):
    included: int
    excluded: int


class ChapterMergeBackResponse(BaseModel):
    book_id: int
    merged_count: int
    output_path: str
    total_pages: int


class HierarchyExportNode(BaseModel):
    """Node in the exported hierarchy JSON."""
    title: str
    level: int
    level_label: str
    global_index: Optional[int] = None
    local_index: Optional[str] = None
    start_page: int
    end_page: int
    page_count: int
    confidence: float
    status: str
    split_file: Optional[str] = None
    children: List["HierarchyExportNode"] = []
