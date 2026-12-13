import json
import time

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from app.ai.exceptions import (
    ai_invalid_credentials,
    ai_invalid_response,
    ai_model_unavailable,
    ai_provider_unavailable,
    ai_rate_limited,
    ai_timeout,
)
from app.ai.providers.base import (
    AIProvider,
    AIUsageMetadata,
    StructuredGenerationRequest,
    StructuredGenerationResult,
)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash"


class GeminiProvider(AIProvider):
    provider_name = "gemini"

    def __init__(self, api_key: str, default_model: str | None = None) -> None:
        self._api_key = api_key
        self.default_model = (default_model or "").strip() or DEFAULT_GEMINI_MODEL

    def generate_structured(
        self, request: StructuredGenerationRequest
    ) -> StructuredGenerationResult:
        model = (request.model or "").strip() or self.default_model
        client = genai.Client(api_key=self._api_key)
        schema_json = json.dumps(request.response_schema.model_json_schema())
        system_prompt = (
            f"{request.system_instructions}\n\n"
            f"Target JSON Schema ({request.schema_name}):\n{schema_json}"
        )
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
            response_mime_type="application/json",
            thinking_config=types.ThinkingConfig(thinking_budget=256),
            http_options=types.HttpOptions(
                timeout=max(1000, int((request.timeout_seconds or 60.0) * 1000))
            ),
        )

        started = time.monotonic()
        try:
            response = client.models.generate_content(
                model=model,
                contents=request.user_prompt,
                config=config,
            )
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", None)
            if code in {401, 403}:
                raise ai_invalid_credentials() from None
            if code == 404:
                raise ai_model_unavailable(model) from None
            if code == 429:
                raise ai_rate_limited() from None
            if code in {408, 504}:
                raise ai_timeout() from None
            raise ai_provider_unavailable() from None
        except TimeoutError:
            raise ai_timeout() from None
        except OSError:
            raise ai_provider_unavailable() from None
        except Exception as exc:
            if "timeout" in type(exc).__name__.lower() or "timed out" in str(exc).lower():
                raise ai_timeout() from None
            raise ai_provider_unavailable() from None

        latency_ms = int((time.monotonic() - started) * 1000)
        raw_text = getattr(response, "text", None) or ""
        if not raw_text.strip():
            raise ai_invalid_response("Gemini returned an empty response.")

        try:
            parsed = request.response_schema.model_validate_json(raw_text)
        except ValidationError:
            raise ai_invalid_response(
                "Gemini returned JSON that failed schema validation."
            ) from None

        usage_meta = getattr(response, "usage_metadata", None)
        usage = AIUsageMetadata(
            input_tokens=getattr(usage_meta, "prompt_token_count", None) if usage_meta else None,
            output_tokens=(
                getattr(usage_meta, "candidates_token_count", None) if usage_meta else None
            ),
            latency_ms=latency_ms,
        )
        return StructuredGenerationResult(
            provider=self.provider_name,
            model=model,
            parsed=parsed,
            usage=usage,
        )
