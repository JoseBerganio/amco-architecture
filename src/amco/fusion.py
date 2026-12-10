# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Combine a full-text result list and a semantic result list into one.

Pure functions over plain dicts: no database, no models. Inputs are never changed.
Every returned dict is a memory with a positive `match_score` (the fused score), so the
ranking module can treat it like any other candidate, and with the diagnostic fields
`fts_rank`, `fts_score`, `vector_rank` and `vector_score` where they apply.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def _merge(fts: Sequence[dict[str, Any]], vec: Sequence[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    merged: dict[int, dict[str, Any]] = {}
    for rank, memory in enumerate(fts, start=1):
        merged[memory["id"]] = {
            **memory,
            "fts_rank": rank,
            "fts_score": float(memory.get("match_score", 0.0)),
        }
    for rank, memory in enumerate(vec, start=1):
        entry = merged.setdefault(memory["id"], dict(memory))
        entry["vector_rank"] = rank
        entry["vector_score"] = float(memory["vector_score"])
    return merged


def _sorted(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(entries, key=lambda e: (e["match_score"], e["id"]), reverse=True)


def fuse_rrf(
    fts: Sequence[dict[str, Any]], vec: Sequence[dict[str, Any]], k: int = 60
) -> list[dict[str, Any]]:
    """Reciprocal rank fusion: each list contributes 1 / (k + rank). Needs no score scaling."""
    if k < 1:
        raise ValueError("RRF k must be at least 1.")
    fused = []
    for entry in _merge(fts, vec).values():
        score = 0.0
        if "fts_rank" in entry:
            score += 1.0 / (k + entry["fts_rank"])
        if "vector_rank" in entry:
            score += 1.0 / (k + entry["vector_rank"])
        fused.append({**entry, "match_score": score})
    return _sorted(fused)


def fuse_weighted(
    fts: Sequence[dict[str, Any]], vec: Sequence[dict[str, Any]], vector_weight: float = 0.5
) -> list[dict[str, Any]]:
    """(1 - w) * BM25 scaled to the best hit + w * cosine. A memory missing from a list scores 0 there."""
    if not 0.0 <= vector_weight <= 1.0:
        raise ValueError("The vector weight must be between 0 and 1.")
    best = max((float(m.get("match_score", 0.0)) for m in fts), default=0.0)
    fused = []
    for entry in _merge(fts, vec).values():
        fts_part = entry["fts_score"] / best if "fts_rank" in entry and best > 0 else 0.0
        vec_part = max(0.0, entry["vector_score"]) if "vector_rank" in entry else 0.0
        score = (1.0 - vector_weight) * fts_part + vector_weight * vec_part
        if score > 0:
            fused.append({**entry, "match_score": score})
    return _sorted(fused)