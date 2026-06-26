"""
Storage Service
===============
Abstraction layer over local disk and Google Cloud Storage (GCS).

In development (ENVIRONMENT=local or docker), files are stored only on
the local filesystem under `UPLOAD_DIR` (default: `./uploads/`).

In production (ENVIRONMENT=production with GCS_BUCKET_NAME set), files
are written locally first AND then uploaded to the configured GCS bucket.
Cloud Run instances use ephemeral local storage; when a container restarts
or scales, local files are gone. `ensure_local()` transparently re-downloads
the file from GCS if it is missing locally.

Public API:
  `StorageService`           — OOP API; instantiate per-request or as singleton
    .save_upload(file)       — Save FastAPI UploadFile to disk (+ GCS)
    .ensure_local(file_path) — Download from GCS if not present locally
    .delete_file(file_path)  — Delete from disk and GCS
    .get_file_size(file_path) — Return file size in bytes

  `ensure_local(path)`       — Module-level convenience wrapper using a
                               singleton StorageService instance

Related files:
  - backend/app/config.py                         — provides UPLOAD_DIR and GCS_BUCKET_NAME
  - backend/app/modules/tb/api/books.py           — calls save_upload on book upload
  - backend/app/modules/tb/services/anki_builder.py — calls ensure_local before PDF ops
  - backend/app/modules/tb/api/pdf.py             — calls ensure_local before render
  - backend/app/modules/tb/services/chapter_splitter.py — calls ensure_local before split
"""
from pathlib import Path
import shutil
from typing import Optional, Union
from fastapi import UploadFile
from app.config import settings
import uuid


class StorageService:
    """Service for managing file storage.

    When the GCS_BUCKET_NAME environment variable is set, files are written
    locally (to UPLOAD_DIR) AND uploaded to Google Cloud Storage.  On the
    next request the local copy may have been evicted (Cloud Run ephemeral
    disk), so `ensure_local()` re-downloads it transparently.
    """

    def __init__(self):
        self.upload_dir = settings.UPLOAD_DIR
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.bucket_name: Optional[str] = settings.GCS_BUCKET_NAME or None
        self._gcs_bucket = None  # lazy-loaded

    # ------------------------------------------------------------------
    # Internal GCS helpers
    # ------------------------------------------------------------------

    def _bucket(self):
        if self._gcs_bucket is None:
            import os
            from google.cloud import storage as gcs_lib  # noqa: PLC0415
            if os.environ.get("STORAGE_EMULATOR_HOST"):
                # Emulator (fake-gcs-server) — skip ADC, use anonymous creds
                from google.auth.credentials import AnonymousCredentials  # noqa: PLC0415
                client = gcs_lib.Client(
                    credentials=AnonymousCredentials(), project="dev"
                )
            else:
                client = gcs_lib.Client()
            self._gcs_bucket = client.bucket(self.bucket_name)
        return self._gcs_bucket

    def _blob_name(self, local_path: Path) -> str:
        """Return the GCS blob name for a given local path."""
        try:
            return str(local_path.relative_to(self.upload_dir))
        except ValueError:
            return local_path.name

    def _upload_to_gcs(self, local_path: Path) -> None:
        blob = self._bucket().blob(self._blob_name(local_path))
        blob.upload_from_filename(str(local_path))

    def _download_from_gcs(self, local_path: Path) -> None:
        blob = self._bucket().blob(self._blob_name(local_path))
        local_path.parent.mkdir(parents=True, exist_ok=True)
        blob.download_to_filename(str(local_path))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def save_upload(self, file: UploadFile, subfolder: Optional[str] = None) -> Path:
        """Save an uploaded file locally (and to GCS when configured)."""
        file_extension = Path(file.filename).suffix
        unique_filename = f"{uuid.uuid4()}{file_extension}"

        save_dir = self.upload_dir / subfolder if subfolder else self.upload_dir
        save_dir.mkdir(parents=True, exist_ok=True)
        file_path = save_dir / unique_filename

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        if self.bucket_name:
            self._upload_to_gcs(file_path)

        return file_path

    def ensure_local(self, file_path: Union[Path, str]) -> Path:
        """Return a local Path to the file, downloading from GCS if needed."""
        path = Path(file_path)
        if path.exists():
            return path
        if self.bucket_name:
            self._download_from_gcs(path)
            return path
        raise FileNotFoundError(f"File not found: {file_path}")

    def delete_file(self, file_path: Union[Path, str]) -> bool:
        """Delete a file locally and from GCS when configured."""
        path = Path(file_path)
        try:
            if self.bucket_name:
                blob = self._bucket().blob(self._blob_name(path))
                if blob.exists():
                    blob.delete()
            path.unlink(missing_ok=True)
            return True
        except Exception:
            return False

    def get_file_size(self, file_path: Union[Path, str]) -> int:
        """Get file size in bytes (from local copy)."""
        return Path(file_path).stat().st_size

    def file_exists(self, file_path: Union[Path, str]) -> bool:
        """Return True if the file exists locally or in GCS."""
        path = Path(file_path)
        if path.exists():
            return True
        if self.bucket_name:
            return self._bucket().blob(self._blob_name(path)).exists()
        return False


# Module-level singleton so callers can do `from app.services.storage import ensure_local`
_default_service: Optional[StorageService] = None


def ensure_local(file_path: Union[Path, str]) -> Path:
    """Ensure a file is available locally, downloading from GCS if needed."""
    global _default_service
    if _default_service is None:
        _default_service = StorageService()
    return _default_service.ensure_local(file_path)
