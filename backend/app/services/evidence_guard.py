"""EvidenceGuard: deterministic quotation verification against immutable sources."""

from app.schemas.ai import AIRequirementDraft
from app.schemas.api import Answer, Evidence, Requirement
from app.schemas.validation import build_source_map, is_evidence_valid, sanitize_id


def verify_requirements(
    draft_requirements: list[AIRequirementDraft],
    original_request: str,
    clarification_history: list[Answer] | None = None,
) -> tuple[list[Requirement], list[str]]:
    """Verify every requirement's supporting quotations against exact source text.

    - Confirmed and unclear requirements must have >= 1 exact substring quote.
    - Unverified quotes are stripped with a warning.
    - Requirements left with 0 verified quotes are downgraded to 'missing'.
    - Missing requirements always have an empty evidence list.
    """
    history = clarification_history or []
    source_map = build_source_map(original_request, history)

    verified: list[Requirement] = []
    warnings: list[str] = []
    used_ids: set[str] = set()

    for idx, req in enumerate(draft_requirements, start=1):
        description = req.description.strip()
        if not description:
            continue

        req_id = sanitize_id(req.id, "req", idx)
        while req_id in used_ids:
            req_id = f"{req_id}-{idx}"
        used_ids.add(req_id)

        if req.status == "missing":
            if req.evidence:
                warnings.append(
                    f"Removed unrequested evidence from missing requirement '{req_id}'."
                )
            verified.append(
                Requirement(
                    id=req_id,
                    description=description,
                    status="missing",
                    evidence=[],
                )
            )
            continue

        valid_evidence: list[Evidence] = []
        seen_quotes: set[tuple[str, str, str]] = set()
        rejected_count = 0

        for ev in req.evidence:
            quote = ev.quote
            if not quote or not quote.strip():
                rejected_count += 1
                continue

            source_id = "original" if ev.source_type == "original_request" else ev.source_id
            candidate = Evidence(
                source_type=ev.source_type,
                source_id=sanitize_id(source_id, "src", 1),
                quote=quote,
            )
            if is_evidence_valid(candidate, source_map):
                key = (candidate.source_type, candidate.source_id, candidate.quote)
                if key not in seen_quotes:
                    seen_quotes.add(key)
                    valid_evidence.append(candidate)
            else:
                rejected_count += 1

        if rejected_count > 0:
            warnings.append(
                f"EvidenceGuard rejected {rejected_count} unverified quote(s) for requirement '{req_id}'."
            )

        if not valid_evidence:
            warnings.append(
                f"Downgraded requirement '{req_id}' from '{req.status}' to 'missing' because no supporting quote matched the source text."
            )
            verified.append(
                Requirement(
                    id=req_id,
                    description=description,
                    status="missing",
                    evidence=[],
                )
            )
        else:
            verified.append(
                Requirement(
                    id=req_id,
                    description=description,
                    status=req.status,
                    evidence=valid_evidence,
                )
            )

    return verified, warnings
