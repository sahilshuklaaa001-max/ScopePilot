from app.schemas.ai import AIAnalysisDraft, AIDeliverableDraft, AIEvidenceDraft, AIRequirementDraft
from app.schemas.api import AnalysisResponse, Answer, ClarifyRequest
from app.services.analyzer import run_clarification
from app.services.brief_generator import build_deliverables_checklist
from app.services.conflict_detector import detect_clarification_conflicts
from app.services.evidence_guard import verify_requirements
from tests.test_clarify_loop import _initial_analysis_payload
import pytest


def test_identical_undecided_answer_is_not_a_conflict():
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    q = previous.clarification_questions[0].id
    previous.clarification_history = [Answer(id='old', question_id=q, answer='The client has not decided yet.')]
    warnings = detect_clarification_conflicts(previous, [Answer(id='new', question_id=q, answer='The client has not decided yet.')])
    assert not warnings


def test_guest_booking_is_new_information_not_a_booking_conflict():
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    q = previous.clarification_questions[0].id
    answer = Answer(id='guest', question_id=q, answer='Customers can book as guests without creating an account.')
    assert not detect_clarification_conflicts(previous, [answer])


@pytest.mark.parametrize('answer', ['No online payments.', 'Customers do not want online payments.'])
def test_negative_payment_answer_flags_shared_negated_subject(answer):
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    a = Answer(id='negative', question_id=previous.clarification_questions[0].id, answer=answer)
    assert any('conflict' in w.lower() for w in detect_clarification_conflicts(previous, [a]))


def test_distinct_negative_subject_is_not_conflict_from_shared_words():
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    a = Answer(id='distinct', question_id=previous.clarification_questions[0].id, answer='Customers can book without installing an app.')
    assert not detect_clarification_conflicts(previous, [a])


def test_exclusive_cash_option_against_prior_online_option_is_reviewed():
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    a = Answer(id='cash', question_id=previous.clarification_questions[0].id, answer='Cash only.')
    assert any('conflict' in w.lower() for w in detect_clarification_conflicts(previous, [a]))


def test_guest_answer_resolves_question_and_preserves_confirmed_scope():
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    previous.clarification_questions[0].question = 'Should customers create an account, or can guests book without an account?'
    previous.dependency_graph.nodes[0].label = 'User Authentication Policy'
    answer = Answer(id='guest', question_id=previous.clarification_questions[0].id, answer='Customers can book as guests without creating an account.')
    class GuestDraft:
        def clarify_request(self, previous_analysis, new_answers):
            return AIAnalysisDraft(project_title='Booking', project_objective='Booking', requirements=[AIRequirementDraft(id='guest-req', description=answer.answer, status='confirmed', evidence=[AIEvidenceDraft(source_type='clarification', source_id=answer.id, quote=answer.answer)])])
    result = run_clarification(ClarifyRequest(previous_analysis=previous, answers=[answer]), GuestDraft())
    assert not result.clarification_questions
    assert result.clarification_history == [answer]
    assert any(r.id == 'req-booking' and r.status == 'confirmed' for r in result.requirements)
    assert any(r.id == 'guest-req' and r.status == 'confirmed' for r in result.requirements)


@pytest.mark.parametrize(('status', 'expected'), [(429, 'AI_RATE_LIMITED'), (401, 'AI_ACCESS_ERROR'), (403, 'AI_ACCESS_ERROR'), (503, 'AI_PROVIDER_UNAVAILABLE')])
def test_provider_status_maps_without_exposing_details(status, expected):
    from app.services.ai_client import _safe_provider_error
    class ProviderError(Exception):
        code = status
    error = _safe_provider_error(ProviderError('private provider text'))
    assert error.code == expected
    assert 'private provider text' not in error.message


def test_contradiction_and_unsupported_addition_require_review():
    source = 'Customers can book classes.'
    for description in ('Customers cannot book classes.', 'Customers can book classes with Stripe.'):
        req = AIRequirementDraft(id='r', description=description, status='confirmed', evidence=[AIEvidenceDraft(quote=source)])
        result, _ = verify_requirements([req], source)
        assert result[0].status != 'confirmed'


def test_conditional_paraphrase_never_confirmed():
    source = 'Patients must sign in with two-factor authentication only if staff approve.'
    req = AIRequirementDraft(id='r', description='Patients sign in with 2FA.', status='confirmed', evidence=[AIEvidenceDraft(quote='two-factor authentication')])
    result, _ = verify_requirements([req], source)
    assert result[0].status == 'unclear'


