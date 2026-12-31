# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest

from amco.models import ModelError
from amco.session_summary import propose_session_summary, session_has_summary
from amco.storage import add_memory, approve_proposal, get_memory, get_proposal, list_proposals
from amco.summaries import DRAFT_CONFIDENCE, EXTRACTIVE_CONFIDENCE, EXTRACTIVE_PREFIX, Draft
from amco.working import Turn, WorkingMemory

SECRET = "AKIA" + "IOSFODNN7EXAMPLE"


def _working() -> WorkingMemory:
    wm = WorkingMemory()
    for i in range(3):
        wm.add("user", f"message number {i} about storage")
        wm.add("assistant", "ok")
    return wm


def _draft(text: str = "We discussed storage naming.") -> Draft:
    return Draft(text, 6, 6)


def test_a_model_draft_becomes_a_summary_proposal_that_sees_dropped_turns(tmp_path: Path):
    db = tmp_path / "s.sqlite3"
    wm = _working()
    wm.dropped.append(Turn("user", "an older message about naming"))
    seen: list[int] = []

    def draft(whole):
        seen.append(len(whole.turns))
        return _draft()

    outcome = propose_session_summary(wm, draft_fn=draft, db_path=db)
    assert (outcome.status, outcome.method) == ("proposed", "model") and seen == [7]
    item = get_proposal(outcome.proposal_id, db_path=db)
    assert (item["kind"], item["source"], item["confidence"], item["category"]) == (
        "summary", "summary", DRAFT_CONFIDENCE, "session",
    )
    assert item["period_start"] == wm.started_at and item["period_end"]
    assert item["source_session"] == wm.session_id and "model" in item["reason"]
    memory = get_memory(approve_proposal(outcome.proposal_id, db_path=db).memory_id, db_path=db)
    assert (memory["memory_type"], memory["period_start"]) == ("long_term", wm.started_at)


@pytest.mark.parametrize("error", [ModelError("down"), ValueError("rejected draft")])
def test_a_failed_draft_falls_back_to_the_extractive_summary(tmp_path: Path, error):
    db = tmp_path / "f.sqlite3"

    def draft(whole):
        raise error

    outcome = propose_session_summary(_working(), draft_fn=draft, db_path=db)
    assert (outcome.status, outcome.method) == ("proposed", "extractive")
    item = get_proposal(outcome.proposal_id, db_path=db)
    assert (item["source"], item["confidence"]) == ("capture", EXTRACTIVE_CONFIDENCE)
    assert item["content"].startswith(EXTRACTIVE_PREFIX)


def test_nothing_usable_is_skipped(tmp_path: Path):
    wm = WorkingMemory()
    wm.add("assistant", "Only me.")

    def draft(whole):
        raise ModelError("down")

    outcome = propose_session_summary(wm, draft_fn=draft, db_path=tmp_path / "n.sqlite3")
    assert outcome.status == "skipped"


def test_ctrl_c_while_drafting_skips_and_stores_nothing(tmp_path: Path):
    db = tmp_path / "k.sqlite3"

    def draft(whole):
        raise KeyboardInterrupt

    outcome = propose_session_summary(_working(), draft_fn=draft, db_path=db)
    assert (outcome.status, outcome.detail) == ("skipped", "cancelled")
    assert list_proposals(db_path=db) == []


def test_a_session_with_a_summary_gets_no_second_one(tmp_path: Path):
    db = tmp_path / "e.sqlite3"
    wm = _working()
    assert propose_session_summary(wm, draft_fn=lambda w: _draft(), db_path=db).status == "proposed"
    assert propose_session_summary(wm, draft_fn=lambda w: _draft("Another."), db_path=db).status == "exists"

    other = _working()
    add_memory("A recap", kind="summary", source_session=other.session_id, db_path=db)
    assert session_has_summary(other.session_id, db) is True
    assert propose_session_summary(other, draft_fn=lambda w: _draft(), db_path=db).status == "exists"


def test_a_secret_in_a_summary_is_blocked(tmp_path: Path):
    db = tmp_path / "b.sqlite3"
    outcome = propose_session_summary(
        _working(), draft_fn=lambda w: _draft("The key is " + SECRET), db_path=db
    )
    assert outcome.status == "blocked" and SECRET not in outcome.detail
    assert list_proposals(db_path=db) == []


def test_a_summary_too_long_for_the_inbox_is_reported_not_raised(tmp_path: Path):
    outcome = propose_session_summary(
        _working(), draft_fn=lambda w: _draft("word " * 450), db_path=tmp_path / "l.sqlite3"
    )
    assert outcome.status == "failed" and "too long" in outcome.detail