"""Tests for multiple domains and graceful AI provider failure handling (HTTP 502)."""

import pytest

from app.schemas.ai import (
    AIAnalysisDraft,
    AIDeliverableDraft,
    AIEdgeDraft,
    AIEvidenceDraft,
    AIGraphDraft,
    AINodeDraft,
    AIQuestionDraft,
    AIRequirementDraft,
)
from app.services.ai_client import AIProviderError
from tests.conftest import StubAIClient, validate_against_contract


@pytest.mark.parametrize(
    "domain_request,title,quote,decision_label,component_label",
    [
        (
            "Create a telehealth patient portal with video consultations and prescription refills.",
            "Telehealth Patient Portal",
            "video consultations",
            "EHR integration",
            "Prescription workflow",
        ),
        (
            "Build a B2B SaaS analytics dashboard for warehouse inventory forecasting.",
            "Warehouse Analytics SaaS",
            "warehouse inventory forecasting",
            "Multi-tenant isolation model",
            "Data ingestion pipeline",
        ),
        (
            "Develop a local artisan e-commerce marketplace with multi-vendor payouts.",
            "Artisan Marketplace",
            "multi-vendor payouts",
            "Escrow and payout schedule",
            "Vendor settlement ledger",
        ),
    ],
)
def test_multiple_domains_supported_dynamically(
    make_test_client,
    domain_request: str,
    title: str,
    quote: str,
    decision_label: str,
    component_label: str,
) -> None:
    def _draft(_text: str) -> AIAnalysisDraft:
        return AIAnalysisDraft(
            project_title=title,
            project_objective=f"Deliver {title}.",
            requirements=[
                AIRequirementDraft(
                    id="req-core",
                    description=f"Core capability: {quote}",
                    status="confirmed",
                    evidence=[
                        AIEvidenceDraft(
                            source_type="original_request",
                            source_id="original",
                            quote=quote,
                        )
                    ],
                )
            ],
            dependency_graph=AIGraphDraft(
                nodes=[
                    AINodeDraft(
                        id="dec-1",
                        type="decision",
                        label=decision_label,
                        description=f"Decide {decision_label}.",
                    ),
                    AINodeDraft(
                        id="comp-1",
                        type="component",
                        label=component_label,
                        description=f"Affected {component_label}.",
                    ),
                ],
                edges=[
                    AIEdgeDraft(
                        id="edge-1",
                        source="dec-1",
                        target="comp-1",
                        explanation=f"{decision_label} shapes {component_label}.",
                    )
                ],
            ),
            clarification_questions=[
                AIQuestionDraft(
                    id="q-1",
                    question=f"What is the requirement for {decision_label}?",
                    decision_node_id="dec-1",
                    criticality=2,
                )
            ],
            confirmed_deliverables=[
                AIDeliverableDraft(id="deliv-1", description=title)
            ],
        )

    client = make_test_client(StubAIClient(analyze_fn=_draft))
    resp = client.post("/api/analyze", json={"original_request": domain_request})
    assert resp.status_code == 200
    data = resp.json()
    validate_against_contract(data, "AnalysisResponse")
    assert data["project_title"] == title
    assert data["clarification_questions"][0]["priority"] == 5


def test_ai_provider_failure_returns_502_without_leaking_secrets(
    make_test_client,
) -> None:
    def _fail(_text: str) -> AIAnalysisDraft:
        raise AIProviderError("AI provider timed out.", code="AI_TIMEOUT")

    client = make_test_client(StubAIClient(analyze_fn=_fail))
    resp = client.post(
        "/api/analyze",
        json={"original_request": "Build an inventory app."},
    )
    assert resp.status_code == 502
    data = resp.json()
    validate_against_contract(data, "ErrorResponse")
    assert data["error"]["code"] == "AI_TIMEOUT"
    assert "api_key" not in data["error"]["message"].lower()
