"""Strict Pydantic v2 schemas matching docs/API_CONTRACT.md."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

NonEmpty = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]
Id = Annotated[
    str, StringConstraints(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
]


class StrictModel(BaseModel):
    """Base model disallowing additional properties and implicit type coercion."""

    model_config = ConfigDict(extra="forbid", strict=True)


class HealthResponse(StrictModel):
    """Response for GET /health."""

    status: Literal["ok"] = "ok"


class ErrorDetail(StrictModel):
    """Structured error payload."""

    code: NonEmpty
    message: NonEmpty


class ErrorResponse(StrictModel):
    """Standard error envelope for all 4xx/5xx responses."""

    error: ErrorDetail


class AnalyzeRequest(StrictModel):
    """Request body for POST /api/analyze."""

    original_request: NonEmpty


class Answer(StrictModel):
    """Client clarification answer."""

    id: Id
    question_id: Id
    answer: NonEmpty


class Evidence(StrictModel):
    """Exact supporting quotation tied to an immutable source."""

    source_type: Literal["original_request", "clarification"]
    source_id: Id
    quote: NonEmpty


class Requirement(StrictModel):
    """Extracted project requirement with verification status and evidence."""

    id: Id
    description: NonEmpty
    status: Literal["confirmed", "unclear", "missing"]
    evidence: list[Evidence]

    @model_validator(mode="after")
    def validate_evidence_for_status(self) -> "Requirement":
        """Enforce evidence count rules based on requirement status."""
        if self.status == "missing" and len(self.evidence) != 0:
            raise ValueError("Missing requirements must have an empty evidence list.")
        if self.status in ("confirmed", "unclear") and len(self.evidence) < 1:
            raise ValueError(
                "Confirmed and unclear requirements must have at least one evidence item."
            )
        return self


class Node(StrictModel):
    """Dependency graph node representing an unresolved decision or affected component."""

    id: Id
    type: Literal["decision", "component"]
    label: NonEmpty
    description: NonEmpty


class Edge(StrictModel):
    """Directed dependency edge explaining potential downstream impact."""

    id: Id
    source: Id
    target: Id
    explanation: NonEmpty


class Graph(StrictModel):
    """Directed dependency graph."""

    nodes: list[Node]
    edges: list[Edge]


class Question(StrictModel):
    """Prioritised client clarification question linked to a decision node."""

    id: Id
    question: NonEmpty
    decision_node_id: Id
    criticality: int = Field(ge=1, le=3)
    reachable_affected_components: int = Field(ge=0)
    priority: int = Field(ge=2, le=11)


class Deliverable(StrictModel):
    """Proposed deliverable checklist item."""

    id: Id
    description: NonEmpty
    completed: bool = False


class AnalysisResponse(StrictModel):
    """Complete analysis or clarification response."""

    original_request: NonEmpty
    project_title: NonEmpty
    project_objective: NonEmpty
    requirements: list[Requirement]
    dependency_graph: Graph
    clarification_questions: list[Question]
    deliverables_checklist: list[Deliverable]
    project_brief: NonEmpty
    warnings: list[NonEmpty]
    clarification_history: list[Answer]


class ClarifyRequest(StrictModel):
    """Request body for POST /api/clarify."""

    previous_analysis: AnalysisResponse
    answers: list[Answer] = Field(min_length=1)
