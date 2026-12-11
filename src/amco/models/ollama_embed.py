# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from __future__ import annotations

import httpx

from ..config import (
    embed_dimensions,
    embed_identity,
    embed_keep_alive,
    embed_model_name,
    embed_query_instruction,
    embed_query_timeout_seconds,
    embed_timeout_seconds,
    ollama_url,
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


def _shorten(vectors: list[list[float]], dims: int) -> list[list[float]]:
    """Keep the first `dims` components (Matryoshka truncation). Storage re-normalizes."""
    if len(vectors[0]) < dims:
        raise ModelError(
            f"The model returned {len(vectors[0])} dimensions, fewer than "
            f"AMCO_EMBED_DIMENSIONS={dims}. Lower the setting or unset it."
        )
    return [v[:dims] for v in vectors]


class OllamaEmbedder:
    """Embedding adapter for a local Ollama server (/api/embed)."""

    def __init__(self, model: str | None = None) -> None:
        """`model` overrides AMCO_EMBED_MODEL for this adapter (used by `eval run --embed-model`)."""
        self._model = model.strip() if model and model.strip() else None

    @property
    def model(self) -> str:
        """The Ollama model tag that is sent in requests."""
        return self._model or embed_model_name()

    @property
    def name(self) -> str:
        """The identity vectors are stored under (the model, plus '@<dims>' when shortened)."""
        return embed_identity(self.model)

    def embed(
        self, texts: list[str], *, query: bool = False, timeout: float | None = None
    ) -> list[list[float]]:
        if not texts:
            return []
        inputs = [format_query(t) for t in texts] if query else list(texts)
        base_url = ollama_url()
        model = self.model
        if timeout is None:
            timeout = embed_query_timeout_seconds() if query else embed_timeout_seconds()
        payload: dict = {"model": model, "input": inputs}
        keep_alive = embed_keep_alive()
        if keep_alive is not None:
            payload["keep_alive"] = keep_alive
        try:
            response = httpx.post(f"{base_url}/api/embed", json=payload, timeout=timeout)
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
        except httpx.TimeoutException as exc:
            raise ModelError(
                f"Ollama did not answer within {timeout:g} s. On a slow machine raise "
                "AMCO_EMBED_TIMEOUT_SECONDS (stored memories), AMCO_EMBED_WRITE_TIMEOUT_SECONDS "
                "(saves) or AMCO_EMBED_QUERY_TIMEOUT_SECONDS (searches), or lower AMCO_EMBED_BATCH."
            ) from exc
        except httpx.HTTPError as exc:
            raise ModelError(f"Ollama request failed: {exc}") from exc
        vectors = _parse(response, len(inputs))
        dims = embed_dimensions()
        return _shorten(vectors, dims) if dims else vectors