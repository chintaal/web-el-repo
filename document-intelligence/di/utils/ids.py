"""Stable id generation for blocks, headings, figures, etc."""

from __future__ import annotations

import hashlib


def stable_id(prefix: str, *parts: object) -> str:
    """Deterministic short id derived from the given parts.

    Two calls with the same inputs always produce the same id, making
    responses cacheable end-to-end.
    """
    h = hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:10]
    return f"{prefix}_{h}"


def file_hash(path) -> str:
    """SHA-256 of a file, used as the document content hash."""
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()
