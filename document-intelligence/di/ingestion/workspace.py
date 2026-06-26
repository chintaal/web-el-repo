"""Per-document scratch directory.

Every analyze request gets a unique workspace under ``settings.DI_TEMP_DIR``.
The directory is removed at the end unless ``DI_KEEP_TEMP=true`` (handy for
debugging parser output).
"""

from __future__ import annotations

import logging
import shutil
import tempfile
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from fastapi import HTTPException, UploadFile, status

from di.config import settings

_log = logging.getLogger(__name__)


@dataclass
class Workspace:
    document_id: str
    root: Path
    pdf_path: Path
    file_name: str


@contextmanager
def workspace():
    """Yield a fresh workspace and clean it up on exit."""
    settings.DI_TEMP_DIR.mkdir(parents=True, exist_ok=True)
    document_id = uuid.uuid4().hex
    root = Path(tempfile.mkdtemp(prefix=f"di-{document_id}-", dir=str(settings.DI_TEMP_DIR)))
    try:
        yield root, document_id
    finally:
        if settings.DI_KEEP_TEMP:
            _log.info("DI_KEEP_TEMP=true — leaving %s on disk", root)
        else:
            shutil.rmtree(root, ignore_errors=True)


async def save_upload_to_workspace(upload: UploadFile, root: Path, document_id: str) -> Workspace:
    """Stream the upload to disk under ``root`` with size + extension validation."""
    if not upload.filename:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Missing filename")
    suffix = Path(upload.filename).suffix.lower() or ".pdf"
    if suffix != ".pdf":
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Only .pdf is supported in Phase 1 (got {suffix})",
        )

    pdf_path = root / f"input{suffix}"
    bytes_written = await _stream_to_disk(upload, pdf_path)
    if bytes_written == 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Uploaded file is empty")

    return Workspace(
        document_id=document_id,
        root=root,
        pdf_path=pdf_path,
        file_name=upload.filename,
    )


async def _stream_to_disk(upload: UploadFile, dest: Path) -> int:
    written = 0
    chunk = 1 << 20  # 1 MB
    with open(dest, "wb") as f:
        while True:
            data = await upload.read(chunk)
            if not data:
                break
            written += len(data)
            if written > settings.DI_MAX_UPLOAD_SIZE:
                raise HTTPException(
                    status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    f"File exceeds DI_MAX_UPLOAD_SIZE ({settings.DI_MAX_UPLOAD_SIZE} bytes)",
                )
            f.write(data)
    return written


# Convenience for sync callers (tests, scripts)
def save_bytes_to_workspace(blob: bytes, file_name: str, root: Path, document_id: str) -> Workspace:
    suffix = Path(file_name).suffix.lower() or ".pdf"
    pdf_path = root / f"input{suffix}"
    with open(pdf_path, "wb") as f:
        f.write(blob)
    return Workspace(document_id=document_id, root=root, pdf_path=pdf_path, file_name=file_name)


def open_for_streaming(path: Path) -> IO[bytes]:
    return open(path, "rb")
