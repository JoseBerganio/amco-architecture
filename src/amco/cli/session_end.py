# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""What happens when a chat session ends (or on /capture): proposals, never silent writes."""

from __future__ import annotations

from collections.abc import Callable

from ..capture import CaptureReport, CaptureTracker, capture_session
from ..config import capture_mode, capture_summary_policy, summary_min_turns
from ..session_summary import SummaryOutcome, propose_session_summary
from ..storage import SchemaError
from ..summaries import Draft
from ..working import WorkingMemory
from .common import ask, console


def _print_capture_report(report: CaptureReport, tracker: CaptureTracker, quiet_if_empty: bool) -> None:
    lines: list[str] = []
    if report.created:
        lines.append(f"Capture: {len(report.created)} proposal(s) pending. Review with: amco memory proposals")
    if report.screened:
        lines.append(f"  {report.screened} sentence(s) not proposed because they look like secrets.")
    if report.known:
        lines.append(f"  {report.known} already known (remembered, pending or rejected).")
    if report.over_cap:
        lines.append(f"  {report.over_cap} more left out: at most {tracker.max_total} proposals per session.")
    if not lines and not quiet_if_empty:
        lines.append("Capture: nothing worth proposing.")
    for line in lines:
        console.print(line, markup=False, highlight=False)


def run_capture(
    working: WorkingMemory, tracker: CaptureTracker, *, quiet_if_empty: bool = False
) -> CaptureReport | None:
    """Propose memories from what the user said this session. Used by /capture and session end."""
    if capture_mode() == "off":
        console.print("Capture is turned off (AMCO_CAPTURE=off).")
        return None
    turns = [*working.dropped, *working.turns]
    if not any(turn.role == "user" for turn in turns):
        if not quiet_if_empty:
            console.print("Nothing to capture yet. Have a conversation first.")
        return None
    report = capture_session(turns, tracker, session_id=working.session_id)
    _print_capture_report(report, tracker, quiet_if_empty)
    return report


def _print_summary_outcome(outcome: SummaryOutcome) -> None:
    if outcome.status == "proposed":
        console.print(
            f"Summary: proposal #{outcome.proposal_id} ({outcome.method}). "
            "Review with: amco memory proposals",
            markup=False, highlight=False,
        )
    else:
        console.print(f"Summary not proposed: {outcome.detail}.", markup=False, highlight=False)


def _end_summary(
    working: WorkingMemory, summarize_fn: Callable[[WorkingMemory], Draft] | None, interactive: bool
) -> None:
    policy = capture_summary_policy()
    if policy == "off" or summarize_fn is None:
        return
    if len(working.dropped) + len(working.turns) < summary_min_turns():
        return
    if policy == "ask":
        if not interactive:  # nobody can answer, so ask behaves as off
            return
        if ask("Propose a summary of this session for review? (y/n): ").casefold() not in {"y", "yes"}:
            return
    console.print("Drafting a session summary (Ctrl+C skips)...")
    _print_summary_outcome(propose_session_summary(working, draft_fn=summarize_fn))


def end_session(
    working: WorkingMemory,
    tracker: CaptureTracker,
    summarize_fn: Callable[[WorkingMemory], Draft] | None,
    *,
    interactive: bool,
) -> None:
    """Capture and summary proposals at session end. Never raises: a failure here must not
    cost the user the exit, so every error becomes one line."""
    if capture_mode() != "auto":
        return
    try:
        run_capture(working, tracker, quiet_if_empty=True)
        _end_summary(working, summarize_fn, interactive)
    except KeyboardInterrupt:
        console.print("Skipped the rest of the end-of-session steps.")
    except SchemaError as exc:
        console.print("[red]Database error:[/red]", end=" ")
        console.print(str(exc), markup=False, highlight=False)
    except Exception as exc:  # noqa: BLE001 - see the docstring
        console.print(f"Capture skipped: {exc}", markup=False, highlight=False)