# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Types for a saved evaluation run. Data only."""

from __future__ import annotations

from dataclasses import dataclass

from .results import SuiteResult


class RunError(ValueError):
    """A saved run cannot be named, written, read or compared."""
        
    
@dataclass(frozen=True)
class RunMeta:
    """The conditions of a run. Without these a saved result cannot be reproduced."""

    amco_version: str
    python: str
    platform: str
    sqlite_version: str
    fts5: bool                          # False means the keyword fallback produced the numbers
    mode: str                           # "fts" now; Sprint 12 adds "hybrid"
    ranking_weights: dict[str, float]   # relevance, confidence, freshness, usefulness
    half_life_days: float
    context: dict[str, int]             # limit, reserved_output, memory_cap
    followup: dict[str, int]            # min_terms, turns
    retrieval: dict[str, int]           # default_depth, deep_depth, extra_candidates
    tags: tuple[str, ...]               # tag filter used (empty = every query)
    amco_variables: tuple[str, ...]     # names of AMCO_* settings that were set
    created_at: str                     # UTC, e.g. 2026-11-13T01:30:00Z
    note: str | None = None             # free text, for example a git commit or a purpose
    embed_model: str | None = None      # hybrid runs only
    fusion: str | None = None           # "rrf" or "weighted" (hybrid runs only)
    rrf_k: int | None = None            # rrf runs only
    vector_weight: float | None = None  # weighted runs only
    min_vector_score: float | None = None  # hybrid runs only
    embed_instruction: str | None = None  # the query instruction (hybrid runs only)
    fts_min_ratio: float | None = None  # recorded only when a cutoff was used
    vector_margin: float | None = None  # hybrid runs only


@dataclass(frozen=True)
class SavedRun:
    """A run as stored: its conditions plus the scored suite.

    The run's name is the file name, so it is not stored inside the file.
    """

    meta: RunMeta
    suite: SuiteResult