"""Thin wrapper around the AnkiConnect HTTP API (localhost:8765)."""

import base64
import logging
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

ANKICONNECT_URL = settings.ANKICONNECT_URL
ANKICONNECT_VERSION = 6


class AnkiConnectError(Exception):
    """Raised when AnkiConnect returns an error or is unreachable."""


def _invoke(action: str, **params: Any) -> Any:
    """Send a single request to AnkiConnect and return the result."""
    payload: dict[str, Any] = {
        "action": action,
        "version": ANKICONNECT_VERSION,
    }
    if params:
        payload["params"] = params

    try:
        resp = httpx.post(ANKICONNECT_URL, json=payload, timeout=30)
        resp.raise_for_status()
    except httpx.ConnectError:
        raise AnkiConnectError(
            "Cannot reach AnkiConnect – is Anki running with the AnkiConnect add-on?"
        )
    except httpx.HTTPError as exc:
        raise AnkiConnectError(f"AnkiConnect HTTP error: {exc}")

    body = resp.json()
    if body.get("error"):
        raise AnkiConnectError(f"AnkiConnect error: {body['error']}")
    return body.get("result")


# ── Public helpers ────────────────────────────────────────────────────────────


def ensure_deck(deck_name: str) -> int:
    """Create the deck if it doesn't exist. Returns the deck ID."""
    return _invoke("createDeck", deck=deck_name)


def add_notes(notes: list[dict[str, Any]]) -> list[int | None]:
    """Add multiple notes in one call. Each dict must follow the
    AnkiConnect ``addNotes`` spec (modelName, deckName, fields, …).
    Returns a list of note IDs (None for failures).
    """
    return _invoke("addNotes", notes=notes)


def store_media_file(filename: str, data: bytes) -> None:
    """Store an image / audio file in Anki's media folder."""
    _invoke(
        "storeMediaFile",
        filename=filename,
        data=base64.b64encode(data).decode("ascii"),
    )


def get_model_names() -> list[str]:
    """Return all note-type names currently in Anki."""
    return _invoke("modelNames") or []


def create_model(model: dict) -> None:
    """Create a note type. ``model`` follows the AnkiConnect createModel schema."""
    _invoke("createModel", **model)


def ensure_models() -> None:
    """Create the BooksToAnki note types in Anki if they don't already exist."""
    existing = set(get_model_names())

    css = """
        .card {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
            font-size: 18px;
            color: #2c3e50;
            background: #f8f9fa;
            padding: 20px;
            line-height: 1.6;
        }
        .card-number {
            font-size: 12px;
            font-weight: 600;
            color: #94a3b8;
            text-align: center;
            margin-bottom: 16px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        .question-text, .answer-text {
            margin: 12px 0;
            padding: 12px 16px;
            background: white;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.06);
        }
        .question-text { border-left: 3px solid #10b981; }
        .answer-text   { border-left: 3px solid #3b82f6; }
        .images { text-align: center; overflow: visible; min-width: 0; }
        .images img {
            max-width: 100%; width: auto; height: auto;
            object-fit: contain; border-radius: 8px;
            margin: 8px auto; display: block;
        }
        hr { border: none; height: 1px; background: #e2e8f0; margin: 20px 0; }
    """

    if "BooksToAnki-Text" not in existing:
        create_model({
            "modelName": "BooksToAnki-Text",
            "inOrderFields": ["CardNumber", "QuestionText", "QuestionImage",
                              "AnswerText", "AnswerImage", "Source"],
            "css": css,
            "cardTemplates": [{
                "Name": "Question → Answer",
                "Front": ('<div class="card-number">Card #{{CardNumber}}</div>'
                          '{{#QuestionText}}<div class="question-text">{{QuestionText}}</div>{{/QuestionText}}'
                          '<div class="images">{{QuestionImage}}</div>'),
                "Back":  ('<div class="card-number">Card #{{CardNumber}}</div>'
                          '{{#QuestionText}}<div class="question-text">{{QuestionText}}</div>{{/QuestionText}}'
                          '<div class="images">{{QuestionImage}}</div>'
                          '<hr id="answer">'
                          '{{#AnswerText}}<div class="answer-text">{{AnswerText}}</div>{{/AnswerText}}'
                          '<div class="images">{{AnswerImage}}</div>'),
            }],
        })
        logger.info("Created AnkiConnect model: BooksToAnki-Text")

    if "BooksToAnki-Image" not in existing:
        create_model({
            "modelName": "BooksToAnki-Image",
            "inOrderFields": ["QuestionImage", "AnswerImage"],
            "css": css,
            "cardTemplates": [{
                "Name": "Front → Back",
                "Front": '<div class="images">{{QuestionImage}}</div>',
                "Back":  ('<div class="images">{{QuestionImage}}</div>'
                          '<hr id="answer">'
                          '<div class="images">{{AnswerImage}}</div>'),
            }],
        })
        logger.info("Created AnkiConnect model: BooksToAnki-Image")


def find_notes(query: str) -> list[int]:
    """Return note IDs matching an Anki search query."""
    return _invoke("findNotes", query=query)


def delete_notes(note_ids: list[int]) -> None:
    """Delete notes by ID."""
    if note_ids:
        _invoke("deleteNotes", notes=note_ids)
