"""Project brief and confirmed deliverables checklist generator."""

import re

from app.schemas.ai import AIBriefSections, AIDeliverableDraft
from app.schemas.api import Deliverable, Graph, Requirement
from app.schemas.validation import sanitize_id

TBC = "To be confirmed."


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", text.lower())).strip()


def build_deliverables_checklist(
    draft_deliverables: list[AIDeliverableDraft],
    requirements: list[Requirement],
    dependency_graph: Graph | None = None,
    previous_checklist: list[Deliverable] | None = None,
) -> tuple[list[Deliverable], list[str]]:
    """Build deliverables checklist from confirmed deliverables/requirements only.

    Never converts unconfirmed requirements or dependency graph component/decision
    nodes into confirmed deliverables. Preserves 'completed' state from
    previous_checklist when IDs match.
    """
    prev_completed = {
        item.id: item.completed for item in (previous_checklist or [])
    }
    confirmed_reqs = [r for r in requirements if r.status == "confirmed"]
    unconfirmed_norms = {
        _norm(r.description)
        for r in requirements
        if r.status in ("unclear", "missing")
    }
    if dependency_graph is not None:
        unconfirmed_norms.update(
            _norm(node.label) for node in dependency_graph.nodes
        )
    confirmed_norms = {_norm(r.description) for r in confirmed_reqs}

    checklist: list[Deliverable] = []
    warnings: list[str] = []
    used_ids: set[str] = set()

    if not confirmed_reqs:
        if draft_deliverables:
            warnings.append(
                "Excluded proposed deliverables because no requirements are confirmed."
            )
        return [], warnings

    # The shared contract describes checklist entries as proposed, and does
    # not imply confirmation. Retain prior user checklist state by identity.
    for item in previous_checklist or []:
        checklist.append(item)
        used_ids.add(item.id)

    for idx, item in enumerate(draft_deliverables, start=1):
        desc = item.description.strip()
        if not desc:
            continue
        desc_norm = _norm(desc)
        # Reject items that match unconfirmed nodes/requirements without matching confirmed ones
        if any(p.id == item.id and p.description == desc for p in previous_checklist or []):
            continue
        if desc_norm not in confirmed_norms or desc_norm in unconfirmed_norms:
            warnings.append(
                f"Excluded unconfirmed deliverable '{desc}' from confirmed checklist."
            )
            continue

        deliv_id = sanitize_id(item.id, "deliverable", idx)
        while deliv_id in used_ids:
            deliv_id = f"{deliv_id}-{idx}"
        used_ids.add(deliv_id)

        checklist.append(
            Deliverable(
                id=deliv_id,
                description=desc,
                completed=prev_completed.get(deliv_id, False),
            )
        )

    # Fallback: if AI returned no valid deliverables, derive from confirmed requirements.
    if not checklist:
        for idx, req in enumerate(confirmed_reqs, start=1):
            deliv_id = sanitize_id(f"deliverable-{req.id}", "deliverable", idx)
            while deliv_id in used_ids:
                deliv_id = f"{deliv_id}-{idx}"
            used_ids.add(deliv_id)
            checklist.append(
                Deliverable(
                    id=deliv_id,
                    description=req.description,
                    completed=prev_completed.get(deliv_id, False),
                )
            )

    return checklist, warnings


def build_project_brief(
    project_title: str,
    project_objective: str,
    requirements: list[Requirement],
    deliverables: list[Deliverable],
    dependency_graph: Graph,
    brief_sections: AIBriefSections,
    source_texts: list[str] | None = None,
) -> str:
    """Assemble a structured project brief marking unconfirmed fields 'To be confirmed.'."""
    confirmed_reqs = [r.description for r in requirements if r.status == "confirmed"]
    unresolved_reqs = [
        f"{r.description} ({r.status})"
        for r in requirements
        if r.status in ("unclear", "missing")
    ]
    decision_labels = [
        n.label for n in dependency_graph.nodes if n.type == "decision"
    ]

    def _section_value(val: str | None) -> str:
        if val and val.strip() and _norm(val):
            for source in source_texts or []:
                for sentence in re.split(r'(?<=[.!?])\s+', source):
                    value_tokens = re.sub(r'\b(?:is|the)\b', ' ', _norm(val)).split()
                    sentence_tokens = re.sub(r'\b(?:is|the)\b', ' ', _norm(sentence)).split()
                    phrase = ' '.join(value_tokens)
                    if phrase and re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', ' '.join(sentence_tokens)) and not re.search(r"\b(?:not|never|might|may|perhaps|maybe|unless|if)\b", sentence, re.I):
                        return val.strip()
        return TBC

    lines: list[str] = [
        f"# {project_title.strip()}",
        "",
        f"## Project Objective\n{project_objective.strip()}",
        "",
        "## Confirmed Requirements",
    ]
    if confirmed_reqs:
        lines.extend(f"- {item}" for item in confirmed_reqs)
    else:
        lines.append(f"- {TBC}")

    lines.extend(["", "## Confirmed Deliverables"])
    supported_deliverables = [d for d in deliverables if _norm(d.description) in {_norm(r) for r in confirmed_reqs}]
    if supported_deliverables:
        lines.extend(f"- {d.description}" for d in supported_deliverables)
    else:
        lines.append(f"- {TBC}")

    proposed = [d for d in deliverables if d not in supported_deliverables]
    if proposed:
        lines.extend(["", "## Proposed Deliverables (not confirmed)"])
        lines.extend(f"- {d.description}" for d in proposed)

    lines.extend(
        [
            "",
            f"## Constraints\n{_section_value(brief_sections.constraints)}",
            "",
            f"## Timeline\n{_section_value(brief_sections.timeline)}",
            "",
            f"## Budget\n{_section_value(brief_sections.budget)}",
            "",
            f"## Client Responsibilities\n{_section_value(brief_sections.client_responsibilities)}",
            "",
            f"## Acceptance Criteria\n{_section_value(brief_sections.acceptance_criteria)}",
            "",
            "## Unresolved Decisions",
        ]
    )

    if decision_labels:
        lines.extend(f"- {label}" for label in decision_labels)
    elif unresolved_reqs:
        lines.extend(f"- {item}" for item in unresolved_reqs)
    else:
        lines.append("- None.")

    return "\n".join(lines)
