from __future__ import annotations

from ..config import provider_name
from .base import ChatModel, ModelError
from .ollama import OllamaChat

PROVIDERS = {"ollama": OllamaChat}


def get_model() -> ChatModel:
    """Return the adapter selected by AMCO_PROVIDER (default: ollama)."""
    provider = provider_name()
    factory = PROVIDERS.get(provider)
    if factory is None:
        available = ", ".join(sorted(PROVIDERS))
        raise ModelError(
            f"Unknown model provider '{provider}'. "
            f"Available providers: {available}. Set AMCO_PROVIDER to one of them."
        )
    return factory()


__all__ = ["ChatModel", "ModelError", "OllamaChat", "PROVIDERS", "get_model"]