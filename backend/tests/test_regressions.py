"""Regression tests for audited bugs, strict validation, CORS, and recalculation."""

from app.schemas.ai import (
    AIAnalysisDraft,
    AIBriefSections,
    AIDeliverableDraft,
    AIEdgeDraft,
    AIEvidenceDraft,
    AIGraphDraft,
    AINodeDraft,
    AIQuestionDraft,
    AIRequirementDraft,
)
from tests.conftest import StubAIClient, validate_against_contract
from tests.test_clarify_loop import _initial_analysis_payload


def test_regression_clarify_preserves_dropped_confirmed_requirement(
    make_test_client,
) -> None:
    prev = _initial_analysis_payload()

    # AI omits 'req-booking' in clarify response; backend must preserve it.
    def _clarify(_prev, new_answers) -> AIAnalysisDraft:
        return AIAnalysisDraft(
            project_title="Fitness Class Booking",
            project_objective="Let customers book fitness classes.",
            requirements=[
                AIRequirementDraft(
                    id="req-payment",
                    description="Customers pay online at checkout.",
                    status="confirmed",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="clarification",
                            source_id=new_answers[0].id,
                            quote="pay online at checkout",
                        )
                    ],
                )
            ],
            confirmed_deliverables=[
                AIDeliverableDraft(
                    id="deliverable-booking", description="Class booking flow"
                )
            ],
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
    req_ids = {r["id"] for r in data["requirements"]}
    assert "req-booking" in req_ids
    assert "req-payment" in req_ids
    assert any("preserved previously confirmed" in w.lower() for w in data["warnings"])


def test_regression_unconfirmed_deliverables_excluded_when_no_confirmed_reqs(
    make_test_client,
) -> None:
    def _draft(_text: str) -> AIAnalysisDraft:
        return AIAnalysisDraft(
            project_title="Vague Idea",
            project_objective="Explore a vague idea.",
            requirements=[
                AIRequirementDraft(
                    id="req-vague",
                    description="Make it modern.",
                    status="unclear",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="original_request",
                            source_id="original",
                            quote="modern",
                        )
                    ],
                )
            ],
            dependency_graph=AIGraphDraft(
                nodes=[
                    AINodeDraft(
                        id="dec-1",
                        type="decision",
                        label="Platform choice",
                        description="Choose web or mobile.",
                    ),
                    AINodeDraft(
                        id="comp-1",
                        type="component",
                        label="Mobile app",
                        description="Potential mobile app.",
                    ),
                ],
                edges=[
                    AIEdgeDraft(
                        id="e-1",
                        source="dec-1",
                        target="comp-1",
                        explanation="May require mobile app.",
                    )
                ],
            ),
            confirmed_deliverables=[
                AIDeliverableDraft(id="deliv-1", description="Mobile app")
            ],
            brief_sections=AIBriefSections(),
        )

    client = make_test_client(StubAIClient(analyze_fn=_draft))
    resp = client.post(
        "/api/analyze", json={"original_request": "Make something modern."}
    )
    assert resp.status_code == 200
    data = resp.json()
    validate_against_contract(data, "AnalysisResponse")
    assert data["deliverables_checklist"] == []
    assert "## Confirmed Deliverables\n- To be confirmed." in data["project_brief"]
    assert any("excluded" in w.lower() for w in data["warnings"])


def test_regression_deterministic_conflict_detection_without_ai_warning(
    make_test_client,
) -> None:
    prev = _initial_analysis_payload()

    def _clarify(_prev, new_answers) -> AIAnalysisDraft:
        return AIAnalysisDraft(
            project_title="Fitness Class Booking",
            project_objective="Let customers book fitness classes.",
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
                    description="No online payments allowed; cash only.",
                    status="confirmed",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="clarification",
                            source_id=new_answers[0].id,
                            quote="No online payments, cash only.",
                        )
                    ],
                ),
            ],
            warnings=[],  # AI forgot to warn about the contradiction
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
                    "answer": "No online payments, cash only.",
                }
            ],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    validate_against_contract(data, "AnalysisResponse")
    assert any("potential conflict" in w.lower() for w in data["warnings"])


