import json
from pathlib import Path
import pytest
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.main import create_app
from app.project_store.database import engine
from app.config import get_settings
from alembic import command
from alembic.config import Config


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATABASE_URL', f'sqlite:///{(tmp_path / "projects.db").as_posix()}')
    monkeypatch.setenv('COOKIE_SECURE', 'false')
    get_settings.cache_clear()
    engine.cache_clear()
    command.upgrade(Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini')), 'head')
    with TestClient(create_app()) as test_client:
        yield test_client
    engine().dispose()
    engine.cache_clear()
    get_settings.cache_clear()


def test_project_owner_and_immutable_versions(client):
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    snapshot = {'analysis': analysis, 'editable_brief': 'My draft', 'question_labels': {'question-1': 'What should happen?'}, 'request_draft': 'A later request draft', 'acceptance_criteria': [{'id': 'criterion-1', 'requirement_id': 'req-booking', 'description': 'Booking is recorded.', 'origin': 'owner_suggested', 'evidence': None}]}
    created = client.post('/api/projects', json=snapshot)
    assert created.status_code == 201, created.text
    body = created.json()
    project_id = body['version']['project_id']
    assert 'owner_token' not in body
    assert 'HttpOnly' in created.headers['set-cookie']
    token = client.cookies.get('scopepilot_owner')
    assert client.get(f'/api/projects/{project_id}', headers={'X-Project-Owner': 'wrong'}).status_code == 404
    assert client.get(f'/api/projects/{project_id}', headers={'X-Project-Owner': 'wrong'}).status_code == 404
    owner = {'X-Project-Owner': token}
    assert client.get(f'/api/projects/{project_id}', headers=owner).json()['snapshot']['editable_brief'] == 'My draft'
    assert client.post(f'/api/projects/{project_id}/versions', headers={'Origin': 'https://evil.example'}, json={'expected_version': 1, 'snapshot': snapshot}).status_code == 403
    snapshot['editable_brief'] = 'Updated draft'
    updated = client.post(f'/api/projects/{project_id}/versions', headers=owner, json={'expected_version': 1, 'snapshot': snapshot})
    assert updated.status_code == 201, updated.text
    assert updated.json()['number'] == 2
    history = client.get(f'/api/projects/{project_id}/versions', headers=owner).json()
    assert [v['number'] for v in history] == [1, 2]
    assert history[0]['snapshot']['editable_brief'] == 'My draft'
    assert history[0]['snapshot']['question_labels'] == {'question-1': 'What should happen?'}
    assert history[0]['snapshot']['request_draft'] == 'A later request draft'
    assert history[0]['snapshot']['acceptance_criteria'][0]['origin'] == 'owner_suggested'
    assert history[0]['snapshot']['analysis']['original_request'] == analysis['original_request']
    assert client.get(f'/api/projects/{project_id}/versions', headers={'X-Project-Owner': 'wrong'}).status_code == 404
    assert client.post(f'/api/projects/{project_id}/versions', headers=owner, json={'expected_version': 1, 'snapshot': snapshot}).status_code == 409
    assert client.get(f'/api/projects/{project_id}', headers=owner).json()['snapshot']['editable_brief'] == 'Updated draft'
    snapshot['analysis']['original_request'] = 'Changed source'
    assert client.post(f'/api/projects/{project_id}/versions', headers=owner, json={'expected_version': 2, 'snapshot': snapshot}).status_code == 422


def test_secure_same_site_owner_cookie(client, monkeypatch):
    monkeypatch.setenv('COOKIE_SECURE', 'true')
    monkeypatch.setenv('COOKIE_SAMESITE', 'lax')
    get_settings.cache_clear()
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    response = client.post('/api/projects', json={'analysis': analysis, 'editable_brief': 'Demo'})
    cookie = response.headers['set-cookie'].lower()
    assert response.status_code == 201
    assert 'httponly' in cookie and 'secure' in cookie and 'samesite=lax' in cookie


def test_concurrent_saves_only_one_succeeds(client):
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    snapshot = {'analysis': analysis, 'editable_brief': 'Original', 'is_demo': True}
    data = client.post('/api/projects', json=snapshot).json()
    project = data['version']['project_id']
    headers = {'X-Project-Owner': client.cookies.get('scopepilot_owner')}
    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(lambda _: client.post(f'/api/projects/{project}/versions', headers=headers, json={'expected_version': 1, 'snapshot': snapshot}).status_code, range(2)))
    assert sorted(responses) == [201, 409]
    snapshot['is_demo'] = False
    assert client.post(f'/api/projects/{project}/versions', headers=headers, json={'expected_version': 2, 'snapshot': snapshot}).status_code == 422


