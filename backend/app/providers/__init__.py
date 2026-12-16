"""Vision provider factory."""

from app.providers.base import ProviderError, VisionProvider
from app.providers.gemini import GeminiVisionProvider
from app.providers.mock import MockVisionProvider


def get_vision_provider(
    provider_name: str,
    api_key: str = "",
    model: str = "gemini-3.5-flash-lite",
) -> VisionProvider:
    normalized = (provider_name or "gemini").strip().lower()
    if normalized == "gemini":
        return GeminiVisionProvider(api_key=api_key, model=model)
    if normalized == "mock":
        return MockVisionProvider()
    raise ProviderError(f"Unsupported vision provider: '{provider_name}'.")
