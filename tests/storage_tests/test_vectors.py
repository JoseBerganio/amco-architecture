# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import sqlite3
from pathlib import Path

import pytest

from amco.storage import (
    VectorError,
    add_memory,
    delete_memory,
    memories_missing_vectors,
    supersede_memory,
    update_memory,
    upsert_vectors,
    vector_candidates,
    vector_stats,
)
from amco.storage.vecmath import content_hash, unpack

MODEL = "m1"


def _db(tmp_path: Path) -> Path:
    return tmp_path / "v.sqlite3"


def _store(db: Path, memory_id: int, text: str, vector, model: str = MODEL) -> int:
    return upsert_vectors(model, [(memory_id, vector, text)], db_path=db)


def _rows(db: Path) -> list:
    conn = sqlite3.connect(db)
    try:
        return conn.execute(
            "SELECT memory_id, model, dim, vector, content_hash FROM memory_vectors"
        ).fetchall()
    finally:
        conn.close()


# --- Writing ---------------------------------------------------------------------


def test_a_stored_vector_is_normalized_and_carries_model_dim_and_hash(tmp_path: Path):
    db = _db(tmp_path)
    mid = add_memory("alpha", db_path=db)
    assert _store(db, mid, "alpha", [3.0, 4.0]) == 1
    ((memory_id, model, dim, blob, digest),) = _rows(db)
    assert (memory_id, model, dim, digest) == (mid, MODEL, 2, content_hash("alpha"))
    assert unpack(blob) == pytest.approx([0.6, 0.8], rel=1e-6)


def test_storing_again_replaces_the_vector(tmp_path: Path):
    db = _db(tmp_path)
    mid = add_memory("alpha", db_path=db)
    _store(db, mid, "alpha", [1.0, 0.0])
    _store(db, mid, "alpha", [0.0, 1.0])
    assert len(_rows(db)) == 1
    assert unpack(_rows(db)[0][3]) == pytest.approx([0.0, 1.0])


def test_a_bad_vector_stores_nothing_from_its_batch(tmp_path: Path):
    db = _db(tmp_path)
    a, b = add_memory("alpha", db_path=db), add_memory("beta", db_path=db)
    with pytest.raises(VectorError):
        upsert_vectors(MODEL, [(a, [1.0, 0.0], "alpha"), (b, [0.0, 0.0], "beta")], db_path=db)
    assert _rows(db) == []


def test_a_vector_for_text_that_changed_meanwhile_is_not_stored(tmp_path: Path):
    db = _db(tmp_path)
    mid = add_memory("new text", db_path=db)
    assert _store(db, mid, "old text", [1.0, 0.0]) == 0
    assert _store(db, 999, "anything", [1.0, 0.0]) == 0
    assert _rows(db) == []


def test_an_empty_model_name_is_rejected(tmp_path: Path):
    db = _db(tmp_path)
    mid = add_memory("alpha", db_path=db)
    with pytest.raises(VectorError):
        _store(db, mid, "alpha", [1.0], model=" ")


# --- Staleness triggers (E3) -------------------------------------------------------


def test_deleting_a_memory_deletes_its_vector(tmp_path: Path):
    db = _db(tmp_path)
    mid = add_memory("alpha", db_path=db)
    _store(db, mid, "alpha", [1.0, 0.0])
    delete_memory(mid, db_path=db)
    assert _rows(db) == []


def test_changing_content_deletes_the_vector_but_other_edits_keep_it(tmp_path: Path):
    db = _db(tmp_path)
    mid = add_memory("alpha", db_path=db)
    _store(db, mid, "alpha", [1.0, 0.0])
    update_memory(mid, confidence=0.5, category="notes", db_path=db)
    assert len(_rows(db)) == 1
    update_memory(mid, content="alpha two", db_path=db)
    assert _rows(db) == []


# --- Missing vectors ---------------------------------------------------------------


def test_missing_lists_memories_without_a_current_vector_in_id_order(tmp_path: Path):
    db = _db(tmp_path)
    a, b, c = (add_memory(t, db_path=db) for t in ("alpha", "beta", "gamma"))
    _store(db, b, "beta", [1.0, 0.0])
    assert [m["id"] for m in memories_missing_vectors(MODEL, db_path=db)] == [a, c]
    assert len(memories_missing_vectors(MODEL, db_path=db, limit=1)) == 1


