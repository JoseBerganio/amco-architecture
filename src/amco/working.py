# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

STAMP_FORMAT = "%Y-%m-%d %H:%M:%S"  # UTC; the format storage and ranking read
MAX_DROPPED_TURNS = 200  # newest turns kept after trim() drops them, for capture and summaries


def estimate_tokens(text: str) -> int:
    """Rough token estimate (about 4 characters per token)."""
    return (len(text) + 3) // 4 if text else 0


def utc_stamp() -> str:
    """The current UTC time as 'YYYY-MM-DD HH:MM:SS', the form memories store."""
    return datetime.now(timezone.utc).strftime(STAMP_FORMAT)


def _new_session_id() -> str:
    return uuid.uuid4().hex[:8]


@dataclass
class Turn:
    role: str
    content: str


@dataclass
class WorkingMemory:
    """Short-lived state for the current chat session."""

    turns: list[Turn] = field(default_factory=list)
    task: str | None = None
    dropped_turns: int = 0
    last_prompt_tokens: int = 0
    last_report: object | None = None #AME diagnostics, shown by /why
    session_id: str = field(default_factory=_new_session_id)
    started_at: str = field(default_factory=utc_stamp)
    dropped: list[Turn] = field(default_factory=list)  # turns trim() removed, oldest first

    @property
    def tokens(self) -> int:
        return sum(estimate_tokens(turn.content) for turn in self.turns)

    def add(self, role: str, content: str) -> None:
        if role not in {"user", "assistant"}:
            raise ValueError("Role must be 'user' or 'assistant'.")
        self.turns.append(Turn(role, content))

    def set_task(self, task: str | None) -> None:
        task = task.strip() if task else None
        self.task = task or None

    def messages(self) -> list[dict[str, str]]:
        return [{"role": turn.role, "content": turn.content} for turn in self.turns]

    def trim(self, budget_tokens: int) -> int:
        """Drop the oldest whole turns until history fits the budget.

        The remaining history always starts with a user turn. Dropped turns are kept
        (oldest first, bounded) in `self.dropped`. Returns the number of turns removed.
        """
        removed = 0
        gone: list[Turn] = []
        total = self.tokens
        while self.turns and total > budget_tokens:
            turn = self.turns.pop(0)
            total -= estimate_tokens(turn.content)
            gone.append(turn)
            removed += 1
        while self.turns and self.turns[0].role != "user":
            gone.append(self.turns.pop(0))
            removed += 1
        self.dropped_turns += removed
        self.dropped.extend(gone)
        del self.dropped[:-MAX_DROPPED_TURNS]
        return removed

    def clear(self) -> None:
        """Reset history, task and diagnostics, and start a new session (K5)."""
        self.turns.clear()
        self.task = None
        self.dropped_turns = 0
        self.dropped.clear()
        self.last_prompt_tokens = 0
        self.last_report = None
        self.session_id = _new_session_id()
        self.started_at = utc_stamp()
