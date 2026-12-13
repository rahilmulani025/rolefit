import json
import time

import groq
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

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


class GroqProvider(AIProvider):
    provider_name = "groq"

    def __init__(self, api_key: str, default_model: str | None = None) -> None:
        self._api_key = api_key
        self.default_model = (default_model or "").strip() or DEFAULT_GROQ_MODEL

    def generate_structured(
        self, request: StructuredGenerationRequest
    ) -> StructuredGenerationResult:
        model = (request.model or "").strip() or self.default_model
        client = groq.Groq(
            api_key=self._api_key,
            timeout=request.timeout_seconds or 60.0,
            max_retries=0,
        )
        schema_json = json.dumps(request.response_schema.model_json_schema())
        system_prompt = (
            f"{request.system_instructions}\n\n"
            f"Target JSON Schema ({request.schema_name}):\n{schema_json}"
        )

        started = time.monotonic()
        try:
            completion = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": request.user_prompt},
                ],
                temperature=request.temperature,
                max_completion_tokens=request.max_output_tokens,
                response_format={"type": "json_object"},
            )
        except groq.AuthenticationError:
            raise ai_invalid_credentials() from None
        except groq.NotFoundError:
            raise ai_model_unavailable(model) from None
        except groq.RateLimitError as exc:
            retry_after: float | None = None
            if exc.response is not None:
                raw_ra = exc.response.headers.get("retry-after")
                if raw_ra:
                    try:
                        retry_after = float(raw_ra)
                    except ValueError:
                        retry_after = None
            raise ai_rate_limited(retry_after) from None
        except groq.APITimeoutError:
            raise ai_timeout() from None
        except groq.APIConnectionError:
            raise ai_provider_unavailable() from None
        except groq.BadRequestError as exc:
            if exc.status_code == 404 or "model" in str(exc).lower():
                raise ai_model_unavailable(model) from None
            raise ai_invalid_response("AI provider rejected the structured request.") from None
        except groq.APIStatusError:
            raise ai_provider_unavailable() from None

        latency_ms = int((time.monotonic() - started) * 1000)
        content = ""
        if completion.choices:
            content = completion.choices[0].message.content or ""
        if not content.strip():
            raise ai_invalid_response("Groq returned an empty response.")

        try:
            parsed = request.response_schema.model_validate_json(content)
        except ValidationError:
            raise ai_invalid_response("Groq returned JSON that failed schema validation.") from None

        usage_obj = getattr(completion, "usage", None)
        usage = AIUsageMetadata(
            input_tokens=getattr(usage_obj, "prompt_tokens", None) if usage_obj else None,
            output_tokens=getattr(usage_obj, "completion_tokens", None) if usage_obj else None,
            latency_ms=latency_ms,
        )
        return StructuredGenerationResult(
            provider=self.provider_name,
            model=getattr(completion, "model", None) or model,
            parsed=parsed,
            usage=usage,
        )
