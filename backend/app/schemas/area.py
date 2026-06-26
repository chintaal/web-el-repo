from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List


class AreaBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    icon: Optional[str] = Field(None, max_length=50)
    color: Optional[str] = Field(None, max_length=7)


class AreaCreate(AreaBase):
    pass


class AreaUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    icon: Optional[str] = Field(None, max_length=50)
    color: Optional[str] = Field(None, max_length=7)
    sort_order: Optional[int] = None


class AreaResponse(AreaBase):
    id: int
    sort_order: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class TopicBrief(BaseModel):
    id: int
    name: str
    icon: Optional[str] = None
    color: Optional[str] = None
    sort_order: int
    book_count: int = 0

    model_config = {"from_attributes": True}


class AreaDetailResponse(AreaResponse):
    topics: List[TopicBrief] = []

    model_config = {"from_attributes": True}


class AreaReorderRequest(BaseModel):
    ordered_ids: List[int]
