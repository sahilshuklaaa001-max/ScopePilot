"""Stateless readiness calculation shared by demo and live workspaces."""
from fastapi import APIRouter, Response
from pydantic import Field
from app.schemas.api import AnalysisResponse, StrictModel
from app.schemas.readiness import AcceptanceCriterion
from app.services.readiness import calculate_readiness

router = APIRouter(tags=['ScopeGate'])


class ReadinessRequest(StrictModel):
    analysis: AnalysisResponse
    acceptance_criteria: list[AcceptanceCriterion] = Field(default_factory=list, max_length=1000)


@router.post('/api/readiness')
def readiness(payload: ReadinessRequest, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return calculate_readiness(payload.analysis, payload.acceptance_criteria)
