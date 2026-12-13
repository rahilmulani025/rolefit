import re
from dataclasses import dataclass, field

from app.ai.schemas.evaluation import (
    AnswerEvaluationDraft,
    ConceptAssessmentDraft,
    CriterionAssessmentDraft,
)
from app.services.interview.evaluation_rubrics import EvaluationRubric

_WS_RE = re.compile(r"\s+")


def _norm(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().lower()


@dataclass
class ValidatedCriterionResult:
    criterion_id: str
    label: str
    rating: int
    original_weight: int
    effective_weight: float
    applicable: bool
    explanation: str
    evidence_references: list[str] = field(default_factory=list)


@dataclass
class ValidatedAnswerEvaluation:
    question_id: str
    rubric_id: str
    rubric_version: str
    criteria: list[CriterionAssessmentDraft]
    concepts: list[ConceptAssessmentDraft]
    evidence_references: list[str]
    strengths: list[str]
    improvement_areas: list[str]
    concise_feedback: str
    suggested_answer: str
    study_topics: list[str]
    assessment_limitations: list[str]
    errors: list[str]


def validate_answer_evaluation_draft(
    *,
    draft: AnswerEvaluationDraft,
    rubric: EvaluationRubric,
    submitted_answer: str,
) -> ValidatedAnswerEvaluation:
    errors: list[str] = []
    limitations = list(draft.assessment_limitations)
    norm_answer = _norm(submitted_answer)

    rubric_criteria_ids = {c.criterion_id for c in rubric.criteria}
    by_id: dict[str, CriterionAssessmentDraft] = {}

    for item in draft.criterion_assessments:
        if item.criterion_id not in rubric_criteria_ids:
            errors.append(
                f"Unknown criterion_id '{item.criterion_id}' for rubric '{rubric.rubric_id}'."
            )
            continue
        if item.criterion_id in by_id:
            continue

        verified_ev = [
            ev for ev in item.evidence_references if ev.strip() and _norm(ev) in norm_answer
        ]
        if len(verified_ev) < len(item.evidence_references):
            limitations.append(
                f"Removed unverified answer excerpt(s) for criterion '{item.criterion_id}'."
            )
        by_id[item.criterion_id] = item.model_copy(update={"evidence_references": verified_ev})

    missing_criteria = rubric_criteria_ids - set(by_id.keys())
    if missing_criteria:
        errors.append(
            f"Missing rubric criteria for '{rubric.rubric_id}': "
            f"{', '.join(sorted(missing_criteria))}."
        )

    ordered_criteria = [by_id[c.criterion_id] for c in rubric.criteria if c.criterion_id in by_id]

    all_verified_evidence: list[str] = []
    for c_item in ordered_criteria:
        all_verified_evidence.extend(c_item.evidence_references)

    validated_concepts: list[ConceptAssessmentDraft] = []
    for concept in draft.concept_assessments:
        excerpt = concept.evidence_excerpt
        if excerpt and _norm(excerpt) not in norm_answer:
            limitations.append(f"Removed unverified excerpt for concept '{concept.concept}'.")
            excerpt = None
        if excerpt:
            all_verified_evidence.append(excerpt)
        validated_concepts.append(concept.model_copy(update={"evidence_excerpt": excerpt}))

    return ValidatedAnswerEvaluation(
        question_id=draft.question_id,
        rubric_id=rubric.rubric_id,
        rubric_version=rubric.rubric_version,
        criteria=ordered_criteria,
        concepts=validated_concepts,
        evidence_references=list(dict.fromkeys(all_verified_evidence)),
        strengths=list(draft.strengths),
        improvement_areas=list(draft.improvement_areas),
        concise_feedback=draft.concise_feedback.strip(),
        suggested_answer=draft.suggested_answer.strip(),
        study_topics=list(dict.fromkeys(t.strip() for t in draft.study_topics if t.strip())),
        assessment_limitations=list(dict.fromkeys(limitations)),
        errors=errors,
    )
