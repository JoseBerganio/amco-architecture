# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest

from amco.capture import (
    CAPTURE_CATEGORY,
    CaptureTracker,
    capture_session,
    extract_candidates,
    rank_candidates,
    safe_candidates,
)
from amco.storage import add_memory, create_proposal, list_memories, list_proposals, reject_proposal
from amco.working import Turn

SECRET = "AKIA" + "IOSFODNN7EXAMPLE"


def _user(*texts: str) -> list[Turn]:
    return [Turn("user", t) for t in texts]


@pytest.mark.parametrize(
    "text, rule, expected",
    [
        ("Remember that we branch per sprint and never commit to main.", "instruction",
         "We branch per sprint and never commit to main."),
        ("Note: the team sync moved to Monday at 9am.", "instruction",
         "The team sync moved to Monday at 9am."),
        ("We decided to use SQLite for storage.", "decision", "We decided to use SQLite for storage."),
        ("Let\u2019s go with Qwen for the default model.", "decision",
         "Let's go with Qwen for the default model."),
        ("I prefer Typer over Click for command line tools.", "preference",
         "I prefer Typer over Click for command line tools."),
        ("From now on, answer in short bullet points.", "preference",
         "From now on, answer in short bullet points."),
        ("Our staging server is a small VPS in Singapore.", "fact",
         "Our staging server is a small VPS in Singapore."),
    ],
)
def test_each_rule_extracts_and_cues_are_stripped(text, rule, expected):
    (candidate,) = extract_candidates(_user(text))
    assert (candidate.rule, candidate.text) == (rule, expected)


@pytest.mark.parametrize(
    "text",
    [
        "What database do we use?",
        "Write the release notes for version 0.7.",
        "Can you explain how the context budget works?",
        "If we decided to use Postgres we would need a migration.",
        "Maybe we should use JWT instead of cookies.",
        "Thanks, that helps.",
        "We decided to use " + "a " * 150,
        "Remember to buy milk for the office.",
        "My laptop only has eight gigabytes of memory.",
        "Here is my script:\n```python\nremember that x is 3\n```",
    ],
)
def test_sentences_that_must_not_be_captured(text):
    assert extract_candidates(_user(text)) == []


def test_assistant_turns_are_never_read():
    turns = [Turn("assistant", "Remember that the budget is five thousand dollars.")]
    assert extract_candidates(turns) == []


def test_a_repeated_sentence_is_proposed_once():
    found = extract_candidates(_user("We decided to use SQLite for storage.",
                                     "we decided to use sqlite for storage"))
    assert len(found) == 1


def test_ranking_puts_confidence_first_and_limits():
    found = extract_candidates(_user("Our host is in Singapore today.",
                                     "Remember that invoices go out on the first."))
    assert [c.rule for c in rank_candidates(found)] == ["instruction", "fact"]
    assert [c.rule for c in rank_candidates(found, 1)] == ["instruction"]


def test_safe_candidates_drops_blocks_and_flags():
    found = extract_candidates(_user(
        "Remember that the deploy key is " + SECRET + " for staging.",
        "Note that the admin password: Sup3rS3cret works on staging.",
        "We decided to use SQLite for storage.",
    ))
    kept, dropped = safe_candidates(found)
    assert [c.rule for c in kept] == ["decision"] and len(dropped) == 2


def test_capture_creates_pending_proposals_and_never_memories(tmp_path: Path):
    db = tmp_path / "c.sqlite3"
    tracker = CaptureTracker(max_total=5)
    report = capture_session(
        _user("We decided to use SQLite for storage.",
              "Remember that invoices go out on the first of the month."),
        tracker, session_id="ab12cd34", db_path=db,
    )
    assert len(report.created) == 2
    by_content = {p["content"]: p for p in list_proposals(db_path=db)}
    decision = by_content["We decided to use SQLite for storage."]
    assert (decision["status"], decision["source"], decision["category"]) == (
        "pending", "capture", CAPTURE_CATEGORY,
    )
    assert (decision["confidence"], decision["reason"], decision["source_session"]) == (
        0.7, "rule: decision", "ab12cd34",
    )
    assert list_memories(db_path=db) == []


def test_the_session_cap_holds_across_calls(tmp_path: Path):
    db = tmp_path / "cap.sqlite3"
    sentences = [
        "We decided to use SQLite for storage.", "We agreed to freeze the code on Thursday.",
        "We chose Typer for the command line.", "Let's go with Qwen for the default model.",
        "We'll use pytest for all tests.", "We are going with weekly releases.",
        "We decided to keep summaries in long-term memory.",
    ]
    tracker = CaptureTracker(max_total=5)
    first = capture_session(_user(*sentences), tracker, db_path=db)
    assert (len(first.created), first.over_cap) == (5, 2)
    second = capture_session(_user(*sentences), tracker, db_path=db)
    assert (len(second.created), second.over_cap) == (0, 2)
    assert len(list_proposals(db_path=db)) == 5


def test_known_sentences_are_counted_not_proposed(tmp_path: Path):
    db = tmp_path / "known.sqlite3"
    add_memory("We decided to use SQLite for storage.", db_path=db)
    rejected = create_proposal("We chose Typer for the command line.", db_path=db)
    reject_proposal(rejected.proposal_id, db_path=db)
    report = capture_session(
        _user("We decided to use SQLite for storage.", "We chose Typer for the command line."),
        CaptureTracker(max_total=5), db_path=db,
    )
    assert (report.created, report.known) == ((), 2)
    assert len(list_proposals(db_path=db)) == 1


def test_a_secret_never_reaches_proposals_or_memories(tmp_path: Path):
    db = tmp_path / "s.sqlite3"
    report = capture_session(
        _user("Remember that the deploy key is " + SECRET + " for staging."),
        CaptureTracker(max_total=5), db_path=db,
    )
    assert (report.created, report.screened) == ((), 1)
    assert list_proposals(db_path=db) == [] and list_memories(db_path=db) == []