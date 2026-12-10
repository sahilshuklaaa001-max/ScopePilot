"""Orchestrator combining AI extraction with deterministic verification, graph, and scoring."""

import re

from app.schemas.ai import AIAnalysisDraft, AIGraphDraft, AIQuestionDraft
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
from app.services.evidence_guard import verify_requirements, _content_stems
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
        if prev is not None and (req.description != prev.description or req.status != "confirmed"):
            warnings.append(f"Preserved previously confirmed requirement '{req.id}'; proposed revision requires review.")
            req = prev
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
    new_answers: list[Answer] | None = None,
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

    if previous_analysis is not None and extra_warnings:
        prior_confirmed_ids = {r.id for r in previous_analysis.requirements if r.status == "confirmed"}
        safe_requirements = []
        for req in requirements:
            if req.id not in prior_confirmed_ids and req.status == "confirmed" and any(e.source_type == "clarification" for e in req.evidence):
                req = req.model_copy(update={"status": "unclear"})
                warnings.append(f"Requirement '{req.id}' requires review because clarification conflicts were detected.")
            safe_requirements.append(req)
        requirements = safe_requirements

    resolved_nodes: set[str] = set()
    resolved_questions: set[str] = set()
    if previous_analysis is not None and not extra_warnings:
        for answer in new_answers or []:
            q = next((q for q in previous_analysis.clarification_questions if q.id == answer.question_id), None)
            node = next((n for n in previous_analysis.dependency_graph.nodes if q and n.id == q.decision_node_id), None)
            if not node or not q:
                continue
            # Require a substantive answer, explicit exact answer evidence in
            # the new draft, and both terms of the decision label in that answer.
            label_terms, answer_terms = _content_stems(node.label), _content_stems(answer.answer)
            matched = sum(any(x.startswith(y) or y.startswith(x) for y in answer_terms if min(len(x), len(y)) >= 3) for x in label_terms)
            uncertain = re.search(r"\b(?:maybe|perhaps|might|may|unsure|undecided|depends|if|unknown|whether|consider|question|yet|know)\b|\?", answer.answer, re.I)
            cited = any(e.source_type == 'clarification' and e.source_id == answer.id and e.quote == answer.answer for r in requirements for e in r.evidence)
            question_terms = _content_stems(q.question)
            shared = {term for term in answer_terms if len(term) >= 3 and any(term.startswith(qt) or qt.startswith(term) for qt in question_terms if len(qt) >= 3)}
            # A cited full answer can address the wording of a question even
            # when the graph's short label uses different terminology.
            addressed = (len(label_terms) >= 2 and matched == len(label_terms)) or len(shared) >= 3
            if addressed and cited and not uncertain:
                resolved_nodes.add(node.id)
                resolved_questions.add(q.id)
        resolved_nodes = {node_id for node_id in resolved_nodes if all(q.id in resolved_questions for q in previous_analysis.clarification_questions if q.decision_node_id == node_id)}
    if previous_analysis is not None:
        requirements, preserve_warnings = _preserve_confirmed_requirements(
            requirements, previous_analysis.requirements
        )
        warnings.extend(preserve_warnings)

    graph, nx_graph, graph_warnings = build_dependency_graph(
        draft.dependency_graph
    )
    warnings.extend(graph_warnings)

    if previous_analysis is not None:
        # Omission is not proof of resolution. Preserve prior graph objects and
        # questions until an explicit, reviewable resolution mechanism exists.
        previous_graph = previous_analysis.dependency_graph
        merged_nodes = {n.id: n.model_dump() for n in graph.nodes}
        merged_nodes.update({n.id: n.model_dump() for n in previous_graph.nodes if n.id not in resolved_nodes})
        for node_id in resolved_nodes:
            merged_nodes.pop(node_id, None)
        merged_edges = {e.id: e.model_dump() for e in graph.edges}
        merged_edges.update({e.id: e.model_dump() for e in previous_graph.edges if e.source not in resolved_nodes and e.target not in resolved_nodes})
        merged_edges = {k: e for k, e in merged_edges.items() if e['source'] not in resolved_nodes and e['target'] not in resolved_nodes}
        graph, nx_graph, merge_warnings = build_dependency_graph(AIGraphDraft(nodes=list(merged_nodes.values()), edges=list(merged_edges.values())))
        warnings.extend(merge_warnings)
        warnings.append("Prior dependency decisions and questions were retained for review; omission does not prove resolution.")

    draft_questions = list(draft.clarification_questions)
    if previous_analysis is not None:
        by_id = {q.id: q for q in draft_questions}
        by_id.update({q.id: AIQuestionDraft(id=q.id, question=q.question, decision_node_id=q.decision_node_id, criticality=q.criticality) for q in previous_analysis.clarification_questions if q.id not in resolved_questions})
        for question_id in resolved_questions:
            by_id.pop(question_id, None)
        draft_questions = list(by_id.values())
    questions, q_warnings = prioritize_questions(
        draft_questions,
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
    source_texts = [original_request, *(a.answer for a in clarification_history)]
    if project_objective != "To be confirmed." and not any(project_objective in text for text in source_texts):
        project_objective = "To be confirmed."
        warnings.append("Project objective was not directly quoted from a client source and requires review.")

    project_brief = build_project_brief(
        project_title=project_title,
        project_objective=project_objective,
        requirements=requirements,
        deliverables=deliverables,
        dependency_graph=graph,
        brief_sections=draft.brief_sections,
        source_texts=source_texts,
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
        new_answers=request.answers,
    )
