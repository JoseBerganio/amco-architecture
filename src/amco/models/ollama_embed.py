# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from __future__ import annotations

import httpx

from ..config import (
    embed_model_name,
    embed_query_instruction,
    embed_timeout_seconds,
    ollama_url,
    embed_query_timeout_seconds,
)
from .base import ModelError

_UNEXPECTED = "Ollama returned an unexpected embedding response format."


def format_query(text: str) -> str:
    """Qwen3-Embedding query format: a task line, then the query (no space after 'Query:')."""
    return f"Instruct: {embed_query_instruction()}\nQuery:{text}"


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _parse(response: httpx.Response, expected: int) -> list[list[float]]:
    try:
        rows = response.json()["embeddings"]
    except (ValueError, KeyError, TypeError) as exc:
        raise ModelError(_UNEXPECTED) from exc
    if not isinstance(rows, list) or len(rows) != expected:
        raise ModelError(_UNEXPECTED)
    vectors: list[list[float]] = []
    for row in rows:
        if not isinstance(row, list) or not row or not all(_is_number(x) for x in row):
            raise ModelError(_UNEXPECTED)
        vectors.append([float(x) for x in row])
    if len({len(v) for v in vectors}) != 1:
        raise ModelError(_UNEXPECTED)
    return vectors


class OllamaEmbedder:
    """Embedding adapter for a local Ollama server (/api/embed)."""

    def __init__(self, model: str | None = None) -> None:
        """`model` overrides AMCO_EMBED_MODEL for this adapter (used by `eval run --embed-model`)."""
        self._model = model.strip() if model and model.strip() else None

    @property
    def name(self) -> str:
        return self._model or embed_model_name()

    def embed(
        self, texts: list[str], *, query: bool = False, timeout: float | None = None
    ) -> list[list[float]]:
        if not texts:
            return []
        inputs = [format_query(t) for t in texts] if query else list(texts)
        base_url = ollama_url()
        model = self.name
        if timeout is None:
            timeout = embed_query_timeout_seconds() if query else embed_timeout_seconds()
        try:
            response = httpx.post(
                f"{base_url}/api/embed",
                json={"model": model, "input": inputs},
                timeout=timeout,
            )
            response.raise_for_status()
        except httpx.ConnectError as exc:
            raise ModelError(
                f"Cannot connect to Ollama at {base_url}. Start Ollama and confirm it is running."
            ) from exc
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                raise ModelError(
                    f"Embedding model '{model}' was not found. Run: ollama pull {model}"
                ) from exc
            detail = exc.response.text[:500]
            raise ModelError(
                f"Ollama returned HTTP {exc.response.status_code}: {detail}"
            ) from exc
        except httpx.HTTPError as exc:
            raise ModelError(f"Ollama request failed: {exc}") from exc
        return _parse(response, len(inputs))