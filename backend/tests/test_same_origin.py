from fastapi.testclient import TestClient
from app.main import create_app
from app.project_store.database import engine
from app.config import get_settings


def test_frontend_fallback_does_not_intercept_api(tmp_path, monkeypatch):
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'index.html').write_text('<html>ScopePilot test</html>')
    (tmp_path / 'assets' / 'app.js').write_text('test')
    monkeypatch.setenv('FRONTEND_DIST_DIR', str(tmp_path))
    with TestClient(create_app()) as client:
        assert client.get('/').status_code == 200
        assert 'ScopePilot test' in client.get('/project/example').text
        assert client.get('/assets/app.js').text == 'test'
        assert client.get('/assets/missing.js').status_code == 404
        assert client.get('/api/missing').status_code == 404
        assert client.get('/health').json() == {'status': 'ok'}


def test_postgres_url_keeps_tls_options(monkeypatch):
    monkeypatch.setenv('DATABASE_URL', 'postgresql://example:placeholder@localhost/test?sslmode=require')
    get_settings.cache_clear(); engine.cache_clear()
    try:
        url = engine().url
        assert url.drivername == 'postgresql+psycopg'
        assert url.query['sslmode'] == 'require'
    finally:
        engine().dispose(); engine.cache_clear(); get_settings.cache_clear()
