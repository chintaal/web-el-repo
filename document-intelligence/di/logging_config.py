"""Logging setup with the same noise-filtering pattern as the backend.

Docling, RapidOCR, and the underlying torch/transformers stack are extremely
chatty during model load. We aggressively gate them to WARNING+ so the
service log stays readable.
"""

from __future__ import annotations

import logging
import logging.config
from typing import Iterable

_NOISY = (
    "docling",
    "docling_core",
    "docling_ibm_models",
    "RapidOCR",
    "rapidocr",
    "rapidocr_onnxruntime",
    "magic_pdf",
    "mineru",
    "transformers",
    "huggingface_hub",
    "torch",
    "PIL",
    "matplotlib",
    "urllib3",
    "asyncio",
)


class _WarnAndAboveOnly(logging.Filter):
    """Drop INFO/DEBUG records emitted by the noisy library loggers."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= logging.WARNING


class _NoiseFilter(logging.Filter):
    """Catches propagated noise records on the root handler."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno >= logging.WARNING:
            return True
        return not any(record.name == n or record.name.startswith(n + ".") for n in _NOISY)


def configure(level: str = "INFO") -> None:
    config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {
                "format": "%(asctime)s %(levelname)-7s %(name)s — %(message)s",
                "datefmt": "%H:%M:%S",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "default",
                "filters": ["noise"],
            },
        },
        "filters": {
            "noise": {"()": "di.logging_config._NoiseFilter"},
        },
        "loggers": {
            "uvicorn": {"level": "INFO", "handlers": ["console"], "propagate": False},
            "uvicorn.access": {"level": "WARNING", "handlers": ["console"], "propagate": False},
            "uvicorn.error": {"level": "INFO", "handlers": ["console"], "propagate": False},
        },
        "root": {"level": level, "handlers": ["console"]},
    }
    logging.config.dictConfig(config)
    _attach_warn_only(_NOISY)


def _attach_warn_only(names: Iterable[str]) -> None:
    f = _WarnAndAboveOnly()
    for n in names:
        logging.getLogger(n).addFilter(f)
