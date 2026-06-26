"""
This module defines the main endpoint for the Document Intelligence service.

Purpose:
- Provides the `/analyze-document` route, which is the primary entry point for all document processing tasks.
- This endpoint is called by the Backend service, never directly by the Frontend.

Relationships:
- Receives a PDF file from the Backend.
- Uses `di.ingestion.workspace` to create a temporary workspace for the file.
- Calls `di.services.analyzer.analyze_pdf` to orchestrate the actual analysis pipeline.
- Returns a structured `AnalyzeResponse` schema (defined in `di.schemas.analyze`) to the Backend.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from di.ingestion.workspace import save_upload_to_workspace, workspace
from di.schemas.analyze import AnalyzeOptions, AnalyzeResponse
from di.services.analyzer import analyze_pdf

router = APIRouter(tags=["analyze"])
_log = logging.getLogger(__name__)


@router.post("/analyze-document", response_model=AnalyzeResponse)
async def analyze_document(
    file: UploadFile = File(..., description="The PDF to analyze."),
    options: Optional[str] = Form(
        None, description="Optional JSON-encoded AnalyzeOptions."
    ),
) -> AnalyzeResponse:
    """
    Run the full document analysis pipeline.

    This is the main workhorse of the Document Intelligence service. It takes a
    PDF file, runs a series of processing steps on it, and returns a structured
    JSON response containing the analysis results.

    The pipeline includes:
    1.  **Ingestion**: Saves the uploaded file to a temporary workspace.
    2.  **Parsing**: Extracts basic information from the PDF.
    3.  **OCR**: Extracts text from the document.
    4.  **Fusion**: Combines data from different sources.
    5.  **Topic Tree Generation**: Creates a hierarchical topic tree of the document.
    6.  **Chapter Cut Detection**: Identifies the page ranges for each chapter.

    Args:
        file: The PDF file to be analyzed.
        options: Optional JSON-encoded string with analysis options.

    Returns:
        An `AnalyzeResponse` object containing the structured analysis results.
    """
    parsed_options = _parse_options(options)
    # Create a temporary workspace for the uploaded file.
    # The workspace is automatically cleaned up on exit.
    with workspace() as (root, document_id):
        # Save the uploaded file to the workspace.
        ws = await save_upload_to_workspace(file, root, document_id)
        _log.info("Analyzing %s (document_id=%s)", ws.file_name, document_id)
        # Call the main analysis service to run the pipeline.
        return analyze_pdf(
            ws.pdf_path,
            document_id=ws.document_id,
            file_name=ws.file_name,
            options=parsed_options,
        )


def _parse_options(raw: Optional[str]) -> AnalyzeOptions:
    """
    Parses the JSON-encoded options string into a Pydantic model.
    
    Raises HTTPException if the string is not valid JSON or does not conform
    to the AnalyzeOptions schema.
    """
    if not raw:
        return AnalyzeOptions()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"`options` must be valid JSON: {e}"
        ) from e
    # Validate the parsed JSON against the Pydantic model.
    return AnalyzeOptions.model_validate(data)
