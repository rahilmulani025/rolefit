from dataclasses import dataclass

from app.ai.exceptions import AIProviderError
from app.ai.prompts.interview_question_generation_v1 import (
    PROMPT_VERSION,
    SYSTEM_INSTRUCTIONS,
    build_question_generation_user_prompt,
)
from app.ai.providers.base import AIUsageMetadata, StructuredGenerationRequest
from app.ai.schemas.interview import GeneratedQuestionDraft, InterviewQuestionBatch
from app.ai.service import AIService
from app.core.errors import ApiError
from app.core.settings import Settings
from app.services.interview.planner import InterviewPlan
from app.services.interview.question_validator import validate_question_batch


@dataclass(frozen=True)
class QuestionGenerationOutput:
    questions: list[GeneratedQuestionDraft]
    warnings: list[str]
    provider: str
    model: str
    prompt_version: str
    usage: AIUsageMetadata
    retry_count: int


def generate_interview_questions(
    *,
    plan: InterviewPlan,
    context_snapshot: dict,
    settings: Settings,
    allow_fallback: bool = False,
) -> QuestionGenerationOutput:
    user_prompt = build_question_generation_user_prompt(
        plan=plan.to_dict(),
        context_snapshot_sanitized=context_snapshot,
    )
    if len(user_prompt) > settings.ai_max_input_chars:
        raise ApiError(
            422,
            "input_too_large",
            "Interview context exceeds the maximum allowed prompt size.",
        )

    ai_service = AIService(settings)
    last_errors: list[str] = []
    total_retries = 0

    for attempt in range(2):
        extra = (
            f"\n\nPrevious attempt had validation errors: {'; '.join(last_errors)}. "
            f"Ensure exactly {plan.primary_question_count} unique questions."
            if last_errors
            else ""
        )
        req = StructuredGenerationRequest(
            system_instructions=SYSTEM_INSTRUCTIONS,
            user_prompt=user_prompt + extra,
            response_schema=InterviewQuestionBatch,
            schema_name="InterviewQuestionBatch",
            temperature=0.2 if attempt == 0 else 0.1,
            max_output_tokens=min(settings.ai_max_output_tokens, 4096),
            timeout_seconds=float(settings.ai_timeout_seconds),
        )
        outcome = ai_service.generate_structured(req, allow_fallback=allow_fallback)
        total_retries += outcome.retry_count
        batch = InterviewQuestionBatch.model_validate(outcome.result.parsed)

        valid_questions, warnings, errors = validate_question_batch(
            batch=batch,
            expected_count=plan.primary_question_count,
            context_snapshot=context_snapshot,
        )
        if not errors:
            return QuestionGenerationOutput(
                questions=valid_questions,
                warnings=warnings,
                provider=outcome.result.provider,
                model=outcome.result.model,
                prompt_version=PROMPT_VERSION,
                usage=outcome.result.usage,
                retry_count=total_retries,
            )
        last_errors = errors

    raise ApiError(
        502,
        "interview_generation_invalid",
        "Generated interview questions failed validation: " + "; ".join(last_errors),
    )


def map_interview_ai_error(exc: AIProviderError) -> ApiError:
    status_map = {
        "ai_not_configured": 503,
        "invalid_credentials": 503,
        "model_unavailable": 503,
        "rate_limit_exceeded": 429,
        "provider_timeout": 504,
        "provider_unavailable": 503,
        "invalid_structured_response": 502,
        "input_too_large": 422,
    }
    return ApiError(status_map.get(exc.code, 502), exc.code, exc.message)
