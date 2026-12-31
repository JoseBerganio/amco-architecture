# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""The proposals inbox: candidate memories that become real only on explicit approval.

Nothing here touches the memories table except approve_proposal, which inserts the
memory and updates the proposal in ONE transaction. Screening runs before anything is
stored: a blocked secret is not stored at all (not even its fingerprint).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..screening import ScreenFinding, describe_findings, has_block, screen
from .db import session
from .hygiene import check_duplicates
from .memories import (
    _active_sql,
    _check_confidence,
    _check_kind,
    _check_source,
    _check_type,
    _check_period,
    _insert_memory,
    build_memory,
)
from .text import normalize_content

VALID_PROPOSAL_STATUSES = ("pending", "approved", "rejected")
DEFAULT_PROPOSAL_CONFIDENCE = 0.8
# Over the cap a proposal is refused, never truncated: the AME never cuts a memory short.
MAX_CHARS_BY_KIND = {"fact": 500, "summary": 2048, "record": 2048}
MAX_REASON_CHARS = 200

_FIELDS = (
    "id", "content", "category", "memory_type", "kind", "confidence", "status", "source",
    "source_session", "reason", "flags", "fingerprint", "created_at", "decided_at", "memory_id",
    "period_start", "period_end"
)
_COLUMNS = ", ".join(_FIELDS)


class ProposalError(ValueError):
    """A proposal cannot be created, approved, rejected or purged. Never contains secrets."""


@dataclass(frozen=True)
class ProposalOutcome:
    """status: created | blocked | pending_duplicate | rejected_before."""

    status: str
    proposal_id: int | None
    findings: tuple[ScreenFinding, ...] = ()


@dataclass(frozen=True)
class ApprovalResult:
    memory_id: int
    similar: tuple[dict[str, Any], ...] = ()


def normalize_proposal_text(text: str, kind: str = "fact") -> str:
    """One line, whitespace collapsed, within the cap for its kind."""
    kind = _check_kind(kind)
    cleaned = " ".join((text or "").split())
    if not cleaned:
        raise ProposalError("A proposal cannot be empty.")
    limit = MAX_CHARS_BY_KIND[kind]
    if len(cleaned) > limit:
        raise ProposalError(
            f"That proposal is too long ({len(cleaned)} characters; the limit for a {kind} "
            f"is {limit}). Shorten it or split it."
        )
    return cleaned


def content_fingerprint(text: str) -> str:
    """Hash of the normalized text: case, spacing and trailing punctuation do not matter."""
    return hashlib.sha256(normalize_content(text).encode("utf-8")).hexdigest()


def _check_status(status: str) -> str:
    value = status.strip().casefold()
    if value not in VALID_PROPOSAL_STATUSES:
        raise ValueError(f"Proposal status must be one of: {', '.join(VALID_PROPOSAL_STATUSES)}.")
    return value


# --- Create ------------------------------------------------------------------------


