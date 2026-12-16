# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Rich rendering of a screening result. Builds renderables; never prints or shows case text."""

from __future__ import annotations

from rich.console import Group
from rich.table import Table
from rich.text import Text

from .screening_suite import ScreeningResult


def render_screening(result: ScreeningResult, *, verbose: bool = False) -> Group:
    summary = Table(title=Text("Secret screening", style="bold"), title_justify="left")
    summary.add_column("Measure")
    summary.add_column("Result", justify="right")
    summary.add_column("Better")
    summary.add_row(Text("Detection (secrets found)"), Text(str(result.detection)), Text("higher"))
    summary.add_row(
        Text("False positives (benign flagged)"), Text(str(result.false_positives)), Text("lower")
    )

    kinds = Table(title=Text("Detection by type", style="bold"), title_justify="left")
    kinds.add_column("Type")
    kinds.add_column("Detected", justify="right")
    for kind, share in result.by_type.items():
        kinds.add_row(Text(kind), Text(f"{share.num}/{share.den}"))

    parts: list = [Text(f"Cases: {result.name}, {len(result.cases)} cases"), summary, kinds]
    if verbose:
        parts.append(Text(""))
        problems = 0
        for case in result.cases:
            found = ", ".join(case.found) or "nothing"
            if case.detected is False:
                problems += 1
                parts.append(Text(f"missed          {case.id}: expected {case.type} ({case.expect}), found {found}"))
            if case.false_positive:
                problems += 1
                parts.append(Text(f"false positive  {case.id}: flagged {found}"))
        if not problems:
            parts.append(Text("No missed secrets and no false positives."))
    return Group(*parts)