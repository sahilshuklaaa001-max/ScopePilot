"""Deterministic version comparison and evidence-preserving decision reopening."""
from copy import deepcopy
import networkx as nx

from app.project_store.routes import Snapshot
from app.schemas.validation import validate_analysis_semantics
from app.services.impact_graph import count_reachable_components
from app.services.prioritizer import calculate_priority


class VersionConflict(ValueError):
    pass


def _items_diff(before: list[dict], after: list[dict]) -> dict:
    left, right = {item['id']: item for item in before}, {item['id']: item for item in after}
    return {
        'added': [right[key] for key in sorted(right.keys() - left.keys())],
        'removed': [left[key] for key in sorted(left.keys() - right.keys())],
        'modified': [{'before': left[key], 'after': right[key]} for key in sorted(left.keys() & right.keys()) if left[key] != right[key]],
    }


def compare_snapshots(before: Snapshot, after: Snapshot) -> dict:
    left, right = before.model_dump(mode='json'), after.model_dump(mode='json')
    a, b = left['analysis'], right['analysis']
    return {
        'requirements': _items_diff(a['requirements'], b['requirements']),
        'questions': _items_diff(a['clarification_questions'], b['clarification_questions']),
        'nodes': _items_diff(a['dependency_graph']['nodes'], b['dependency_graph']['nodes']),
        'edges': _items_diff(a['dependency_graph']['edges'], b['dependency_graph']['edges']),
        'deliverables': _items_diff(a['deliverables_checklist'], b['deliverables_checklist']),
        'acceptance_criteria': _items_diff(left['acceptance_criteria'], right['acceptance_criteria']),
        'objective_changed': a['project_objective'] != b['project_objective'],
        'brief_changed': left['editable_brief'] != right['editable_brief'],
        'clarification_history_changed': a['clarification_history'] != b['clarification_history'],
    }


def reopen_question(current: Snapshot, historical: Snapshot, question_id: str) -> Snapshot:
    result = deepcopy(current.model_dump(mode='json'))
    previous = historical.model_dump(mode='json')['analysis']
    analysis = result['analysis']
    question = next((q for q in previous['clarification_questions'] if q['id'] == question_id), None)
    if question is None:
        raise VersionConflict('Question was not present in the selected historical version.')
    if any(q['id'] == question_id or q['decision_node_id'] == question['decision_node_id'] for q in analysis['clarification_questions']):
        raise VersionConflict('This question or decision is already open.')

    old_graph, graph = previous['dependency_graph'], analysis['dependency_graph']
    nx_old = nx.DiGraph()
    nx_old.add_nodes_from(n['id'] for n in old_graph['nodes'])
    nx_old.add_edges_from((e['source'], e['target']) for e in old_graph['edges'])
    decision_id = question['decision_node_id']
    if decision_id not in nx_old:
        raise VersionConflict('The historical decision is unavailable.')
    reachable = nx.descendants(nx_old, decision_id) | {decision_id}
    nodes = {node['id']: node for node in graph['nodes']}
    for node in old_graph['nodes']:
        if node['id'] not in reachable:
            continue
        if node['id'] in nodes and nodes[node['id']] != node:
            raise VersionConflict(f"Node '{node['id']}' differs between versions; review it manually.")
        if node['id'] not in nodes:
            graph['nodes'].append(node)
            nodes[node['id']] = node
    edges = {edge['id']: edge for edge in graph['edges']}
    pairs = {(edge['source'], edge['target']) for edge in graph['edges']}
    for edge in old_graph['edges']:
        if edge['source'] not in reachable or edge['target'] not in reachable:
            continue
        if edge['id'] in edges and edges[edge['id']] != edge:
            raise VersionConflict(f"Edge '{edge['id']}' differs between versions; review it manually.")
        if edge['id'] not in edges and (edge['source'], edge['target']) not in pairs:
            graph['edges'].append(edge)
            edges[edge['id']] = edge
            pairs.add((edge['source'], edge['target']))
    analysis['clarification_questions'].append(question)
    current_graph = nx.DiGraph()
    current_graph.add_nodes_from((n['id'], {'type': n['type']}) for n in graph['nodes'])
    current_graph.add_edges_from((e['source'], e['target']) for e in graph['edges'])
    for q in analysis['clarification_questions']:
        count = count_reachable_components(current_graph, q['decision_node_id'])
        q['reachable_affected_components'] = count
        q['priority'] = calculate_priority(q['criticality'], count)
    analysis['clarification_questions'].sort(key=lambda q: (-q['priority'], q['id']))
    warning = 'A historical decision was reopened for review. Existing requirements and the edited brief were not changed automatically.'
    if warning not in analysis['warnings']:
        analysis['warnings'].append(warning)
    result['question_labels'][question_id] = question['question']
    updated = Snapshot.model_validate(result)
    validate_analysis_semantics(updated.analysis)
    return updated
