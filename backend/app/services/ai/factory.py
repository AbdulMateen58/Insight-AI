from app.core.config import settings
from app.services.ai.base import AIProvider
from app.services.ai.mock_provider import MockProvider
from app.services.ai.openai_provider import OpenAIProvider


def get_ai_provider() -> AIProvider:
    """
    Returns the configured AIProvider instance based on application settings.
    Defaults to the deterministic MockProvider if no API key is set.
    """
    provider_type = settings.AI_PROVIDER.lower().strip()
    api_key = settings.AI_API_KEY.strip()

    if provider_type == "openai" and api_key:
        return OpenAIProvider(
            api_key=api_key,
            model_name=settings.AI_MODEL_NAME,
            temperature=settings.AI_TEMPERATURE,
        )

    return MockProvider()
