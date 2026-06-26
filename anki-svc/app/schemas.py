"""Request/response models for anki-svc."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Rating = Literal["again", "hard", "good", "easy"]


class VersionInfo(BaseModel):
    anki_version: str
    buildhash: str
    service: str = "anki-svc"


class DeckInfo(BaseModel):
    id: int
    name: str


class CreateDeckRequest(BaseModel):
    name: str


class AddNoteRequest(BaseModel):
    deck: str = "Default"
    model: str = "Basic"
    fields: dict[str, str]


class AddNoteResponse(BaseModel):
    note_id: int
    card_ids: list[int]


class CountsResponse(BaseModel):
    new: int
    learning: int
    review: int


class NextCardResponse(BaseModel):
    card_id: int | None = None
    deck_id: int | None = None
    question_html: str | None = None
    answer_html: str | None = None
    # FSRS next-interval label per button, e.g. {"again": "<1m", "good": "10m"}
    buttons: dict[str, str] = Field(default_factory=dict)
    done: bool = False


class AnswerRequest(BaseModel):
    card_id: int
    rating: Rating
    time_taken_ms: int | None = None


class OpenResponse(BaseModel):
    user_id: str
    counts: CountsResponse
    deck_count: int
