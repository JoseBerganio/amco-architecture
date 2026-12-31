# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from __future__ import annotations

import sys

from typing import Callable
from rich.markup import escape

from ..config import context_settings, model_name
from ..storage import SchemaError, add_memory, check_duplicates, list_proposals
from ..summaries import DRAFT_CONFIDENCE, Draft, check_summary, summary_limit
from ..working import WorkingMemory, utc_stamp
from .common import ask as _ask, console
from .embedding import embed_after_write
from .guard import allow_write 
from ..capture import CaptureTracker
from .session_end import end_session, run_capture

# FTS5 indexes the category, so it must not be a word people put in questions (K12).
SUMMARY_CATEGORY = "session"

CHAT_HELP = """Chat commands:
  /task <text>      Set the current task (kept in Working Memory)
  /task             Show the current task
  /task clear       Clear the current task
  /remember <text>  Save text to Persistent Memory
  /summary <text>   Save a session summary to Long-Term Memory
  /summarize        Draft a summary with the model, then approve, edit or discard it
  /capture          Propose memories from what you said this session (review: amco memory proposals)
  /proposals        Show pending proposals (decide them with: amco memory approve / reject)
  /why              Explain how the last answer's memories were chosen
  /status           Show Working Memory, session and context usage
  /clear            Reset Working Memory (history, task and session)
  /help             Show this help
  /exit             Quit"""


def _remember(arg: str, working: WorkingMemory) -> None:
    if not arg:
        console.print("Usage: /remember <text>", markup=False)
        return
    exact, similar = check_duplicates(arg)
    if not allow_write(arg, hint="To store it anyway, use: amco memory add --force"):
        return
    if exact:
        console.print(f"Already remembered as [bold]#{exact['id']}[/bold].")
        return
    memory_id = add_memory(
        arg,
        category="chat",
        memory_type="persistent",
        source="chat",
        source_session=working.session_id,
    )
    console.print(f"Saved memory [bold]#{memory_id}[/bold] to Persistent Memory.")
    embed_after_write(memory_id)
    if similar:
        ids = ", ".join(f"#{m['id']}" for m in similar)
        console.print(
            f"Similar memories exist: {ids}. If this replaces one, run: "
            f"amco memory supersede <old-id> {memory_id}",
            markup=False,
        )


def _save_summary(
    text: str, working: WorkingMemory, *, source: str = "chat", confidence: float = 1.0
) -> None:
    """Save checked summary text to Long-Term Memory with this session and its period."""
    if not allow_write(text, hint="To store it anyway, use: amco memory add --force --kind summary"):
        return
    exact, _ = check_duplicates(text)  # near-duplicates are normal for summaries: no hint
    if exact:
        console.print(f"Already remembered as [bold]#{exact['id']}[/bold].")
        return
    memory_id = add_memory(
        text,
        category=SUMMARY_CATEGORY,
        kind="summary",
        source=source,
        confidence=confidence,
        source_session=working.session_id,
        period_start=working.started_at,
        period_end=utc_stamp(),
    )
    console.print(
        f"Saved summary [bold]#{memory_id}[/bold] to Long-Term Memory "
        f"(session {working.session_id})."
    )
    embed_after_write(memory_id)
    if source == "summary":
        console.print(
            f"The model drafted it, so its confidence is {confidence:.2f}. "
            f"Raise it after checking: amco memory update {memory_id} --confidence 1",
            markup=False,
        )


def _summary(arg: str, working: WorkingMemory) -> None:
    """Save the user's own words as a Long-Term Memory summary of this session."""
    if not arg:
        console.print("Usage: /summary <text>", markup=False)
        return
    try:
        text = check_summary(arg, summary_limit(*context_settings()))
    except ValueError as exc:
        console.print(str(exc), markup=False, highlight=False)
        return
    _save_summary(text, working)


def _summarize(
    working: WorkingMemory, summarize_fn: Callable[[WorkingMemory], Draft] | None
) -> None:
    """Draft a summary with the model, show it, and save it only if the user agrees."""
    if summarize_fn is None:
        console.print("Summaries drafted by the model are not available here.")
        return
    if not working.turns:
        console.print("Nothing to summarize yet. Have a conversation first.")
        return
    if working.dropped_turns:
        console.print(
            f"Note: {working.dropped_turns} older turn(s) were dropped earlier to fit the "
            "context and are not included."
        )
    console.print("Drafting a summary with the model (Ctrl+C cancels)...")
    try:
        draft = summarize_fn(working)
    except KeyboardInterrupt:
        console.print("Cancelled.")
        return
    except ValueError as exc:
        console.print(str(exc), markup=False, highlight=False)
        return
    except RuntimeError as exc:
        console.print("[red]Model error:[/red]", end=" ")
        console.print(str(exc), markup=False, highlight=False)
        return

    if draft.turns_used < draft.turns_total:
        console.print(
            f"Only the last {draft.turns_used} of {draft.turns_total} turns fit the model's "
            "context and were summarized."
        )
    console.print("\nDraft summary:")
    console.print(draft.text, markup=False, highlight=False)

    choice = _ask("Save it? (y = yes, n = no, e = edit): ").casefold()
    if choice in {"y", "yes"}:
        _save_summary(draft.text, working, source="summary", confidence=DRAFT_CONFIDENCE)
    elif choice in {"e", "edit"}:
        mine = _ask("Your version: ")
        if not mine:
            console.print("Cancelled.")
            return
        try:
            text = check_summary(mine, summary_limit(*context_settings()))
        except ValueError as exc:
            console.print(str(exc), markup=False, highlight=False)
            return
        _save_summary(text, working)  # the user's own words: source chat, confidence 1
    else:
        console.print("Discarded. Nothing was saved.")