def test_review_link_security_actions_and_stale_versions(client):
    from datetime import datetime, timedelta, timezone
    from app.project_store.database import session_factory
    from app.project_store.models import ReviewLink
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    snapshot = {'analysis': analysis, 'editable_brief': 'Draft', 'is_demo': True}
    project = client.post('/api/projects', json=snapshot).json()['version']['project_id']
    owner = {'X-Project-Owner': client.cookies.get('scopepilot_owner')}
    base = f'/api/projects/{project}/review-links'
    assert client.post(base, headers={'X-Project-Owner': 'wrong'}, json={'version_number': 1}).status_code == 404
    created = client.post(base, headers=owner, json={'version_number': 1})
    assert created.status_code == 201, created.text
    link = created.json()
    reviewer = {'X-Review-Token': link['token']}
    with session_factory()() as session:
        assert session.get(ReviewLink, link['id']).token_digest != link['token']
    path = f"/api/reviews/{link['id']}"
    assert client.get(path).status_code == 404
    assert client.get(path, headers={'X-Review-Token': 'wrong'}).status_code == 404
    assert client.get(path, headers=reviewer).json()['version']['number'] == 1
    assert 'token' not in str(client.get(base, headers=owner).json())
    approve = {'requirement_id': 'req-booking', 'action': 'approve'}
    with ThreadPoolExecutor(max_workers=2) as executor:
        repeated = list(executor.map(lambda _: client.post(path + '/actions', headers=reviewer, json=approve), range(2)))
    assert [r.status_code for r in repeated] == [200, 200]
    assert repeated[0].json()['id'] == repeated[1].json()['id']
    assert client.post(path + '/actions', headers=reviewer, json={**approve, 'action': 'request_revision', 'comment': 'Change it'}).status_code == 409
    assert client.post(path + '/actions', headers=reviewer, json={'requirement_id': 'req-payment', 'action': 'approve'}).status_code == 422
    assert client.post(path + '/actions', headers=reviewer, json={'requirement_id': 'req-payment', 'action': 'request_revision'}).status_code == 422
    assert client.post(f"{base}/{link['id']}/baseline", headers=owner).status_code == 409
    assert client.post(f'/api/projects/{project}/versions', headers=owner, json={'expected_version': 1, 'snapshot': snapshot}).status_code == 201
    assert not client.get(path, headers=reviewer).json()['is_current']
    assert client.post(path + '/actions', headers=reviewer, json=approve).status_code == 409
    assert client.post(f"{base}/{link['id']}/baseline", headers=owner).status_code == 409
    assert client.post(f"{base}/{link['id']}/revoke", headers=owner).status_code == 200
    assert client.get(path, headers=reviewer).status_code == 404
    second = client.post(base, headers=owner, json={'version_number': 2}).json()
    with session_factory().begin() as session:
        session.get(ReviewLink, second['id']).expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert client.get(f"/api/reviews/{second['id']}", headers={'X-Review-Token': second['token']}).status_code == 404


