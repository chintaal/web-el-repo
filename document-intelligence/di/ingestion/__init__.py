"""Ingestion layer — file intake + per-job temp workspaces."""

from di.ingestion.workspace import Workspace, save_upload_to_workspace

__all__ = ["Workspace", "save_upload_to_workspace"]
