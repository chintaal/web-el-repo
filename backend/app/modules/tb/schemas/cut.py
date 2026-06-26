from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Any, List


class CutBase(BaseModel):
    page_number: int = Field(..., ge=1)
    x: float = Field(..., ge=0)
    y: float = Field(..., ge=0)
    width: float = Field(..., gt=0)
    height: float = Field(..., gt=0)
    absolute_y: Optional[float] = None
    absolute_height: Optional[float] = None
    section_type: str = Field(default="front", pattern="^(front|back|exclude)$")
    section_order: int = Field(default=0, ge=0)
    card_type: str = Field(default="basic", max_length=50)
    front_text: Optional[str] = Field(None, max_length=512)
    back_text: Optional[str] = Field(None, max_length=512)
    tags: Optional[str] = Field(None, max_length=255)
    label: Optional[str] = Field(None, max_length=255)
    origin_module: Optional[str] = Field(None, max_length=50)
    extra_metadata: Optional[dict[str, Any]] = None


class CutCreate(CutBase):
    book_id: int


class CutUpdate(BaseModel):
    page_number: Optional[int] = Field(None, ge=1)
    x: Optional[float] = Field(None, ge=0)
    y: Optional[float] = Field(None, ge=0)
    width: Optional[float] = Field(None, gt=0)
    height: Optional[float] = Field(None, gt=0)
    absolute_y: Optional[float] = None
    absolute_height: Optional[float] = None
    section_type: Optional[str] = Field(None, pattern="^(front|back|exclude)$")
    section_order: Optional[int] = Field(None, ge=0)
    card_type: Optional[str] = Field(None, max_length=50)
    front_text: Optional[str] = Field(None, max_length=512)
    back_text: Optional[str] = Field(None, max_length=512)
    tags: Optional[str] = Field(None, max_length=255)
    label: Optional[str] = Field(None, max_length=255)
    origin_module: Optional[str] = Field(None, max_length=50)
    extra_metadata: Optional[dict[str, Any]] = None
    version: Optional[int] = None


class CutBatchUpdateItem(BaseModel):
    """Single item in a batch update request."""
    id: int
    updates: CutUpdate
    expected_version: Optional[int] = None


class CutBatchUpdateRequest(BaseModel):
    """Batch update multiple cuts in one transaction."""
    items: List[CutBatchUpdateItem] = Field(..., min_length=1)


class CutResponse(CutBase):
    id: int
    book_id: int
    version: int = 1
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
