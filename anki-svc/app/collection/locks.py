"""
Per-user exclusive locks
=========================
Guarantees a single writer per user's collection.

Phase 1: in-process `asyncio.Lock` (correct for one process / dev / shape B with
a single instance). Production multi-instance MUST replace this with a
cluster-wide lock — Postgres `pg_advisory_lock` keyed by hash(user_id), or a
Redis lock with TTL — to preserve the single-writer invariant across instances.
See ANKI_MIGRATION_PLAN.md §2.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager


class UserLocks:
    def __init__(self) -> None:
        self._locks: dict[str, asyncio.Lock] = {}
        self._guard = asyncio.Lock()

    async def _lock_for(self, user_id: str) -> asyncio.Lock:
        async with self._guard:
            lk = self._locks.get(user_id)
            if lk is None:
                lk = asyncio.Lock()
                self._locks[user_id] = lk
            return lk

    @asynccontextmanager
    async def acquire(self, user_id: str):
        lock = await self._lock_for(user_id)
        async with lock:
            yield


user_locks = UserLocks()
