from app.ai.exceptions import ai_not_configured
from app.ai.providers.base import AIProvider
from app.ai.providers.gemini_provider import GeminiProvider
from app.ai.providers.groq_provider import GroqProvider
from app.core.settings import AIProviderName, Settings


def create_provider(provider_name: AIProviderName | None, settings: Settings) -> AIProvider:
    if provider_name == "groq":
        if not settings.groq_api_key:
            raise ai_not_configured("Groq API key is not configured.")
        return GroqProvider(
            api_key=settings.groq_api_key.get_secret_value(),
            default_model=settings.groq_model,
        )
    if provider_name == "gemini":
        if not settings.gemini_api_key:
            raise ai_not_configured("Gemini API key is not configured.")
        return GeminiProvider(
            api_key=settings.gemini_api_key.get_secret_value(),
            default_model=settings.gemini_model,
        )
    raise ai_not_configured("No AI provider is configured.")


def is_provider_configured(provider_name: AIProviderName | None, settings: Settings) -> bool:
    if provider_name == "groq":
        return settings.groq_api_key is not None
    if provider_name == "gemini":
        return settings.gemini_api_key is not None
    return False
