# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Propose a Long-Term Memory summary of a whole chat session, at session end.

The result is a PROPOSAL in the inbox, never a memory. The model is passed in as a
function (the same signature as engine.summarize), so this module loads no adapter.
The draft sees the dropped turns as well as the kept ones.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .config import context_settings
from .storage import create_proposal, list_memories, list_proposals
from .summaries import (
    DRAFT_CONFIDENCE,
    EXTRACTIVE_CONFIDENCE,
    Draft,
    extractive_summary,
    summary_limit,
)
from .working import WorkingMemory, utc_stamp


@dataclass(frozen=True)
class SummaryOutcome:
    """status: proposed | exists | skipped | blocked | failed."""

    status: str
    detail: str
    proposal_id: int | None = None
    method: str | None = None  # model | extractive


def session_has_summary(session_id: str, db_path: Path | None = None) -> bool:
    """True if this session already has a summary memory or a pending summary proposal."""
    if any(m["source_session"] == session_id for m in list_memories(db_path=db_path, kind="summary")):
        return True
    return any(
        p["source_session"] == session_id and p["kind"] == "summary"
        for p in list_proposals("pending", db_path=db_path)
    )


def propose_session_summary(
    working: WorkingMemory,
    *,
    draft_fn: Callable[[WorkingMemory], Draft],
    db_path: Path | None = None,
) -> SummaryOutcome:
    """Draft (model first, extractive fallback) and put the result in the inbox."""
    if session_has_summary(working.session_id, db_path):
        return SummaryOutcome("exists", "this session already has a summary")
    turns = [*working.dropped, *working.turns]
    whole = WorkingMemory(turns=list(turns), session_id=working.session_id, started_at=working.started_at)
    try:
        draft = draft_fn(whole)
        text, source, confidence, method = draft.text, "summary", DRAFT_CONFIDENCE, "model"
        coverage = f"covers {draft.turns_used} of {draft.turns_total} turns"
    except KeyboardInterrupt:
        return SummaryOutcome("skipped", "cancelled")
    except (ValueError, RuntimeError):  # unusable draft, or a ModelError
        try:
            text = extractive_summary(turns, summary_limit(*context_settings()))
        except ValueError:
            return SummaryOutcome("skipped", "nothing usable to summarize")
        source, confidence, method = "capture", EXTRACTIVE_CONFIDENCE, "extractive"
        coverage = "first sentences of the user's messages"
    try:
        outcome = create_proposal(
            text,
            category="session",
            kind="summary",
            confidence=confidence,
            source=source,
            source_session=working.session_id,
            reason=f"session summary ({method}; {coverage})",
            period_start=working.started_at,
            period_end=utc_stamp(),
            db_path=db_path,
        )
    except ValueError as exc:  # ProposalError: for example too long for the inbox cap
        return SummaryOutcome("failed", str(exc))
    if outcome.status == "created":
        return SummaryOutcome("proposed", "added to the inbox", outcome.proposal_id, method)
    if outcome.status == "blocked":
        return SummaryOutcome("blocked", "it contains a likely secret, so nothing was stored")
    return SummaryOutcome("exists", "the same summary is already in the inbox or was rejected")