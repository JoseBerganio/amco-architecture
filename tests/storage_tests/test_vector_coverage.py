# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

from amco.storage import add_memory, upsert_vectors, vector_coverage


def test_coverage_counts_vectors_per_dimension_for_one_model(tmp_path: Path):
    db = tmp_path / "c.sqlite3"
    a, b, c = (add_memory(t, db_path=db) for t in ("alpha", "beta", "gamma"))
    upsert_vectors("m1", [(a, [1.0, 0.0], "alpha")], db_path=db)
    upsert_vectors("m1", [(b, [1.0, 0.0, 0.0], "beta")], db_path=db)
    upsert_vectors("m2", [(c, [1.0, 0.0], "gamma")], db_path=db)

    coverage = vector_coverage("m1", db_path=db)
    assert coverage.memories == 3
    assert coverage.dims == {2: 1, 3: 1}
    assert vector_coverage("nobody", db_path=db).dims == {}