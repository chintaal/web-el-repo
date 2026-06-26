"""Document- and engine-level metadata."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class EngineInfo(BaseModel):
    """Static description of one parser/engine the service is aware of."""

    name: str
    version: Optional[str] = None
    available: bool
    role: str = Field(..., description="parser | ocr | geometry")
    error: Optional[str] = None


class DocumentMeta(BaseModel):
    """Identifies the analyzed document and reports how it was processed."""

    document_id: str
    file_name: str
    content_hash: str
    page_count: int
    has_text_layer: bool
    avg_chars_per_page: float
    is_likely_scanned: bool
    parsers_used: list[str] = Field(default_factory=list)
    ocr_used: bool = False
    elapsed_ms: float = 0.0
