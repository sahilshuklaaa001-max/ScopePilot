"""Deterministic conflict detection for ClarifyLoop client answers."""

import re

from app.schemas.api import AnalysisResponse, Answer

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "could",
        "for", "from", "have", "in", "is", "it", "may", "must", "need",
        "of", "on", "or", "should", "that", "the", "this", "to", "use",
        "want", "we", "will", "with", "would", "yes", "no", "not",
    }
)


def _keywords(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9]+", text.lower())
        if len(tok) >= 3 and tok not in _STOPWORDS
    }


def _extract_amounts(text: str) -> set[str]:
    return set(re.findall(r"\$\s?\d[\d,]*(?:\.\d+)?", text))


def detect_clarification_conflicts(
    previous_analysis: AnalysisResponse, new_answers: list[Answer]
) -> list[str]:
    """Detect deterministic contradictions between new answers and prior context."""
    warnings: list[str] = []

    prior_by_question = {
        ans.question_id: ans for ans in previous_analysis.clarification_history
    }
    prior_texts: list[tuple[str, str]] = [
        ("original request", previous_analysis.original_request),
        *[
            (f"prior answer '{ans.id}'", ans.answer)
            for ans in previous_analysis.clarification_history
        ],
    ]
    confirmed_texts = [
        (f"confirmed requirement '{req.id}'", req.description)
        for req in previous_analysis.requirements
        if req.status == "confirmed"
    ]

    for ans in new_answers:
        ans_lower = ans.answer.lower()
        ans_amounts = _extract_amounts(ans.answer)

        for other in new_answers:
            if other.id != ans.id and other.question_id == ans.question_id and other.answer.strip().casefold() != ans.answer.strip().casefold():
                warnings.append(f"Potential conflict: answers '{other.id}' and '{ans.id}' differ for question '{ans.question_id}'; review before resolving.")
                break

        # 1. Re-answering the same question with different text
        prior_same_q = prior_by_question.get(ans.question_id)
        if prior_same_q and prior_same_q.answer.strip().casefold() != ans.answer.strip().casefold():
            warnings.append(
                f"Potential conflict: answer '{ans.id}' modifies earlier response '{prior_same_q.id}' for question '{ans.question_id}'."
            )

        # Compare the object of a negation, not every word in the answer.
        # Shared words alone are not proof of a contradictory proposition.
        negated = re.search(r"\b(?:no|not|never|without|dont|don't|disable|remove|cancel)\b\s+([^.;!?]+)", ans_lower)
        negated_terms = _keywords(negated.group(1)) if negated else set()
        if negated_terms:
            for source_label, source_text in [*prior_texts, *confirmed_texts]:
                if ans.answer.strip().casefold() == source_text.strip().casefold():
                    continue
                overlap = negated_terms & _keywords(source_text)
                if overlap:
                    warnings.append(
                        f"Potential conflict: clarification answer '{ans.id}' may contradict {source_label} regarding {', '.join(sorted(overlap)[:3])}."
                    )
                    break

        # Exclusive alternatives can contradict an earlier positive choice
        # without containing an explicit negation word.
        if re.search(r'\b(?:cash|offline)\s+only\b', ans_lower):
            for source_label, source_text in [*prior_texts, *confirmed_texts]:
                if re.search(r'\bonline\b', source_text, re.I):
                    warnings.append(f"Potential conflict: clarification answer '{ans.id}' specifies an exclusive offline choice while {source_label} mentions an online option; review before resolving.")
                    break

        # 3. Conflicting monetary amounts
        if ans_amounts:
            for source_label, source_text in prior_texts:
                prior_amounts = _extract_amounts(source_text)
                if prior_amounts and prior_amounts != ans_amounts:
                    warnings.append(
                        f"Potential conflict: clarification answer '{ans.id}' states budget/amount {', '.join(sorted(ans_amounts))} which differs from {source_label} ({', '.join(sorted(prior_amounts))})."
                    )

    return warnings
