# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Try a grid of ranking weights: scored on the train split, checked on the dev split.

This is a sensitivity analysis, not an optimizer. Most benchmark queries return fewer
candidates than the depth, so the order rarely decides a hit, and "nothing moves" is a
valid answer. Nothing is ever applied automatically (SPRINT.md R1, R2, R6).
"""

from __future__ import annotations

import itertools
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from ..models import get_embedder
from ..ranking import RankingWeights, weights_from_env
from ..retrieval import RetrievalOptions
from .aggregate import summarize
from .fixture_types import FixtureSet
from .metrics import Ratio
from .results import QueryResult
from .runner import DEFAULT_K, prepare_run, run_query

Weights = tuple[float, float, float, float]  # relevance, confidence, freshness, usefulness

GRID = (
    (0.4, 0.5, 0.65, 0.8),   # relevance
    (0.05, 0.15, 0.25),      # confidence
    (0.0, 0.05, 0.15),       # freshness
    (0.05, 0.15, 0.25),      # usefulness
)


@dataclass(frozen=True)
class SplitScore:
    queries: int
    hits: Ratio
    mrr: float | None
    precision: float | None


@dataclass(frozen=True)
class TuneRow:
    weights: Weights
    train: SplitScore
    dev: SplitScore


@dataclass(frozen=True)
class TuneResult:
    rows: tuple[TuneRow, ...]   # best on train first
    current: TuneRow            # the weights AMCO uses now
    evaluated: int


def _normalized(values: tuple[float, ...]) -> Weights:
    total = sum(values)
    return tuple(round(v / total, 4) for v in values)  # type: ignore[return-value]


def candidate_grid() -> list[Weights]:
    """Every combination, scaled to sum to 1 (scaling never changes an ordering) and de-duplicated."""
    seen: dict[Weights, None] = {}
    for combo in itertools.product(*GRID):
        seen[_normalized(combo)] = None
    return list(seen)


def _score(results: list[QueryResult], split: str) -> SplitScore:
    chosen = [r for r in results if r.split == split]
    summary = summarize(chosen)
    return SplitScore(len(chosen), summary.candidates.hits, summary.candidates.mrr, summary.selected.precision)


class _CachingEmbedder:
    """Embeds each distinct query once, so a hybrid grid does not call the model 100 times per query."""

    def __init__(self, inner) -> None:
        self._inner = inner
        self.name = inner.name
        self._cache: dict[str, list[float]] = {}

    def embed(self, texts, *, query=False, timeout=None):
        if not query:
            return self._inner.embed(texts, query=query, timeout=timeout)
        out = []
        for text in texts:
            if text not in self._cache:
                self._cache[text] = self._inner.embed([text], query=True, timeout=timeout)[0]
            out.append(self._cache[text])
        return out


def run_tune(
    fixtures: FixtureSet,
    options: RetrievalOptions | None = None,
    k: int = DEFAULT_K,
    top: int = 5,
    now: datetime | None = None,
    progress: Callable[[str], None] | None = None,
) -> TuneResult:
    """Score every weight setting on the train split and report the dev split beside it."""
    say = progress or (lambda message: None)
    opts = options if options is not None else RetrievalOptions(mode="fts")
    if opts.mode == "hybrid":
        opts = replace(opts, embedder=_CachingEmbedder(opts.embedder or get_embedder()))
    queries = [q for q in fixtures.queries if q.split in ("train", "dev")]
    current_weights = weights_from_env()
    default = _normalized(
        (current_weights.relevance, current_weights.confidence,
         current_weights.freshness, current_weights.usefulness)
    )
    with tempfile.TemporaryDirectory(prefix="amco-tune-", ignore_cleanup_errors=True) as folder:
        path = Path(folder) / "tune.sqlite3"
        key_by_id, opts = prepare_run(fixtures, path, now, opts)

        def row_for(weights: Weights) -> TuneRow:
            run_opts = replace(opts, weights=RankingWeights(*weights))
            results = [run_query(q, path, key_by_id, k, run_opts) for q in queries]
            return TuneRow(weights, _score(results, "train"), _score(results, "dev"))

        grid = candidate_grid()
        rows = []
        for index, weights in enumerate(grid, start=1):
            rows.append(row_for(weights))
            if index % 20 == 0:
                say(f"  {index} of {len(grid)} settings tried")
        current = row_for(default)

    def key(row: TuneRow):
        hits = row.train.hits.value if row.train.hits.value is not None else -1.0
        distance = sum(abs(a - b) for a, b in zip(row.weights, default))
        return (-hits, -(row.train.mrr or 0.0), -(row.train.precision or 0.0), distance)

    ordered = tuple(sorted(rows, key=key)[: max(1, top)])
    return TuneResult(ordered, current, len(grid))