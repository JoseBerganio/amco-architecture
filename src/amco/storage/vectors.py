# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Reading and writing semantic vectors. Pure Python, no numpy (SPRINT.md E2)."""

from __future__ import annotations

import heapq
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .db import session
from .memories import _FIELDS, _active_sql
from .vecmath import VectorError, content_hash, dot, normalize, pack, unpack

_M_COLUMNS = ", ".join(f"m.{name}" for name in _FIELDS)


@dataclass(frozen=True)
class VectorStats:
    memories: int
    vectors: int
    models: tuple[tuple[str, int, int], ...]   # (model, dim, count)
    missing: int | None                        # for the model asked about; None if none given


def memories_missing_vectors(
    model: str, db_path: Path | None = None, limit: int | None = None
) -> list[dict[str, Any]]:
    """Memories with no up-to-date vector for `model`, oldest ID first.

    Every memory counts, including superseded and expired ones, so restoring one
    never leaves a hole. A vector is current only if its model matches and its hash
    equals the hash of the memory's content now.
    """
    with session(db_path) as conn:
        rows = conn.execute(
            """SELECT m.id, m.content, v.model, v.content_hash
               FROM memories m LEFT JOIN memory_vectors v ON v.memory_id = m.id
               ORDER BY m.id"""
        ).fetchall()
    todo = [
        {"id": row["id"], "content": row["content"]}
        for row in rows
        if not (row["model"] == model and row["content_hash"] == content_hash(row["content"]))
    ]
    return todo[:limit] if limit else todo


def upsert_vectors(
    model: str,
    items: Sequence[tuple[int, Sequence[float], str]],
    db_path: Path | None = None,
) -> int:
    """Store vectors as (memory_id, vector, text that was embedded). Returns how many were stored.

    All vectors are validated before anything is written, so one bad vector stores
    nothing. A vector is skipped (not an error) if its memory is gone or its content
    no longer equals the embedded text: the memory was edited while being embedded,
    and a stale vector must never survive.
    """
    if not model.strip():
        raise VectorError("A vector needs a model name.")
    prepared = [(memory_id, normalize(vector), text) for memory_id, vector, text in items]
    stored = 0
    with session(db_path) as conn:
        for memory_id, unit, text in prepared:
            row = conn.execute(
                "SELECT content FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
            if row is None or row["content"] != text:
                continue
            conn.execute(
                """INSERT OR REPLACE INTO memory_vectors
                       (memory_id, model, dim, vector, content_hash)
                   VALUES (?, ?, ?, ?, ?)""",
                (memory_id, model, len(unit), pack(unit), content_hash(text)),
            )
            stored += 1
    return stored


def vector_candidates(
    query_vec: Sequence[float], pool: int, model: str, db_path: Path | None = None
) -> list[dict[str, Any]]:
    """The `pool` active memories closest to the query, best first, each with `vector_score`.

    Only vectors of the same model AND the same dimension are compared, so a database
    holding vectors from another model is never mixed in. No score cutoff is applied
    here: how weak a match may be is a retrieval decision (Sprint 12b and 13).
    """
    if pool < 1:
        return []
    unit = normalize(query_vec)
    with session(db_path) as conn:
        rows = conn.execute(
            f"""SELECT {_M_COLUMNS}, v.vector AS vector
                FROM memories m JOIN memory_vectors v ON v.memory_id = m.id
                WHERE v.model = ? AND v.dim = ? AND {_active_sql('m')}""",
            (model, len(unit)),
        ).fetchall()
    scored: list[tuple[float, int, dict[str, Any]]] = []
    for row in rows:
        record = dict(row)
        stored = unpack(record.pop("vector"))
        if len(stored) != len(unit):  # a damaged blob: skip it rather than score garbage
            continue
        scored.append((dot(unit, stored), record["id"], record))
    best = heapq.nlargest(pool, scored, key=lambda item: (item[0], item[1]))
    return [{**record, "vector_score": score} for score, _, record in best]


def vector_stats(model: str | None = None, db_path: Path | None = None) -> VectorStats:
    with session(db_path) as conn:
        memories = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
        groups = conn.execute(
            """SELECT model, dim, COUNT(*) FROM memory_vectors
               GROUP BY model, dim ORDER BY model, dim"""
        ).fetchall()
    missing = len(memories_missing_vectors(model, db_path)) if model else None
    return VectorStats(
        memories=memories,
        vectors=sum(g[2] for g in groups),
        models=tuple((g[0], g[1], g[2]) for g in groups),
        missing=missing,
    )
    
@dataclass(frozen=True)
class VectorCoverage:
    memories: int
    dims: dict[int, int]  # dimension -> number of vectors stored for the model
    
def vector_coverage(model: str, db_path: Path | None = None) -> VectorCoverage:
    """How many memories exist and how many vectors the model has, per dimension."""
    with session(db_path) as conn:
        memories = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
        rows = conn.execute(
            "SELECT dim, COUNT(*) FROM memory_vectors WHERE model = ? GROUP BY dim", (model,)
        ).fetchall()
    return VectorCoverage(memories=memories, dims={row[0]: row[1] for row in rows})