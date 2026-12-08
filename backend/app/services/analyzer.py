"""Orchestrator combining AI extraction with deterministic verification, graph, and scoring."""

from app.schemas.ai import AIAnalysisDraft
from app.schemas.api import (
    AnalysisResponse,
    AnalyzeRequest,
    Answer,
    ClarifyRequest,
    Requirement,
)
from app.schemas.validation import validate_analysis_semantics, validate_clarify_request
from app.services.ai_client import AIClientProtocol
from app.services.brief_generator import (
    build_deliverables_checklist,
    build_project_brief,
)
from app.services.conflict_detector import detect_clarification_conflicts
from app.services.evidence_guard import verify_requirements
from app.services.impact_graph import build_dependency_graph
from app.services.prioritizer import prioritize_questions


def _preserve_confirmed_requirements(
    new_requirements: list[Requirement],
    previous_requirements: list[Requirement],
) -> tuple[list[Requirement], list[str]]:
    """Ensure previously confirmed requirements are never silently dropped during ClarifyLoop."""
    warnings: list[str] = []
    prev_confirmed = {
        r.id: r for r in previous_requirements if r.status == "confirmed"
    }
    by_id: dict[str, Requirement] = {}
    merged: list[Requirement] = []

    for req in new_requirements:
        prev = prev_confirmed.get(req.id)
        if prev is not None and req.status == "confirmed":
            # Retain any original evidence alongside new clarification evidence
            seen = {(e.source_type, e.source_id, e.quote) for e in req.evidence}
            combined_ev = list(req.evidence)
            for ev in prev.evidence:
                key = (ev.source_type, ev.source_id, ev.quote)
                if key not in seen:
                    seen.add(key)
                    combined_ev.append(ev)
            req = Requirement(
                id=req.id,
                description=req.description,
                status=req.status,
                evidence=combined_ev,
            )
        by_id[req.id] = req
        merged.append(req)

    for prev_id, prev_req in prev_confirmed.items():
        if prev_id not in by_id:
            merged.append(prev_req)
            warnings.append(
                f"Preserved previously confirmed requirement '{prev_id}' omitted during clarification."
            )

    return merged, warnings


def _assemble_response(
    original_request: str,
    draft: AIAnalysisDraft,
    clarification_history: list[Answer],
    previous_analysis: AnalysisResponse | None = None,
    extra_warnings: list[str] | None = None,
) -> AnalysisResponse:
    """Run deterministic pipeline over an AI draft to produce a contract-compliant response."""
    warnings: list[str] = [
        w.strip() for w in draft.warnings if w and w.strip()
    ]
    if extra_warnings:
        warnings.extend(extra_warnings)

    requirements, ev_warnings = verify_requirements(
        draft.requirements,
        original_request=original_request,
        clarification_history=clarification_history,
    )
    warnings.extend(ev_warnings)

    if previous_analysis is not None:
        requirements, preserve_warnings = _preserve_confirmed_requirements(
            requirements, previous_analysis.requirements
        )
        warnings.extend(preserve_warnings)

    graph, nx_graph, graph_warnings = build_dependency_graph(
        draft.dependency_graph
    )
    warnings.extend(graph_warnings)

    questions, q_warnings = prioritize_questions(
        draft.clarification_questions,
        nx_graph=nx_graph,
    )
    warnings.extend(q_warnings)

    deliverables, deliv_warnings = build_deliverables_checklist(
        draft.confirmed_deliverables,
        requirements=requirements,
        dependency_graph=graph,
        previous_checklist=(
            previous_analysis.deliverables_checklist if previous_analysis else None
        ),
    )
    warnings.extend(deliv_warnings)

    project_title = draft.project_title.strip() or "Untitled Project"
    project_objective = draft.project_objective.strip() or "To be confirmed."

    project_brief = build_project_brief(
        project_title=project_title,
        project_objective=project_objective,
        requirements=requirements,
        deliverables=deliverables,
        dependency_graph=graph,
        brief_sections=draft.brief_sections,
    )

    # Deduplicate warnings while preserving order
    unique_warnings = list(dict.fromkeys(warnings))

    response = AnalysisResponse(
        original_request=original_request,
        project_title=project_title,
        project_objective=project_objective,
        requirements=requirements,
        dependency_graph=graph,
        clarification_questions=questions,
        deliverables_checklist=deliverables,
        project_brief=project_brief,
        warnings=unique_warnings,
        clarification_history=clarification_history,
    )
    validate_analysis_semantics(response)
    return response


def run_analysis(
    request: AnalyzeRequest, ai_client: AIClientProtocol
) -> AnalysisResponse:
    """Execute initial project request analysis."""
    draft = ai_client.analyze_request(request.original_request)
    return _assemble_response(
        original_request=request.original_request,
        draft=draft,
        clarification_history=[],
    )


def run_clarification(
    request: ClarifyRequest, ai_client: AIClientProtocol
) -> AnalysisResponse:
    """Execute stateless clarification round, preserving original request and history."""
    validate_clarify_request(request)

    conflict_warnings = detect_clarification_conflicts(
        request.previous_analysis, request.answers
    )
    draft = ai_client.clarify_request(
        previous_analysis=request.previous_analysis,
        new_answers=request.answers,
    )
    updated_history = [
        *request.previous_analysis.clarification_history,
        *request.answers,
    ]
    return _assemble_response(
        original_request=request.previous_analysis.original_request,
        draft=draft,
        clarification_history=updated_history,
        previous_analysis=request.previous_analysis,
        extra_warnings=conflict_warnings,
    )
