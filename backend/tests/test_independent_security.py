import json
from pathlib import Path
from datetime import datetime, timedelta, timezone
from tests.test_project_storage import client
from app.project_store.database import session_factory
from app.project_store.models import ReviewLink


def test_independent_capability_boundaries_and_revoked_approval(client):
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    analysis['requirements'] = analysis['requirements'][:2]
    analysis['clarification_questions'] = []
    snapshot = {'analysis': analysis, 'editable_brief': '<script>alert(1)</script>', 'is_demo': True}
    first = client.post('/api/projects', json=snapshot)
    a = first.json()['version']['project_id']
    owner_a = {'X-Project-Owner': first.cookies.get('scopepilot_owner')}
    second = client.post('/api/projects', json=snapshot)
    b = second.json()['version']['project_id']
    owner_b = {'X-Project-Owner': second.cookies.get('scopepilot_owner')}
    for path in (f'/api/projects/{b}', f'/api/projects/{b}/versions', f'/api/projects/{b}/compare?from_version=1&to_version=1', f'/api/projects/{b}/baselines'):
        assert client.get(path, headers=owner_a).status_code == 404
    base = f'/api/projects/{a}/review-links'
    link = client.post(base, headers=owner_a, json={'version_number': 1}).json()
    review = {'X-Review-Token': link['token']}
    assert client.get(f'/api/projects/{a}/versions', headers={'X-Project-Owner': link['token']}).status_code == 404
    baseline = f"{base}/{link['id']}/baseline"
    assert client.post(baseline, headers=owner_b).status_code == 404
    assert client.post(baseline, headers={'X-Project-Owner': link['token']}).status_code == 404
    for req in analysis['requirements']:
        assert client.post(f"/api/reviews/{link['id']}/actions", headers=review, json={'requirement_id': req['id'], 'action': 'approve'}).status_code == 200
    assert client.post(f"{base}/{link['id']}/revoke", headers=owner_a).status_code == 200
    assert client.get(f"/api/reviews/{link['id']}", headers=review).status_code == 404
    assert client.post(baseline, headers=owner_a).status_code == 409
    second_link = client.post(base, headers=owner_a, json={'version_number': 1}).json()
    with session_factory().begin() as session:
        session.get(ReviewLink, second_link['id']).expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert client.get(f"/api/reviews/{second_link['id']}", headers={'X-Review-Token': second_link['token']}).status_code == 404
    assert client.post(f"{base}/{second_link['id']}/baseline", headers=owner_a).status_code == 409
    assert client.get(f'/api/projects/{a}', headers=owner_a).json()['snapshot']['editable_brief'] == snapshot['editable_brief']
    assert client.post(f'/api/projects/{a}/versions', headers={'Origin': 'https://evil.example'}, json={'expected_version': 1, 'snapshot': snapshot}).status_code == 403
    assert client.post(f'/api/projects/{a}/versions', headers=owner_a, json={'expected_version': 0, 'snapshot': snapshot}).status_code == 422


def test_concurrent_save_and_baseline_snapshot_integrity(client):
    from concurrent.futures import ThreadPoolExecutor
    analysis = json.loads((Path(__file__).resolve().parents[2] / 'docs/sample-response.json').read_text(encoding='utf8'))
    analysis['requirements'] = analysis['requirements'][:2]
    analysis['clarification_questions'] = []
    snapshot = {'analysis': analysis, 'editable_brief': "'; DROP TABLE projects; --", 'is_demo': True}
    created = client.post('/api/projects', json=snapshot)
    project = created.json()['version']['project_id']
    owner = {'X-Project-Owner': created.cookies.get('scopepilot_owner')}
    base = f'/api/projects/{project}/review-links'
    link = client.post(base, headers=owner, json={'version_number': 1}).json()
    for req in analysis['requirements']:
        assert client.post(f"/api/reviews/{link['id']}/actions", headers={'X-Review-Token': link['token']}, json={'requirement_id': req['id'], 'action': 'approve'}).status_code == 200
    assert client.post(f"{base}/{link['id']}/baseline", headers=owner).status_code == 200
    changed = {**snapshot, 'editable_brief': 'new version'}
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(lambda _: client.post(f'/api/projects/{project}/versions', headers=owner, json={'expected_version': 1, 'snapshot': changed}).status_code, range(2)))
    assert sorted(codes) == [201, 409]
    versions = client.get(f'/api/projects/{project}/versions', headers=owner).json()
    assert versions[0]['snapshot']['editable_brief'] == snapshot['editable_brief']
    assert versions[1]['snapshot']['editable_brief'] == 'new version'
    assert client.get(f'/api/projects/{project}/baselines', headers=owner).json()[0]['version_number'] == 1
