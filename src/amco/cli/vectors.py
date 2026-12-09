# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""`amco memory vectors`: semantic-vector coverage, and a preview of semantic matches."""

from __future__ import annotations

from typing import Optional

import typer

from ..config import embed_model_name
from ..models import ModelError, get_embedder
from ..storage import VectorError, vector_candidates, vector_stats
from .common import console, err_console, handle_schema_errors


@handle_schema_errors
def memory_vectors(
    query: Optional[str] = typer.Option(
        None, "--query", "-q",
        help="Embed this text and list the closest memories (a preview of semantic search).",
    ),
    limit: int = typer.Option(5, "--limit", min=1, max=50, help="Maximum matches with --query."),
) -> None:
    """Show semantic-vector coverage, or preview semantic matches for a query."""
    if query is None:
        model = embed_model_name()
        stats = vector_stats(model)
        console.print(f"Memories: {stats.memories}")
        console.print(f"Vectors:  {stats.vectors}")
        for name, dim, count in stats.models:
            console.print(f"  {name} ({dim} dims): {count}", markup=False)
        if stats.missing:
            console.print(
                f"{stats.missing} memories have no up-to-date vector for {model}. "
                "Run: amco memory reindex --vectors",
                markup=False,
            )
        elif stats.memories:
            console.print(f"Every memory has an up-to-date vector for {model}.", markup=False)
        return

    try:
        embedder = get_embedder()
        query_vec = embedder.embed([query], query=True)[0]
        matches = vector_candidates(query_vec, limit, embedder.name)
    except (ModelError, VectorError) as exc:
        err_console.print(str(exc), markup=False, highlight=False)
        raise typer.Exit(code=1) from exc
    if not matches:
        console.print(
            f"No vectors for {embedder.name} yet. Run: amco memory reindex --vectors",
            markup=False,
        )
        return
    for item in matches:
        console.print(
            f"#{item['id']} (cosine {item['vector_score']:.3f}) "
            f"[{item['memory_type']}/{item['category']}] {item['content']}",
            markup=False,
            highlight=False,
        )