def test_review_baseline_requires_every_confirmed_requirement(client):
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    analysis['requirements'] = analysis['requirements'][:2]
    analysis['clarification_questions'] = []
    snapshot = {'analysis': analysis, 'editable_brief': 'Draft'}
    project = client.post('/api/projects', json=snapshot).json()['version']['project_id']
    owner = {'X-Project-Owner': client.cookies.get('scopepilot_owner')}
    base = f'/api/projects/{project}/review-links'
    link = client.post(base, headers=owner, json={'version_number': 1}).json()
    reviewer = {'X-Review-Token': link['token']}
    action_path = f"/api/reviews/{link['id']}/actions"
    baseline_path = f"{base}/{link['id']}/baseline"
    assert client.post(baseline_path, headers=owner).status_code == 409
    for requirement in analysis['requirements']:
        assert client.post(action_path, headers=reviewer, json={'requirement_id': requirement['id'], 'action': 'approve'}).status_code == 200
    baseline = client.post(baseline_path, headers=owner)
    assert baseline.status_code == 200, baseline.text
    assert client.post(baseline_path, headers=owner).json()['id'] == baseline.json()['id']
    assert client.get(f'/api/projects/{project}/baselines', headers=owner).json()[0]['version_number'] == 1
    assert client.get(f'/api/projects/{project}/baselines', headers={'X-Project-Owner': 'wrong'}).status_code == 404


def test_compare_and_reopen_historical_decision_preserves_unrelated_data(client):
    from copy import deepcopy
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    original = {'analysis': analysis, 'editable_brief': 'Preserve this edited brief', 'is_demo': True}
    project = client.post('/api/projects', json=original).json()['version']['project_id']
    owner = {'X-Project-Owner': client.cookies.get('scopepilot_owner')}
    current = deepcopy(original)
    data = current['analysis']
    data['clarification_questions'] = [q for q in data['clarification_questions'] if q['id'] != 'question-payment']
    data['dependency_graph']['nodes'] = [n for n in data['dependency_graph']['nodes'] if n['id'] != 'decision-payment']
    data['dependency_graph']['edges'] = [e for e in data['dependency_graph']['edges'] if e['source'] != 'decision-payment']
    data['clarification_history'].append({'id': 'answer-payment', 'question_id': 'question-payment', 'answer': 'Yes, online payments are needed.'})
    assert client.post(f'/api/projects/{project}/versions', headers=owner, json={'expected_version': 1, 'snapshot': current}).status_code == 201
    comparison = client.get(f'/api/projects/{project}/compare?from_version=1&to_version=2', headers=owner)
    assert comparison.status_code == 200
    assert comparison.json()['questions']['removed'][0]['id'] == 'question-payment'
    assert comparison.json()['clarification_history_changed']
    endpoint = f'/api/projects/{project}/reopen-decision'
    payload = {'expected_version': 2, 'source_version': 1, 'question_id': 'question-payment'}
    assert client.post(endpoint, headers={'X-Project-Owner': 'wrong'}, json=payload).status_code == 404
    reopened = client.post(endpoint, headers=owner, json=payload)
    assert reopened.status_code == 201, reopened.text
    result = reopened.json()['snapshot']
    assert result['editable_brief'] == current['editable_brief']
    assert result['analysis']['requirements'] == current['analysis']['requirements']
    assert result['analysis']['clarification_history'] == current['analysis']['clarification_history']
    question = next(q for q in result['analysis']['clarification_questions'] if q['id'] == 'question-payment')
    assert question['reachable_affected_components'] == 3 and question['priority'] == 9
    assert any(q['id'] == 'question-cancellation' for q in result['analysis']['clarification_questions'])
    assert result['question_labels']['question-payment'] == question['question']
    versions = client.get(f'/api/projects/{project}/versions', headers=owner).json()
    assert versions[1]['snapshot']['analysis'] == current['analysis']
    assert client.post(endpoint, headers=owner, json=payload).status_code == 409
    assert client.post(endpoint, headers=owner, json={**payload, 'expected_version': 3}).status_code == 409


