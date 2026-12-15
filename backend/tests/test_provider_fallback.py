import pytest
from app.services.ai_client import AIProviderError, FallbackAIClient, _safe_provider_error, create_ai_client
from app.config import Settings

class Stub:
    def __init__(self, code=None): self.code, self.calls = code, 0
    def analyze_request(self, value):
        self.calls += 1
        if self.code: raise AIProviderError('safe', self.code)
        return 'draft'
    def clarify_request(self, previous, answers): return self.analyze_request(previous)

@pytest.mark.parametrize('code', ['AI_PROVIDER_UNAVAILABLE', 'AI_TIMEOUT', 'AI_RATE_LIMITED'])
def test_fallback(code):
    primary, backup = Stub(code), Stub()
    client = FallbackAIClient(primary, backup)
    assert client.analyze_request('x') == 'draft'
    assert client.clarify_request('x', []) == 'draft'
    assert primary.calls == backup.calls == 2

@pytest.mark.parametrize('code', ['AI_ACCESS_ERROR', 'AI_INVALID_REQUEST', 'AI_INVALID_RESPONSE', 'AI_MODEL_NOT_FOUND'])
def test_no_fallback_for_other_errors(code):
    backup = Stub()
    with pytest.raises(AIProviderError): FallbackAIClient(Stub(code), backup).analyze_request('x')
    assert backup.calls == 0

def test_fallback_failure_and_classification():
    with pytest.raises(AIProviderError) as exc: FallbackAIClient(Stub('AI_TIMEOUT'), Stub('AI_ACCESS_ERROR')).analyze_request('x')
    assert exc.value.code == 'AI_ACCESS_ERROR'
    assert not isinstance(create_ai_client(Settings(_env_file=None)), FallbackAIClient)
    for status, code in [(400,'AI_INVALID_REQUEST'), (404,'AI_MODEL_NOT_FOUND'), (429,'AI_RATE_LIMITED'), (503,'AI_PROVIDER_UNAVAILABLE')]:
        error = Exception('secret'); error.status_code = status
        result = _safe_provider_error(error)
        assert result.code == code and 'secret' not in result.message
