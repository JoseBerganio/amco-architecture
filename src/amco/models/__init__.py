# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from __future__ import annotations

from ..config import provider_name
from .base import ChatModel, Embedder, ModelError
from .ollama import OllamaChat
from .ollama_embed import OllamaEmbedder

PROVIDERS = {"ollama": OllamaChat}
EMBED_PROVIDERS = {"ollama": OllamaEmbedder}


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


def get_embedder() -> Embedder:
    """Return the embedding adapter selected by AMCO_PROVIDER (default: ollama)."""
    provider = provider_name()
    factory = EMBED_PROVIDERS.get(provider)
    if factory is None:
        available = ", ".join(sorted(EMBED_PROVIDERS))
        raise ModelError(
            f"Unknown embedding provider '{provider}'. "
            f"Available providers: {available}. Set AMCO_PROVIDER to one of them."
        )
    return factory()


__all__ = [
    "ChatModel", "EMBED_PROVIDERS", "Embedder", "ModelError", "OllamaChat",
    "OllamaEmbedder", "PROVIDERS", "get_embedder", "get_model",
]