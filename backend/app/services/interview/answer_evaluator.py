from dataclasses import dataclass

from app.ai.exceptions import AIProviderError
from app.ai.prompts.interview_answer_evaluation_v1 import (
    PROMPT_VERSION,
    SYSTEM_INSTRUCTIONS,
    build_evaluation_user_prompt,
)
from app.ai.providers.base import AIUsageMetadata, StructuredGenerationRequest
from app.ai.schemas.evaluation import AnswerEvaluationBatch
from app.core.settings import Settings
from app.services.interview.evaluation_rubrics import get_rubric_for_category
from app.services.interview.evaluation_scoring import (
    ComputedAnswerScore,
    compute_answer_weighted_score,
)
from app.services.interview.evaluation_validator import (
    ValidatedAnswerEvaluation,
    validate_answer_evaluation_draft,
)


@dataclass
class EvaluatedItemResult:
    question_id: str
    validated: ValidatedAnswerEvaluation | None
    computed_score: ComputedAnswerScore | None
    error_message: str | None = None


@dataclass
class BatchEvaluationOutcome:
    results: list[EvaluatedItemResult]
    provider: str
    model: str
    prompt_version: str
    usage: AIUsageMetadata | None
    retry_count: int


def evaluate_answer_batch(
    *,
    target_role: str,
    difficulty: str,
    batch_items: list[dict],
    settings: Settings,
    allow_fallback: bool = False,
) -> BatchEvaluationOutcome:
    prompt_items: list[dict] = []
    rubric_by_qid: dict[str, object] = {}
    answer_by_qid: dict[str, str] = {}

    for item in batch_items:
        qid = str(item["question_id"])
        rubric = get_rubric_for_category(str(item["category"]))
        rubric_by_qid[qid] = rubric
        answer_by_qid[qid] = str(item["answer_text"])
        prompt_items.append(
            {
                "question_id": qid,
                "question_text": item["question_text"],
                "category": item["category"],
                "difficulty": item["difficulty"],
                "rubric_id": rubric.rubric_id,
                "rubric_criteria": [
                    {
                        "criterion_id": c.criterion_id,
                        "label": c.label,
                        "weight": c.weight,
                        "description": c.description,
                    }
                    for c in rubric.criteria
                ],
                "expected_concepts": item.get("expected_concepts", []),
                "evaluation_criteria": item.get("evaluation_criteria", []),
                "submitted_answer": item["answer_text"],
            }
        )

    user_prompt = build_evaluation_user_prompt(
        target_role=target_role,
        difficulty=difficulty,
        items=prompt_items,
    )
    req = StructuredGenerationRequest(
        system_instructions=SYSTEM_INSTRUCTIONS,
        user_prompt=user_prompt,
        response_schema=AnswerEvaluationBatch,
        schema_name="AnswerEvaluationBatch",
        temperature=0.1,
        max_output_tokens=min(settings.ai_max_output_tokens, 4096),
        timeout_seconds=float(settings.ai_timeout_seconds),
    )

    from app.ai.service import AIService

    try:
        outcome = AIService(settings).generate_structured(req, allow_fallback=allow_fallback)
    except AIProviderError as exc:
        err_provider = getattr(exc, "provider", None) or settings.ai_provider
        return BatchEvaluationOutcome(
            results=[
                EvaluatedItemResult(
                    question_id=str(it["question_id"]),
                    validated=None,
                    computed_score=None,
                    error_message=exc.message,
                )
                for it in batch_items
            ],
            provider=err_provider,
            model=settings.groq_model if err_provider == "groq" else settings.gemini_model,
            prompt_version=PROMPT_VERSION,
            usage=None,
            retry_count=0,
        )

    parsed_batch = AnswerEvaluationBatch.model_validate(outcome.result.parsed)
    draft_by_qid = {d.question_id: d for d in parsed_batch.evaluations}

    results: list[EvaluatedItemResult] = []
    for item in batch_items:
        qid = str(item["question_id"])
        draft = draft_by_qid.get(qid)
        if draft is None:
            results.append(
                EvaluatedItemResult(
                    question_id=qid,
                    validated=None,
                    computed_score=None,
                    error_message="AI provider omitted evaluation for this question.",
                )
            )
            continue

        rubric = get_rubric_for_category(str(item["category"]))
        validated = validate_answer_evaluation_draft(
            draft=draft,
            rubric=rubric,
            submitted_answer=answer_by_qid[qid],
        )
        if validated.errors:
            results.append(
                EvaluatedItemResult(
                    question_id=qid,
                    validated=None,
                    computed_score=None,
                    error_message="; ".join(validated.errors),
                )
            )
            continue

        try:
            computed = compute_answer_weighted_score(
                criterion_assessments=validated.criteria,
                rubric=rubric,
            )
        except ValueError as exc:
            results.append(
                EvaluatedItemResult(
                    question_id=qid,
                    validated=None,
                    computed_score=None,
                    error_message=str(exc),
                )
            )
            continue

        results.append(
            EvaluatedItemResult(
                question_id=qid,
                validated=validated,
                computed_score=computed,
            )
        )

    return BatchEvaluationOutcome(
        results=results,
        provider=outcome.result.provider,
        model=outcome.result.model,
        prompt_version=PROMPT_VERSION,
        usage=outcome.result.usage,
        retry_count=outcome.retry_count,
    )