def create_proposal(
    content: str,
    *,
    category: str = "general",
    memory_type: str | None = None,
    kind: str = "fact",
    confidence: float = DEFAULT_PROPOSAL_CONFIDENCE,
    source: str = "user",
    source_session: str | None = None,
    reason: str | None = None,
    period_start: str | None = None,
    period_end: str | None = None,
    db_path: Path | None = None,
) -> ProposalOutcome:
    """Screen, normalize and store a candidate. Never writes to the memories table."""
    kind = _check_kind(kind)
    memory_type = _check_type(memory_type) if memory_type is not None else None
    source = _check_source(source)
    confidence = _check_confidence(confidence)
    start, end = _check_period(period_start, period_end)
    text = normalize_proposal_text(content, kind)
    findings = tuple(screen(text))
    if has_block(findings):
        return ProposalOutcome("blocked", None, findings)

    note = (" ".join(reason.split())[:MAX_REASON_CHARS] or None) if reason else None
    flags = ",".join(sorted({f.type for f in findings})) or None
    key = content_fingerprint(text)
    with session(db_path) as conn:
        rows = conn.execute(
            "SELECT id, status FROM proposals "
            "WHERE fingerprint = ? AND status IN ('pending', 'rejected') ORDER BY id",
            (key,),
        ).fetchall()
        for row in rows:
            if row["status"] == "rejected":
                return ProposalOutcome("rejected_before", int(row["id"]), findings)
        if rows:
            return ProposalOutcome("pending_duplicate", int(rows[0]["id"]), findings)
        cur = conn.execute(
            """INSERT INTO proposals(content, category, memory_type, kind, confidence, source,
                                     source_session, reason, flags, fingerprint,
                                     period_start, period_end)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                text, " ".join(category.split()) or "general", memory_type, kind, confidence,
                source, (source_session or "").strip() or None, note, flags, key, start, end,
            ),
        )
        return ProposalOutcome("created", int(cur.lastrowid), findings)


# --- Read ---------------------------------------------------------------------------


def get_proposal(proposal_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with session(db_path) as conn:
        row = conn.execute(
            f"SELECT {_COLUMNS} FROM proposals WHERE id = ?", (proposal_id,)
        ).fetchone()
    return dict(row) if row else None


def get_proposal_for_memory(memory_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    """The proposal a memory was approved from, if any."""
    with session(db_path) as conn:
        row = conn.execute(
            f"SELECT {_COLUMNS} FROM proposals WHERE memory_id = ?", (memory_id,)
        ).fetchone()
    return dict(row) if row else None


def list_proposals(status: str | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Proposals in creation order (oldest first, the natural order for triage)."""
    query = f"SELECT {_COLUMNS} FROM proposals"
    params: tuple = ()
    if status is not None:
        query += " WHERE status = ?"
        params = (_check_status(status),)
    with session(db_path) as conn:
        rows = conn.execute(query + " ORDER BY id", params).fetchall()
    return [dict(row) for row in rows]


# --- Decide -------------------------------------------------------------------------


def _exact_duplicate(conn, text: str) -> int | None:
    key = normalize_content(text)
    for row in conn.execute(f"SELECT id, content FROM memories WHERE {_active_sql()} ORDER BY id"):
        if normalize_content(row["content"]) == key:
            return int(row["id"])
    return None


def approve_proposal(
    proposal_id: int,
    *,
    content: str | None = None,
    confidence: float | None = None,
    supersedes: int | None = None,
    force: bool = False,
    db_path: Path | None = None,
) -> ApprovalResult:
    """Turn a pending proposal into a memory (source 'capture'), atomically.

    The final text is screened again. Any finding needs force. An exact duplicate of an
    active memory rejects the proposal (the rejection is committed) and raises.
    """
    proposal = get_proposal(proposal_id, db_path)
    if proposal is None:
        raise ProposalError(f"No proposal found with ID #{proposal_id}.")
    if proposal["status"] != "pending":
        raise ProposalError(f"Proposal #{proposal_id} is already {proposal['status']}.")
    kind = proposal["kind"]
    text = normalize_proposal_text(content, kind) if content is not None else proposal["content"]
    findings = tuple(screen(text))
    if findings and not force:
        raise ProposalError(f"{describe_findings(findings)} Use --force to approve it anyway.")
    new = build_memory(
        text,
        category=proposal["category"],
        memory_type=proposal["memory_type"],
        confidence=proposal["confidence"] if confidence is None else confidence,
        kind=kind,
        source="capture",
        source_session=proposal["source_session"],
        period_start=proposal["period_start"],
        period_end=proposal["period_end"],
    )
    similar = () if supersedes is not None else tuple(check_duplicates(text, db_path=db_path)[1])

    duplicate_of: int | None = None
    memory_id = 0
    with session(db_path) as conn:
        row = conn.execute("SELECT status FROM proposals WHERE id = ?", (proposal_id,)).fetchone()
        if row is None or row["status"] != "pending":
            raise ProposalError(f"Proposal #{proposal_id} is no longer pending.")
        duplicate_of = _exact_duplicate(conn, text)
        if duplicate_of is None:
            memory_id = _insert_memory(conn, new, supersedes)
            conn.execute(
                "UPDATE proposals SET status = 'approved', decided_at = CURRENT_TIMESTAMP, "
                "memory_id = ? WHERE id = ?",
                (memory_id, proposal_id),
            )
        else:
            conn.execute(
                "UPDATE proposals SET status = 'rejected', decided_at = CURRENT_TIMESTAMP, "
                "reason = ? WHERE id = ?",
                (f"identical to memory #{duplicate_of}", proposal_id),
            )
    # Raised after the block above commits, because session() rolls back on an exception.
    if duplicate_of is not None:
        raise ProposalError(
            f"Proposal #{proposal_id} was rejected: it is identical to memory #{duplicate_of}."
        )
    return ApprovalResult(memory_id, similar)


def reject_proposal(proposal_id: int, db_path: Path | None = None) -> bool:
    """Reject a pending proposal. Returns False if it does not exist."""
    with session(db_path) as conn:
        row = conn.execute("SELECT status FROM proposals WHERE id = ?", (proposal_id,)).fetchone()
        if row is None:
            return False
        if row["status"] != "pending":
            raise ProposalError(f"Proposal #{proposal_id} is already {row['status']}.")
        conn.execute(
            "UPDATE proposals SET status = 'rejected', decided_at = CURRENT_TIMESTAMP WHERE id = ?",
            (proposal_id,),
        )
    return True


def purge_proposals(older_than_days: int, status: str, db_path: Path | None = None) -> int:
    """Delete decided proposals. Pending ones are never purged.

    Purging a rejected proposal forgets its fingerprint, so that text can be proposed again.
    """
    if status not in ("approved", "rejected"):
        raise ProposalError("Only decided proposals can be purged: use approved or rejected.")
    if older_than_days < 0:
        raise ProposalError("The age in days cannot be negative.")
    with session(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM proposals WHERE status = ? AND decided_at IS NOT NULL "
            "AND decided_at <= datetime('now', ?)",
            (status, f"-{int(older_than_days)} days"),
        )
        return cur.rowcount