"""Question prioritisation service using ImpactGraph reachability."""

import networkx as nx

from app.schemas.ai import AIQuestionDraft
from app.schemas.api import Question
from app.schemas.validation import sanitize_id
from app.services.impact_graph import count_reachable_components


def calculate_priority(criticality: int, reachable_components: int) -> int:
    """Compute Priority Score = 2 * criticality + min(5, reachable_components)."""
    return 2 * criticality + min(5, max(0, reachable_components))


def prioritize_questions(
    draft_questions: list[AIQuestionDraft],
    nx_graph: nx.DiGraph,
) -> tuple[list[Question], list[str]]:
    """Validate, score, and deterministically sort clarification questions.

    - Each question must reference an existing 'decision' node.
    - Criticality is validated/clamped to [1, 3].
    - Sorted by descending priority, tie-broken by ascending lexicographic ID.
    """
    warnings: list[str] = []
    questions: list[Question] = []
    used_ids: set[str] = set()

    for idx, raw_q in enumerate(draft_questions, start=1):
        text = raw_q.question.strip()
        if not text:
            continue

        node_data = nx_graph.nodes.get(raw_q.decision_node_id)
        if node_data is None or node_data.get("type") != "decision":
            warnings.append(
                f"Skipped question '{raw_q.id}' because it does not reference a valid decision node."
            )
            continue

        q_id = sanitize_id(raw_q.id, "question", idx)
        while q_id in used_ids:
            q_id = f"{q_id}-{idx}"
        used_ids.add(q_id)

        criticality = raw_q.criticality
        if criticality < 1 or criticality > 3:
            clamped = max(1, min(3, criticality))
            warnings.append(
                f"Clamped criticality for question '{q_id}' from {criticality} to {clamped}."
            )
            criticality = clamped

        reachable = count_reachable_components(nx_graph, raw_q.decision_node_id)
        priority = calculate_priority(criticality, reachable)

        questions.append(
            Question(
                id=q_id,
                question=text,
                decision_node_id=raw_q.decision_node_id,
                criticality=criticality,
                reachable_affected_components=reachable,
                priority=priority,
            )
        )

    questions.sort(key=lambda q: (-q.priority, q.id))
    return questions, warnings