def test_exact_fragment_with_omitted_negation_requires_review():
    source = 'Customers can book classes only if an administrator approves.'
    req = AIRequirementDraft(id='r', description='Customers can book classes.', status='confirmed', evidence=[AIEvidenceDraft(quote='Customers can book classes')])
    result, _ = verify_requirements([req], source)
    assert result[0].status == 'unclear'


@pytest.mark.parametrize('exception', [TimeoutError('timeout'), ValueError('malformed')])
def test_openai_provider_errors_are_safe(monkeypatch, exception):
    from app.services.ai_client import AIProviderError, OpenAIAIClient
    from app.config import Settings
    import openai
    def fail(**kwargs):
        raise exception
    monkeypatch.setattr(openai, 'OpenAI', fail)
    with pytest.raises(AIProviderError) as error:
        OpenAIAIClient(Settings(openai_api_key='test-placeholder', ai_provider='openai')).analyze_request('Build a website')
    assert 'test-placeholder' not in str(error.value)


def test_invented_deliverable_with_confirmed_requirement_is_excluded():
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    items, _ = build_deliverables_checklist([AIDeliverableDraft(id='invented', description='Biometric surveillance')], previous.requirements)
    assert all(item.description != 'Biometric surveillance' for item in items)


def test_empty_draft_retains_unresolved_graph_and_recalculates():
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    class Empty:
        def clarify_request(self, previous_analysis, new_answers):
            return AIAnalysisDraft(project_title='Test', project_objective='Test')
    answer = Answer(id='answer-test', question_id=previous.clarification_questions[0].id, answer='Yes')
    result = run_clarification(ClarifyRequest(previous_analysis=previous, answers=[answer]), Empty())
    assert {q.id for q in previous.clarification_questions} <= {q.id for q in result.clarification_questions}
    assert {e.id for e in previous.dependency_graph.edges} <= {e.id for e in result.dependency_graph.edges}
    assert result.original_request == previous.original_request
    assert result.clarification_history[-1] == answer
    assert all(q.priority == 2*q.criticality + min(5, q.reachable_affected_components) for q in result.clarification_questions)


def test_same_batch_conflict_is_flagged():
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    q = previous.clarification_questions[0].id
    warnings = detect_clarification_conflicts(previous, [Answer(id='a', question_id=q, answer='Yes'), Answer(id='b', question_id=q, answer='No')])
    assert any('conflict' in warning.lower() for warning in warnings)


def test_same_id_cannot_silently_replace_confirmed_scope():
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    old = next(r for r in previous.requirements if r.status == 'confirmed')
    class Revision:
        def clarify_request(self, previous_analysis, new_answers):
            return AIAnalysisDraft(project_title='Test', project_objective='Test', requirements=[AIRequirementDraft(id=old.id, description='Unrelated invented item', status='missing')])
    answer = Answer(id='answer-new', question_id=previous.clarification_questions[0].id, answer='Yes')
    result = run_clarification(ClarifyRequest(previous_analysis=previous, answers=[answer]), Revision())
    kept = next(r for r in result.requirements if r.id == old.id)
    assert kept == old
    assert any('review' in warning.lower() for warning in result.warnings)


def test_two_rounds_preserve_history_questions_and_evidence():
    previous = AnalysisResponse.model_validate(_initial_analysis_payload())
    class Empty:
        def clarify_request(self, previous_analysis, new_answers):
            return AIAnalysisDraft(project_title='Test', project_objective='Test')
    q = previous.clarification_questions[0].id
    first = Answer(id='answer-1', question_id=q, answer='Yes')
    second = Answer(id='answer-2', question_id=q, answer='No')
    round_one = run_clarification(ClarifyRequest(previous_analysis=previous, answers=[first]), Empty())
    round_two = run_clarification(ClarifyRequest(previous_analysis=round_one, answers=[second]), Empty())
    assert round_two.clarification_history == [first, second]
    assert round_two.original_request == previous.original_request
    assert {e.id for e in previous.dependency_graph.edges} <= {e.id for e in round_two.dependency_graph.edges}
    assert all(r in round_two.requirements for r in previous.requirements if r.status == 'confirmed')
    assert any('conflict' in w.lower() for w in round_two.warnings)
