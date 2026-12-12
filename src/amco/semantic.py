# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Turning memories into vectors. The embedder is passed in, so this loads no adapter.

Failures never raise to the caller: an unreachable embedder just leaves memories
without vectors, and they stay reachable through full-text search (SPRINT.md E4, E6).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .config import embed_batch_size, embed_write_timeout_seconds
from .models import Embedder, ModelError
from .storage import (
    VectorError,
    get_memory,
    memories_missing_vectors,
    upsert_vectors,
)


@dataclass(frozen=True)
class EmbedReport:
    total: int            # memories that needed a vector when the run started
    embedded: int
    remaining: int        # still without a vector (the run stopped, or the content changed)
    error: str | None = None


def embed_missing(
    embedder: Embedder,
    db_path: Path | None = None,
    progress: Callable[[int, int], None] | None = None,
    batch_size: int | None = None,
) -> EmbedReport:
    """Embed every memory that has no up-to-date vector, one batch at a time.

    Each batch is committed before the next request, so a failure keeps everything
    already done and a re-run continues where it stopped. A ModelError or VectorError
    stops the run (later batches would fail the same way) and is returned in the report.
    """
    model = embedder.name
    size = max(1, batch_size or embed_batch_size())
    todo = memories_missing_vectors(model, db_path=db_path)
    embedded = 0
    for start in range(0, len(todo), size):
        chunk = todo[start : start + size]
        texts = [m["content"] for m in chunk]
        try:
            vectors = embedder.embed(texts)
            if len(vectors) != len(chunk):
                raise ModelError(
                    f"The embedder returned {len(vectors)} vectors for {len(chunk)} texts."
                )
            items = [(m["id"], v, m["content"]) for m, v in zip(chunk, vectors)]
            embedded += upsert_vectors(model, items, db_path=db_path)
        except (ModelError, VectorError) as exc:
            return EmbedReport(len(todo), embedded, len(todo) - embedded, str(exc))
        if progress is not None:
            progress(start + len(chunk), len(todo))
    return EmbedReport(len(todo), embedded, len(todo) - embedded)


def embed_memory(memory_id: int, embedder: Embedder, db_path: Path | None = None) -> bool:
    """Embed one memory, best effort. True if a vector was stored."""
    memory = get_memory(memory_id, db_path=db_path)
    if memory is None:
        return False
    try:
        vectors = embedder.embed([memory["content"]], timeout=embed_write_timeout_seconds())
        if len(vectors) != 1:
            return False
        stored = upsert_vectors(
            embedder.name, [(memory_id, vectors[0], memory["content"])], db_path=db_path
        )
    except (ModelError, VectorError):
        return False
    return stored == 1