# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import sqlite3
from pathlib import Path

import pytest

import amco.storage.schema as schema
from amco.storage import add_memory, connect, list_memories


def _raw(path: Path, sql: str, params=()) -> list:
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        rows = conn.execute(sql, params).fetchall()
        conn.commit()
        return rows
    finally:
        conn.close()


def _names(path: Path) -> set[str]:
    return {row[0] for row in _raw(path, "SELECT name FROM sqlite_master")}


def test_a_fresh_database_has_the_table_indexes_and_trigger(tmp_path: Path):
    db = tmp_path / "f.sqlite3"
    connect(db).close()
    assert {
        "proposals", "idx_proposals_fingerprint", "idx_proposals_status",
        "proposals_on_memory_delete",
    } <= _names(db)
    assert schema.SCHEMA_VERSION >= 4
    assert list(tmp_path.glob("*.bak-*")) == []


def test_a_version_3_database_upgrades_with_its_data_and_one_backup(tmp_path: Path):
    db = tmp_path / "v3.sqlite3"
    add_memory("keep me", db_path=db)
    _raw(db, "DROP TRIGGER proposals_on_memory_delete")
    _raw(db, "DROP TABLE proposals")
    _raw(db, "PRAGMA user_version = 3")

    assert [m["content"] for m in list_memories(db_path=db)] == ["keep me"]

    assert "proposals" in _names(db)
    backup = tmp_path / "v3.sqlite3.bak-v3"
    assert backup.exists() and "proposals" not in _names(backup)
    assert _raw(db, "PRAGMA user_version") == [(schema.SCHEMA_VERSION,)]


def test_migration_4_is_idempotent_and_keeps_existing_rows(tmp_path: Path):
    db = tmp_path / "again.sqlite3"
    connect(db).close()
    _raw(db, "INSERT INTO proposals(content, fingerprint) VALUES ('kept', 'abc')")
    _raw(db, "PRAGMA user_version = 3")
    connect(db).close()
    assert _raw(db, "SELECT content FROM proposals") == [("kept",)]


def test_the_status_column_only_accepts_the_three_states(tmp_path: Path):
    db = tmp_path / "c.sqlite3"
    connect(db).close()
    with pytest.raises(sqlite3.IntegrityError):
        _raw(db, "INSERT INTO proposals(content, fingerprint, status) VALUES ('x', 'y', 'maybe')")