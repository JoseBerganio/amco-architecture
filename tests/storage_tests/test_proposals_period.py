# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import sqlite3
from pathlib import Path

import pytest

import amco.storage.schema as schema
from amco.storage import (
    add_memory,
    approve_proposal,
    connect,
    create_proposal,
    get_memory,
    get_proposal,
    list_memories,
)

V4_TABLE = (
    "CREATE TABLE proposals (id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL, "
    "category TEXT NOT NULL DEFAULT 'general', memory_type TEXT, "
    "kind TEXT NOT NULL DEFAULT 'fact', confidence REAL NOT NULL DEFAULT 0.8, "
    "status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')), "
    "source TEXT NOT NULL DEFAULT 'user', source_session TEXT, reason TEXT, flags TEXT, "
    "fingerprint TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, "
    "decided_at TEXT, memory_id INTEGER)"
)


def _raw(path: Path, sql: str) -> list:
    conn = sqlite3.connect(path)
    try:
        rows = conn.execute(sql).fetchall()
        conn.commit()
        return rows
    finally:
        conn.close()


def _columns(path: Path) -> set[str]:
    return {row[1] for row in _raw(path, "PRAGMA table_info(proposals)")}


def test_a_fresh_database_has_the_period_columns(tmp_path: Path):
    db = tmp_path / "f.sqlite3"
    connect(db).close()
    assert {"period_start", "period_end"} <= _columns(db)
    assert schema.SCHEMA_VERSION >= 5


def test_a_version_4_database_upgrades_keeping_its_rows_and_one_backup(tmp_path: Path):
    db = tmp_path / "v4.sqlite3"
    add_memory("keep me", db_path=db)
    _raw(db, "DROP TRIGGER proposals_on_memory_delete")
    _raw(db, "DROP TABLE proposals")
    _raw(db, V4_TABLE)
    _raw(db, "INSERT INTO proposals(content, fingerprint) VALUES ('old proposal', 'abc')")
    _raw(db, "PRAGMA user_version = 4")

    assert [m["content"] for m in list_memories(db_path=db)] == ["keep me"]

    assert {"period_start", "period_end"} <= _columns(db)
    assert _raw(db, "SELECT content FROM proposals") == [("old proposal",)]
    assert (tmp_path / "v4.sqlite3.bak-v4").exists()


def test_migration_5_is_idempotent(tmp_path: Path):
    db = tmp_path / "again.sqlite3"
    connect(db).close()
    _raw(db, "PRAGMA user_version = 4")
    connect(db).close()
    assert _raw(db, "PRAGMA user_version") == [(schema.SCHEMA_VERSION,)]


def test_a_period_survives_proposal_and_approval(tmp_path: Path):
    db = tmp_path / "p.sqlite3"
    outcome = create_proposal(
        "Recap of the session.", kind="summary", category="session",
        period_start="2026-12-16 09:00:00", period_end="2026-12-16 10:30:00", db_path=db,
    )
    item = get_proposal(outcome.proposal_id, db_path=db)
    assert (item["period_start"], item["period_end"]) == ("2026-12-16 09:00:00", "2026-12-16 10:30:00")
    memory = get_memory(approve_proposal(outcome.proposal_id, db_path=db).memory_id, db_path=db)
    assert (memory["period_start"], memory["period_end"]) == (item["period_start"], item["period_end"])
    assert (memory["kind"], memory["memory_type"]) == ("summary", "long_term")


def test_a_bad_period_is_refused_before_anything_is_stored(tmp_path: Path):
    db = tmp_path / "bad.sqlite3"
    with pytest.raises(ValueError, match="cannot be after"):
        create_proposal("x recap", period_start="2026-12-17", period_end="2026-12-16", db_path=db)