# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import sqlite3
from pathlib import Path

import amco.storage.schema as schema
from amco.storage import add_memory, connect, list_memories, upsert_vectors, vector_stats


def _raw(path: Path, sql: str) -> list:
    conn = sqlite3.connect(path)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def _names(path: Path) -> set[str]:
    return {row[0] for row in _raw(path, "SELECT name FROM sqlite_master")}


def _stamp(path: Path, version: int, drop: bool) -> None:
    conn = sqlite3.connect(path)
    if drop:
        conn.execute("DROP TRIGGER vectors_on_memory_delete")
        conn.execute("DROP TRIGGER vectors_on_memory_update")
        conn.execute("DROP TABLE memory_vectors")
    conn.execute(f"PRAGMA user_version = {version}")
    conn.commit()
    conn.close()


def test_a_fresh_database_has_the_vector_table_and_both_triggers(tmp_path: Path):
    db = tmp_path / "f.sqlite3"
    connect(db).close()
    assert {"memory_vectors", "vectors_on_memory_delete", "vectors_on_memory_update"} <= _names(db)
    assert schema.SCHEMA_VERSION >= 3
    assert _raw(db, "PRAGMA user_version") == [(schema.SCHEMA_VERSION,)]


def test_a_version_2_database_upgrades_with_its_data_and_one_backup(tmp_path: Path):
    db = tmp_path / "v2.sqlite3"
    add_memory("keep me", db_path=db)
    _stamp(db, 2, drop=True)

    assert [m["content"] for m in list_memories(db_path=db)] == ["keep me"]

    assert "memory_vectors" in _names(db)
    assert _raw(db, "PRAGMA user_version") == [(schema.SCHEMA_VERSION,)]
    backup = tmp_path / "v2.sqlite3.bak-v2"
    assert backup.exists()
    assert "memory_vectors" not in _names(backup)


def test_migration_3_is_idempotent_and_keeps_existing_vectors(tmp_path: Path):
    db = tmp_path / "again.sqlite3"
    memory_id = add_memory("keep me", db_path=db)
    upsert_vectors("m", [(memory_id, [1.0, 0.0], "keep me")], db_path=db)
    _stamp(db, 2, drop=False)  # the table already exists, as after a stamp-back

    assert vector_stats(db_path=db).vectors == 1