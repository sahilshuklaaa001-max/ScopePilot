"""API contract and endpoint tests validated against docs/API_CONTRACT.md."""

import json
from pathlib import Path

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


def test_sample_response_matches_contract_schema() -> None:
    sample_path = Path(__file__).resolve().parents[2] / "docs" / "sample-response.json"
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    validate_against_contract(sample, "AnalysisResponse")


def test_health_endpoint(make_test_client) -> None:
    client = make_test_client(StubAIClient())
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    validate_against_contract(data, "HealthResponse")
    assert data == {"status": "ok"}


def test_empty_and_malformed_requests_return_error_response(make_test_client) -> None:
    client = make_test_client(StubAIClient())

    # Empty string
    resp_empty = client.post("/api/analyze", json={"original_request": ""})
    assert resp_empty.status_code == 422
    validate_against_contract(resp_empty.json(), "ErrorResponse")

    # Whitespace only
    resp_ws = client.post("/api/analyze", json={"original_request": "   \n\t  "})
    assert resp_ws.status_code == 422
    validate_against_contract(resp_ws.json(), "ErrorResponse")

    # Malformed JSON -> HTTP 400
    resp_bad_json = client.post(
        "/api/analyze",
        content="{not valid json",
        headers={"Content-Type": "application/json"},
    )
    assert resp_bad_json.status_code == 400
    validate_against_contract(resp_bad_json.json(), "ErrorResponse")


def test_vague_request_analysis_marks_unconfirmed_brief_fields_tbc(
    make_test_client,
) -> None:
    request_text = (
        "Build a food delivery app with online payments, live order tracking "
        "and a modern interface. We need it ASAP."
    )

    def _draft(_text: str) -> AIAnalysisDraft:
        return AIAnalysisDraft(
            project_title="Food Delivery App",
            project_objective="Build a food delivery app with online payments and live order tracking.",
            requirements=[
                AIRequirementDraft(
                    id="req-payments",
                    description="Support online payments.",
                    status="confirmed",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="original_request",
                            source_id="original",
                            quote="online payments",
                        )
                    ],
                ),
                AIRequirementDraft(
                    id="req-asap",
                    description="Clarify target launch timeline ('ASAP').",
                    status="unclear",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="original_request",
                            source_id="original",
                            quote="We need it ASAP.",
                        )
                    ],
                ),
                AIRequirementDraft(
                    id="req-budget",
                    description="Define project budget.",
                    status="missing",
                    evidence=[],
                ),
            ],
            dependency_graph=AIGraphDraft(
                nodes=[
                    AINodeDraft(
                        id="dec-delivery-model",
                        type="decision",
                        label="Delivery operating model",
                        description="Decide who fulfills deliveries.",
                    ),
                    AINodeDraft(
                        id="comp-driver-app",
                        type="component",
                        label="Driver interface",
                        description="Mobile view for drivers.",
                    ),
                    AINodeDraft(
                        id="comp-assignment",
                        type="component",
                        label="Order assignment",
                        description="Dispatch logic.",
                    ),
                ],
                edges=[
                    AIEdgeDraft(
                        id="e-1",
                        source="dec-delivery-model",
                        target="comp-driver-app",
                        explanation="In-house drivers require a driver interface.",
                    ),
                    AIEdgeDraft(
                        id="e-2",
                        source="dec-delivery-model",
                        target="comp-assignment",
                        explanation="Operating model determines dispatch rules.",
                    ),
                ],
            ),
            clarification_questions=[
                AIQuestionDraft(
                    id="q-delivery-model",
                    question="Will deliveries use in-house drivers or third-party couriers?",
                    decision_node_id="dec-delivery-model",
                    criticality=3,
                )
            ],
            confirmed_deliverables=[
                AIDeliverableDraft(
                    id="deliv-tracking",
                    description="Live order tracking view",
                )
            ],
            brief_sections=AIBriefSections(
                constraints=None,
                timeline=None,
                budget=None,
                client_responsibilities=None,
                acceptance_criteria=None,
            ),
            warnings=[],
        )

    client = make_test_client(StubAIClient(analyze_fn=_draft))
    resp = client.post("/api/analyze", json={"original_request": request_text})
    assert resp.status_code == 200
    data = resp.json()
    validate_against_contract(data, "AnalysisResponse")

    assert data["original_request"] == request_text
    assert data["clarification_history"] == []
    assert "To be confirmed." in data["project_brief"]
    assert data["clarification_questions"][0]["reachable_affected_components"] == 2
    assert data["clarification_questions"][0]["priority"] == 8
    # Unconfirmed component nodes must not become confirmed deliverables
    deliv_descs = [d["description"] for d in data["deliverables_checklist"]]
    assert "Driver interface" not in deliv_descs


def test_detailed_request_populates_explicit_brief_sections(make_test_client) -> None:
    request_text = (
        "Build an internal HR onboarding portal. Budget is $15,000, "
        "launch deadline is 2027-02-01, must comply with SOC2, "
        "client will provide SSO credentials, and acceptance requires 95% test pass rate."
    )

    def _draft(_text: str) -> AIAnalysisDraft:
        return AIAnalysisDraft(
            project_title="HR Onboarding Portal",
            project_objective="Build an internal HR onboarding portal.",
            requirements=[
                AIRequirementDraft(
                    id="req-portal",
                    description="Internal HR onboarding portal.",
                    status="confirmed",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="original_request",
                            source_id="original",
                            quote="internal HR onboarding portal",
                        )
                    ],
                )
            ],
            confirmed_deliverables=[
                AIDeliverableDraft(id="deliv-portal", description="HR onboarding portal")
            ],
            brief_sections=AIBriefSections(
                constraints="Must comply with SOC2.",
                timeline="Launch deadline: 2027-02-01.",
                budget="$15,000",
                client_responsibilities="Client will provide SSO credentials.",
                acceptance_criteria="95% test pass rate.",
            ),
        )

    client = make_test_client(StubAIClient(analyze_fn=_draft))
    resp = client.post("/api/analyze", json={"original_request": request_text})
    assert resp.status_code == 200
    data = resp.json()
    validate_against_contract(data, "AnalysisResponse")
    assert "$15,000" in data["project_brief"]
    assert "Must comply with SOC2." in data["project_brief"]
    assert "2027-02-01" in data["project_brief"]
