"""Parser discovery + advisory enable flags.

Listing parsers must be cheap and *must not* import heavy ML libraries — the
service has to start even when no model weights have been downloaded yet.
Adapters use ``importlib.util.find_spec`` for the availability probe and
defer the real import until ``parse()`` is called.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from di.config import settings
from di.schemas.document import EngineInfo

if TYPE_CHECKING:
    from di.parsers.base import ParserBase

_log = logging.getLogger(__name__)


def _instantiate() -> list["ParserBase"]:
    """Construct every adapter regardless of availability — they're cheap.

    Subsequent code calls ``.is_available()`` to filter at runtime.
    """
    from di.parsers.docling.parser import DoclingParser
    from di.parsers.mineru.parser import MineruParser

    return [DoclingParser(), MineruParser()]


def available_parsers(restrict: list[str] | None = None) -> list["ParserBase"]:
    """Return adapters that are both ENABLED in settings and IMPORTABLE."""
    out: list["ParserBase"] = []
    for p in _instantiate():
        if restrict is not None and p.name not in restrict:
            continue
        if not _enabled_in_settings(p.name):
            continue
        try:
            if p.is_available():
                out.append(p)
            else:
                _log.info("Parser %s not available (library missing or model not downloaded)", p.name)
        except Exception as e:  # noqa: BLE001 — defensive: any probe error → unavailable
            _log.warning("Parser %s availability probe raised: %s", p.name, e)
    return out


def build_parsers(restrict: list[str] | None = None) -> list["ParserBase"]:
    """Alias used by orchestrators — same semantics, different name for readability."""
    return available_parsers(restrict)


def parser_engine_infos() -> list[EngineInfo]:
    """Describe every parser the service knows about, available or not."""
    out: list[EngineInfo] = []
    for p in _instantiate():
        try:
            avail = bool(p.is_available()) and _enabled_in_settings(p.name)
            err = None if avail else _why_not(p)
        except Exception as e:  # noqa: BLE001
            avail = False
            err = str(e)
        out.append(
            EngineInfo(
                name=p.name,
                version=getattr(p, "version", None),
                available=avail,
                role="parser",
                error=err,
            )
        )

    # Add OCR + geometry as engines too — they're not parsers but the caller
    # asked /engines for the full picture.
    out.append(_ocr_info())
    out.append(_geometry_info())
    return out


def _enabled_in_settings(name: str) -> bool:
    return {
        "docling": settings.DI_DOCLING_ENABLED,
        "mineru": settings.DI_MINERU_ENABLED,
    }.get(name, True)


def _why_not(p: "ParserBase") -> str:
    if not _enabled_in_settings(p.name):
        return "disabled via settings"
    return "library not importable"


def _ocr_info() -> EngineInfo:
    from di.ocr.tesseract.ocr import TesseractOcr

    t = TesseractOcr()
    avail = bool(t.is_available()) and settings.DI_TESSERACT_ENABLED
    return EngineInfo(
        name="tesseract",
        version=getattr(t, "version", None),
        available=avail,
        role="ocr",
        error=None if avail else "tesseract binary missing or disabled",
    )


def _geometry_info() -> EngineInfo:
    from di.geometry.pymupdf.analyzer import PyMuPdfGeometry

    g = PyMuPdfGeometry()
    return EngineInfo(
        name="pymupdf",
        version=getattr(g, "version", None),
        available=g.is_available(),
        role="geometry",
        error=None if g.is_available() else "pymupdf not importable",
    )
