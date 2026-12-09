# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT
  
"""Best-effort embedding after a memory is written, only in hybrid mode."""

from __future__ import annotations

from ..config import retrieval_mode
from ..models import ModelError, get_embedder
from ..semantic import embed_memory
from .common import console

_HINT = "It is still searchable by words. Run: amco memory reindex --vectors"


def embed_after_write(memory_id: int) -> None:
    """Embed a freshly written or edited memory. Never raises, never blocks the save."""
    if retrieval_mode() != "hybrid":
        return
    try:
        embedder = get_embedder()
    except ModelError as exc:
        console.print(f"Not embedded: {exc} {_HINT}", markup=False, highlight=False)
        return
    if not embed_memory(memory_id, embedder):
        console.print(
            f"Saved, but the memory could not be embedded (is the embedding model available?). {_HINT}",
            markup=False,
            highlight=False,
        )
        