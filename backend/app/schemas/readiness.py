"""Requirement-linked, explicitly attributed acceptance criteria."""
from typing import Literal
from pydantic import Field, model_validator
from app.schemas.api import AnalysisResponse, Evidence, Id, NonEmpty, StrictModel
from app.schemas.validation import SemanticValidationError, build_source_map, is_evidence_valid


class AcceptanceCriterion(StrictModel):
    id: Id
    requirement_id: Id
    description: NonEmpty = Field(max_length=2000)
    origin: Literal['owner_suggested', 'client_confirmed']
    evidence: Evidence | None = None

    @model_validator(mode='after')
    def evidence_matches_origin(self):
        if self.origin == 'client_confirmed' and self.evidence is None:
            raise ValueError('Client-confirmed criteria require supporting source evidence.')
        if self.origin == 'owner_suggested' and self.evidence is not None:
            raise ValueError('Suggested criteria do not have client-confirmed evidence.')
        return self


def validate_criteria(criteria: list[AcceptanceCriterion], analysis: AnalysisResponse):
    seen = set()
    sources = build_source_map(analysis.original_request, analysis.clarification_history)
    for criterion in criteria:
        if criterion.id in seen:
            raise SemanticValidationError(f"Duplicate acceptance criterion ID '{criterion.id}'.")
        seen.add(criterion.id)
        if criterion.evidence and not is_evidence_valid(criterion.evidence, sources):
            raise SemanticValidationError(f"Acceptance criterion '{criterion.id}' has unverified source evidence.")