def test_regression_evidence_guard_downgrades_unrelated_exact_quote(
    make_test_client,
) -> None:
    def _draft(_text: str) -> AIAnalysisDraft:
        return AIAnalysisDraft(
            project_title="Booking Site",
            project_objective="Build a booking site.",
            requirements=[
                AIRequirementDraft(
                    id="req-stripe",
                    description="Integrate Stripe billing with Apple Pay.",
                    status="confirmed",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="original_request",
                            source_id="original",
                            quote="We need a website",
                        )
                    ],
                )
            ],
        )

    client = make_test_client(StubAIClient(analyze_fn=_draft))
    resp = client.post(
        "/api/analyze", json={"original_request": "We need a website for bookings."}
    )
    assert resp.status_code == 200
    data = resp.json()
    validate_against_contract(data, "AnalysisResponse")
    assert data["requirements"][0]["status"] == "unclear"
    assert any("may not directly support" in w.lower() for w in data["warnings"])


def test_regression_strict_pydantic_rejects_coerced_types(make_test_client) -> None:
    client = make_test_client(StubAIClient())

    # Bool in int field (criticality: true) -> 422
    bad_int = _initial_analysis_payload()
    bad_int["clarification_questions"][0]["criticality"] = True
    r1 = client.post(
        "/api/clarify",
        json={
            "previous_analysis": bad_int,
            "answers": [
                {"id": "answer-1", "question_id": "question-payment", "answer": "Yes."}
            ],
        },
    )
    assert r1.status_code == 422
    validate_against_contract(r1.json(), "ErrorResponse")

    # String in int field (priority: "7") -> 422
    bad_str_int = _initial_analysis_payload()
    bad_str_int["clarification_questions"][0]["priority"] = "7"
    r2 = client.post(
        "/api/clarify",
        json={
            "previous_analysis": bad_str_int,
            "answers": [
                {"id": "answer-1", "question_id": "question-payment", "answer": "Yes."}
            ],
        },
    )
    assert r2.status_code == 422
    validate_against_contract(r2.json(), "ErrorResponse")

    # Int in bool field (completed: 1) -> 422
    bad_bool = _initial_analysis_payload()
    bad_bool["deliverables_checklist"][0]["completed"] = 1
    r3 = client.post(
        "/api/clarify",
        json={
            "previous_analysis": bad_bool,
            "answers": [
                {"id": "answer-1", "question_id": "question-payment", "answer": "Yes."}
            ],
        },
    )
    assert r3.status_code == 422
    validate_against_contract(r3.json(), "ErrorResponse")


def test_dependency_and_priority_recalculation_after_clarification(
    make_test_client,
) -> None:
    prev = _initial_analysis_payload()

    def _clarify(_prev, new_answers) -> AIAnalysisDraft:
        return AIAnalysisDraft(
            project_title="Fitness Class Booking",
            project_objective="Let customers book fitness classes.",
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
                    description="Customers pay online at checkout.",
                    status="confirmed",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="clarification",
                            source_id=new_answers[0].id,
                            quote="Customers pay online.",
                        )
                    ],
                ),
            ],
            dependency_graph=AIGraphDraft(
                nodes=[
                    AINodeDraft(
                        id="decision-cancellation",
                        type="decision",
                        label="Cancellation policy",
                        description="Decide refund rules.",
                    ),
                    AINodeDraft(
                        id="component-checkout",
                        type="component",
                        label="Booking checkout",
                        description="Checkout flow.",
                    ),
                    AINodeDraft(
                        id="component-refund",
                        type="component",
                        label="Refund handling",
                        description="Refund flow.",
                    ),
                    AINodeDraft(
                        id="component-email",
                        type="component",
                        label="Cancellation email",
                        description="Email notification.",
                    ),
                ],
                edges=[
                    AIEdgeDraft(
                        id="e-1",
                        source="decision-cancellation",
                        target="component-refund",
                        explanation="Policy determines refunds.",
                    ),
                    AIEdgeDraft(
                        id="e-2",
                        source="component-refund",
                        target="component-email",
                        explanation="Refund status updates email.",
                    ),
                ],
            ),
            clarification_questions=[
                AIQuestionDraft(
                    id="question-cancellation",
                    question="What is the cancellation policy?",
                    decision_node_id="decision-cancellation",
                    criticality=2,
                )
            ],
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
                    "answer": "Customers pay online.",
                }
            ],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    validate_against_contract(data, "AnalysisResponse")
    assert len(data["clarification_questions"]) == 1
    q = data["clarification_questions"][0]
    assert q["id"] == "question-cancellation"
    assert q["reachable_affected_components"] == 2
    assert q["priority"] == 6  # 2 * 2 + min(5, 2)


def test_cors_preflight_allows_frontend_origin(make_test_client) -> None:
    client = make_test_client(StubAIClient())
    resp = client.options(
        "/api/analyze",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
