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
