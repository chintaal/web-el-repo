"""
Reviewer endpoints
==================
The study loop, driven by Anki's v3 FSRS scheduler. This is the JSON-shaped
equivalent of what aqt/mediasrv.py serves to the desktop reviewer webview; the
ported ts/reviewer Svelte component will eventually call a proto bridge, but
these typed endpoints prove the loop end-to-end against the wrapper now.
"""
from __future__ import annotations

import time
from typing import Annotated

from anki import scheduler_pb2
from anki.collection import Collection
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import get_current_user_id
from app.collection.session import manager
from app.schemas import AnswerRequest, CountsResponse, NextCardResponse

router = APIRouter(tags=["review"])

UserId = Annotated[str, Depends(get_current_user_id)]

_RATING = {
    "again": scheduler_pb2.CardAnswer.AGAIN,
    "hard": scheduler_pb2.CardAnswer.HARD,
    "good": scheduler_pb2.CardAnswer.GOOD,
    "easy": scheduler_pb2.CardAnswer.EASY,
}
_BUTTONS = ["again", "hard", "good", "easy"]

# Strip Unicode bidi isolates that describe_next_states wraps labels in.
_ISOLATES = dict.fromkeys(map(ord, "⁦⁧⁨⁩"), None)


def _clean(label: str) -> str:
    return label.translate(_ISOLATES)


@router.get("/review/next", response_model=NextCardResponse)
async def next_card(
    user_id: UserId,
    deck_id: int | None = Query(
        default=None,
        description="Select this deck before fetching. Anki's v3 scheduler only "
        "queues the currently-selected deck (+children). The selection persists "
        "on the open collection, so /review/answer targets the same deck.",
    ),
) -> NextCardResponse:
    def _next(col: Collection) -> NextCardResponse:
        if deck_id is not None:
            col.decks.select(deck_id)
        queued = col.sched.get_queued_cards(fetch_limit=1)
        if not queued.cards:
            return NextCardResponse(done=True)
        qc = queued.cards[0]
        card = col.get_card(qc.card.id)
        labels = [_clean(s) for s in col.sched.describe_next_states(qc.states)]
        return NextCardResponse(
            card_id=card.id,
            deck_id=card.did,
            question_html=card.question(),
            answer_html=card.answer(),
            buttons=dict(zip(_BUTTONS, labels)),
            done=False,
        )

    return await manager.run(user_id, _next)


@router.post("/review/answer", response_model=CountsResponse)
async def answer_card(req: AnswerRequest, user_id: UserId) -> CountsResponse:
    def _answer(col: Collection) -> CountsResponse:
        queued = col.sched.get_queued_cards(fetch_limit=1)
        if not queued.cards:
            raise HTTPException(status.HTTP_409_CONFLICT, "no card is due")
        qc = queued.cards[0]
        if qc.card.id != req.card_id:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"stale card: top of queue is {qc.card.id}, not {req.card_id}",
            )
        card = col.get_card(req.card_id)
        if req.time_taken_ms is not None:
            card.timer_started = time.time() - req.time_taken_ms / 1000
        else:
            card.start_timer()
        answer = col.sched.build_answer(
            card=card, states=qc.states, rating=_RATING[req.rating]
        )
        col.sched.answer_card(answer)
        new, lrn, rev = col.sched.counts()
        return CountsResponse(new=new, learning=lrn, review=rev)

    return await manager.run(user_id, _answer)
