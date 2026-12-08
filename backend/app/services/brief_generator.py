"""Project brief and confirmed deliverables checklist generator."""

from app.schemas.ai import AIBriefSections, AIDeliverableDraft
from app.schemas.api import Deliverable, Graph, Requirement
from app.schemas.validation import sanitize_id

TBC = "To be confirmed."


def build_deliverables_checklist(
    draft_deliverables: list[AIDeliverableDraft],
    requirements: list[Requirement],
    previous_checklist: list[Deliverable] | None = None,
) -> list[Deliverable]:
    """Build deliverables checklist from confirmed deliverables/requirements only.

    Never converts unconfirmed dependency graph components into deliverables.
    Preserves 'completed' state from previous_checklist when IDs match.
    """
    prev_completed = {
        item.id: item.completed for item in (previous_checklist or [])
    }
    checklist: list[Deliverable] = []
    used_ids: set[str] = set()

    for idx, item in enumerate(draft_deliverables, start=1):
        desc = item.description.strip()
        if not desc:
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

    # Fallback: if AI returned no explicit deliverables, derive from confirmed requirements.
    if not checklist:
        confirmed = [r for r in requirements if r.status == "confirmed"]
        for idx, req in enumerate(confirmed, start=1):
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

    return checklist


def build_project_brief(
    project_title: str,
    project_objective: str,
    requirements: list[Requirement],
    deliverables: list[Deliverable],
    dependency_graph: Graph,
    brief_sections: AIBriefSections,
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
        if val and val.strip():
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
    if deliverables:
        lines.extend(f"- {d.description}" for d in deliverables)
    else:
        lines.append(f"- {TBC}")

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

    if brief_sections.summary_note and brief_sections.summary_note.strip():
        lines.extend(["", f"## Notes\n{brief_sections.summary_note.strip()}"])

    return "\n".join(lines)
