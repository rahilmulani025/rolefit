from app.core.errors import ApiError


class AIProviderError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 502,
        retryable: bool = False,
        error_category: str = "provider_error",
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.retryable = retryable
        self.error_category = error_category
        self.retry_after_seconds = retry_after_seconds

    def to_api_error(self) -> ApiError:
        headers = None
        if self.retry_after_seconds is not None and self.status_code in {429, 503}:
            headers = {"Retry-After": str(max(1, int(self.retry_after_seconds)))}
        return ApiError(self.status_code, self.code, self.message, headers=headers)


def ai_not_configured(
    message: str = "AI candidate profile generation is not configured.",
) -> AIProviderError:
    return AIProviderError(
        "ai_not_configured",
        message,
        status_code=503,
        retryable=False,
        error_category="configuration",
    )


def ai_invalid_credentials() -> AIProviderError:
    return AIProviderError(
        "ai_invalid_credentials",
        "AI provider credentials are invalid or unauthorized.",
        status_code=503,
        retryable=False,
        error_category="authentication",
    )


def ai_model_unavailable(model: str) -> AIProviderError:
    return AIProviderError(
        "ai_model_unavailable",
        f"Configured AI model '{model}' is unavailable.",
        status_code=503,
        retryable=False,
        error_category="model_unavailable",
    )


def ai_rate_limited(retry_after_seconds: float | None = None) -> AIProviderError:
    return AIProviderError(
        "ai_rate_limited",
        "AI provider rate limit reached. Please try again in a moment.",
        status_code=429,
        retryable=True,
        error_category="rate_limit",
        retry_after_seconds=retry_after_seconds,
    )


def ai_timeout() -> AIProviderError:
    return AIProviderError(
        "ai_timeout",
        "AI generation timed out. Please try again.",
        status_code=504,
        retryable=True,
        error_category="timeout",
    )


def ai_provider_unavailable() -> AIProviderError:
    return AIProviderError(
        "ai_provider_unavailable",
        "The AI provider is temporarily unavailable. Please try again.",
        status_code=503,
        retryable=True,
        error_category="provider_unavailable",
    )


def ai_invalid_response(
    message: str = "The AI provider returned an invalid structured response.",
) -> AIProviderError:
    return AIProviderError(
        "ai_invalid_response",
        message,
        status_code=502,
        retryable=True,
        error_category="invalid_response",
    )


def ai_input_too_large(max_chars: int) -> AIProviderError:
    return AIProviderError(
        "ai_input_too_large",
        f"Resume text exceeds the maximum {max_chars:,} character limit for AI processing.",
        status_code=422,
        retryable=False,
        error_category="input_too_large",
    )
