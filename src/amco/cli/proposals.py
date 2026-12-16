# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""`amco memory propose | proposals | approve | reject`: the proposals inbox."""

from __future__ import annotations

from typing import Optional

import typer
from rich.markup import escape
from rich.table import Table

from ..config import context_settings
from ..storage import (
    DEFAULT_PROPOSAL_CONFIDENCE,
    VALID_PROPOSAL_STATUSES,
    ProposalError,
    ProposalOutcome,
    approve_proposal,
    create_proposal,
    get_proposal,
    list_proposals,
    purge_proposals,
    reject_proposal,
)
from ..summaries import check_summary, summary_limit
from .common import (
    ADD_TYPE_HELP,
    CONFIDENCE_HELP,
    KIND_HELP,
    console,
    err_console,
    handle_schema_errors,
)
from .embedding import embed_after_write
from .guard import report_findings


def _fail(message: str) -> typer.Exit:
    err_console.print(message, markup=False, highlight=False)
    return typer.Exit(code=1)


def _print_outcome(outcome: ProposalOutcome) -> None:
    if outcome.status == "blocked":
        report_findings(outcome.findings)
        raise _fail("Not stored: it looks like a secret. Nothing was saved.")
    if outcome.status == "created":
        console.print(
            f"Proposal [bold]#{outcome.proposal_id}[/bold] is pending. "
            "Review it with: amco memory proposals"
        )
        if outcome.findings:
            report_findings(outcome.findings)
            console.print("Approving it will need --force.", markup=False)
    elif outcome.status == "pending_duplicate":
        console.print(f"The same proposal is already pending as #{outcome.proposal_id}.")
    else:
        console.print(
            f"The same proposal was rejected earlier (#{outcome.proposal_id}); "
            "it will not be proposed again."
        )


@handle_schema_errors
def memory_propose(
    content: str = typer.Argument(..., help="Text of the candidate memory."),
    category: str = typer.Option("general", "--category", "-c", help="Memory category."),
    memory_type: Optional[str] = typer.Option(None, "--type", "-t", help=ADD_TYPE_HELP),
    kind: str = typer.Option("fact", "--kind", "-k", help=KIND_HELP),
    confidence: float = typer.Option(
        DEFAULT_PROPOSAL_CONFIDENCE, "--confidence", min=0.0, max=1.0, help=CONFIDENCE_HELP
    ),
    reason: Optional[str] = typer.Option(None, "--reason", help="Why this should be remembered."),
) -> None:
    """Put a candidate memory in the proposals inbox. Nothing is remembered until you approve it."""
    try:
        if kind.strip().casefold() == "summary":
            content = check_summary(content, summary_limit(*context_settings()))
        outcome = create_proposal(
            content, category=category, memory_type=memory_type, kind=kind,
            confidence=confidence, source="user", reason=reason,
        )
    except ProposalError as exc:
        raise _fail(str(exc)) from exc
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    _print_outcome(outcome)


@handle_schema_errors
def memory_proposals(
    status: str = typer.Option("pending", "--status", help="pending, approved, rejected or all."),
    purge: bool = typer.Option(
        False, "--purge", help="Delete decided proposals (needs --status approved or rejected)."
    ),
    older_than: int = typer.Option(
        30, "--older-than", min=0, help="With --purge: only proposals decided this many days ago or more."
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation with --purge."),
) -> None:
    """List the proposals inbox, or with --purge delete old decided proposals."""
    wanted = status.strip().casefold()
    allowed = (*VALID_PROPOSAL_STATUSES, "all")
    if wanted not in allowed:
        raise typer.BadParameter(f"Use one of: {', '.join(allowed)}.", param_hint="--status")
    if purge:
        if wanted not in ("approved", "rejected"):
            raise typer.BadParameter(
                "--purge needs --status approved or rejected. Pending proposals are never purged.",
                param_hint="--purge",
            )
        extra = " Their content could then be proposed again." if wanted == "rejected" else ""
        if not yes and not typer.confirm(
            f"Delete {wanted} proposals decided {older_than} or more days ago?{extra}", default=False
        ):
            console.print("Cancelled.")
            raise typer.Exit()
        try:
            count = purge_proposals(older_than, wanted)
        except ProposalError as exc:
            raise _fail(str(exc)) from exc
        console.print(f"Purged {count} proposal(s).")
        return
    records = list_proposals(None if wanted == "all" else wanted)
    if not records:
        console.print("No proposals to show.")
        return
    table = Table("ID", "Status", "Kind", "Category", "Conf", "Flags", "Created", "Content")
    for item in records:
        table.add_row(
            str(item["id"]), item["status"], item["kind"], escape(item["category"]),
            f"{item['confidence']:.2f}", escape(item["flags"] or ""), item["created_at"],
            escape(item["content"]),
        )
    console.print(table)


@handle_schema_errors
def memory_approve(
    proposal_id: int = typer.Argument(..., min=1, help="Proposal ID."),
    content: Optional[str] = typer.Option(None, "--content", help="Edit the text before saving."),
    confidence: Optional[float] = typer.Option(
        None, "--confidence", min=0.0, max=1.0, help=CONFIDENCE_HELP
    ),
    supersedes: Optional[int] = typer.Option(
        None, "--supersedes", min=1, help="ID of an older memory this one replaces."
    ),
    force: bool = typer.Option(
        False, "--force", help="Approve even if screening finds a likely secret."
    ),
) -> None:
    """Approve a pending proposal: it becomes a real memory."""
    try:
        proposal = get_proposal(proposal_id)
        if proposal is not None and proposal["kind"] == "summary":
            candidate = content if content is not None else proposal["content"]
            check_summary(candidate, summary_limit(*context_settings()))
        result = approve_proposal(
            proposal_id, content=content, confidence=confidence, supersedes=supersedes, force=force
        )
    except ProposalError as exc:
        raise _fail(str(exc)) from exc
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    console.print(f"Approved proposal #{proposal_id}: saved as memory [bold]#{result.memory_id}[/bold].")
    embed_after_write(result.memory_id)
    if supersedes is not None:
        console.print(f"Memory #{supersedes} is now superseded by #{result.memory_id}.")
    elif result.similar:
        console.print("[yellow]Similar memories already exist:[/yellow]")
        for item in result.similar:
            console.print(
                f"  #{item['id']} ({item['similarity']:.0%} similar) {item['content']}",
                markup=False, highlight=False,
            )
        console.print(
            f"If this replaces one, run: amco memory supersede <old-id> {result.memory_id}",
            markup=False,
        )


@handle_schema_errors
def memory_reject(
    proposal_id: int = typer.Argument(..., min=1, help="Proposal ID."),
) -> None:
    """Reject a pending proposal. The same text will not be proposed again."""
    try:
        found = reject_proposal(proposal_id)
    except ProposalError as exc:
        raise _fail(str(exc)) from exc
    if not found:
        raise _fail(f"No proposal found with ID #{proposal_id}.")
    console.print(f"Rejected proposal #{proposal_id}. It will not be proposed again.")