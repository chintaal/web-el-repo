from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List


class CutTemplateData(BaseModel):
    """Individual cut configuration in a template"""
    x: float = Field(..., ge=0.0, le=1.0, description="X position as percentage")
    y: float = Field(..., ge=0.0, le=1.0, description="Y position as percentage")
    width: float = Field(..., gt=0.0, le=1.0, description="Width as percentage")
    height: float = Field(..., gt=0.0, le=1.0, description="Height as percentage")
    section_type: str = Field(default="front", pattern="^(front|back|exclude)$")
    section_order: int = Field(default=0, ge=0)


class TemplateBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="Template name")
    description: Optional[str] = Field(None, description="Optional description")
    cuts: List[CutTemplateData] = Field(..., min_length=1, description="List of cut configurations")


class TemplateCreate(TemplateBase):
    pass


class TemplateUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    cuts: Optional[List[CutTemplateData]] = Field(None, min_length=1)


class TemplateResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    cuts: List[CutTemplateData]
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class TemplateApplyRequest(BaseModel):
    """Request to apply a template to page(s)"""
    book_id: int = Field(..., description="Book ID to apply template to")
    page_numbers: List[int] = Field(..., min_length=1, description="Page numbers to apply template to")
    replace_existing: bool = Field(default=False, description="Replace existing cuts on these pages")
