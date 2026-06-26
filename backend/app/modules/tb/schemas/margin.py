from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class MarginBase(BaseModel):
    top: float = Field(default=0.0, ge=0.0, le=1.0, description="Top margin as percentage (0-1)")
    bottom: float = Field(default=0.0, ge=0.0, le=1.0, description="Bottom margin as percentage (0-1)")
    left: float = Field(default=0.0, ge=0.0, le=1.0, description="Left margin as percentage (0-1)")
    right: float = Field(default=0.0, ge=0.0, le=1.0, description="Right margin as percentage (0-1)")
    apply_to_all_pages: bool = Field(default=True, description="Apply to all pages or specific page")
    page_number: Optional[int] = Field(None, ge=1, description="Specific page number (null = all pages)")
    name: Optional[str] = Field(None, max_length=100, description="Optional name for this margin config")


class MarginCreate(MarginBase):
    book_id: Optional[int] = Field(None, description="Book ID (null = global default)")


class MarginUpdate(BaseModel):
    top: Optional[float] = Field(None, ge=0.0, le=1.0)
    bottom: Optional[float] = Field(None, ge=0.0, le=1.0)
    left: Optional[float] = Field(None, ge=0.0, le=1.0)
    right: Optional[float] = Field(None, ge=0.0, le=1.0)
    apply_to_all_pages: Optional[bool] = None
    page_number: Optional[int] = Field(None, ge=1)
    name: Optional[str] = Field(None, max_length=100)


class MarginResponse(MarginBase):
    id: int
    book_id: Optional[int]
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
