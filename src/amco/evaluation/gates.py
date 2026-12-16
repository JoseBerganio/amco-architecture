# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Pass/fail thresholds for `amco eval run`. Pure: no files, no Rich."""

from __future__ import annotations

from .results import Summary

_EPS = 1e-9


def check_gates(
    summary: Summary,
    min_recall: float | None = None,
    min_mrr: float | None = None,
) -> list[str]:
    """Reasons the run fails its thresholds. An empty list means it passes.

    Gates judge the candidates view (retrieval quality in the top k). A metric
    that is undefined, for example because every selected query is negative,
    cannot meet a threshold.
    """
    checks = (
        ("candidate recall", summary.candidates.recall, min_recall),
        ("candidate MRR", summary.candidates.mrr, min_mrr),
    )
    failures: list[str] = []
    for label, actual, minimum in checks:
        if minimum is None:
            continue
        if actual is None:
            failures.append(
                f"Gate failed: {label} is undefined (no selected query expects a memory), "
                f"so the required {minimum:.3f} cannot be met."
            )
        elif actual + _EPS < minimum:
            failures.append(
                f"Gate failed: {label} {actual:.3f} is below the required {minimum:.3f}."
            )
    return failures