def test_reopen_handles_cycles_and_refuses_changed_node_ids():
    from copy import deepcopy
    from app.project_store.routes import Snapshot
    from app.project_store.version_ops import VersionConflict, reopen_question
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    graph = analysis['dependency_graph']
    graph['edges'].append({'id': 'edge-cycle', 'source': 'component-confirmation', 'target': 'decision-payment', 'explanation': 'Historical cycle.'})
    graph['edges'].append({'id': 'edge-duplicate', 'source': 'decision-payment', 'target': 'component-checkout', 'explanation': 'Duplicate potential relationship.'})
    old = Snapshot.model_validate({'analysis': analysis, 'editable_brief': 'Draft'})
    new = deepcopy(old.model_dump(mode='json'))
    new['analysis']['clarification_questions'] = [q for q in new['analysis']['clarification_questions'] if q['id'] != 'question-payment']
    new['analysis']['dependency_graph']['nodes'] = [n for n in new['analysis']['dependency_graph']['nodes'] if n['id'] != 'decision-payment']
    new['analysis']['dependency_graph']['edges'] = [e for e in new['analysis']['dependency_graph']['edges'] if e['source'] != 'decision-payment' and e['target'] != 'decision-payment']
    reopened = reopen_question(Snapshot.model_validate(new), old, 'question-payment')
    question = next(q for q in reopened.analysis.clarification_questions if q.id == 'question-payment')
    assert question.reachable_affected_components == 3
    pairs = [(e.source, e.target) for e in reopened.analysis.dependency_graph.edges]
    assert len(pairs) == len(set(pairs))
    next(n for n in new['analysis']['dependency_graph']['nodes'] if n['id'] == 'component-checkout')['description'] = 'Changed since the historical version.'
    with pytest.raises(VersionConflict, match='differs between versions'):
        reopen_question(Snapshot.model_validate(new), old, 'question-payment')


def test_scenarios_are_isolated_comparable_and_applied_as_new_version(client):
    from copy import deepcopy
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    snapshot = {'analysis': analysis, 'editable_brief': 'Human edited brief', 'is_demo': True}
    project = client.post('/api/projects', json=snapshot).json()['version']['project_id']
    owner = {'X-Project-Owner': client.cookies.get('scopepilot_owner')}
    endpoint = f'/api/projects/{project}/scenarios'
    graph = deepcopy(analysis['dependency_graph'])
    graph['nodes'].append({'id': 'component-invoice', 'type': 'component', 'label': 'Invoice', 'description': 'Potential invoice flow.'})
    graph['nodes'].append({'id': 'component-isolated', 'type': 'component', 'label': 'Unconnected', 'description': 'No recorded relationship.'})
    next(n for n in graph['nodes'] if n['id'] == 'component-checkout')['description'] = 'A revised hypothetical checkout.'
    graph['edges'].append({'id': 'edge-invoice', 'source': 'component-checkout', 'target': 'component-invoice', 'explanation': 'Checkout could produce an invoice.'})
    graph['edges'].append({'id': 'edge-cycle', 'source': 'component-invoice', 'target': 'decision-payment', 'explanation': 'Invoice choice could affect payment.'})
    payload = {'base_version': 1, 'name': 'Invoices', 'assumptions': [{'decision_id': 'decision-payment', 'description': 'Suppose invoices are required.'}], 'graph': graph}
    assert client.post(endpoint, headers={'X-Project-Owner': 'wrong'}, json=payload).status_code == 404
    one = client.post(endpoint, headers=owner, json=payload)
    assert one.status_code == 201, one.text
    scenario = one.json()
    assert {n['id'] for n in scenario['report']['changes']['components']['added']} == {'component-invoice', 'component-isolated'}
    assert scenario['report']['changes']['components']['modified'][0]['after']['id'] == 'component-checkout'
    impacts = scenario['report']['impacts'][0]['scenario']
    assert 'component-invoice' in [n['id'] for n in impacts['indirect']]
    assert len({n['id'] for n in impacts['direct'] + impacts['indirect']}) == 4
    other = deepcopy(payload)
    other['name'] = 'No refund model'
    other['graph'] = deepcopy(analysis['dependency_graph'])
    other['graph']['nodes'] = [n for n in other['graph']['nodes'] if n['id'] != 'component-refund']
    other['graph']['edges'] = [e for e in other['graph']['edges'] if e['target'] != 'component-refund']
    two = client.post(endpoint, headers=owner, json=other).json()
    compare = client.get(f"{endpoint}/{scenario['id']}/compare/{two['id']}", headers=owner)
    assert compare.status_code == 200
    assert {n['id'] for n in compare.json()['changes']['components']['removed']} == {'component-invoice', 'component-refund', 'component-isolated'}
    assert client.get(f'/api/projects/{project}', headers=owner).json()['snapshot']['analysis'] == analysis
    applied = client.post(f"{endpoint}/{scenario['id']}/apply", headers=owner, json={'expected_version': 1})
    assert applied.status_code == 201, applied.text
    result = applied.json()['snapshot']
    assert result['analysis']['requirements'] == analysis['requirements']
    assert result['analysis']['original_request'] == analysis['original_request']
    assert result['editable_brief'] == 'Human edited brief'
    assert result['applied_scenario']['assumptions'][0]['description'] == 'Suppose invoices are required.'
    assert next(q for q in result['analysis']['clarification_questions'] if q['id'] == 'question-payment')['priority'] == 10
    assert client.post(f"{endpoint}/{two['id']}/apply", headers=owner, json={'expected_version': 1}).status_code == 409
    versions = client.get(f'/api/projects/{project}/versions', headers=owner).json()
    assert versions[0]['snapshot']['analysis'] == analysis


