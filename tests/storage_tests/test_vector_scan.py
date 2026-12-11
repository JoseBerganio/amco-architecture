# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import math
import random
import sqlite3
from pathlib import Path

import pytest

import amco.storage.vecmath as vecmath
from amco.storage import add_memory, supersede_memory, upsert_vectors, vector_candidates

MODEL = "m"
DIM = 16


def _unit(vector):
    norm = math.sqrt(sum(x * x for x in vector))
    return [x / norm for x in vector]


def _seed(db: Path, count: int = 60) -> tuple[dict[int, list[float]], random.Random]:
    rng = random.Random(3)
    stored = {}
    for i in range(count):
        text = f"memory {i}"
        memory_id = add_memory(text, db_path=db)
        vector = [rng.gauss(0, 1) for _ in range(DIM)]
        upsert_vectors(MODEL, [(memory_id, vector, text)], db_path=db)
        stored[memory_id] = vector
    return stored, rng


@pytest.mark.parametrize("use_sumprod", [True, False])
def test_the_scan_matches_a_plain_reference(tmp_path: Path, monkeypatch, use_sumprod):
    if not use_sumprod:
        monkeypatch.setattr(vecmath, "_sumprod", None)
    db = tmp_path / "s.sqlite3"
    stored, rng = _seed(db)
    query = [rng.gauss(0, 1) for _ in range(DIM)]
    q = _unit(query)
    reference = sorted(
        ((sum(a * b for a, b in zip(q, _unit(v))), memory_id) for memory_id, v in stored.items()),
        reverse=True,
    )[:10]

    found = vector_candidates(query, 10, MODEL, db_path=db)

    assert [m["id"] for m in found] == [memory_id for _, memory_id in reference]
    assert [m["vector_score"] for m in found] == pytest.approx([s for s, _ in reference], abs=1e-5)
    assert all("content" in m and "kind" in m for m in found)  # full records, as before


def test_equal_scores_go_to_the_higher_id(tmp_path: Path):
    db = tmp_path / "t.sqlite3"
    first, second = add_memory("one", db_path=db), add_memory("two", db_path=db)
    upsert_vectors(MODEL, [(first, [1.0, 0.0], "one")], db_path=db)
    upsert_vectors(MODEL, [(second, [1.0, 0.0], "two")], db_path=db)
    assert [m["id"] for m in vector_candidates([1.0, 0.0], 5, MODEL, db_path=db)] == [second, first]


def test_inactive_memories_are_still_excluded(tmp_path: Path):
    db = tmp_path / "i.sqlite3"
    old, new = add_memory("old", db_path=db), add_memory("new", db_path=db)
    for memory_id, text in ((old, "old"), (new, "new")):
        upsert_vectors(MODEL, [(memory_id, [1.0, 0.0], text)], db_path=db)
    supersede_memory(old, new, db_path=db)
    assert [m["id"] for m in vector_candidates([1.0, 0.0], 5, MODEL, db_path=db)] == [new]


def test_a_damaged_blob_is_skipped_not_scored(tmp_path: Path):
    db = tmp_path / "d.sqlite3"
    good, bad = add_memory("good", db_path=db), add_memory("bad", db_path=db)
    for memory_id, text in ((good, "good"), (bad, "bad")):
        upsert_vectors(MODEL, [(memory_id, [1.0, 0.0], text)], db_path=db)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE memory_vectors SET vector = x'0000' WHERE memory_id = ?", (bad,))
    conn.commit()
    conn.close()
    assert [m["id"] for m in vector_candidates([1.0, 0.0], 5, MODEL, db_path=db)] == [good]


def test_no_vectors_gives_an_empty_list(tmp_path: Path):
    db = tmp_path / "e.sqlite3"
    add_memory("alone", db_path=db)
    assert vector_candidates([1.0, 0.0], 5, MODEL, db_path=db) == []