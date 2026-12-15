"""Opt-in integration checks against a dedicated disposable PostgreSQL database."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from app.config import get_settings
from app.main import create_app
from app.project_store.database import engine


@pytest.fixture
def postgres_client(monkeypatch):
    url = os.environ.get('SCOPEPILOT_TEST_POSTGRES_URL')
    if not url:
        pytest.skip('Dedicated PostgreSQL test database is not configured')
    if not url.startswith(('postgresql://', 'postgresql+psycopg://')):
        pytest.fail('PostgreSQL test URL must use PostgreSQL')
    monkeypatch.setenv('DATABASE_URL', url)
    monkeypatch.setenv('COOKIE_SECURE', 'false')
    get_settings.cache_clear(); engine.cache_clear()
    command.upgrade(Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini')), 'head')
    with TestClient(create_app()) as test_client:
        yield test_client
    engine().dispose(); engine.cache_clear(); get_settings.cache_clear()


def test_postgres_migrations_project_reviews_and_atomic_scenario_updates(postgres_client):
    client = postgres_client
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    snapshot = {'analysis': analysis, 'editable_brief': 'PostgreSQL test draft', 'is_demo': True}
    created = client.post('/api/projects', json=snapshot)
    assert created.status_code == 201, created.text
    project = created.json()['version']['project_id']
    owner = {'X-Project-Owner': client.cookies.get('scopepilot_owner')}
    assert client.get(f'/api/projects/{project}', headers={'X-Project-Owner': 'wrong'}).status_code == 404
    links = f'/api/projects/{project}/review-links'
    review = client.post(links, headers=owner, json={'version_number': 1}).json()
    reviewer = {'X-Review-Token': review['token']}
    review_path = f"/api/reviews/{review['id']}"
    action = {'requirement_id': 'req-booking', 'action': 'approve'}
    with ThreadPoolExecutor(max_workers=2) as executor:
        actions = list(executor.map(lambda _: client.post(review_path + '/actions', headers=reviewer, json=action), range(2)))
    assert [r.status_code for r in actions] == [200, 200]
    assert actions[0].json()['id'] == actions[1].json()['id']
    scenario_path = f'/api/projects/{project}/scenarios'
    scenario = client.post(scenario_path, headers=owner, json={'base_version': 1, 'name': 'PostgreSQL scenario', 'assumptions': [{'decision_id': 'decision-payment', 'description': 'Potential payment change.'}], 'graph': analysis['dependency_graph']})
    assert scenario.status_code == 201, scenario.text
    sid = scenario.json()['id']
    with ThreadPoolExecutor(max_workers=2) as executor:
        codes = list(executor.map(lambda _: client.post(f'{scenario_path}/{sid}/apply', headers=owner, json={'expected_version': 1}).status_code, range(2)))
    assert sorted(codes) == [201, 409]
    versions = client.get(f'/api/projects/{project}/versions', headers=owner).json()
    assert len(versions) == 2
    assert versions[0]['snapshot']['analysis'] == analysis
    assert versions[1]['snapshot']['editable_brief'] == 'PostgreSQL test draft'
    assert client.post(review_path + '/actions', headers=reviewer, json={'requirement_id': 'req-confirmation', 'action': 'approve'}).status_code == 409
    assert client.post(f"{links}/{review['id']}/revoke", headers=owner).status_code == 200
    assert client.get(review_path, headers=reviewer).status_code == 404


def test_postgres_approved_baseline_snapshot_remains_immutable(postgres_client):
    client = postgres_client
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    analysis['requirements'] = analysis['requirements'][:2]
    analysis['clarification_questions'] = []
    snapshot = {'analysis': analysis, 'editable_brief': 'Approved original', 'is_demo': True}
    created = client.post('/api/projects', json=snapshot)
    assert created.status_code == 201
    project = created.json()['version']['project_id']
    owner = {'X-Project-Owner': client.cookies.get('scopepilot_owner')}
    base = f'/api/projects/{project}/review-links'
    link = client.post(base, headers=owner, json={'version_number': 1}).json()
    for req in analysis['requirements']:
        action = client.post(f"/api/reviews/{link['id']}/actions", headers={'X-Review-Token': link['token']}, json={'requirement_id': req['id'], 'action': 'approve'})
        assert action.status_code == 200
    baseline = client.post(f"{base}/{link['id']}/baseline", headers=owner)
    assert baseline.status_code == 200
    updated = {**snapshot, 'editable_brief': 'Later edit'}
    assert client.post(f'/api/projects/{project}/versions', headers=owner, json={'expected_version': 1, 'snapshot': updated}).status_code == 201
    history = client.get(f'/api/projects/{project}/versions', headers=owner).json()
    assert history[0]['snapshot']['editable_brief'] == 'Approved original'
    assert client.get(f'/api/projects/{project}/baselines', headers=owner).json()[0]['version_number'] == 1
