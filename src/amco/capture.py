# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Rule-based capture of memory candidates from the user's own chat turns.

Only user turns are read: assistant text can contain invented "facts". Every candidate
is screened (automatic capture drops flagged text as well as blocked text) and becomes a
PROPOSAL in the inbox, never a memory. The model is not involved.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .config import capture_max_proposals
from .screening import screen
from .storage import check_duplicates, create_proposal, normalize_content
from .working import Turn

RULES = ("instruction", "decision", "preference", "fact")
CONFIDENCE = {"instruction": 0.9, "decision": 0.7, "preference": 0.7, "fact": 0.5}
# FTS5 indexes the category (K12), so it must not be a word people put in questions.
CAPTURE_CATEGORY = "captured"
MIN_CHARS = 20
MAX_CHARS = 300

_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_REQUEST_RE = re.compile(
    r"^(?:(?:please|kindly)\s+)?(?:(?:can|could|would|will)\s+you\b|"
    r"(?:write|create|make|build|explain|summarize|summarise|list|draft|fix|implement|show|"
    r"give|describe|compare|review|translate|tell|help|generate|add|update|refactor)\b)",
    re.IGNORECASE,
)
_HEDGE_RE = re.compile(r"^(?:if|maybe|perhaps|what if|suppose|imagine)\b", re.IGNORECASE)
_INSTRUCTION_RE = re.compile(
    r"^(?:please\s+)?(?:remember|note|keep in mind|don't forget|do not forget)"
    r"(?:\s+that\b|[:,])\s*(?P<body>.+)$",
    re.IGNORECASE,
)
_DECISION_RE = re.compile(
    r"\b(?:we(?:'ve)?\s+decided|we\s+agreed|we\s+chose|let's\s+go\s+with|"
    r"we(?:'ll|\s+will)\s+use|we(?:'re|\s+are)\s+going\s+with)\b",
    re.IGNORECASE,
)
_PREFERENCE_RE = re.compile(
    r"\b(?:i\s+(?:prefer|always|never)|from\s+now\s+on|please\s+(?:always|never))\b",
    re.IGNORECASE,
)
_FACT_RE = re.compile(
    r"^(?:my|our)\s+(?:[\w'-]+\s+){0,4}?(?:is|are|was|were)\s+\S", re.IGNORECASE
)


@dataclass(frozen=True)
class Candidate:
    text: str
    rule: str
    confidence: float
    turn_index: int  # position in the turn list that was given


@dataclass(frozen=True)
class CaptureReport:
    candidates: int            # fresh candidates considered this call
    created: tuple[int, ...] = ()
    screened: int = 0          # dropped because they look like secrets
    known: int = 0             # already remembered, already pending, or rejected before
    over_cap: int = 0          # left out because the session cap was reached


@dataclass
class CaptureTracker:
    """Per-session state, so /capture followed by session end never exceeds the cap."""

    max_total: int = field(default_factory=capture_max_proposals)
    created: int = 0
    seen: set[str] = field(default_factory=set)

    @property
    def remaining(self) -> int:
        return max(0, self.max_total - self.created)


def _classify(sentence: str) -> tuple[str, str] | None:
    match = _INSTRUCTION_RE.match(sentence)
    if match:
        body = match.group("body").strip()
        return "instruction", body[:1].upper() + body[1:]
    if _DECISION_RE.search(sentence):
        return "decision", sentence
    if _PREFERENCE_RE.search(sentence):
        return "preference", sentence
    if _FACT_RE.match(sentence):
        return "fact", sentence
    return None


def extract_candidates(turns: Sequence[Turn]) -> list[Candidate]:
    """Candidates from the user turns, in order, deduplicated within the session."""
    found: list[Candidate] = []
    seen: set[str] = set()
    for index, turn in enumerate(turns):
        if turn.role != "user":
            continue
        text = _FENCE_RE.sub(" ", turn.content).replace("\u2019", "'")
        for raw in _SPLIT_RE.split(text):
            sentence = " ".join(raw.split())
            if not MIN_CHARS <= len(sentence) <= MAX_CHARS:
                continue
            if sentence.endswith("?") or _REQUEST_RE.match(sentence) or _HEDGE_RE.match(sentence):
                continue
            hit = _classify(sentence)
            if hit is None:
                continue
            rule, text_out = hit
            if len(text_out) < MIN_CHARS:
                continue
            key = normalize_content(text_out)
            if key in seen:
                continue
            seen.add(key)
            found.append(Candidate(text_out, rule, CONFIDENCE[rule], index))
    return found


def rank_candidates(candidates: Sequence[Candidate], limit: int | None = None) -> list[Candidate]:
    """Highest confidence first; ties keep conversation order."""
    ordered = sorted(candidates, key=lambda c: -c.confidence)
    return ordered if limit is None else ordered[:limit]


def safe_candidates(candidates: Sequence[Candidate]) -> tuple[list[Candidate], list[Candidate]]:
    """Split into (kept, dropped). Any screening finding, block or flag, drops a candidate."""
    kept: list[Candidate] = []
    dropped: list[Candidate] = []
    for candidate in candidates:
        (dropped if screen(candidate.text) else kept).append(candidate)
    return kept, dropped


def capture_session(
    turns: Sequence[Turn],
    tracker: CaptureTracker,
    *,
    session_id: str | None = None,
    db_path: Path | None = None,
) -> CaptureReport:
    """Turn the session's candidates into pending proposals, within the session cap."""
    fresh = [c for c in extract_candidates(turns) if normalize_content(c.text) not in tracker.seen]
    safe, dropped = safe_candidates(fresh)
    for candidate in dropped:
        tracker.seen.add(normalize_content(candidate.text))
    created: list[int] = []
    known = over_cap = 0
    for candidate in rank_candidates(safe):
        if tracker.remaining <= 0:
            over_cap += 1
            continue
        tracker.seen.add(normalize_content(candidate.text))
        exact, _ = check_duplicates(candidate.text, db_path=db_path)
        if exact:
            known += 1
            continue
        outcome = create_proposal(
            candidate.text,
            category=CAPTURE_CATEGORY,
            kind="fact",
            confidence=candidate.confidence,
            source="capture",
            source_session=session_id,
            reason=f"rule: {candidate.rule}",
            db_path=db_path,
        )
        if outcome.status == "created":
            created.append(int(outcome.proposal_id))
            tracker.created += 1
        else:
            known += 1
    return CaptureReport(len(fresh), tuple(created), len(dropped), known, over_cap)