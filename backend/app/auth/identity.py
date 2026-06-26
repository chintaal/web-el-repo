"""
Identity Resolution
===================
Maps an Auth Actor (from a JWT) to a database Learner row.

This is the join between the auth layer (Supabase) and the application layer
(PostgreSQL). On first call for a new user the Learner row is created
automatically (upsert-on-first-request pattern), so no separate signup endpoint
is required.

Usage::

    from app.auth import require_auth, resolve_learner, Actor
    from app.modules.core.models.learner import Learner

    @router.get("/me")
    def get_me(
        actor: Annotated[Actor, Depends(require_auth)],
        db: Session = Depends(get_db),
    ) -> LearnerResponse:
        learner = resolve_learner(actor, db)
        return LearnerResponse.model_validate(learner)
"""
from __future__ import annotations

import logging
from contextvars import ContextVar

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.auth.actor import Actor

_log = logging.getLogger(__name__)
_current_learner: ContextVar[object | None] = ContextVar("current_learner", default=None)


def set_current_learner(learner) -> None:
    """Store the resolved learner for the current request context."""
    _current_learner.set(learner)


def get_current_learner():
    """Return the learner stored for the current request context, if any."""
    return _current_learner.get()


def resolve_learner(actor: Actor, db: Session):
    """Return the Learner row for *actor*, creating it on first call.

    The lookup is keyed by ``external_id`` (= Supabase ``sub``), which is
    indexed and unique. If no row exists yet it is created inside the
    current transaction.

    Returns:
        A ``Learner`` ORM instance (either pre-existing or just-created).
    """
    # Import inside function to avoid circular imports at module load time.
    from app.modules.core.models.learner import Learner
    from app.modules.core.models.learner_profile import LearnerProfile

    learner = (
        db.query(Learner)
        .filter(Learner.external_id == actor.supabase_auth_id)
        .first()
    )

    if learner is not None:
        # Update email if it has changed (user may have updated their Supabase email).
        if learner.email != actor.email and actor.email:
            learner.email = actor.email
            db.commit()
            db.refresh(learner)
        return learner

    # First login — create the Learner (and an empty LearnerProfile) atomically.
    _log.info("Creating new Learner for sub=%s email=%s", actor.supabase_auth_id, actor.email)
    learner = Learner(
        external_id=actor.supabase_auth_id,
        email=actor.email,
        display_name=None,
    )
    db.add(learner)
    db.flush()  # get the generated id without committing

    # Auto-create the empty profile row so GET /me/profile never 404s.
    db.add(LearnerProfile(learner_id=learner.id))
    try:
        db.commit()
        db.refresh(learner)
        return learner
    except IntegrityError:
        # Concurrent first-requests can race to create the same external_id.
        db.rollback()
        existing = (
            db.query(Learner)
            .filter(Learner.external_id == actor.supabase_auth_id)
            .first()
        )
        if existing is None:
            raise
        if existing.email != actor.email and actor.email:
            existing.email = actor.email
            db.commit()
            db.refresh(existing)
        return existing
