import time
from dataclasses import dataclass

from app.ai.exceptions import AIProviderError, ai_timeout
from app.ai.providers.base import StructuredGenerationRequest, StructuredGenerationResult
from app.ai.providers.factory import create_provider, is_provider_configured
from app.core.settings import Settings


@dataclass(frozen=True)
class AIServiceOutcome:
    result: StructuredGenerationResult
    retry_count: int
    used_fallback: bool


class AIService:
    """Executes structured AI requests with bounded retries, deadline, and opt-in fallback."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _run_with_retries(
        self,
        provider_name,
        request: StructuredGenerationRequest,
        deadline: float,
    ) -> tuple[StructuredGenerationResult, int]:
        provider = create_provider(provider_name, self._settings)
        max_retries = self._settings.ai_max_retries
        last_error: AIProviderError | None = None

        for attempt in range(max_retries + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0.5:
                raise ai_timeout()

            bounded_request = StructuredGenerationRequest(
                system_instructions=request.system_instructions,
                user_prompt=request.user_prompt,
                response_schema=request.response_schema,
                schema_name=request.schema_name,
                model=request.model,
                temperature=request.temperature,
                max_output_tokens=request.max_output_tokens,
                timeout_seconds=(
                    min(request.timeout_seconds, remaining)
                    if request.timeout_seconds is not None
                    else remaining
                ),
            )
            try:
                result = provider.generate_structured(bounded_request)
                return result, attempt
            except AIProviderError as exc:
                last_error = exc
                if not exc.retryable or attempt >= max_retries:
                    raise

                delay = (
                    exc.retry_after_seconds
                    if exc.retry_after_seconds is not None
                    else (0.5 * (2**attempt))
                )
                delay = min(delay, 4.0)
                if time.monotonic() + delay >= deadline:
                    raise ai_timeout() from None
                time.sleep(delay)

        assert last_error is not None
        raise last_error

    def generate_structured(
        self,
        request: StructuredGenerationRequest,
        *,
        allow_fallback: bool = False,
    ) -> AIServiceOutcome:
        deadline = time.monotonic() + float(self._settings.ai_timeout_seconds)
        primary = self._settings.ai_provider
        fallback = self._settings.ai_fallback_provider
        can_fallback = (
            allow_fallback
            and self._settings.ai_fallback_enabled
            and fallback is not None
            and fallback != primary
            and is_provider_configured(fallback, self._settings)
        )

        try:
            result, retries = self._run_with_retries(primary, request, deadline)
            return AIServiceOutcome(result=result, retry_count=retries, used_fallback=False)
        except AIProviderError as primary_exc:
            if not can_fallback or not primary_exc.retryable:
                raise
            result, fb_retries = self._run_with_retries(fallback, request, deadline)
            return AIServiceOutcome(
                result=result,
                retry_count=self._settings.ai_max_retries + fb_retries + 1,
                used_fallback=True,
            )
