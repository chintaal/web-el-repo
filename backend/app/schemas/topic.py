from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List


class TopicBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    icon: Optional[str] = Field(None, max_length=50)
    color: Optional[str] = Field(None, max_length=7)


class TopicCreate(TopicBase):
    area_id: int


class TopicUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    icon: Optional[str] = Field(None, max_length=50)
    color: Optional[str] = Field(None, max_length=7)
    sort_order: Optional[int] = None


class TopicMoveRequest(BaseModel):
    area_id: int


class TopicResponse(TopicBase):
    id: int
    area_id: int
    sort_order: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class BookBrief(BaseModel):
    id: int
    title: str
    author: Optional[str] = None
    total_pages: int
    file_size: int

    model_config = {"from_attributes": True}


class TopicDetailResponse(TopicResponse):
    books: List[BookBrief] = []

    model_config = {"from_attributes": True}


class TopicReorderRequest(BaseModel):
    area_id: int
    ordered_ids: List[int]
