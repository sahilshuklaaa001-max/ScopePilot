"""Deterministic graph comparisons for explicit hypothetical scenarios."""
from copy import deepcopy
import networkx as nx
from app.schemas.api import AnalysisResponse, Graph
from app.schemas.scenario import Assumption
from app.schemas.validation import SemanticValidationError, validate_analysis_semantics
from app.services.impact_graph import count_reachable_components
from app.services.prioritizer import calculate_priority
from app.services.readiness import calculate_readiness


def _network(graph: Graph) -> nx.DiGraph:
    result = nx.DiGraph()
    result.add_nodes_from((n.id, {'type': n.type}) for n in graph.nodes)
    result.add_edges_from((e.source, e.target) for e in graph.edges)
    return result


def validate_scenario(base: AnalysisResponse, graph: Graph, assumptions: list[Assumption]):
    if len(graph.nodes) > 1000 or len(graph.edges) > 3000:
        raise SemanticValidationError('Scenario graph exceeds the supported size.')
    node_ids = [n.id for n in graph.nodes]
    edge_ids = [e.id for e in graph.edges]
    if len(set(node_ids)) != len(node_ids) or len(set(edge_ids)) != len(edge_ids):
        raise SemanticValidationError('Scenario node and edge IDs must be unique.')
    nodes = {n.id: n for n in graph.nodes}
    base_nodes = {n.id: n for n in base.dependency_graph.nodes}
    if any(node.id in base_nodes and base_nodes[node.id].type != node.type for node in graph.nodes):
        raise SemanticValidationError('Existing node IDs cannot change type.')
    pairs = set()
    for edge in graph.edges:
        if edge.source not in nodes or edge.target not in nodes or edge.source == edge.target:
            raise SemanticValidationError('Scenario edges must connect distinct existing nodes.')
        pair = (edge.source, edge.target)
        if pair in pairs:
            raise SemanticValidationError('Duplicate scenario relationships are not allowed.')
        pairs.add(pair)
    if any(q.decision_node_id not in nodes or nodes[q.decision_node_id].type != 'decision' for q in base.clarification_questions):
        raise SemanticValidationError('Scenario must retain each open question’s decision node.')
    ids = [a.decision_id for a in assumptions]
    if len(ids) != len(set(ids)):
        raise SemanticValidationError('Each decision may have only one assumption per scenario.')
    if any(i not in base_nodes or base_nodes[i].type != 'decision' or i not in nodes for i in ids):
        raise SemanticValidationError('Assumptions must reference decisions in the base and scenario graphs.')


def graph_diff(before: Graph, after: Graph) -> dict:
    def changes(left, right):
        a, b = {n.id: n.model_dump() for n in left}, {n.id: n.model_dump() for n in right}
        return {'added': [b[i] for i in sorted(b.keys() - a.keys())], 'removed': [a[i] for i in sorted(a.keys() - b.keys())], 'modified': [{'before': a[i], 'after': b[i]} for i in sorted(a.keys() & b.keys()) if a[i] != b[i]]}
    return {'components': changes([n for n in before.nodes if n.type == 'component'], [n for n in after.nodes if n.type == 'component']), 'relationships': changes(before.edges, after.edges)}


def _impacts(graph: Graph, decision: str) -> dict:
    network = _network(graph)
    if decision not in network:
        return {'direct': [], 'indirect': []}
    nodes = {n.id: n for n in graph.nodes}
    direct = {i for i in network.successors(decision) if nodes[i].type == 'component'}
    reachable = {i for i in nx.descendants(network, decision) if nodes[i].type == 'component'}
    return {'direct': [nodes[i].model_dump() for i in sorted(direct)], 'indirect': [nodes[i].model_dump() for i in sorted(reachable - direct)]}


def scenario_report(base: AnalysisResponse, graph: Graph, assumptions: list[Assumption]) -> dict:
    validate_scenario(base, graph, assumptions)
    scenario_analysis = base.model_copy(update={'dependency_graph': graph}, deep=True)
    base_score = next(d['score'] for d in calculate_readiness(base, [])['dimensions'] if d['key'] == 'dependencies')
    scenario_score = next(d['score'] for d in calculate_readiness(scenario_analysis, [])['dimensions'] if d['key'] == 'dependencies')
    return {'changes': graph_diff(base.dependency_graph, graph), 'impacts': [{'decision_id': a.decision_id, 'assumption': a.description, 'base': _impacts(base.dependency_graph, a.decision_id), 'scenario': _impacts(graph, a.decision_id)} for a in assumptions], 'dependency_readiness_before': base_score, 'dependency_readiness_after': scenario_score, 'dependency_readiness_delta': scenario_score - base_score}


def apply_graph(analysis: AnalysisResponse, graph: Graph) -> AnalysisResponse:
    updated = deepcopy(analysis.model_dump(mode='json'))
    updated['dependency_graph'] = graph.model_dump(mode='json')
    network = _network(graph)
    for question in updated['clarification_questions']:
        reach = count_reachable_components(network, question['decision_node_id'])
        question['reachable_affected_components'] = reach
        question['priority'] = calculate_priority(question['criticality'], reach)
    updated['clarification_questions'].sort(key=lambda q: (-q['priority'], q['id']))
    warning = 'A hypothetical scenario graph was applied for review. Assumptions and potential dependencies are not confirmed requirements.'
    if warning not in updated['warnings']:
        updated['warnings'].append(warning)
    result = AnalysisResponse.model_validate(updated)
    validate_analysis_semantics(result)
    return result
