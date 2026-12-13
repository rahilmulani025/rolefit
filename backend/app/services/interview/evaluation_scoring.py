from dataclasses import dataclass

from app.ai.schemas.evaluation import CriterionAssessmentDraft
from app.services.interview.evaluation_rubrics import EvaluationRubric
from app.services.interview.evaluation_validator import ValidatedCriterionResult


@dataclass(frozen=True)
class ComputedAnswerScore:
    weighted_score: float
    criteria: list[ValidatedCriterionResult]


def compute_answer_weighted_score(
    *,
    criterion_assessments: list[CriterionAssessmentDraft],
    rubric: EvaluationRubric,
) -> ComputedAnswerScore:
    by_id = {c.criterion_id: c for c in criterion_assessments}
    applicable_weight_sum = sum(
        rc.weight
        for rc in rubric.criteria
        if by_id.get(rc.criterion_id) is not None and by_id[rc.criterion_id].applicable
    )
    if applicable_weight_sum <= 0:
        raise ValueError("At least one rubric criterion must be applicable.")

    results: list[ValidatedCriterionResult] = []
    weighted_total = 0.0

    for rc in rubric.criteria:
        item = by_id[rc.criterion_id]
        if item.applicable:
            eff_weight = round(100.0 * rc.weight / applicable_weight_sum, 4)
            weighted_total += item.rating * eff_weight / 100.0
        else:
            eff_weight = 0.0

        results.append(
            ValidatedCriterionResult(
                criterion_id=rc.criterion_id,
                label=rc.label,
                rating=item.rating,
                original_weight=rc.weight,
                effective_weight=round(eff_weight, 2),
                applicable=item.applicable,
                explanation=item.explanation,
                evidence_references=list(item.evidence_references),
            )
        )

    return ComputedAnswerScore(
        weighted_score=round(weighted_total, 2),
        criteria=results,
    )


def compute_report_metrics(
    *,
    session_items: list[dict],
    evaluations_by_qid: dict[str, dict],
) -> dict:
    """Compute deterministic primary, follow-up, coverage, and category-wise metrics."""
    primary_items = [it for it in session_items if not it["is_followup"]]
    followup_items = [it for it in session_items if it["is_followup"]]

    submitted_primary = [it for it in primary_items if it["answer_status"] == "submitted"]
    evaluated_primary_scores = [
        evaluations_by_qid[str(it["question_id"])]["weighted_score"]
        for it in submitted_primary
        if str(it["question_id"]) in evaluations_by_qid
        and evaluations_by_qid[str(it["question_id"])]["status"] == "completed"
    ]

    submitted_followup = [it for it in followup_items if it["answer_status"] == "submitted"]
    evaluated_followup_scores = [
        evaluations_by_qid[str(it["question_id"])]["weighted_score"]
        for it in submitted_followup
        if str(it["question_id"]) in evaluations_by_qid
        and evaluations_by_qid[str(it["question_id"])]["status"] == "completed"
    ]

    total_primary = len(primary_items)
    primary_coverage = (
        round(100.0 * len(submitted_primary) / total_primary, 2) if total_primary > 0 else 0.0
    )
    primary_quality = (
        round(sum(evaluated_primary_scores) / len(evaluated_primary_scores), 2)
        if evaluated_primary_scores
        else None
    )
    primary_adjusted = (
        round(primary_quality * (primary_coverage / 100.0), 2)
        if primary_quality is not None
        else None
    )
    followup_quality = (
        round(sum(evaluated_followup_scores) / len(evaluated_followup_scores), 2)
        if evaluated_followup_scores
        else None
    )

    # Category-wise aggregation (primary questions)
    categories: dict[str, dict] = {}
    for it in primary_items:
        cat = str(it["category"])
        bucket = categories.setdefault(
            cat,
            {
                "category": cat,
                "total_primary": 0,
                "submitted": 0,
                "evaluated": 0,
                "skipped": 0,
                "_scores": [],
            },
        )
        bucket["total_primary"] += 1
        if it["answer_status"] == "submitted":
            bucket["submitted"] += 1
            ev = evaluations_by_qid.get(str(it["question_id"]))
            if ev and ev["status"] == "completed":
                bucket["evaluated"] += 1
                bucket["_scores"].append(ev["weighted_score"])
        elif it["answer_status"] == "skipped":
            bucket["skipped"] += 1

    category_scores: list[dict] = []
    for cat_data in categories.values():
        scores = cat_data.pop("_scores")
        tp = cat_data["total_primary"]
        sub = cat_data["submitted"]
        ev_cnt = cat_data["evaluated"]
        cat_data["mean_score"] = round(sum(scores) / len(scores), 2) if scores else None
        cat_data["answer_coverage_pct"] = round(100.0 * sub / tp, 2) if tp > 0 else 0.0
        cat_data["evaluation_coverage_pct"] = round(100.0 * ev_cnt / sub, 2) if sub > 0 else 0.0
        category_scores.append(cat_data)

    total_eligible = len(submitted_primary) + len(submitted_followup)
    total_evaluated = len(evaluated_primary_scores) + len(evaluated_followup_scores)
    total_failed = sum(1 for ev in evaluations_by_qid.values() if ev.get("status") == "failed")
    eval_cov_pct = round(100.0 * total_evaluated / total_eligible, 2) if total_eligible > 0 else 0.0

    total_questions = len(session_items)
    total_answered = len(submitted_primary) + len(submitted_followup)
    total_skipped = sum(1 for it in session_items if it["answer_status"] == "skipped")

    return {
        "primary_answer_quality": primary_quality,
        "primary_answer_coverage": primary_coverage,
        "primary_coverage_adjusted_score": primary_adjusted,
        "followup_answer_quality": followup_quality,
        "category_scores": category_scores,
        "completion_statistics": {
            "total_questions": total_questions,
            "primary_questions": total_primary,
            "followup_questions": len(followup_items),
            "answered_questions": total_answered,
            "skipped_questions": total_skipped,
            "overall_answer_coverage_pct": (
                round(100.0 * total_answered / total_questions, 2) if total_questions > 0 else 0.0
            ),
        },
        "evaluation_coverage": {
            "total_eligible": total_eligible,
            "evaluated_count": total_evaluated,
            "failed_count": total_failed,
            "coverage_pct": eval_cov_pct,
        },
    }
