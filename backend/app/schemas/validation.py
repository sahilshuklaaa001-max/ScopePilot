"""Semantic validation helpers enforcing docs/API_CONTRACT.md rules."""

import re

from app.schemas.api import AnalysisResponse, Answer, ClarifyRequest, Evidence

_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


class SemanticValidationError(ValueError):
    """Raised when a payload violates semantic API contract constraints (HTTP 422)."""

    def __init__(self, message: str, code: str = "VALIDATION_ERROR") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def sanitize_id(raw_id: str, fallback_prefix: str, index: int) -> str:
    """Normalize an arbitrary string into a valid contract Id."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", raw_id.strip()).strip("-_")
    if not cleaned or not _ID_PATTERN.match(cleaned):
        return f"{fallback_prefix}-{index}"
    return cleaned


def build_source_map(
    original_request: str, clarification_history: list[Answer]
) -> dict[tuple[str, str], str]:
    """Build lookup mapping (source_type, source_id) -> exact source text."""
    sources: dict[tuple[str, str], str] = {
        ("original_request", "original"): original_request
    }
    for ans in clarification_history:
        sources[("clarification", ans.id)] = ans.answer
    return sources


def is_evidence_valid(
    evidence: Evidence, source_map: dict[tuple[str, str], str]
) -> bool:
    """Return True iff evidence points to a valid source and quote is an exact substring."""
    if evidence.source_type == "original_request" and evidence.source_id != "original":
        return False
    source_text = source_map.get((evidence.source_type, evidence.source_id))
    if source_text is None:
        return False
    return bool(evidence.quote) and evidence.quote in source_text


def _ensure_unique_ids(items: list, entity_name: str) -> set[str]:
    seen: set[str] = set()
    for item in items:
        if item.id in seen:
            raise SemanticValidationError(
                f"Duplicate {entity_name} ID '{item.id}'."
            )
        seen.add(item.id)
    return seen


def validate_analysis_semantics(analysis: AnalysisResponse) -> None:
    """Validate all cross-field semantic rules on an AnalysisResponse."""
    _ensure_unique_ids(analysis.requirements, "requirement")
    node_ids = _ensure_unique_ids(analysis.dependency_graph.nodes, "node")
    _ensure_unique_ids(analysis.dependency_graph.edges, "edge")
    _ensure_unique_ids(analysis.clarification_questions, "question")
    _ensure_unique_ids(analysis.deliverables_checklist, "deliverable")

    history_ids: set[str] = set()
    for ans in analysis.clarification_history:
        if ans.id == "original":
            raise SemanticValidationError(
                "Answer ID 'original' is reserved and cannot be used."
            )
        if ans.id in history_ids:
            raise SemanticValidationError(
                f"Duplicate clarification answer ID '{ans.id}'."
            )
        history_ids.add(ans.id)

    node_by_id = {n.id: n for n in analysis.dependency_graph.nodes}
    for edge in analysis.dependency_graph.edges:
        if edge.source not in node_ids or edge.target not in node_ids:
            raise SemanticValidationError(
                f"Edge '{edge.id}' references unknown node(s)."
            )
        if edge.source == edge.target:
            raise SemanticValidationError(
                f"Edge '{edge.id}' cannot be a self-edge."
            )

    for q in analysis.clarification_questions:
        node = node_by_id.get(q.decision_node_id)
        if node is None or node.type != "decision":
            raise SemanticValidationError(
                f"Question '{q.id}' must reference a valid decision node."
            )

    source_map = build_source_map(
        analysis.original_request, analysis.clarification_history
    )
    for req in analysis.requirements:
        for ev in req.evidence:
            if not is_evidence_valid(ev, source_map):
                raise SemanticValidationError(
                    f"Requirement '{req.id}' contains invalid or unverified evidence."
                )


def validate_clarify_request(payload: ClarifyRequest) -> None:
    """Validate semantic rules for POST /api/clarify."""
    validate_analysis_semantics(payload.previous_analysis)

    existing_answer_ids = {
        ans.id for ans in payload.previous_analysis.clarification_history
    }
    valid_question_ids = {
        q.id for q in payload.previous_analysis.clarification_questions
    }

    for ans in payload.answers:
        if ans.id == "original":
            raise SemanticValidationError(
                "Answer ID 'original' is reserved and cannot be used."
            )
        if ans.id in existing_answer_ids:
            raise SemanticValidationError(
                f"Duplicate answer ID '{ans.id}'."
            )
        existing_answer_ids.add(ans.id)

        if ans.question_id not in valid_question_ids:
            raise SemanticValidationError(
                f"Answer '{ans.id}' references unknown question_id '{ans.question_id}'."
            )
