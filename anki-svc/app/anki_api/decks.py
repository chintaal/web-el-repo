"""Deck listing/creation + collection open."""
from __future__ import annotations

from typing import Annotated

from anki.collection import Collection
from fastapi import APIRouter, Depends

from app.auth import get_current_user_id
from app.collection.session import manager
from app.schemas import (
    CountsResponse,
    CreateDeckRequest,
    DeckInfo,
    OpenResponse,
)

router = APIRouter(tags=["decks"])

UserId = Annotated[str, Depends(get_current_user_id)]


@router.post("/collection/open", response_model=OpenResponse)
async def open_collection(user_id: UserId) -> OpenResponse:
    def _open(col: Collection) -> OpenResponse:
        new, lrn, rev = col.sched.counts()
        return OpenResponse(
            user_id=user_id,
            counts=CountsResponse(new=new, learning=lrn, review=rev),
            deck_count=len(col.decks.all_names_and_ids()),
        )

    return await manager.run(user_id, _open)


@router.get("/decks", response_model=list[DeckInfo])
async def list_decks(user_id: UserId) -> list[DeckInfo]:
    def _decks(col: Collection) -> list[DeckInfo]:
        return [
            DeckInfo(id=d.id, name=d.name) for d in col.decks.all_names_and_ids()
        ]

    return await manager.run(user_id, _decks)


@router.post("/decks", response_model=DeckInfo)
async def create_deck(req: CreateDeckRequest, user_id: UserId) -> DeckInfo:
    def _create(col: Collection) -> DeckInfo:
        did = col.decks.id(req.name)  # creates if missing
        return DeckInfo(id=did, name=req.name)

    return await manager.run(user_id, _create)
