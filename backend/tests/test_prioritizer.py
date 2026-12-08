"""Tests for question prioritisation formula and deterministic tie-breaking."""

import networkx as nx

from app.schemas.ai import AIQuestionDraft
from app.services.prioritizer import calculate_priority, prioritize_questions


def test_priority_formula_matches_spec() -> None:
    assert calculate_priority(3, 4) == 10
    assert calculate_priority(1, 2) == 4
    assert calculate_priority(3, 9) == 11  # capped at min(5, 9) = 5


def test_prioritize_questions_sorts_and_breaks_ties_deterministically() -> None:
    g = nx.DiGraph()
    g.add_node("dec-b", type="decision")
    g.add_node("dec-a", type="decision")
    g.add_node("dec-c", type="decision")
    for i in range(6):
        comp_id = f"comp-{i}"
        g.add_node(comp_id, type="component")
        if i < 2:
            g.add_edge("dec-a", comp_id)
            g.add_edge("dec-b", comp_id)
        g.add_edge("dec-c", comp_id)

    draft_questions = [
        AIQuestionDraft(
            id="q-b", question="Question B?", decision_node_id="dec-b", criticality=2
        ),
        AIQuestionDraft(
            id="q-a", question="Question A?", decision_node_id="dec-a", criticality=2
        ),
        AIQuestionDraft(
            id="q-c", question="Question C?", decision_node_id="dec-c", criticality=5
        ),
    ]

    questions, warnings = prioritize_questions(draft_questions, g)
    assert [q.id for q in questions] == ["q-c", "q-a", "q-b"]
    # q-c clamped from 5 -> 3, reachable=6 -> min(5,6)=5 -> 2*3 + 5 = 11
    assert questions[0].criticality == 3
    assert questions[0].reachable_affected_components == 6
    assert questions[0].priority == 11
    # q-a and q-b both have priority 2*2 + 2 = 6; q-a comes before q-b
    assert questions[1].priority == 6
    assert questions[2].priority == 6
    assert any("clamped" in w.lower() for w in warnings)