def test_scenario_rejects_invalid_graphs_and_duplicate_relationships(client):
    from copy import deepcopy
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    project = client.post('/api/projects', json={'analysis': analysis, 'editable_brief': 'Draft'}).json()['version']['project_id']
    owner = {'X-Project-Owner': client.cookies.get('scopepilot_owner')}
    endpoint = f'/api/projects/{project}/scenarios'
    payload = {'base_version': 1, 'name': 'Test', 'assumptions': [{'decision_id': 'decision-payment', 'description': 'An assumption.'}], 'graph': deepcopy(analysis['dependency_graph'])}
    broken = deepcopy(payload)
    broken['graph']['edges'][0]['target'] = 'unknown'
    assert client.post(endpoint, headers=owner, json=broken).status_code == 422
    duplicate = deepcopy(payload)
    duplicate['graph']['edges'].append({**duplicate['graph']['edges'][0], 'id': 'duplicate'})
    assert client.post(endpoint, headers=owner, json=duplicate).status_code == 422


def test_concurrent_scenario_application_creates_only_one_version(client):
    from copy import deepcopy
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    project = client.post('/api/projects', json={'analysis': analysis, 'editable_brief': 'Draft'}).json()['version']['project_id']
    owner = {'X-Project-Owner': client.cookies.get('scopepilot_owner')}
    endpoint = f'/api/projects/{project}/scenarios'
    payload = {'base_version': 1, 'name': 'Test', 'assumptions': [{'decision_id': 'decision-payment', 'description': 'An assumption.'}], 'graph': deepcopy(analysis['dependency_graph'])}
    scenario = client.post(endpoint, headers=owner, json=payload).json()
    with ThreadPoolExecutor(max_workers=2) as executor:
        codes = list(executor.map(lambda _: client.post(f"{endpoint}/{scenario['id']}/apply", headers=owner, json={'expected_version': 1}).status_code, range(2)))
    assert sorted(codes) == [201, 409]
    assert len(client.get(f'/api/projects/{project}/versions', headers=owner).json()) == 2


def test_project_owner_cannot_access_another_project_or_revoke_its_review(client):
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    snapshot = {'analysis': analysis, 'editable_brief': 'Demo'}
    first = client.post('/api/projects', json=snapshot)
    second = client.post('/api/projects', json=snapshot)
    first_id = first.json()['version']['project_id']
    second_id = second.json()['version']['project_id']
    first_owner = {'X-Project-Owner': first.cookies.get('scopepilot_owner')}
    second_owner = {'X-Project-Owner': second.cookies.get('scopepilot_owner')}
    assert client.get(f'/api/projects/{second_id}', headers=first_owner).status_code == 404
    link = client.post(f'/api/projects/{second_id}/review-links', headers=second_owner, json={'version_number': 1}).json()
    assert client.post(f"/api/projects/{first_id}/review-links/{link['id']}/revoke", headers=first_owner).status_code == 404
    assert client.get(f"/api/reviews/{link['id']}", headers={'X-Review-Token': link['token']}).status_code == 200
