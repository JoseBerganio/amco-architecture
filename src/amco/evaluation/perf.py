# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Time retrieval on synthetic collections, so the cost of scanning vectors can be measured
on any machine without Ollama.

The data is random but seeded, so two runs build the same collections. It exercises the real
code paths (search_candidates, vector_candidates, find_candidates) against a throwaway database.
"""

from __future__ import annotations

import random
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from ..retrieval import RetrievalOptions, find_candidates
from ..storage import list_memories, search_candidates, session, upsert_vectors, vector_candidates
from .metrics import Distribution, describe

MODEL = "perf"
MAX_SIZE = 100_000
VOCAB_SIZE = 2000
WORDS_PER_MEMORY = 8
BATCH = 500


@dataclass(frozen=True)
class PerfRow:
    size: int
    dim: int
    build_seconds: float
    db_megabytes: float
    fts: Distribution       # full-text search only, ms
    scan: Distribution      # vector similarity over every stored vector, ms
    hybrid: Distribution    # both, fused and ranked (instant fake embedder), ms


class _FixedEmbedder:
    """Returns a prepared vector instantly, so the timing excludes the real embedding call."""

    name = MODEL

    def __init__(self, vector: list[float]) -> None:
        self._vector = vector

    def embed(self, texts, *, query=False, timeout=None):
        return [list(self._vector) for _ in texts]


def _noise(rng: random.Random, dim: int) -> list[float]:
    return [rng.gauss(0.0, 1.0) for _ in range(dim)]


def _build(db: Path, size: int, dim: int, rng: random.Random, vocab: list[str]) -> None:
    rows = [(" ".join(rng.sample(vocab, WORDS_PER_MEMORY)),) for _ in range(size)]
    with session(db) as conn:  # one bulk insert; the full-text triggers index every row
        conn.executemany(
            "INSERT INTO memories(content, category, updated_at) "
            "VALUES (?, 'synthetic', CURRENT_TIMESTAMP)",
            rows,
        )
    memories = list_memories(db_path=db, include_inactive=True)
    for start in range(0, len(memories), BATCH):
        chunk = memories[start : start + BATCH]
        items = [(m["id"], _noise(rng, dim), m["content"]) for m in chunk]
        upsert_vectors(MODEL, items, db_path=db)


def _measure(call: Callable[[str, list[float]], object], items: list[tuple[str, list[float]]]) -> Distribution:
    call(*items[0])  # warm-up: the first call pays for caches
    samples = []
    for text, vec in items:
        started = time.perf_counter()
        call(text, vec)
        samples.append((time.perf_counter() - started) * 1000)
    return describe(samples)


def run_perf(
    sizes: Sequence[int],
    dim: int = 1024,
    queries: int = 20,
    pool: int = 20,
    seed: int = 7,
    progress: Callable[[str], None] | None = None,
) -> list[PerfRow]:
    """Build one throwaway collection per size and time the three retrieval paths."""
    if not sizes or any(n < 1 or n > MAX_SIZE for n in sizes):
        raise ValueError(f"Sizes must be whole numbers from 1 to {MAX_SIZE}.")
    if dim < 2 or queries < 1 or pool < 1:
        raise ValueError("dim must be at least 2, and queries and pool at least 1.")
    say = progress or (lambda message: None)
    vocab = [f"w{i}" for i in range(VOCAB_SIZE)]
    rows: list[PerfRow] = []
    for size in sizes:
        rng = random.Random(seed)
        with tempfile.TemporaryDirectory(prefix="amco-perf-", ignore_cleanup_errors=True) as folder:
            db = Path(folder) / "perf.sqlite3"
            say(f"Building {size} memories with {dim}-dimension vectors...")
            started = time.perf_counter()
            _build(db, size, dim, rng, vocab)
            build_seconds = time.perf_counter() - started
            items = [(" ".join(rng.sample(vocab, 3)), _noise(rng, dim)) for _ in range(queries)]
            say(f"Timing {queries} queries at {size} memories...")

            def hybrid(text: str, vec: list[float]) -> object:
                options = RetrievalOptions(
                    mode="hybrid", db_path=db, embedder=_FixedEmbedder(vec),
                    min_vector_score=0.0, pool=pool,
                )
                return find_candidates(text, 8, False, options)

            rows.append(
                PerfRow(
                    size=size,
                    dim=dim,
                    build_seconds=build_seconds,
                    db_megabytes=db.stat().st_size / 1_000_000,
                    fts=_measure(lambda t, v: search_candidates(t, pool=pool, db_path=db), items),
                    scan=_measure(lambda t, v: vector_candidates(v, pool, MODEL, db_path=db), items),
                    hybrid=_measure(hybrid, items),
                )
            )
    return rows