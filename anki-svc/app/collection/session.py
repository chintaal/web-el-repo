"""
Collection session manager
==========================
The core multi-tenant orchestration that Anki itself does not provide.

Key facts driving this design:
  * An Anki `Collection` is a SQLite-backed, single-writer object.
  * pylib ties a collection to the OS thread that opened it.
So each open collection gets its OWN single-thread executor: the collection is
opened on that thread and every subsequent operation runs on the same thread.
This satisfies Anki's thread affinity AND serialises access for free.

`CollectionManager` keeps an LRU of open sessions, opening on demand and
evicting/flushing the least-recently-used when over capacity. All access is
funnelled through `manager.run(user_id, fn)`, which holds the user's exclusive
lock (locks.py) for the duration of the operation.

Production notes (ANKI_MIGRATION_PLAN.md §2): under deploy shape B (Cloud Run,
open-per-request) keep `max_open_collections` low and rely on storage flush;
under shape A (sticky stateful) this LRU becomes the hot-collection cache.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, TypeVar

from anki.collection import Collection

from app.collection.locks import user_locks
from app.config import settings
from app.storage import storage

log = logging.getLogger(__name__)

T = TypeVar("T")


class CollectionSession:
    """One open collection, pinned to one worker thread."""

    def __init__(self, user_id: str, path: str) -> None:
        self.user_id = user_id
        self.path = path
        self.col: Collection | None = None
        self.last_used = time.monotonic()
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix=f"col-{user_id[:8]}"
        )

    async def _submit(self, fn: Callable[[], T]) -> T:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, fn)

    async def open(self) -> None:
        def _open() -> None:
            self.col = Collection(self.path)

        await self._submit(_open)
        log.info("opened collection for user=%s path=%s", self.user_id, self.path)

    async def run(self, fn: Callable[[Collection], T]) -> T:
        self.last_used = time.monotonic()

        def _call() -> T:
            if self.col is None:
                raise RuntimeError("collection not open")
            return fn(self.col)

        return await self._submit(_call)

    async def close(self) -> None:
        def _close() -> None:
            if self.col is not None:
                self.col.close()
                self.col = None

        try:
            await self._submit(_close)
        finally:
            self._executor.shutdown(wait=True)
        log.info("closed collection for user=%s", self.user_id)


class CollectionManager:
    def __init__(self) -> None:
        self._sessions: "OrderedDict[str, CollectionSession]" = OrderedDict()
        self._map_lock = asyncio.Lock()

    async def _get_or_open(self, user_id: str) -> CollectionSession:
        async with self._map_lock:
            sess = self._sessions.get(user_id)
            if sess is not None:
                self._sessions.move_to_end(user_id)
                return sess

            # Evict LRU sessions (never the one we're about to use) over capacity.
            while len(self._sessions) >= settings.max_open_collections:
                old_id, old = self._sessions.popitem(last=False)
                await old.close()
                await asyncio.to_thread(storage.flush, old_id)

            path = await asyncio.to_thread(storage.ensure_local, user_id)
            sess = CollectionSession(user_id, str(path))
            await sess.open()
            self._sessions[user_id] = sess
            return sess

    async def run(self, user_id: str, fn: Callable[[Collection], T]) -> T:
        """Run `fn(collection)` with cluster-safe single-writer semantics."""
        async with user_locks.acquire(user_id):
            sess = await self._get_or_open(user_id)
            return await sess.run(fn)

    async def close_all(self) -> None:
        async with self._map_lock:
            for user_id, sess in list(self._sessions.items()):
                await sess.close()
                await asyncio.to_thread(storage.flush, user_id)
            self._sessions.clear()


manager = CollectionManager()
