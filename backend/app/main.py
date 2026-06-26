"""
Textbook Tools Backend — FastAPI entrypoint.

Initializes the FastAPI application, mounts textbook (`/tb`) and taxonomy routes,
and configures middleware. Calls the Document Intelligence service for PDF analysis.
"""
import logging
import time
import uuid
from contextlib import asynccontextmanager
from logging.config import dictConfig

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware
from app.config import settings
from app.auth.dependencies import require_current_learner

from app.api import areas, topics

from app.modules.tb.api import (
    books, cuts, pdf, anki, margins, templates, pdf_cutter,
    chapters, chapter_detection, chapter_ocr, cards,
    auto_cutter, extraction, cv_cards, textbook_pipeline, di_parse,
    tree,
)

from app.modules.coachpilot.api import router as coachpilot_router
from app.modules.coursito.api import router as coursito_router
from app.modules.timetunes.api import router as timetunes_router


class _NoiseFilter(logging.Filter):
    _SUPPRESS = ("sqlalchemy",)

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        if record.levelno >= logging.WARNING:
            return True
        return not any(record.name.startswith(p) for p in self._SUPPRESS)


class _WarnAndAboveOnly(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        return record.levelno >= logging.WARNING


LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": "%(asctime)s %(levelname)s %(name)s: %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        }
    },
    "handlers": {
        "default": {
            "class": "logging.StreamHandler",
            "formatter": "default",
            "stream": "ext://sys.stdout",
        }
    },
    "root": {"level": "INFO", "handlers": ["default"]},
    "loggers": {
        "uvicorn":        {"level": "INFO", "handlers": ["default"], "propagate": False},
        "uvicorn.error":  {"level": "INFO", "handlers": ["default"], "propagate": False},
        "uvicorn.access": {"level": "INFO", "handlers": ["default"], "propagate": False},
        "sqlalchemy":     {"level": "WARNING", "propagate": True},
    },
}

dictConfig(LOGGING_CONFIG)

for _h in logging.getLogger().handlers:
    _h.addFilter(_NoiseFilter())

_warn_filter = _WarnAndAboveOnly()
for _name in ("sqlalchemy",):
    _noisy_log = logging.getLogger(_name)
    _noisy_log.setLevel(logging.WARNING)
    _noisy_log.addFilter(_warn_filter)


@asynccontextmanager
async def _lifespan(app: FastAPI):
    from app.database import engine
    from sqlalchemy import text

    _startup_logger = logging.getLogger("app.startup")
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        _startup_logger.info("Database connection OK")
    except Exception as exc:
        _startup_logger.error(
            "Database unreachable at startup: %s\n"
            "  → Check DATABASE_URL and that PostgreSQL is running.",
            exc,
        )

    from app.services.llm_service import llm_service, LLMConfig

    api_keys = {}
    if settings.OPENAI_API_KEY:
        api_keys["openai"] = settings.OPENAI_API_KEY
    if settings.ANTHROPIC_API_KEY:
        api_keys["anthropic"] = settings.ANTHROPIC_API_KEY
    if settings.GEMINI_API_KEY:
        api_keys["gemini"] = settings.GEMINI_API_KEY

    llm_service.configure(LLMConfig(
        default_model=settings.LLM_DEFAULT_MODEL,
        fallback_model=settings.LLM_FALLBACK_MODEL,
        temperature=settings.LLM_TEMPERATURE,
        max_tokens=settings.LLM_MAX_TOKENS,
        max_retries=settings.LLM_MAX_RETRIES,
        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        api_keys=api_keys,
    ))
    _startup_logger.info("LLM service configured (model=%s)", settings.LLM_DEFAULT_MODEL)

    yield


app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.BACKEND_DEBUG,
    lifespan=_lifespan,
)

_api_logger = logging.getLogger("app.api")
_request_logger = logging.getLogger("app.requests")


class RequestMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("x-request-id", str(uuid.uuid4())[:8])
        request.state.request_id = request_id
        start = time.monotonic()
        try:
            response = await call_next(request)
            duration_ms = (time.monotonic() - start) * 1000
            response.headers["x-request-id"] = request_id
            if request.url.path not in ("/health", "/docs", "/openapi.json"):
                log_fn = (
                    _request_logger.warning
                    if duration_ms >= settings.SLOW_REQUEST_MS
                    else _request_logger.info
                )
                prefix = "SLOW " if duration_ms >= settings.SLOW_REQUEST_MS else ""
                log_fn(
                    "%s%s %s %d %.0fms rid=%s",
                    prefix,
                    request.method, request.url.path,
                    response.status_code, duration_ms, request_id,
                )
            return response
        except Exception:
            duration_ms = (time.monotonic() - start) * 1000
            _api_logger.exception(
                "Unhandled error %s %s rid=%s (%.0fms)",
                request.method, request.url.path, request_id, duration_ms,
            )
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error", "request_id": request_id},
                headers={"x-request-id": request_id},
            )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    import json

    def _make_serializable(obj):
        if isinstance(obj, dict):
            return {k: _make_serializable(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [_make_serializable(i) for i in obj]
        try:
            json.dumps(obj)
            return obj
        except (TypeError, ValueError):
            return str(obj)

    errors = _make_serializable(exc.errors())
    _api_logger.warning("Request validation error on %s %s: %s", request.method, request.url.path, errors)
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    _api_logger.exception("Unhandled exception on %s %s rid=%s", request.method, request.url.path, request_id)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "request_id": request_id},
    )


app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(RequestMiddleware)

_origins = [
    o.strip()
    for o in settings.ALLOWED_ORIGINS.replace(",", " ").split()
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins if "*" not in _origins else ["*"],
    allow_credentials="*" not in _origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(areas.router)
app.include_router(topics.router)

_tb_router = APIRouter(prefix="/tb", dependencies=[Depends(require_current_learner)])
_tb_router.include_router(books.router)
_tb_router.include_router(cuts.router)
_tb_router.include_router(pdf.router)
_tb_router.include_router(anki.router)
_tb_router.include_router(margins.router)
_tb_router.include_router(templates.router)
_tb_router.include_router(pdf_cutter.router)
_tb_router.include_router(chapter_detection.router)
_tb_router.include_router(chapter_ocr.router)
_tb_router.include_router(chapters.router)
_tb_router.include_router(cards.router)
_tb_router.include_router(auto_cutter.router)
_tb_router.include_router(tree.router)
_tb_router.include_router(extraction.router)
_tb_router.include_router(cv_cards.router)
_tb_router.include_router(textbook_pipeline.router)
app.include_router(_tb_router)

app.include_router(di_parse.router, prefix="/tb")

app.include_router(coachpilot_router, prefix="/api")
app.include_router(coursito_router, prefix="/api")

_timetunes_router = APIRouter(prefix="/api/timetunes", dependencies=[Depends(require_current_learner)])
_timetunes_router.include_router(timetunes_router)
app.include_router(_timetunes_router)


@app.get("/")
def root():
    return {
        "message": "Cogito API",
        "version": "1.0.0",
        "docs": "/docs",
    }


@app.get("/health")
def health_check():
    from app.database import engine
    from sqlalchemy import text

    db_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        pass

    status = "healthy" if db_ok else "degraded"
    return {"status": status, "database": "connected" if db_ok else "unreachable"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.BACKEND_HOST,
        port=settings.BACKEND_PORT,
        reload=settings.BACKEND_DEBUG,
    )
