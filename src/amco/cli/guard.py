# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Screening in front of direct writes. Prints findings by type and position, never the text."""

from __future__ import annotations

from collections.abc import Sequence

from ..screening import BLOCK, ScreenFinding, has_block, screen
from .common import console, err_console

DEFAULT_HINT = "Use --force to save it anyway."


def report_findings(findings: Sequence[ScreenFinding]) -> None:
    for finding in findings:
        label = "Likely secret" if finding.severity == BLOCK else "Possible secret"
        console.print(f"{label}: {finding.describe()}.", markup=False, highlight=False)


def allow_write(text: str, *, force: bool = False, hint: str = DEFAULT_HINT) -> bool:
    """True if `text` may be saved. A block needs force; a flag only warns."""
    findings = screen(text)
    if not findings:
        return True
    report_findings(findings)
    if has_block(findings) and not force:
        err_console.print(f"Not saved. {hint}", markup=False, highlight=False)
        return False
    return True