def test_a_different_model_makes_every_vector_missing(tmp_path: Path):
    db = _db(tmp_path)
    mid = add_memory("alpha", db_path=db)
    _store(db, mid, "alpha", [1.0, 0.0])
    assert memories_missing_vectors(MODEL, db_path=db) == []
    assert [m["id"] for m in memories_missing_vectors("m2", db_path=db)] == [mid]


def test_superseded_memories_still_need_vectors(tmp_path: Path):
    db = _db(tmp_path)
    old, new = add_memory("old", db_path=db), add_memory("new", db_path=db)
    supersede_memory(old, new, db_path=db)
    assert {m["id"] for m in memories_missing_vectors(MODEL, db_path=db)} == {old, new}


def test_a_vector_with_a_stale_hash_counts_as_missing(tmp_path: Path):
    db = _db(tmp_path)
    mid = add_memory("alpha", db_path=db)
    _store(db, mid, "alpha", [1.0, 0.0])
    conn = sqlite3.connect(db)
    conn.execute("UPDATE memory_vectors SET content_hash = 'stale'")
    conn.commit()
    conn.close()
    assert [m["id"] for m in memories_missing_vectors(MODEL, db_path=db)] == [mid]


# --- Candidates ----------------------------------------------------------------------


def _seed_three(db: Path) -> dict[str, int]:
    ids = {}
    for text, vec in (("car", [1.0, 0.0]), ("db", [0.0, 1.0]), ("mix", [1.0, 1.0])):
        ids[text] = add_memory(text, db_path=db)
        _store(db, ids[text], text, vec)
    return ids


def test_candidates_are_ranked_by_cosine_and_carry_a_score(tmp_path: Path):
    db = _db(tmp_path)
    ids = _seed_three(db)
    found = vector_candidates([1.0, 0.1], 5, MODEL, db_path=db)
    assert [m["id"] for m in found] == [ids["car"], ids["mix"], ids["db"]]
    scores = [m["vector_score"] for m in found]
    assert scores == sorted(scores, reverse=True) and scores[0] > 0.99
    assert {"content", "kind", "memory_type"} <= set(found[0])


def test_the_pool_limits_the_results(tmp_path: Path):
    db = _db(tmp_path)
    ids = _seed_three(db)
    assert [m["id"] for m in vector_candidates([1.0, 0.0], 1, MODEL, db_path=db)] == [ids["car"]]
    assert vector_candidates([1.0, 0.0], 0, MODEL, db_path=db) == []


def test_superseded_and_expired_memories_are_never_candidates(tmp_path: Path):
    db = _db(tmp_path)
    old = add_memory("old", db_path=db)
    new = add_memory("new", db_path=db)
    gone = add_memory("gone", expires_at="2000-01-01", db_path=db)
    for mid, text in ((old, "old"), (new, "new"), (gone, "gone")):
        _store(db, mid, text, [1.0, 0.0])
    supersede_memory(old, new, db_path=db)
    assert [m["id"] for m in vector_candidates([1.0, 0.0], 5, MODEL, db_path=db)] == [new]


def test_vectors_of_another_model_or_dimension_are_ignored(tmp_path: Path):
    db = _db(tmp_path)
    ids = _seed_three(db)
    assert vector_candidates([1.0, 0.0], 5, "other-model", db_path=db) == []
    assert vector_candidates([1.0, 0.0, 0.0], 5, MODEL, db_path=db) == []  # dim 3 vs stored dim 2
    assert len(vector_candidates([1.0, 0.0], 5, MODEL, db_path=db)) == len(ids)


def test_a_zero_query_vector_is_rejected(tmp_path: Path):
    db = _db(tmp_path)
    _seed_three(db)
    with pytest.raises(VectorError):
        vector_candidates([0.0, 0.0], 5, MODEL, db_path=db)


# --- Stats ---------------------------------------------------------------------------


def test_stats_report_coverage_per_model(tmp_path: Path):
    db = _db(tmp_path)
    a, b = add_memory("alpha", db_path=db), add_memory("beta", db_path=db)
    _store(db, a, "alpha", [1.0, 0.0])
    stats = vector_stats(MODEL, db_path=db)
    assert (stats.memories, stats.vectors, stats.missing) == (2, 1, 1)
    assert stats.models == ((MODEL, 2, 1),)
    assert vector_stats(db_path=db).missing is None