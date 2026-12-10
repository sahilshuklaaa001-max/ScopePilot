"""EvidenceGuard: deterministic quotation and relevance verification."""

import re

from app.schemas.ai import AIRequirementDraft
from app.schemas.api import Answer, Evidence, Requirement
from app.schemas.validation import build_source_map, is_evidence_valid, sanitize_id

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "could",
        "define", "determine", "do", "does", "for", "from", "have", "how",
        "if", "in", "into", "is", "it", "its", "may", "might", "must",
        "need", "needs", "of", "on", "or", "should", "specify", "support",
        "that", "the", "their", "them", "they", "this", "to", "use", "want",
        "we", "what", "when", "where", "whether", "which", "who", "will",
        "with", "would",
    }
)


def _content_stems(text: str) -> set[str]:
    """Extract normalized content-word stems for lightweight relevance checking."""
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    stems: set[str] = set()
    for tok in tokens:
        if tok in _STOPWORDS or len(tok) < 2:
            continue
        # Simple suffix normalization for common English inflections
        stem = re.sub(r"(ments|ment|tions|tion|ings|ing|ers|ies|es|ed|s)$", "", tok)
        stems.add(stem if len(stem) >= 2 else tok)
    return stems


_SYNONYM_GROUPS: tuple[frozenset[str], ...] = (
    frozenset({"2fa", "mfa", "two", "factor", "authentication", "auth"}),
    frozenset({"sso", "single", "sign"}),
    frozenset({"ui", "ux", "interface", "design"}),
    frozenset({"db", "database", "storage"}),
)


def _expand_synonyms(stems: set[str]) -> set[str]:
    expanded = set(stems)
    for group in _SYNONYM_GROUPS:
        if expanded & group:
            expanded |= group
    return expanded


def quote_supports_description(description: str, quote: str) -> bool:
    """Conservative literal check, not a semantic entailment guarantee.

    Paraphrases and qualified statements require review; exact source matching
    alone cannot establish what the client intended.
    """
    normalized_description = re.sub(r"\s+", " ", description.strip().casefold()).rstrip(".?!")
    normalized_quote = re.sub(r"\s+", " ", quote.strip().casefold()).rstrip(".?!")
    uncertain = re.compile(r"\b(may|might|maybe|perhaps|possibly|could|consider|potentially)\b")
    return bool(normalized_description and normalized_description == normalized_quote and not uncertain.search(normalized_quote))


def _supported_in_context(description: str, quote: str, source: str) -> bool:
    """Recognize a small, explicit equivalence in the quote's source sentence.

    This intentionally does not infer support from overlapping words.
    """
    for sentence in re.split(r'(?<=[.!?])\s+', source):
        if quote not in sentence:
            continue
        if re.search(r"\b(?:if|unless|only|might|may|perhaps|maybe|could|consider)\b", sentence, re.I) or '?' in sentence:
            continue
        def canonical(text: str) -> str:
            text = re.sub(r'\b(?:two[ -]factor authentication|2fa)\b', ' twofactor ', text.casefold())
            text = re.sub(r'\b(?:must|should)\b', ' ', text)
            return ' '.join(re.findall(r'[a-z0-9]+', text))
        desc, context = canonical(description), canonical(sentence)
        if desc and re.search(r'(?<!\w)' + re.escape(desc) + r'(?!\w)', context):
            return True
    return False


def _quote_has_safe_context(quote: str, source: str) -> bool:
    """Refuse confirmation when omitted sentence context changes certainty."""
    for sentence in re.split(r'(?<=[.!?])\s+', source):
        if quote not in sentence:
            continue
        outside = sentence.replace(quote, ' ', 1)
        if re.search(r"\b(?:not|no|never|cannot|can't|unless|if|only|might|may|perhaps|maybe|could|consider)\b", outside, re.I) or '?' in sentence:
            continue
        return True
    return False


def verify_requirements(
    draft_requirements: list[AIRequirementDraft],
    original_request: str,
    clarification_history: list[Answer] | None = None,
) -> tuple[list[Requirement], list[str]]:
    """Verify every requirement's supporting quotations against exact source text.

    - Confirmed and unclear requirements must have >= 1 exact substring quote.
    - Unverified quotes are stripped with a warning.
    - Requirements left with 0 verified quotes are downgraded to 'missing'.
    - Confirmed requirements whose quotes have no content overlap with the
      requirement description are downgraded to 'unclear' for review.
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
            continue

        final_status = req.status
        if final_status == "confirmed" and not any(
            _quote_has_safe_context(ev.quote, source_map[(ev.source_type, ev.source_id)]) and (quote_supports_description(description, ev.quote) or _supported_in_context(description, ev.quote, source_map[(ev.source_type, ev.source_id)]))
            for ev in valid_evidence
        ):
            final_status = "unclear"
            warnings.append(
                f"Downgraded requirement '{req_id}' from 'confirmed' to 'unclear' because its exact quote may not directly support the requirement description; semantic review is required."
            )

        verified.append(
            Requirement(
                id=req_id,
                description=description,
                status=final_status,
                evidence=valid_evidence,
            )
        )

    return verified, warnings
