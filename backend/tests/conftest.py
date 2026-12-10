"""Shared pytest fixtures and contract schema loader."""

import json
import re
from pathlib import Path
from typing import Callable

import jsonschema
import pytest
from fastapi.testclient import TestClient

from app.api.routes import get_ai_client
from app.main import create_app
from app.schemas.ai import AIAnalysisDraft
from app.schemas.api import AnalysisResponse, Answer


def load_contract_schema() -> dict:
    """Extract the JSON Schema from docs/API_CONTRACT.md."""
    contract_path = Path(__file__).resolve().parents[2] / "docs" / "API_CONTRACT.md"
    text = contract_path.read_text(encoding="utf-8")
    match = re.search(r"```json\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    assert match is not None, "Could not find JSON schema block in docs/API_CONTRACT.md"
    return json.loads(match.group(1))


CONTRACT_SCHEMA = load_contract_schema()


def validate_against_contract(payload: dict, def_name: str) -> None:
    """Validate a dict against a named $defs entry in docs/API_CONTRACT.md."""
    schema = {
        "$schema": CONTRACT_SCHEMA["$schema"],
        "$defs": CONTRACT_SCHEMA["$defs"],
        "$ref": f"#/$defs/{def_name}",
    }
    jsonschema.validate(instance=payload, schema=schema)


class StubAIClient:
    """Configurable stub AI client for deterministic testing."""

    def __init__(
        self,
        analyze_fn: Callable[[str], AIAnalysisDraft] | None = None,
        clarify_fn: Callable[[AnalysisResponse, list[Answer]], AIAnalysisDraft] | None = None,
    ) -> None:
        self._analyze_fn = analyze_fn
        self._clarify_fn = clarify_fn

    def analyze_request(self, original_request: str) -> AIAnalysisDraft:
        if self._analyze_fn is None:
            raise AssertionError("analyze_fn was not configured")
        return self._analyze_fn(original_request)

    def clarify_request(
        self, previous_analysis: AnalysisResponse, new_answers: list[Answer]
    ) -> AIAnalysisDraft:
        if self._clarify_fn is None:
            raise AssertionError("clarify_fn was not configured")
        return self._clarify_fn(previous_analysis, new_answers)


@pytest.fixture
def make_test_client():
    """Factory returning a FastAPI TestClient wired to a given AI client."""

    def _factory(ai_client) -> TestClient:
        app = create_app()
        app.dependency_overrides[get_ai_client] = lambda: ai_client
        return TestClient(app, raise_server_exceptions=False)

    return _factory
