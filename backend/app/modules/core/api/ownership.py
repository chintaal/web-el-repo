"""Request-scoped ownership helpers for learner-scoped routes."""

from __future__ import annotations

from typing import Optional, Type, TypeVar

from fastapi import HTTPException, status
from sqlalchemy.orm import Query, Session

from app.auth.identity import get_current_learner

T = TypeVar("T")


def auth_disabled() -> bool:
    from app.config import settings

    return settings.auth_disabled


def current_learner_or_401(db: Session | None = None):
    learner = db.info.get("current_learner") if db is not None else None
    if learner is None:
        learner = get_current_learner()
    if learner is None:
        if auth_disabled():
            from app.auth.dependencies import default_actor
            from app.auth.identity import resolve_learner, set_current_learner

            if db is None:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Database session required.",
                )
            learner = resolve_learner(default_actor(), db)
            set_current_learner(learner)
            db.info["current_learner"] = learner
            return learner
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return learner


def current_learner_id(db: Session | None = None) -> int:
    return current_learner_or_401(db).id


def optional_learner_id(db: Session) -> Optional[int]:
    """Return learner id for read scoping, or None when auth is disabled."""
    if auth_disabled():
        return None
    return current_learner_or_401(db).id


def apply_learner_filter(query: Query, model: Type[T], db: Session) -> Query:
    """Restrict a query to the current learner unless auth is disabled."""
    learner_id = optional_learner_id(db)
    if learner_id is None:
        return query
    return query.filter(model.learner_id == learner_id)


def topic_visible(topic, db: Session) -> bool:
    learner_id = optional_learner_id(db)
    if learner_id is None:
        return True
    return topic.learner_id == learner_id
