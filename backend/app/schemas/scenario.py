"""Explicit user-authored hypothetical assumptions."""
from pydantic import Field
from app.schemas.api import Graph, Id, NonEmpty, StrictModel


class Assumption(StrictModel):
    decision_id: Id
    description: NonEmpty = Field(max_length=2000)


class ScenarioInput(StrictModel):
    base_version: int = Field(ge=1)
    name: NonEmpty = Field(max_length=160)
    assumptions: list[Assumption] = Field(min_length=1, max_length=50)
    graph: Graph


class AppliedScenario(StrictModel):
    name: NonEmpty
    base_version: int = Field(ge=1)
    assumptions: list[Assumption]
