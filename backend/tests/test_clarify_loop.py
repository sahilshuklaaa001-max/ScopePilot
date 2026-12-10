"""Tests for POST /api/clarify (ClarifyLoop), history preservation, and 422 validation."""

from app.schemas.ai import (
    AIAnalysisDraft,
    AIBriefSections,
    AIDeliverableDraft,
    AIEvidenceDraft,
    AIRequirementDraft,
)
from tests.conftest import StubAIClient, validate_against_contract


def _initial_analysis_payload() -> dict:
    return {
        "original_request": "We need a website where customers can book fitness classes. We may want online payments.",
        "project_title": "Fitness Class Booking",
        "project_objective": "Let customers book fitness classes.",
        "requirements": [
            {
                "id": "req-booking",
                "description": "Customers can book fitness classes on a website.",
                "status": "confirmed",
                "evidence": [
                    {
                        "source_type": "original_request",
                        "source_id": "original",
                        "quote": "We need a website where customers can book fitness classes.",
                    }
                ],
            },
            {
                "id": "req-payment",
                "description": "Determine whether customers will pay online.",
                "status": "unclear",
                "evidence": [
                    {
                        "source_type": "original_request",
                        "source_id": "original",
                        "quote": "We may want online payments.",
                    }
                ],
            },
        ],
        "dependency_graph": {
            "nodes": [
                {
                    "id": "decision-payment",
                    "type": "decision",
                    "label": "Online payment",
                    "description": "Decide whether booking includes online payment.",
                },
                {
                    "id": "component-checkout",
                    "type": "component",
                    "label": "Booking checkout",
                    "description": "Customer checkout flow.",
                },
            ],
            "edges": [
                {
                    "id": "edge-1",
                    "source": "decision-payment",
                    "target": "component-checkout",
                    "explanation": "Online payment adds a payment step.",
                }
            ],
        },
        "clarification_questions": [
            {
                "id": "question-payment",
                "question": "Should customers pay online when booking?",
                "decision_node_id": "decision-payment",
                "criticality": 3,
                "reachable_affected_components": 1,
                "priority": 7,
            }
        ],
        "deliverables_checklist": [
            {
                "id": "deliverable-booking",
                "description": "Class booking flow",
                "completed": True,
            }
        ],
        "project_brief": "Build a fitness class booking website.",
        "warnings": [],
        "clarification_history": [],
    }


def test_clarify_preserves_history_and_updates_resolved_decision(
    make_test_client,
) -> None:
    prev = _initial_analysis_payload()

    def _clarify(previous_analysis, new_answers) -> AIAnalysisDraft:
        return AIAnalysisDraft(
            project_title=previous_analysis.project_title,
            project_objective=previous_analysis.project_objective,
            requirements=[
                AIRequirementDraft(
                    id="req-booking",
                    description="Customers can book fitness classes on a website.",
                    status="confirmed",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="original_request",
                            source_id="original",
                            quote="We need a website where customers can book fitness classes.",
                        )
                    ],
                ),
                AIRequirementDraft(
                    id="req-payment",
                    description="Customers must pay online when booking, contradicting earlier uncertainty.",
                    status="confirmed",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="clarification",
                            source_id=new_answers[0].id,
                            quote="Customers must pay online at checkout.",
                        )
                    ],
                ),
            ],
            confirmed_deliverables=[
                AIDeliverableDraft(
                    id="deliverable-booking", description="Class booking flow"
                ),
                AIDeliverableDraft(
                    id="deliverable-payment", description="Online payment checkout"
                ),
            ],
            brief_sections=AIBriefSections(),
            warnings=["Client confirmed online payments after initially expressing uncertainty."],
        )

    client = make_test_client(StubAIClient(clarify_fn=_clarify))
    resp = client.post(
        "/api/clarify",
        json={
            "previous_analysis": prev,
            "answers": [
                {
                    "id": "answer-1",
                    "question_id": "question-payment",
                    "answer": "Customers must pay online at checkout.",
                }
            ],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    validate_against_contract(data, "AnalysisResponse")

    assert data["original_request"] == prev["original_request"]
    assert len(data["clarification_history"]) == 1
    assert data["clarification_history"][0]["id"] == "answer-1"
    # Preserved completed state of existing deliverable
    booking_deliv = next(
        d for d in data["deliverables_checklist"] if d["id"] == "deliverable-booking"
    )
    assert booking_deliv["completed"] is True
    assert any("contradict" in w.lower() or "confirmed online payments" in w.lower() for w in data["warnings"])


def test_clarify_rejects_unknown_question_duplicate_id_and_reserved_original(
    make_test_client,
) -> None:
    prev = _initial_analysis_payload()
    client = make_test_client(StubAIClient())

    # Unknown question_id -> 422
    r1 = client.post(
        "/api/clarify",
        json={
            "previous_analysis": prev,
            "answers": [
                {"id": "answer-1", "question_id": "nonexistent-q", "answer": "Yes."}
            ],
        },
    )
    assert r1.status_code == 422
    validate_against_contract(r1.json(), "ErrorResponse")

    # Reserved 'original' answer ID -> 422
    r2 = client.post(
        "/api/clarify",
        json={
            "previous_analysis": prev,
            "answers": [
                {"id": "original", "question_id": "question-payment", "answer": "Yes."}
            ],
        },
    )
    assert r2.status_code == 422
    validate_against_contract(r2.json(), "ErrorResponse")

    # Duplicate answer ID across history -> 422
    prev_with_history = _initial_analysis_payload()
    prev_with_history["clarification_history"] = [
        {"id": "answer-1", "question_id": "question-payment", "answer": "Maybe."}
    ]
    r3 = client.post(
        "/api/clarify",
        json={
            "previous_analysis": prev_with_history,
            "answers": [
                {"id": "answer-1", "question_id": "question-payment", "answer": "Yes."}
            ],
        },
    )
    assert r3.status_code == 422
    validate_against_contract(r3.json(), "ErrorResponse")