PROPOSAL_PREVIEW = 3


def _proposals() -> None:
    pending = list_proposals("pending")
    if not pending:
        console.print("No pending proposals.")
        return
    console.print(f"{len(pending)} proposal(s) pending. Review with: amco memory proposals")
    for item in pending[:PROPOSAL_PREVIEW]:
        text = item["content"]
        short = text if len(text) <= 80 else text[:77] + "..."
        console.print(f"  #{item['id']} [{item['kind']}] {short}", markup=False, highlight=False)


def _stdin_is_interactive() -> bool:
    return sys.stdin.isatty()


def _finish_session(
    working: WorkingMemory,
    tracker: CaptureTracker,
    summarize_fn: Callable[[WorkingMemory], Draft] | None,
) -> None:
    end_session(working, tracker, summarize_fn, interactive=_stdin_is_interactive())
            

def _handle_chat_command(
    line: str,
    working: WorkingMemory,
    summarize_fn: Callable[[WorkingMemory], Draft] | None = None,
    tracker: CaptureTracker | None = None,
) -> None:
    command, _, arg = line.partition(" ")
    command = command.casefold()
    arg = arg.strip()

    if command == "/help":
        console.print(CHAT_HELP, markup=False, highlight=False)
    elif command == "/task":
        if not arg:
            console.print(
                f"Current task: {working.task}" if working.task else "No task set.",
                markup=False,
            )
        elif arg.casefold() == "clear":
            working.set_task(None)
            console.print("Task cleared.")
        else:
            working.set_task(arg)
            console.print("Task set.")
    elif command == "/remember":
        _remember(arg, working)
    elif command == "/summary":
        _summary(arg, working)
    elif command == "/summarize":
        _summarize(working, summarize_fn)
    elif command == "/why":
        report = working.last_report
        if report is None:
            console.print("Nothing to explain yet. Ask a question first.")
        else:
            for text in report.lines():
                console.print(text, markup=False, highlight=False)
    elif command == "/clear":
        working.clear()
        console.print(f"Working Memory cleared. New session: {working.session_id}.")
    elif command == "/status":
        limit, reserved, _ = context_settings()
        console.print(f"Session: {working.session_id} (started {working.started_at} UTC)")
        console.print(
            f"Working Memory: {len(working.turns)} turns (~{working.tokens} tokens)"
        )
        console.print(f"Turns dropped to fit context: {working.dropped_turns}")
        console.print(
            f"Last prompt: ~{working.last_prompt_tokens} of {limit - reserved} usable tokens"
        )
        console.print(f"Task: {working.task or '(none)'}", markup=False)
    elif command == "/capture":
        run_capture(working, tracker if tracker is not None else CaptureTracker())
    elif command == "/proposals":
        _proposals()
    else:
        console.print("Unknown command. Type /help.")


def _describe_retrieved(memories: list[dict]) -> str:
    parts = []
    for m in memories:
        label = f"#{m['id']}"
        if "score" in m:
            label += f" ({m['score']:.2f})"
        parts.append(label)
    return ", ".join(parts)


def _report_database_error(exc: SchemaError) -> None:
    console.print("[red]Database error:[/red]", end=" ")
    console.print(str(exc), markup=False, highlight=False)


def _print_notes(working:WorkingMemory, seen: set[str]) -> None:
    """Show retrieval notes (for example 'semantic search unavailable') once per chat session."""
    report = working.last_report
    for note in getattr(report, "notes", None) or []:
        if note not in seen:
            seen.add(note)
            console.print(f"[dim]Note: {escape(note)}[/dim]")


def run_chat(
    answer_fn: Callable[[str, WorkingMemory], tuple[str, list[dict]]],
    summarize_fn: Callable[[WorkingMemory], Draft] | None = None,
) -> None:
    """The interactive loop. `answer_fn` and `summarize_fn` are passed in so tests can replace them."""
    working = WorkingMemory()
    tracker = CaptureTracker()
    seen_notes: set[str] = set()
    console.print("AMCO chat — type /help for commands, /exit to quit.")
    console.print(f"Model: {model_name()}")
    while True:
        try:
            query = console.input("\n[bold cyan]You[/bold cyan]> ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print()
            _finish_session(working, tracker, summarize_fn)
            console.print("Goodbye.")
            break
        if query.casefold() in {"/exit", "/quit"}:
            _finish_session(working, tracker, summarize_fn)
            console.print("Goodbye.")
            break
        if not query:
            continue
        if query.startswith("/"):
            try:
                _handle_chat_command(query, working, summarize_fn, tracker)
            except SchemaError as exc:
                _report_database_error(exc)
            continue
        try:
            response, used_memories = answer_fn(query, working)
        except SchemaError as exc:
            _report_database_error(exc)
            continue
        except RuntimeError as exc:
            console.print(f"[red]Model error:[/red] {exc}")
            continue
        console.print("\n[bold green]AMCO[/bold green]> ", end="")
        console.print(response, markup=False, highlight=False)
        if used_memories:
            console.print(
                f"[dim]Retrieved memories: {_describe_retrieved(used_memories)}[/dim]"
            )
        else:
            console.print("[dim]Retrieved memories: none[/dim]")
        _print_notes(working, seen_notes)
