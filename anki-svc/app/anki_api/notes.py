"""Note creation + notetype listing."""
from __future__ import annotations

from typing import Annotated

from anki.collection import Collection
from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import get_current_user_id
from app.collection.session import manager
from app.schemas import AddNoteRequest, AddNoteResponse

router = APIRouter(tags=["notes"])

UserId = Annotated[str, Depends(get_current_user_id)]


@router.get("/models")
async def list_models(user_id: UserId) -> list[dict]:
    def _models(col: Collection) -> list[dict]:
        return [
            {"id": m.id, "name": m.name} for m in col.models.all_names_and_ids()
        ]

    return await manager.run(user_id, _models)


@router.post("/notes/add", response_model=AddNoteResponse)
async def add_note(req: AddNoteRequest, user_id: UserId) -> AddNoteResponse:
    def _add(col: Collection) -> AddNoteResponse:
        notetype = col.models.by_name(req.model)
        if notetype is None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, f"unknown notetype: {req.model}"
            )
        note = col.new_note(notetype)
        for field_name, value in req.fields.items():
            if field_name in note:
                note[field_name] = value
        did = col.decks.id(req.deck)  # creates deck if missing
        col.add_note(note, did)
        return AddNoteResponse(note_id=note.id, card_ids=list(note.card_ids()))

    return await manager.run(user_id, _add)
