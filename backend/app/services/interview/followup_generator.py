from dataclasses import dataclass

from app.ai.prompts.interview_followup_generation_v1 import (
    PROMPT_VERSION,
    SYSTEM_INSTRUCTIONS,
    build_followup_user_prompt,
)
from app.ai.providers.base import AIUsageMetadata, StructuredGenerationRequest
from app.ai.schemas.interview import GeneratedFollowupDraft
from app.ai.service import AIService
from app.core.settings import Settings


@dataclass(frozen=True)
class FollowupGenerationOutput:
    draft: GeneratedFollowupDraft
    provider: str
    model: str
    prompt_version: str
    usage: AIUsageMetadata
    retry_count: int


def generate_adaptive_followup(
    *,
    target_role: str,
    primary_question_text: str,
    primary_category: str,
    primary_difficulty: str,
    submitted_answer: str,
    previously_asked: list[str],
    is_adaptive_difficulty: bool,
    settings: Settings,
    allow_fallback: bool = False,
) -> FollowupGenerationOutput:
    user_prompt = build_followup_user_prompt(
        target_role=target_role,
        primary_question_text=primary_question_text,
        primary_category=primary_category,
        primary_difficulty=primary_difficulty,
        submitted_answer=submitted_answer,
        previously_asked=previously_asked,
        is_adaptive_difficulty=is_adaptive_difficulty,
    )
    req = StructuredGenerationRequest(
        system_instructions=SYSTEM_INSTRUCTIONS,
        user_prompt=user_prompt,
        response_schema=GeneratedFollowupDraft,
        schema_name="GeneratedFollowupDraft",
        temperature=0.2,
        max_output_tokens=min(settings.ai_max_output_tokens, 1200),
        timeout_seconds=float(settings.ai_timeout_seconds),
    )
    outcome = AIService(settings).generate_structured(req, allow_fallback=allow_fallback)
    draft = GeneratedFollowupDraft.model_validate(outcome.result.parsed)
    return FollowupGenerationOutput(
        draft=draft,
        provider=outcome.result.provider,
        model=outcome.result.model,
        prompt_version=PROMPT_VERSION,
        usage=outcome.result.usage,
        retry_count=outcome.retry_count,
    )
