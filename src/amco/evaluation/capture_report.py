# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Rich rendering of a capture result. Never shows transcript text, only ids and turn numbers."""

from __future__ import annotations

from rich.console import Group
from rich.table import Table
from rich.text import Text

from .capture_suite import CaptureResult


def _num(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def render_capture(result: CaptureResult, *, verbose: bool = False) -> Group:
    summary = Table(title=Text("Rule-based capture", style="bold"), title_justify="left")
    summary.add_column("Measure")
    summary.add_column("Result", justify="right")
    summary.add_column("Better")
    rows = (
        ("Precision (captured turns that should be)", str(result.precision), "higher"),
        ("Recall (wanted turns that were captured)", str(result.recall), "higher"),
        ("F1", _num(result.f1), "higher"),
        ("Candidates dropped by screening", str(result.screened), "info"),
        ("Candidates from assistant turns", str(result.from_assistant), "must be 0"),
    )
    for label, value, better in rows:
        summary.add_row(Text(label), Text(value), Text(better))

    rules = Table(title=Text("By rule class", style="bold"), title_justify="left")
    rules.add_column("Rule")
    rules.add_column("Precision", justify="right")
    rules.add_column("Recall", justify="right")
    for rule, score in result.by_rule.items():
        rules.add_row(Text(rule), Text(str(score.precision)), Text(str(score.recall)))

    d = result.per_session
    noise = Text(
        f"Proposals per session after the cap: mean {_num(d.mean)}, p50 {_num(d.p50)}, "
        f"max {_num(d.maximum)} over {result.sessions} sessions"
    )
    parts: list = [
        Text(f"Transcripts: {result.name}, {result.sessions} sessions, {result.user_turns} user turns"),
        summary, rules, noise,
    ]
    if verbose:
        parts.append(Text(""))
        if not result.problems:
            parts.append(Text("No missed turns and no false positives."))
        for p in result.problems:
            if p.kind == "missed":
                parts.append(Text(f"missed          {p.session} turn {p.turn}: expected rule {p.rule}"))
            else:
                parts.append(
                    Text(f"false positive  {p.session} turn {p.turn}: produced {', '.join(p.produced)}")
                )
    return Group(*parts)