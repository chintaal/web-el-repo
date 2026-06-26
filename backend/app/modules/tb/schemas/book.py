from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class BookBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    author: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    type: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None


class BookCreate(BookBase):
    topic_id: Optional[int] = None


class BookUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    author: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    type: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None
    topic_id: Optional[int] = None


class BookMoveRequest(BaseModel):
    topic_id: Optional[int] = None


class BookResponse(BookBase):
    id: int
    topic_id: Optional[int] = None
    file_name: str
    cover_image_path: Optional[str] = None
    total_pages: int
    file_size: int
    chapter_count: int = 0
    card_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class BookDetailResponse(BookResponse):
    file_path: str
    cuts_count: int = 0

    model_config = {"from_attributes": True}
