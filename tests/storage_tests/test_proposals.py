# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import sqlite3
from pathlib import Path

import pytest

import amco.storage.proposals as proposals_module
from amco.storage import (
    ProposalError,
    add_memory,
    approve_proposal,
    create_proposal,
    delete_memory,
    get_memory,
    get_proposal,
    get_proposal_for_memory,
    list_memories,
    list_proposals,
    purge_proposals,
    reject_proposal,
)

SECRET = "AKIA" + "IOSFODNN7EXAMPLE"
PASSWORD = "The admin password: Sup3rS3cret"


def _db(tmp_path: Path) -> Path:
    return tmp_path / "p.sqlite3"


def _raw(db: Path, sql: str, params=()) -> list:
    conn = sqlite3.connect(db)
    try:
        rows = conn.execute(sql, params).fetchall()
        conn.commit()
        return rows
    finally:
        conn.close()


# --- create ---------------------------------------------------------------------------


def test_a_proposal_is_stored_pending_normalized_and_with_defaults(tmp_path: Path):
    db = _db(tmp_path)
    outcome = create_proposal("  We chose\nSQLite \t for storage.  ", db_path=db)
    assert outcome.status == "created" and outcome.findings == ()
    item = get_proposal(outcome.proposal_id, db_path=db)
    assert item["content"] == "We chose SQLite for storage."
    assert (item["status"], item["kind"], item["source"], item["confidence"]) == (
        "pending", "fact", "user", 0.8,
    )
    assert (item["memory_type"], item["memory_id"], item["decided_at"], item["flags"]) == (
        None, None, None, None,
    )
    assert list_memories(db_path=db) == []


def test_a_blocked_secret_is_not_stored_at_all(tmp_path: Path):
    db = _db(tmp_path)
    outcome = create_proposal("Deploy key " + SECRET, db_path=db)
    assert outcome.status == "blocked" and outcome.proposal_id is None
    assert [f.type for f in outcome.findings] == ["aws_access_key"]
    assert list_proposals(db_path=db) == []
    assert _raw(db, "SELECT COUNT(*) FROM proposals") == [(0,)]


def test_a_flag_is_stored_with_a_marker_of_types_only(tmp_path: Path):
    db = _db(tmp_path)
    outcome = create_proposal(PASSWORD, db_path=db)
    assert outcome.status == "created"
    assert [f.type for f in outcome.findings] == ["password_assignment"]
    assert get_proposal(outcome.proposal_id, db_path=db)["flags"] == "password_assignment"


def test_a_rejected_fingerprint_blocks_a_second_proposal(tmp_path: Path):
    db = _db(tmp_path)
    first = create_proposal("We use SQLite.", db_path=db)
    assert reject_proposal(first.proposal_id, db_path=db) is True
    again = create_proposal("we   use sqlite", db_path=db)
    assert (again.status, again.proposal_id) == ("rejected_before", first.proposal_id)
    assert len(list_proposals(db_path=db)) == 1


def test_a_pending_duplicate_is_not_added_twice(tmp_path: Path):
    db = _db(tmp_path)
    first = create_proposal("We use SQLite.", db_path=db)
    second = create_proposal("we use sqlite", db_path=db)
    assert (second.status, second.proposal_id) == ("pending_duplicate", first.proposal_id)


def test_size_caps_depend_on_the_kind_and_nothing_is_truncated(tmp_path: Path):
    db = _db(tmp_path)
    with pytest.raises(ProposalError, match="too long"):
        create_proposal("word " * 101, db_path=db)
    assert create_proposal("word " * 120, kind="summary", db_path=db).status == "created"
    with pytest.raises(ProposalError, match="empty"):
        create_proposal("   ", db_path=db)


def test_bad_values_are_rejected(tmp_path: Path):
    db = _db(tmp_path)
    with pytest.raises(ValueError, match="Memory kind"):
        create_proposal("x note", kind="diary", db_path=db)
    with pytest.raises(ValueError, match="Memory source"):
        create_proposal("x note", source="robot", db_path=db)
    with pytest.raises(ValueError, match="Confidence"):
        create_proposal("x note", confidence=2, db_path=db)


