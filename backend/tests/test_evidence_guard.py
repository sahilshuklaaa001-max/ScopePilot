"""Tests for EvidenceGuard quotation verification and downgrade rules."""

from app.schemas.ai import AIEvidenceDraft, AIRequirementDraft
from app.schemas.api import Answer
from app.services.evidence_guard import verify_requirements


def test_unsupported_quote_downgrades_confirmed_requirement_to_missing() -> None:
    original = "Build a food delivery app with online payments."
    draft = [
        AIRequirementDraft(
            id="req-stripe",
            description="Integrate Stripe for payments.",
            status="confirmed",
            evidence=[
                AIEvidenceDraft(
                    source_type="original_request",
                    source_id="original",
                    quote="Use Stripe for payments",
                )
            ],
        )
    ]

    reqs, warnings = verify_requirements(draft, original)
    assert len(reqs) == 1
    assert reqs[0].status == "missing"
    assert reqs[0].evidence == []
    assert any("rejected" in w.lower() for w in warnings)
    assert any("downgraded" in w.lower() for w in warnings)


def test_quote_matching_is_case_sensitive() -> None:
    original = "Customers should receive a confirmation after booking."
    draft = [
        AIRequirementDraft(
            id="req-confirm",
            description="Send booking confirmation.",
            status="confirmed",
            evidence=[
                AIEvidenceDraft(
                    source_type="original_request",
                    source_id="original",
                    quote="customers should receive a confirmation",
                )
            ],
        )
    ]

    reqs, warnings = verify_requirements(draft, original)
    assert reqs[0].status == "missing"
    assert reqs[0].evidence == []
    assert len(warnings) >= 1


def test_missing_requirement_strips_fabricated_evidence() -> None:
    original = "Build a booking website."
    draft = [
        AIRequirementDraft(
            id="req-budget",
            description="Define project budget.",
            status="missing",
            evidence=[
                AIEvidenceDraft(
                    source_type="original_request",
                    source_id="original",
                    quote="Build a booking website.",
                )
            ],
        )
    ]

    reqs, warnings = verify_requirements(draft, original)
    assert reqs[0].status == "missing"
    assert reqs[0].evidence == []
    assert any("removed" in w.lower() for w in warnings)


def test_clarification_source_verification() -> None:
    original = "Build a clinic portal."
    history = [
        Answer(
            id="answer-1",
            question_id="q-auth",
            answer="Patients must sign in with two-factor authentication.",
        )
    ]
    draft = [
        AIRequirementDraft(
            id="req-auth",
            description="Patients sign in with 2FA.",
            status="confirmed",
            evidence=[
                AIEvidenceDraft(
                    source_type="clarification",
                    source_id="answer-1",
                    quote="two-factor authentication.",
                )
            ],
        )
    ]

    reqs, warnings = verify_requirements(draft, original, history)
    assert reqs[0].status == "confirmed"
    assert len(reqs[0].evidence) == 1
    assert reqs[0].evidence[0].source_id == "answer-1"
    assert warnings == []
