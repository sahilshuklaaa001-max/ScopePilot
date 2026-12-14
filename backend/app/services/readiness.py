"""Transparent, deterministic readiness heuristics; scores are not probabilities."""
import networkx as nx
from app.schemas.api import AnalysisResponse
from app.schemas.readiness import AcceptanceCriterion, validate_criteria
from app.schemas.validation import build_source_map, is_evidence_valid, validate_analysis_semantics
from app.services.impact_graph import count_reachable_components
from app.services.prioritizer import calculate_priority


def _percent(numerator: int, denominator: int) -> int:
    return (100 * numerator // denominator) if denominator else 0


def calculate_readiness(analysis: AnalysisResponse, criteria: list[AcceptanceCriterion]) -> dict:
    validate_analysis_semantics(analysis)
    validate_criteria(criteria, analysis)
    requirements = analysis.requirements
    total = len(requirements)
    confirmed = [r for r in requirements if r.status == 'confirmed']
    sources = build_source_map(analysis.original_request, analysis.clarification_history)
    evidenced = [r for r in requirements if r.evidence and all(is_evidence_valid(e, sources) for e in r.evidence)]
    open_ids = {q.id for q in analysis.clarification_questions}
    known_ids = open_ids | {a.question_id for a in analysis.clarification_history}
    resolved_ids = known_ids - open_ids
    criteria_req_ids = {c.requirement_id for c in criteria if c.origin == 'client_confirmed'}
    covered = [r for r in confirmed if r.id in criteria_req_ids]

    graph = nx.DiGraph()
    graph.add_nodes_from((n.id, {'type': n.type}) for n in analysis.dependency_graph.nodes)
    graph.add_edges_from((e.source, e.target) for e in analysis.dependency_graph.edges)
    questions = []
    for q in analysis.clarification_questions:
        count = count_reachable_components(graph, q.decision_node_id)
        questions.append({'id': q.id, 'question': q.question, 'decision_node_id': q.decision_node_id, 'criticality': q.criticality, 'affected_components': count, 'priority': calculate_priority(q.criticality, count)})
    questions.sort(key=lambda q: (-q['priority'], q['id']))
    # No graph/decision information is not evidence of low dependency risk.
    risk_score = (100 * (11 - questions[0]['priority']) // 11) if questions else (100 if known_ids else 0)
    if total == 0:
        risk_score = 0
    dimensions = [
        {'key': 'completeness', 'label': 'Requirement completeness', 'score': _percent(len(confirmed), total), 'weight': 30, 'explanation': f'{len(confirmed)} of {total} identified requirements are confirmed.'},
        {'key': 'evidence', 'label': 'Evidence coverage', 'score': _percent(len(evidenced), total), 'weight': 20, 'explanation': f'{len(evidenced)} of {total} identified requirements have exact source quotations. A match does not verify interpretation.'},
        {'key': 'decisions', 'label': 'Decision resolution', 'score': _percent(len(resolved_ids), len(known_ids)), 'weight': 20, 'explanation': f'{len(resolved_ids)} of {len(known_ids)} identified question IDs have prior answers and are not currently open. No identified decisions scores zero.'},
        {'key': 'acceptance', 'label': 'Acceptance criteria coverage', 'score': _percent(len(covered), total), 'weight': 20, 'explanation': f'{len(covered)} of {total} requirements are confirmed and have a client-confirmed, source-matched criterion. Suggested criteria do not count.'},
        {'key': 'dependencies', 'label': 'Dependency risk', 'score': risk_score, 'weight': 10, 'explanation': 'For open questions: floor(100 × (11 − highest recalculated priority) / 11). With no open questions, score 100 only when decision history exists; otherwise 0.'},
    ]
    blockers = []
    recommendations = []
    if not total:
        blockers.append('No requirements have been identified.')
        recommendations.append('Analyze a client request and review the extracted requirements.')
    unresolved = [r for r in requirements if r.status != 'confirmed']
    if unresolved:
        blockers.append(f'{len(unresolved)} requirements are unclear or missing.')
        recommendations.append('Clarify each unclear or missing requirement before treating it as agreed scope.')
    if questions:
        blockers.append(f'{len(questions)} client questions remain open.')
        recommendations.append('Address the highest-priority open decisions with the client.')
    if len(evidenced) < total:
        recommendations.append('Find exact source evidence for requirements where available; do not invent quotations.')
    if len(covered) < total:
        blockers.append(f'{total - len(covered)} requirements lack source-backed, client-confirmed acceptance criteria.')
        recommendations.append('Define measurable acceptance criteria and obtain source-backed client confirmation.')
    if not known_ids:
        recommendations.append('Review whether important decisions have been identified; none are recorded.')
    unknown = sorted({c.requirement_id for c in criteria} - {r.id for r in requirements})
    if unknown:
        recommendations.append('Review criteria linked to requirements that no longer exist in this version.')
    score = sum(d['score'] * d['weight'] for d in dimensions) // 100
    return {'score': score, 'dimensions': dimensions, 'blockers': blockers, 'recommendations': recommendations, 'high_impact_decisions': [q for q in questions if q['priority'] >= 7], 'unlinked_criterion_ids': [c.id for c in criteria if c.requirement_id in unknown]}