def test_listing_filters_by_status_in_creation_order(tmp_path: Path):
    db = _db(tmp_path)
    a = create_proposal("first note", db_path=db).proposal_id
    b = create_proposal("second note", db_path=db).proposal_id
    reject_proposal(a, db_path=db)
    assert [p["id"] for p in list_proposals(db_path=db)] == [a, b]
    assert [p["id"] for p in list_proposals("pending", db_path=db)] == [b]
    with pytest.raises(ValueError):
        list_proposals("maybe", db_path=db)


# --- approve --------------------------------------------------------------------------


def test_approving_writes_a_capture_memory_and_links_both_ways(tmp_path: Path):
    db = _db(tmp_path)
    proposed = create_proposal(
        "We branch per sprint.", category="process", source="chat",
        source_session="ab12cd34", db_path=db,
    )
    result = approve_proposal(proposed.proposal_id, db_path=db)
    memory = get_memory(result.memory_id, db_path=db)
    assert (memory["source"], memory["memory_type"], memory["kind"], memory["category"]) == (
        "capture", "persistent", "fact", "process",
    )
    assert memory["confidence"] == 0.8 and memory["source_session"] == "ab12cd34"
    item = get_proposal(proposed.proposal_id, db_path=db)
    assert (item["status"], item["memory_id"]) == ("approved", result.memory_id)
    assert item["decided_at"]
    assert get_proposal_for_memory(result.memory_id, db_path=db)["id"] == proposed.proposal_id


def test_an_edited_approval_changes_the_memory_not_the_proposal(tmp_path: Path):
    db = _db(tmp_path)
    proposed = create_proposal("We branch per sprint.", db_path=db)
    result = approve_proposal(
        proposed.proposal_id, content="We branch per feature.", confidence=1.0, db_path=db
    )
    memory = get_memory(result.memory_id, db_path=db)
    assert (memory["content"], memory["confidence"]) == ("We branch per feature.", 1.0)
    assert get_proposal(proposed.proposal_id, db_path=db)["content"] == "We branch per sprint."


def test_a_summary_proposal_becomes_a_long_term_memory(tmp_path: Path):
    db = _db(tmp_path)
    proposed = create_proposal("Recap of the week.", kind="summary", db_path=db)
    memory = get_memory(approve_proposal(proposed.proposal_id, db_path=db).memory_id, db_path=db)
    assert (memory["kind"], memory["memory_type"]) == ("summary", "long_term")


def test_a_flagged_proposal_needs_force_and_an_edit_can_clear_the_flag(tmp_path: Path):
    db = _db(tmp_path)
    a = create_proposal(PASSWORD, db_path=db).proposal_id
    with pytest.raises(ProposalError, match="--force"):
        approve_proposal(a, db_path=db)
    assert get_proposal(a, db_path=db)["status"] == "pending"
    assert approve_proposal(a, force=True, db_path=db).memory_id == 1

    b = create_proposal("The admin credentials: Sup3rS3cret", db_path=db).proposal_id
    result = approve_proposal(b, content="The admin password lives in the vault.", db_path=db)
    assert result.memory_id == 2


def test_an_edit_that_adds_a_secret_is_refused_without_echoing_it(tmp_path: Path):
    db = _db(tmp_path)
    p = create_proposal("Deploy notes", db_path=db).proposal_id
    with pytest.raises(ProposalError) as info:
        approve_proposal(p, content="Deploy key " + SECRET, db_path=db)
    assert SECRET not in str(info.value) and "AWS access key ID" in str(info.value)
    assert list_memories(db_path=db) == []


def test_an_exact_duplicate_rejects_the_proposal_with_a_reason(tmp_path: Path):
    db = _db(tmp_path)
    add_memory("We use SQLite.", db_path=db)
    p = create_proposal("we use sqlite", db_path=db).proposal_id
    with pytest.raises(ProposalError, match="identical to memory #1"):
        approve_proposal(p, db_path=db)
    item = get_proposal(p, db_path=db)
    assert item["status"] == "rejected" and "memory #1" in item["reason"]
    assert len(list_memories(db_path=db)) == 1


