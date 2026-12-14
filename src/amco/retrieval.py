# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Finding candidate memories: full-text only, or hybrid (full-text plus semantic).

fts mode is exactly what AMCO did before: search_candidates, then rank_memories.
hybrid mode adds a semantic list, fuses the two, then ranks ONCE. Any problem with
the semantic side falls back to the full-text result and says why in `notes`, so a
down embedder never costs the user an answer (SPRINT.md E6).

This module does not import the AME: it takes plain values, so ame can import it.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import (
    DEFAULT_RRF_K,
    DEFAULT_VECTOR_MIN_SCORE,
    DEFAULT_VECTOR_WEIGHT,
    retrieval_fusion,
    retrieval_mode,
    rrf_k,
    vector_min_score,
    DEFAULT_FTS_MIN_RATIO, 
    fts_min_ratio, 
    vector_margin,
)
from .fusion import fuse_rrf, fuse_weighted
from .models import Embedder, ModelError, get_embedder
from .ranking import RankingWeights, rank_memories
from .storage import VectorError, search_candidates, vector_candidates, vector_coverage

MODES = ("fts", "hybrid")
FUSIONS = ("rrf", "weighted")
MIN_POOL = 20
_REINDEX = "run: amco memory reindex --vectors"


@dataclass(frozen=True)
class RetrievalOptions:
    mode: str = "fts"
    db_path: Path | None = None
    weights: RankingWeights | None = None   # None: weights from the environment, as before
    pool: int | None = None                 # None: max(limit * 4, MIN_POOL), as before
    fusion: str = "rrf"
    rrf_k: int = DEFAULT_RRF_K
    vector_weight: float = DEFAULT_VECTOR_WEIGHT        # weighted fusion only
    min_vector_score: float = DEFAULT_VECTOR_MIN_SCORE  # weakest cosine a semantic match may have
    fts_min_ratio: float = DEFAULT_FTS_MIN_RATIO   # drop full-text matches below this share of the best (0 = off)
    vector_margin: float | None = None             # drop semantic matches this far below the best cosine
    embedder: Embedder | None = field(default=None, compare=False, repr=False)

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"Unknown retrieval mode '{self.mode}'. Use fts or hybrid.")
        if self.fusion not in FUSIONS:
            raise ValueError(f"Unknown fusion '{self.fusion}'. Use rrf or weighted.")
        if self.rrf_k < 1:
            raise ValueError("RRF k must be at least 1.")
        if not 0.0 <= self.vector_weight <= 1.0:
            raise ValueError("The vector weight must be between 0 and 1.")
        if not 0.0 <= self.min_vector_score <= 1.0:
            raise ValueError("The minimum vector score must be between 0 and 1.")
        if self.pool is not None and self.pool < 1:
            raise ValueError("The pool must be at least 1.")
        if not 0.0 <= self.fts_min_ratio <= 1.0:
            raise ValueError("The full-text minimum ratio must be between 0 and 1.")
        if self.vector_margin is not None and not 0.0 < self.vector_margin <= 1.0:
            raise ValueError("The vector margin must be above 0 and at most 1.")

    @classmethod
    def from_config(cls, **overrides: Any) -> "RetrievalOptions":
        """Options from the AMCO_* settings. Keyword overrides win."""
        values: dict[str, Any] = dict(
            mode=retrieval_mode(),
            fusion=retrieval_fusion(),
            rrf_k=rrf_k(),
            min_vector_score=vector_min_score(),
            fts_min_ratio=fts_min_ratio(),
            vector_margin=vector_margin(),
        )
        values.update(overrides)
        return cls(**values)


@dataclass(frozen=True)
class RetrievalResult:
    memories: list[dict[str, Any]]      # ranked, best first
    mode: str                           # the mode actually used
    requested: str                      # the mode that was asked for
    embed_ms: float = 0.0               # time spent embedding the query
    notes: tuple[str, ...] = ()         # why a fallback happened, or what is incomplete


def _relative_cutoff(fts: list[dict[str, Any]], ratio: float) -> list[dict[str, Any]]:
    """Keep full-text matches scoring at least `ratio` of the best one (the list is best first)."""
    if ratio <= 0 or not fts:
        return fts
    best = float(fts[0].get("match_score", 0.0))
    if best <= 0:
        return fts
    return [m for m in fts if float(m.get("match_score", 0.0)) >= ratio * best]

def _semantic(
    query: str, pool: int, options: RetrievalOptions
) -> tuple[list[dict[str, Any]] | None, float, list[str]]:
    """The semantic candidate list, or None when hybrid cannot be used (with the reasons)."""
    notes: list[str] = []
    embed_ms = 0.0
    try:
        embedder = options.embedder or get_embedder()
        started = time.perf_counter()
        vectors = embedder.embed([query], query=True)
        embed_ms = (time.perf_counter() - started) * 1000
        if len(vectors) != 1:
            raise ModelError("The embedder returned no query vector.")
        query_vec = vectors[0]
        model = embedder.name
        coverage = vector_coverage(model, db_path=options.db_path)
        if not coverage.dims:
            return None, embed_ms, [f"no vectors for {model}; {_REINDEX}"]
        if len(query_vec) not in coverage.dims:
            stored = ", ".join(str(d) for d in sorted(coverage.dims))
            return None, embed_ms, [
                f"vector dimension mismatch for {model}: stored {stored}, query {len(query_vec)}; "
                f"{_REINDEX}"
            ]
        have = sum(coverage.dims.values())
        if have < coverage.memories:
            notes.append(f"{have} of {coverage.memories} memories have vectors for {model}; {_REINDEX}")
        found = vector_candidates(query_vec, pool, model, db_path=options.db_path)
    except (ModelError, VectorError) as exc:
        return None, embed_ms, [f"semantic search unavailable ({exc}); used full-text search only"]
    found = [m for m in found if m["vector_score"] >= options.min_vector_score]
    if options.vector_margin is not None and found:
        best = found[0]["vector_score"]  # best first
        found = [m for m in found if m["vector_score"] >= best - options.vector_margin]
    return found, embed_ms, notes


def find_candidates(
    query: str, limit: int, history: bool, options: RetrievalOptions
) -> RetrievalResult:
    """The `limit` best memories for `query`, ranked once. `history` lifts the long-term demotion."""
    limit = max(1, limit)
    pool = options.pool or max(limit * 4, MIN_POOL)
    fts = search_candidates(query, pool=pool, db_path=options.db_path)
    fts = _relative_cutoff(fts, options.fts_min_ratio)

    def ranked(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return rank_memories(candidates, weights=options.weights, history=history)[:limit]

    if options.mode != "hybrid":
        return RetrievalResult(ranked(fts), "fts", options.mode)

    vec, embed_ms, notes = _semantic(query, pool, options)
    if vec is None:
        return RetrievalResult(ranked(fts), "fts", "hybrid", embed_ms, tuple(notes))
    if options.fusion == "weighted":
        fused = fuse_weighted(fts, vec, options.vector_weight)
    else:
        fused = fuse_rrf(fts, vec, options.rrf_k)
    return RetrievalResult(ranked(fused), "hybrid", "hybrid", embed_ms, tuple(notes))