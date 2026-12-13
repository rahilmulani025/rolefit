import re
from difflib import SequenceMatcher

from app.ai.schemas.interview import GeneratedQuestionDraft, InterviewQuestionBatch
from app.services.skill_normalizer import SKILL_ALIASES, normalize_skill_token, term_in_text

_WS_RE = re.compile(r"\s+")
_EXPERIENCE_CLAIM_RE = re.compile(
    r"\b(?:in your (?:previous )?(?:project|role|work|experience)|"
    r"you (?:used|built|worked with|implemented))\b",
    re.IGNORECASE,
)


def _norm(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().lower()


def _collect_supported_candidate_skills(context_snapshot: dict) -> set[str]:
    supported: set[str] = set()
    cp = context_snapshot.get("candidate_profile") or {}
    for s in cp.get("technical_skills", []):
        supported.add(normalize_skill_token(str(s.get("name", ""))))
    for exp in [*cp.get("work_experience", []), *cp.get("internships", [])]:
        for t in exp.get("technologies", []):
            supported.add(normalize_skill_token(str(t)))
    for proj in cp.get("projects", []):
        for t in proj.get("technologies", []):
            supported.add(normalize_skill_token(str(t)))
    return {s for s in supported if s}


def validate_question_batch(
    *,
    batch: InterviewQuestionBatch,
    expected_count: int,
    context_snapshot: dict,
) -> tuple[list[GeneratedQuestionDraft], list[str], list[str]]:
    """Validate generated questions. Returns (valid_questions, warnings, errors)."""
    errors: list[str] = []
    warnings: list[str] = list(batch.warnings)

    if len(batch.questions) != expected_count:
        errors.append(
            f"Expected {expected_count} primary questions, received {len(batch.questions)}."
        )

    supported_skills = _collect_supported_candidate_skills(context_snapshot)
    has_profile = context_snapshot.get("candidate_profile") is not None

    seen_norms: list[str] = []
    valid_questions: list[GeneratedQuestionDraft] = []

    for idx, q in enumerate(batch.questions, start=1):
        norm_q = _norm(q.question_text)
        if not norm_q:
            errors.append(f"Question {idx} has empty text.")
            continue

        # Duplicate detection
        is_dup = any(
            norm_q == prev or SequenceMatcher(None, norm_q, prev).ratio() >= 0.86
            for prev in seen_norms
        )
        if is_dup:
            errors.append(f"Question {idx} is a near-duplicate of an earlier question.")
            continue
        seen_norms.append(norm_q)

        # Guard against claiming unverified candidate experience with a missing skill
        if has_profile and _EXPERIENCE_CLAIM_RE.search(q.question_text):
            for alias, canon in SKILL_ALIASES.items():
                if term_in_text(alias, q.question_text) and canon not in supported_skills:
                    warnings.append(
                        f"Question {idx} phrased '{alias}' as prior candidate experience "
                        "although it is not in the confirmed profile; treat as a gap check."
                    )
                    break

        valid_questions.append(q.model_copy(update={"sequence_number": idx}))

    return valid_questions, list(dict.fromkeys(warnings)), errors
