from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class CardBase(BaseModel):
    card_name: str = Field(..., min_length=1, max_length=512)
    front: Optional[str] = None
    back: Optional[str] = None
    image_path: Optional[str] = Field(None, max_length=512)
    card_type: str = Field(default="basic", max_length=50)
    source_reference: Optional[str] = Field(None, max_length=512)
    topic_key: Optional[str] = Field(None, max_length=255)
    difficulty: Optional[float] = Field(None, ge=0.0, le=1.0)
    order: int = 0


class CardCreate(CardBase):
    book_id: int
    chapter_id: int


class CardUpdate(BaseModel):
    card_name: Optional[str] = Field(None, min_length=1, max_length=512)
    front: Optional[str] = None
    back: Optional[str] = None
    image_path: Optional[str] = Field(None, max_length=512)
    card_type: Optional[str] = Field(None, max_length=50)
    source_reference: Optional[str] = Field(None, max_length=512)
    topic_key: Optional[str] = Field(None, max_length=255)
    difficulty: Optional[float] = Field(None, ge=0.0, le=1.0)
    order: Optional[int] = None


class CardResponse(CardBase):
    id: int
    book_id: int
    chapter_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
