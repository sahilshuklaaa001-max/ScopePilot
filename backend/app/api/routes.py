"""FastAPI routes for ScopePilot."""

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.schemas.api import (
    AnalysisResponse,
    AnalyzeRequest,
    ClarifyRequest,
    ErrorResponse,
    HealthResponse,
)
from app.services.ai_client import AIClientProtocol, create_ai_client
from app.services.analyzer import run_analysis, run_clarification

router = APIRouter()


def get_ai_client(settings: Settings = Depends(get_settings)) -> AIClientProtocol:
    """Dependency provider for the configured AI client."""
    return create_ai_client(settings)


@router.get("/health", response_model=HealthResponse, tags=["health"])
def health_check() -> HealthResponse:
    """Return backend health status."""
    return HealthResponse(status="ok")


@router.post(
    "/api/analyze",
    response_model=AnalysisResponse,
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
    },
    tags=["analysis"],
)
def analyze(
    payload: AnalyzeRequest,
    ai_client: AIClientProtocol = Depends(get_ai_client),
) -> AnalysisResponse:
    """Analyze a client project request and return a structured audit."""
    return run_analysis(payload, ai_client=ai_client)


@router.post(
    "/api/clarify",
    response_model=AnalysisResponse,
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
    },
    tags=["analysis"],
)
def clarify(
    payload: ClarifyRequest,
    ai_client: AIClientProtocol = Depends(get_ai_client),
) -> AnalysisResponse:
    """Re-analyze a project incorporating new client clarification answers."""
    return run_clarification(payload, ai_client=ai_client)
