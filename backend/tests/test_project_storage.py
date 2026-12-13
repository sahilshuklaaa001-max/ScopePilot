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
    snapshot = {'analysis': analysis, 'editable_brief': 'My draft', 'question_labels': {'question-1': 'What should happen?'}, 'request_draft': 'A later request draft'}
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
    assert history[0]['snapshot']['analysis']['original_request'] == analysis['original_request']
    assert client.get(f'/api/projects/{project_id}/versions', headers={'X-Project-Owner': 'wrong'}).status_code == 404
    assert client.post(f'/api/projects/{project_id}/versions', headers=owner, json={'expected_version': 1, 'snapshot': snapshot}).status_code == 409
    assert client.get(f'/api/projects/{project_id}', headers=owner).json()['snapshot']['editable_brief'] == 'Updated draft'
    snapshot['analysis']['original_request'] = 'Changed source'
    assert client.post(f'/api/projects/{project_id}/versions', headers=owner, json={'expected_version': 2, 'snapshot': snapshot}).status_code == 422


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
