from types import SimpleNamespace
import pytest
from pydantic import ValidationError
from app.config import Settings
from app.schemas.ai import AIAnalysisDraft
from app.services.ai_client import ASIAIClient, AIProviderError, FallbackAIClient, create_ai_client


def test_asi_uses_separate_credentials_and_structured_schema(monkeypatch):
    import openai
    seen = {}
    draft = AIAnalysisDraft.model_validate({'project_title': 'Demo', 'project_objective': 'Build demo'})
    def fake_openai(**kwargs):
        seen.update(kwargs)
        def parse(**request):
            seen.update(request)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=draft))])
        return SimpleNamespace(beta=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse))))
    monkeypatch.setattr(openai, 'OpenAI', fake_openai)
    settings = Settings(_env_file=None, ai_provider='asi', asi_api_key='test-only', asi_model='asi1-mini')
    assert create_ai_client(settings).analyze_request('Build demo') == draft
    assert seen['base_url'] == 'https://api.asi1.ai/v1' and seen['model'] == 'asi1-mini'
    assert seen['response_format'] is AIAnalysisDraft and seen['max_retries'] == 0
    assert seen['timeout'] == 90.0
    assert isinstance(create_ai_client(Settings(_env_file=None, ai_provider='gemini', ai_fallback_provider='asi')), FallbackAIClient)

@pytest.mark.parametrize(('status','code'), [(401,'AI_ACCESS_ERROR'), (429,'AI_RATE_LIMITED'), (503,'AI_PROVIDER_UNAVAILABLE')])
def test_asi_status_errors_are_safe(monkeypatch, status, code):
    import openai
    def fail(**kwargs):
        error = Exception('private'); error.status_code = status; raise error
    monkeypatch.setattr(openai, 'OpenAI', fail)
    with pytest.raises(AIProviderError) as exc: ASIAIClient(Settings(_env_file=None, asi_api_key='test')).analyze_request('test')
    assert exc.value.code == code and 'private' not in exc.value.message

def test_asi_unconfigured_and_malformed(monkeypatch):
    import openai
    with pytest.raises(AIProviderError) as exc: ASIAIClient(Settings(_env_file=None)).analyze_request('test')
    assert exc.value.code == 'AI_PROVIDER_UNCONFIGURED'
    def parse(**kwargs): return AIAnalysisDraft.model_validate({})
    monkeypatch.setattr(openai, 'OpenAI', lambda **kwargs: SimpleNamespace(beta=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse)))))
    with pytest.raises(AIProviderError) as exc: ASIAIClient(Settings(_env_file=None, asi_api_key='test')).analyze_request('test')
    assert exc.value.code == 'AI_INVALID_RESPONSE'

def test_asi_timeout(monkeypatch):
    import openai
    def fail(**kwargs): raise TimeoutError('private')
    monkeypatch.setattr(openai, 'OpenAI', fail)
    with pytest.raises(AIProviderError) as exc: ASIAIClient(Settings(_env_file=None, asi_api_key='test')).analyze_request('test')
    assert exc.value.code == 'AI_TIMEOUT'


def test_asi_timeout_override_and_openai_timeout_are_independent(monkeypatch):
    import openai
    seen = []
    def fake(**kwargs):
        seen.append(kwargs)
        raise TimeoutError('private')
    monkeypatch.setattr(openai, 'OpenAI', fake)
    from app.services.ai_client import OpenAIAIClient
    settings = Settings(_env_file=None, asi_api_key='test', openai_api_key='test', asi_timeout_seconds=75, ai_timeout_seconds=12)
    for client in (ASIAIClient(settings), OpenAIAIClient(settings)):
        with pytest.raises(AIProviderError) as exc: client.analyze_request('test')
        assert exc.value.code == 'AI_TIMEOUT'
    assert [item['timeout'] for item in seen] == [75, 12]
    assert all(item['max_retries'] == 0 for item in seen)
