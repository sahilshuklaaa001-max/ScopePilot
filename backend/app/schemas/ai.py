"""Internal structured output schemas for LLM requirement extraction."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AIDraftModel(BaseModel):
    """Base model for AI structured outputs."""

    model_config = ConfigDict(extra="ignore")


class AIEvidenceDraft(AIDraftModel):
    """Evidence quotation proposed by the AI."""

    source_type: Literal["original_request", "clarification"] = "original_request"
    source_id: str = "original"
    quote: str = ""


class AIRequirementDraft(AIDraftModel):
    """Requirement extracted by the AI before deterministic EvidenceGuard verification."""

    id: str
    description: str
    status: Literal["confirmed", "unclear", "missing"]
    evidence: list[AIEvidenceDraft] = Field(default_factory=list)


class AINodeDraft(AIDraftModel):
    """Graph node proposed by the AI."""

    id: str
    type: Literal["decision", "component"]
    label: str
    description: str


class AIEdgeDraft(AIDraftModel):
    """Graph edge proposed by the AI."""

    id: str
    source: str
    target: str
    explanation: str


class AIGraphDraft(AIDraftModel):
    """Dependency graph proposed by the AI before NetworkX processing."""

    nodes: list[AINodeDraft] = Field(default_factory=list)
    edges: list[AIEdgeDraft] = Field(default_factory=list)


class AIQuestionDraft(AIDraftModel):
    """Clarification question proposed by the AI before deterministic scoring."""

    id: str
    question: str
    decision_node_id: str
    criticality: int = Field(default=2)


class AIDeliverableDraft(AIDraftModel):
    """Deliverable proposed by the AI from confirmed requirements."""

    id: str
    description: str


class AIBriefSections(AIDraftModel):
    """Structured brief fields extracted by the AI; unconfirmed fields should be None."""

    constraints: str | None = None
    timeline: str | None = None
    budget: str | None = None
    client_responsibilities: str | None = None
    acceptance_criteria: str | None = None
    summary_note: str | None = None


class AIAnalysisDraft(AIDraftModel):
    """Complete structured output expected from the LLM."""

    project_title: str
    project_objective: str
    requirements: list[AIRequirementDraft] = Field(default_factory=list)
    dependency_graph: AIGraphDraft = Field(default_factory=AIGraphDraft)
    clarification_questions: list[AIQuestionDraft] = Field(default_factory=list)
    confirmed_deliverables: list[AIDeliverableDraft] = Field(default_factory=list)
    brief_sections: AIBriefSections = Field(default_factory=AIBriefSections)
    warnings: list[str] = Field(default_factory=list)
