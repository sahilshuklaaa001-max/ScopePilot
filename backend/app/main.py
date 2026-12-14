"""FastAPI application entrypoint, CORS configuration, and contract error handlers."""

import logging
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy.exc import OperationalError

from app.api.routes import router
from app.api.readiness import router as readiness_router
from app.project_store.routes import router as project_router
from app.project_store.reviews import router as review_router
from app.project_store.scenarios import router as scenario_router
from app.config import get_settings
from app.middleware import RequestProtection
from app.schemas.api import ErrorDetail, ErrorResponse
from app.schemas.validation import SemanticValidationError
from app.services.ai_client import AIProviderError

logger = logging.getLogger(__name__)


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    payload = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(status_code=status_code, content=payload.model_dump())


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="ScopePilot API",
        version="1.0.0",
        description="AI-powered project requirement auditing with Dependency Intelligence.",
    )

    app.add_middleware(RequestProtection, max_bytes=settings.max_request_bytes, ai_requests_per_minute=settings.ai_requests_per_minute)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.get_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        if any(err.get("type") == "json_invalid" for err in errors):
            return _error_response(
                400, "MALFORMED_JSON", "Malformed JSON request body."
            )
        first = errors[0] if errors else {}
        loc = ".".join(str(part) for part in first.get("loc", []) if part != "body")
        msg = first.get("msg", "Invalid request payload.")
        detail = f"{loc}: {msg}" if loc else msg
        return _error_response(422, "VALIDATION_ERROR", detail)

    @app.exception_handler(SemanticValidationError)
    async def semantic_validation_handler(
        _request: Request, exc: SemanticValidationError
    ) -> JSONResponse:
        return _error_response(422, exc.code, exc.message)

    @app.exception_handler(AIProviderError)
    async def ai_provider_error_handler(
        _request: Request, exc: AIProviderError
    ) -> JSONResponse:
        return _error_response(502, exc.code, exc.message)

    @app.exception_handler(OperationalError)
    async def database_unavailable_handler(_request: Request, _exc: OperationalError) -> JSONResponse:
        return _error_response(503, "DATABASE_UNAVAILABLE", "Project storage is temporarily unavailable. Please retry.")

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return _error_response(
            exc.status_code,
            f"HTTP_{exc.status_code}",
            str(exc.detail) if exc.detail else "Request failed.",
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.error("Unhandled exception: %s", type(exc).__name__)
        return _error_response(
            500, "INTERNAL_ERROR", "An unexpected internal error occurred."
        )

    app.include_router(router)
    app.include_router(readiness_router)
    app.include_router(project_router)
    app.include_router(review_router)
    app.include_router(scenario_router)
    static_dir = Path(os.environ.get('FRONTEND_DIST_DIR', '/app/frontend/dist')).resolve()
    if (static_dir / 'index.html').is_file():
        app.mount('/assets', StaticFiles(directory=static_dir / 'assets'), name='assets')

        @app.get('/{path:path}', include_in_schema=False)
        def frontend(path: str):
            if path == 'api' or path.startswith('api/') or path == 'health' or path.startswith('health/'):
                return _error_response(404, 'HTTP_404', 'Not Found')
            candidate = (static_dir / path).resolve()
            if candidate.is_relative_to(static_dir) and candidate.is_file():
                return FileResponse(candidate)
            if Path(path).suffix:
                return _error_response(404, 'HTTP_404', 'Not Found')
            return FileResponse(static_dir / 'index.html', headers={'Cache-Control': 'no-cache'})
    return app


app = create_app()