def test_similar_memories_are_reported_and_supersedes_replaces_one(tmp_path: Path):
    db = _db(tmp_path)
    old = add_memory("The API timeout for requests is 30 seconds", db_path=db)
    p = create_proposal("The API timeout for requests is 60 seconds", db_path=db).proposal_id
    result = approve_proposal(p, db_path=db)
    assert [m["id"] for m in result.similar] == [old]

    q = create_proposal("The API timeout for requests is 90 seconds", db_path=db).proposal_id
    replaced = approve_proposal(q, supersedes=old, db_path=db)
    assert replaced.similar == ()
    assert get_memory(old, db_path=db)["superseded_by"] == replaced.memory_id


def test_a_bad_supersedes_id_changes_nothing(tmp_path: Path):
    db = _db(tmp_path)
    p = create_proposal("A fresh note", db_path=db).proposal_id
    with pytest.raises(ValueError, match="No memory found"):
        approve_proposal(p, supersedes=999, db_path=db)
    assert list_memories(db_path=db) == []
    assert get_proposal(p, db_path=db)["status"] == "pending"


def test_a_failure_after_the_insert_rolls_the_whole_approval_back(tmp_path: Path, monkeypatch):
    db = _db(tmp_path)
    p = create_proposal("A fresh note", db_path=db).proposal_id
    real = proposals_module._insert_memory

    def boom(conn, new, supersedes=None):
        real(conn, new, supersedes)
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(proposals_module, "_insert_memory", boom)
    with pytest.raises(RuntimeError):
        approve_proposal(p, db_path=db)
    assert list_memories(db_path=db) == []
    assert get_proposal(p, db_path=db)["status"] == "pending"


def test_missing_and_decided_proposals_cannot_be_approved(tmp_path: Path):
    db = _db(tmp_path)
    with pytest.raises(ProposalError, match="No proposal found"):
        approve_proposal(99, db_path=db)
    p = create_proposal("A fresh note", db_path=db).proposal_id
    approve_proposal(p, db_path=db)
    with pytest.raises(ProposalError, match="already approved"):
        approve_proposal(p, db_path=db)


def test_deleting_the_memory_clears_the_link(tmp_path: Path):
    db = _db(tmp_path)
    p = create_proposal("A fresh note", db_path=db).proposal_id
    memory_id = approve_proposal(p, db_path=db).memory_id
    delete_memory(memory_id, db_path=db)
    item = get_proposal(p, db_path=db)
    assert item["status"] == "approved" and item["memory_id"] is None


# --- reject and purge ---------------------------------------------------------------------


def test_reject_rules(tmp_path: Path):
    db = _db(tmp_path)
    assert reject_proposal(99, db_path=db) is False
    p = create_proposal("A fresh note", db_path=db).proposal_id
    assert reject_proposal(p, db_path=db) is True
    with pytest.raises(ProposalError, match="already rejected"):
        reject_proposal(p, db_path=db)


def test_purge_removes_only_old_decided_proposals(tmp_path: Path):
    db = _db(tmp_path)
    old = create_proposal("old rejected note", db_path=db).proposal_id
    new = create_proposal("new rejected note", db_path=db).proposal_id
    pending = create_proposal("pending note", db_path=db).proposal_id
    reject_proposal(old, db_path=db)
    reject_proposal(new, db_path=db)
    _raw(db, "UPDATE proposals SET decided_at = datetime('now', '-40 days') WHERE id = ?", (old,))

    assert purge_proposals(30, "rejected", db_path=db) == 1
    assert {p["id"] for p in list_proposals(db_path=db)} == {new, pending}
    assert purge_proposals(30, "approved", db_path=db) == 0
    with pytest.raises(ProposalError, match="decided"):
        purge_proposals(30, "pending", db_path=db)