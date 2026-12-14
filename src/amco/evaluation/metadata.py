# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Describe the conditions of a run so a saved result can be reproduced and compared fairly.

Every setting is read through amco.config, the only module allowed to read the environment.
"""

from __future__ import annotations

import platform
import sqlite3
from collections.abc import Collection
from datetime import datetime, timezone

from .. import __version__
from ..ame import EXTRA_CANDIDATES
from ..config import (
    context_settings,
    followup_settings,
    freshness_half_life_days,
    ranking_weight_settings,
    set_amco_variables,
    embed_query_instruction,
    depth_settings,
    followup_assistant_chars,
)
from ..retrieval import RetrievalOptions
from .run_record import RunMeta

_WEIGHT_NAMES = ("relevance", "confidence", "freshness", "usefulness")


def fts5_available() -> bool:
    """True if this SQLite build can create an FTS5 table."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        conn.close()


def collect_meta(
    *,
    mode: str = "fts",
    tags: Collection[str] | str | None = None,
    note: str | None = None,
    now: datetime | None = None,
    retrieval: RetrievalOptions | None = None,
    embed_model: str | None = None,
) -> RunMeta:
    """Snapshot the current settings. A naive `now` is taken to be UTC.

    With `retrieval`, its mode wins and the hybrid settings are recorded.
    """
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    if isinstance(tags, str):
        tag_filter: tuple[str, ...] = (tags,)
    else:
        tag_filter = tuple(sorted(tags or ()))
    if retrieval is not None:
        mode = retrieval.mode
    hybrid = retrieval is not None and retrieval.mode == "hybrid"
    limit, reserved, memory_cap = context_settings()
    min_terms, turns = followup_settings()
    default_depth, deep_depth = depth_settings()
    return RunMeta(
        amco_version=__version__,
        python=platform.python_version(),
        platform=platform.platform(),
        sqlite_version=sqlite3.sqlite_version,
        fts5=fts5_available(),
        mode=mode,
        ranking_weights=dict(zip(_WEIGHT_NAMES, ranking_weight_settings())),
        half_life_days=freshness_half_life_days(),
        context={"limit": limit, "reserved_output": reserved, "memory_cap": memory_cap},
        followup={
            "min_terms": min_terms,
            "turns": turns,
            "assistant_chars": followup_assistant_chars(),
        },
        retrieval={
            "default_depth": default_depth,
            "deep_depth": deep_depth,
            "extra_candidates": EXTRA_CANDIDATES,
        },
        tags=tag_filter,
        amco_variables=set_amco_variables(),
        created_at=moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        note=note,
        embed_model=embed_model if hybrid else None,
        fusion=retrieval.fusion if hybrid else None,
        rrf_k=retrieval.rrf_k if hybrid and retrieval.fusion == "rrf" else None,
        vector_weight=retrieval.vector_weight if hybrid and retrieval.fusion == "weighted" else None,
        min_vector_score=retrieval.min_vector_score if hybrid else None,
        embed_instruction=embed_query_instruction() if hybrid else None,
        fts_min_ratio=(
            retrieval.fts_min_ratio if retrieval is not None and retrieval.fts_min_ratio > 0 else None
        ),
        vector_margin=retrieval.vector_margin if hybrid else None,
    )