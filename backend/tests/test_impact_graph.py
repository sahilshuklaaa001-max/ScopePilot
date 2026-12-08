"""Tests for ImpactGraph NetworkX processing, deduplication, and cycle safety."""

from app.schemas.ai import AIEdgeDraft, AIGraphDraft, AINodeDraft
from app.services.impact_graph import build_dependency_graph, count_reachable_components


def test_duplicate_and_self_edges_are_removed() -> None:
    draft = AIGraphDraft(
        nodes=[
            AINodeDraft(
                id="dec-1",
                type="decision",
                label="Payment Gateway",
                description="Choose payment provider.",
            ),
            AINodeDraft(
                id="comp-1",
                type="component",
                label="Checkout Flow",
                description="Customer checkout.",
            ),
        ],
        edges=[
            AIEdgeDraft(
                id="e1",
                source="dec-1",
                target="comp-1",
                explanation="Gateway shapes checkout.",
            ),
            AIEdgeDraft(
                id="e2",
                source="dec-1",
                target="comp-1",
                explanation="Duplicate edge.",
            ),
            AIEdgeDraft(
                id="e3",
                source="comp-1",
                target="comp-1",
                explanation="Self edge.",
            ),
            AIEdgeDraft(
                id="e4",
                source="dec-1",
                target="missing-node",
                explanation="Dangling edge.",
            ),
        ],
    )

    graph, nx_graph, warnings = build_dependency_graph(draft)
    assert len(graph.edges) == 1
    assert graph.edges[0].id == "e1"
    assert len(warnings) == 3
    assert count_reachable_components(nx_graph, "dec-1") == 1


def test_cyclic_graph_traversal_counts_distinct_components_safely() -> None:
    draft = AIGraphDraft(
        nodes=[
            AINodeDraft(
                id="dec-model",
                type="decision",
                label="Operating model",
                description="Decide driver model.",
            ),
            AINodeDraft(
                id="dec-other",
                type="decision",
                label="Other decision",
                description="Another decision.",
            ),
            AINodeDraft(
                id="comp-a",
                type="component",
                label="Order assignment",
                description="Assigns orders.",
            ),
            AINodeDraft(
                id="comp-b",
                type="component",
                label="Driver app",
                description="Driver interface.",
            ),
        ],
        edges=[
            AIEdgeDraft(
                id="e1",
                source="dec-model",
                target="comp-a",
                explanation="Model affects assignment.",
            ),
            AIEdgeDraft(
                id="e2",
                source="comp-a",
                target="comp-b",
                explanation="Assignment updates driver app.",
            ),
            AIEdgeDraft(
                id="e3",
                source="comp-b",
                target="comp-a",
                explanation="Driver status feeds back into assignment.",
            ),
            AIEdgeDraft(
                id="e4",
                source="comp-b",
                target="dec-other",
                explanation="Links to another decision (must not count as component).",
            ),
        ],
    )

    graph, nx_graph, warnings = build_dependency_graph(draft)
    assert warnings == []
    assert len(graph.edges) == 4
    assert count_reachable_components(nx_graph, "dec-model") == 2
