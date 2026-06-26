"""
Collection storage
==================
Resolves where a user's `.anki2` collection lives and (in production) syncs it
to object storage around each session.

Phase 1 ships LOCAL-ONLY. The GCS path is the documented extension point that
mirrors backend/app/services/storage.py `ensure_local()` semantics for Cloud
Run's ephemeral disk:

  ensure_local(user_id):  download collections/{user_id}/collection.anki2 from
                          GCS if the local copy is missing (cold instance).
  flush(user_id):         upload the local copy back to GCS after close.

See ANKI_MIGRATION_PLAN.md §2 for why this matters (single-writer invariant,
deploy shapes A/B).
"""
from __future__ import annotations

import logging
from pathlib import Path

from app.config import settings

log = logging.getLogger(__name__)


class LocalStorage:
    def __init__(self) -> None:
        self.root = Path(settings.data_dir) / "collections"

    def user_dir(self, user_id: str) -> Path:
        d = self.root / user_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def collection_path(self, user_id: str) -> Path:
        return self.user_dir(user_id) / "collection.anki2"

    def ensure_local(self, user_id: str) -> Path:
        """Return the local collection path, materialising the dir.

        Local-only: nothing to download. A GCS subclass would pull the object
        here if the local file is absent.
        """
        if settings.gcs_bucket_name:
            # Extension point — see module docstring. Intentionally explicit so
            # we never silently run multi-tenant prod on local-only storage.
            log.warning(
                "GCS_BUCKET_NAME set but GCS storage not yet implemented; "
                "using local disk. Implement GcsStorage before production."
            )
        self.user_dir(user_id)
        return self.collection_path(user_id)

    def flush(self, user_id: str) -> None:
        """Persist the collection back to durable storage. Local-only: no-op."""
        return None


storage = LocalStorage()
