"""Rate limits, streamed body limits and bounded provider retries."""
import asyncio
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from app.api.routes import get_ai_client
from app.config import Settings, get_settings
from app.main import create_app
from app.middleware import RequestProtection
from app.services.ai_client import AIProviderError, GeminiAIClient, OpenAIAIClient


def test_request_limits_and_cors(monkeypatch):
    monkeypatch.setenv('AI_REQUESTS_PER_MINUTE', '2')
    monkeypatch.setenv('MAX_REQUEST_BYTES', '1024')
    get_settings.cache_clear()
    app = create_app()
    class FailingClient:
        def analyze_request(self, original_request):
            raise AIProviderError('Temporarily unavailable.', code='TEST_UNAVAILABLE')
    app.dependency_overrides[get_ai_client] = lambda: FailingClient()
    with TestClient(app) as client:
        origin = {'Origin': 'http://127.0.0.1:5173'}
        assert client.post('/api/analyze', json={'original_request': 'A project'}, headers=origin).status_code == 502
        assert client.post('/api/analyze', json={'original_request': 'A project'}, headers=origin).status_code == 502
        limited = client.post('/api/analyze', json={'original_request': 'A project'}, headers=origin)
        assert limited.status_code == 429
        assert limited.json()['error']['code'] == 'RATE_LIMITED'
        assert int(limited.headers['retry-after']) > 0
        assert limited.headers['access-control-allow-origin'] == origin['Origin']
        oversized = client.post('/api/readiness', content=b'x' * 1025, headers=origin)
        assert oversized.status_code == 413
        assert oversized.json()['error']['code'] == 'REQUEST_TOO_LARGE'
        assert oversized.headers['access-control-allow-origin'] == origin['Origin']
        assert client.get('/health').status_code == 200
    get_settings.cache_clear()


def test_streamed_body_is_limited_without_content_length():
    called, sent = [], []
    async def downstream(scope, receive, send):
        called.append(True)
    chunks = iter([{'type': 'http.request', 'body': b'a' * 700, 'more_body': True}, {'type': 'http.request', 'body': b'b' * 400, 'more_body': False}])
    async def receive():
        return next(chunks)
    async def send(message):
        sent.append(message)
    middleware = RequestProtection(downstream, max_bytes=1024, ai_requests_per_minute=2)
    asyncio.run(middleware({'type': 'http', 'method': 'POST', 'path': '/api/readiness', 'headers': [], 'client': ('test', 1)}, receive, send))
    assert not called
    assert sent[0]['status'] == 413


def test_gemini_does_not_retry_quota_and_disables_sdk_retries(monkeypatch):
    from google import genai
    calls, options = [], []
    class Quota(Exception):
        code = 429
    def create_client(**kwargs):
        options.append(kwargs['http_options'])
        def generate(**kw):
            calls.append(kw['model'])
            raise Quota('private provider response')
        return SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    monkeypatch.setattr(genai, 'Client', create_client)
    with pytest.raises(AIProviderError) as error:
        GeminiAIClient(Settings(gemini_api_key='fake-test-value')).analyze_request('Build a website')
    assert error.value.code == 'AI_RATE_LIMITED'
    assert len(calls) == 1 and options[0].retry_options.attempts == 1
    assert 'private' not in str(error.value)


def test_openai_retries_only_transient_server_errors(monkeypatch):
    import openai
    from app.services import ai_client
    calls, options, sleeps = [], [], []
    class ProviderError(Exception):
        def __init__(self, status): self.status_code = status
    def create_client(**kwargs):
        options.append(kwargs)
        def parse(**kw):
            calls.append(1)
            raise ProviderError(503)
        return SimpleNamespace(beta=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse))))
    monkeypatch.setattr(openai, 'OpenAI', create_client)
    monkeypatch.setattr(ai_client.time, 'sleep', lambda seconds: sleeps.append(seconds))
    with pytest.raises(AIProviderError) as error:
        OpenAIAIClient(Settings(openai_api_key='fake-test-value')).analyze_request('Build a website')
    assert error.value.code == 'AI_PROVIDER_UNAVAILABLE'
    assert len(calls) == 2 and sleeps == [0.5] and options[0]['max_retries'] == 0


def test_openai_quota_is_not_retried(monkeypatch):
    import openai
    calls = []
    class Quota(Exception):
        status_code = 429
    def create_client(**kwargs):
        def parse(**kw):
            calls.append(1)
            raise Quota('private quota detail')
        return SimpleNamespace(beta=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse))))
    monkeypatch.setattr(openai, 'OpenAI', create_client)
    with pytest.raises(AIProviderError) as error:
        OpenAIAIClient(Settings(openai_api_key='fake-test-value')).analyze_request('Build a website')
    assert error.value.code == 'AI_RATE_LIMITED' and len(calls) == 1
    assert 'private' not in str(error.value)


def test_gemini_transient_failure_has_one_bounded_retry(monkeypatch):
    from google import genai
    from google.genai import errors
    from app.services import ai_client
    calls, delays = [], []
    def create_client(**kwargs):
        def generate(**kw):
            calls.append(1)
            raise errors.ServerError(503, {'error': {'message': 'private detail'}})
        return SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    monkeypatch.setattr(genai, 'Client', create_client)
    monkeypatch.setattr(ai_client.time, 'sleep', lambda seconds: delays.append(seconds))
    with pytest.raises(AIProviderError) as error:
        GeminiAIClient(Settings(gemini_api_key='fake-test-value')).analyze_request('Build a website')
    assert error.value.code == 'AI_PROVIDER_UNAVAILABLE'
    assert len(calls) == 2 and delays == [0.5]


def test_provider_timeout_has_safe_specific_error():
    from app.services.ai_client import _safe_provider_error
    error = _safe_provider_error(TimeoutError('private details'))
    assert error.code == 'AI_TIMEOUT' and 'private details' not in error.message


def test_database_connection_error_is_safe_and_retryable():
    from sqlalchemy.exc import OperationalError
    app = create_app()
    @app.get('/test-database-error')
    def fail():
        raise OperationalError('private connection details', {}, Exception('private details'))
    with TestClient(app) as client:
        response = client.get('/test-database-error')
    assert response.status_code == 503
    assert response.json()['error']['code'] == 'DATABASE_UNAVAILABLE'
    assert 'private' not in response.text


def test_project_and_review_limits_are_separate_from_ai():
    middleware = RequestProtection(None, max_bytes=1024, ai_requests_per_minute=2)
    for _ in range(60):
        assert middleware._allow('create:client', 60)[0]
    assert not middleware._allow('create:client', 60)[0]
    assert middleware._allow('review-link:client', 60)[0]
    assert middleware._allow('review-action:client', 60)[0]
    assert middleware._allow('client')[0]


def test_project_and_review_endpoints_return_429_after_limit(monkeypatch):
    get_settings.cache_clear()
    with TestClient(create_app()) as client:
        for path in ['/api/projects', '/api/projects/nonexistent/review-links', '/api/reviews/nonexistent/actions']:
            for _ in range(60):
                assert client.post(path, json={}).status_code != 429
            response = client.post(path, json={})
            assert response.status_code == 429
            assert int(response.headers['retry-after']) > 0
    get_settings.cache_clear()
