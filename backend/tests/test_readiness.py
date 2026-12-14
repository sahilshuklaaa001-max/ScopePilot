"""Independent checks for deterministic, conservative ScopeGate scoring."""
import json
from copy import deepcopy
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import create_app

SAMPLE = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))


def post(analysis, criteria=None):
    with TestClient(create_app()) as client:
        return client.post('/api/readiness', json={'analysis': analysis, 'acceptance_criteria': criteria or []})


def test_readiness_formula_and_source_backed_criteria():
    initial = post(SAMPLE)
    assert initial.status_code == 200, initial.text
    body = initial.json()
    assert body['score'] == 31
    assert [d['score'] for d in body['dimensions']] == [50, 75, 0, 0, 18]
    assert body['high_impact_decisions'][0]['priority'] == 9
    assert any('acceptance criteria' in blocker for blocker in body['blockers'])
    suggested = {'id': 'criterion-1', 'requirement_id': 'req-booking', 'description': 'A booking is recorded.', 'origin': 'owner_suggested', 'evidence': None}
    assert post(SAMPLE, [suggested]).json()['score'] == 31
    confirmed = {**suggested, 'origin': 'client_confirmed', 'evidence': {'source_type': 'original_request', 'source_id': 'original', 'quote': 'We need a website where customers can book fitness classes.'}}
    assert post(SAMPLE, [confirmed]).json()['score'] == 36
    forged = deepcopy(confirmed)
    forged['evidence']['quote'] = 'Guaranteed within one second.'
    assert post(SAMPLE, [forged]).status_code == 422
    assert post(SAMPLE, [confirmed, confirmed]).status_code == 422


def test_empty_projects_and_recalculation_after_resolution():
    empty = deepcopy(SAMPLE)
    empty.update(requirements=[], clarification_questions=[], clarification_history=[], dependency_graph={'nodes': [], 'edges': []})
    assert post(empty).json()['score'] == 0
    resolved = deepcopy(SAMPLE)
    resolved['clarification_questions'] = [q for q in resolved['clarification_questions'] if q['id'] != 'question-payment']
    resolved['clarification_history'].append({'id': 'answer-1', 'question_id': 'question-payment', 'answer': 'Yes.'})
    result = post(resolved).json()
    assert result['dimensions'][2]['score'] == 50
    assert result['dimensions'][4]['score'] == 54
    assert result['score'] == 45
    assert post(resolved).json() == result


def test_unlinked_criteria_are_preserved_but_do_not_inflate_score():
    criterion = {'id': 'criterion-orphan', 'requirement_id': 'removed-requirement', 'description': 'A check.', 'origin': 'owner_suggested', 'evidence': None}
    result = post(SAMPLE, [criterion]).json()
    assert result['score'] == 31
    assert result['unlinked_criterion_ids'] == ['criterion-orphan']
    assert any('no longer exist' in item for item in result['recommendations'])
