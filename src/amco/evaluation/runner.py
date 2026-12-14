# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Run fixture queries through the real AME pipeline and score them.

The model is never called and ame.finish() is never called, so use_count stays
untouched and runs are repeatable.
"""

from __future__ import annotations

import re
import tempfile
from collections.abc import Collection, Sequence
from datetime import datetime
from pathlib import Path
from dataclasses import replace

from .. import ame
from ..working import WorkingMemory
from .aggregate import build_suite_result
from .build import build_database
from .fixture_types import KNOWN_TAGS, FixtureQuery, FixtureSet
from .fixtures import fixture_hash
from .results import Observation, QueryResult, SuiteResult
from .scoring import score_query
from ..models import get_embedder
from ..retrieval import RetrievalOptions
from ..semantic import embed_missing
from .run_record import RunError

DEFAULT_K = 5  # matches ame.DEFAULT_DEPTH (a test enforces it)

_ID_RE = re.compile(r"#(\d+)")


def _check_k(k: int) -> int:
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be a whole number of at least 1.")
    return k


def select_queries(
    fixtures: FixtureSet, tags: Collection[str] | str | None = None
) -> tuple[FixtureQuery, ...]:
    """Queries carrying at least one of `tags` (all queries when no tags are given)."""
    if not tags:
        return fixtures.queries
    wanted = {tags} if isinstance(tags, str) else set(tags)
    unknown = sorted(wanted - KNOWN_TAGS)
    if unknown:
        raise ValueError(f"Unknown tag(s): {', '.join(unknown)}.")
    chosen = tuple(q for q in fixtures.queries if wanted & set(q.tags))
    if not chosen:
        raise ValueError(f"No queries carry the tag(s): {', '.join(sorted(wanted))}.")
    return chosen


def _observe(report, key_by_id: dict[int, str]) -> Observation:
    """Translate an AME ContextReport into plain facts keyed by fixture key."""

    def keys(ids) -> tuple[str, ...]:
        return tuple(key_by_id[i] for i in ids)

    def name_ids(text: str) -> str:  # "duplicate of #3" -> "duplicate of logs-a"
        return _ID_RE.sub(lambda m: key_by_id.get(int(m.group(1)), m.group(0)), text)

    a = report.analysis
    return Observation(
        kind=a.kind,
        wants_history=a.wants_history,
        borrowed=a.borrowed_context,
        depth=a.limit,
        search_text=a.retrieval_query,
        candidates=keys(i for i, _ in report.candidates),
        selected=keys(report.selected),
        skipped=tuple((key_by_id[s["id"]], name_ids(s["reason"])) for s in report.skipped),
        conflicts=tuple((key_by_id[w], key_by_id[loser]) for w, loser in report.conflicts),
        memory_tokens=report.memory_tokens,
        prompt_tokens=report.prompt_tokens,
        retrieval_ms=report.retrieval_ms,
        total_ms=report.total_ms,
    )


def run_query(
    query: FixtureQuery,
    db_path: Path,
    key_by_id: dict[int, str],
    k: int,
    options: RetrievalOptions | None = None,
) -> QueryResult:
    """One query with a fresh Working Memory seeded from the fixture.

    A hybrid run that silently fell back to full-text search would measure the wrong
    thing, so that is an error, not a result.
    """
    opts = (
        replace(options, db_path=db_path)
        if options is not None
        else RetrievalOptions(mode="fts", db_path=db_path)
    )
    working = WorkingMemory()
    for turn in query.turns:
        working.add(turn.role, turn.content)
    working.set_task(query.task)
    prepared = ame.prepare(query.query, working, options=opts)
    report = prepared.report
    if opts.mode == "hybrid" and report.analysis.needs_retrieval and report.mode != "hybrid":
        reason = "; ".join(report.notes) or "unknown reason"
        raise RunError(
            f"Query '{query.id}' fell back to full-text search, so this run would not "
            f"measure hybrid retrieval: {reason}"
        )
    return score_query(query, _observe(report, key_by_id), k)


def prepare_run(
    fixtures: FixtureSet, path: Path, now: datetime | None, options: RetrievalOptions | None
) -> tuple[dict[int, str], RetrievalOptions]:
    """Build the benchmark database (and embed it for hybrid). Returns (key by id, options for the run)."""
    key_to_id = build_database(fixtures, path, now)  # always ALL memories, even with a tag filter
    key_by_id = {memory_id: key for key, memory_id in key_to_id.items()}
    opts = options if options is not None else RetrievalOptions(mode="fts")
    if opts.mode == "hybrid":
        embedder = opts.embedder or get_embedder()
        embedded = embed_missing(embedder, db_path=path)
        if embedded.error or embedded.remaining:
            raise RunError(
                f"Could not embed the benchmark memories ({embedded.embedded} of "
                f"{embedded.total} done): {embedded.error or 'content changed during the run'}"
            )
        opts = replace(opts, embedder=embedder)
    return key_by_id, replace(opts, db_path=path)


def _run_at(
    fixtures: FixtureSet,
    queries: Sequence[FixtureQuery],
    path: Path,
    k: int,
    now: datetime | None,
    options: RetrievalOptions | None,
) -> SuiteResult:
    key_by_id, opts = prepare_run(fixtures, path, now, options)
    results = [run_query(q, path, key_by_id, k, opts) for q in queries]
    return build_suite_result(fixtures.name, fixture_hash(fixtures), k, results)


def run_suite(
    fixtures: FixtureSet,
    k: int = DEFAULT_K,
    db_path: Path | str | None = None,
    tags: Collection[str] | str | None = None,
    now: datetime | None = None,
    options: RetrievalOptions | None = None,
) -> SuiteResult:
    """Build a database from the fixtures, run the queries, score and summarize.

    db_path=None uses a temporary database that is deleted afterwards. With a path,
    the database is built there (it must be absent or empty) and kept for inspection.
    `tags` filters queries only; every memory is always built.
    `options=None` means plain full-text retrieval: the environment is NOT consulted,
    so AMCO_RETRIEVAL_MODE can never change a benchmark by accident. Hybrid options
    embed the benchmark memories first (with options.embedder, or the configured one).
    """
    _check_k(k)
    queries = select_queries(fixtures, tags)
    if db_path is not None:
        return _run_at(fixtures, queries, Path(db_path), k, now, options)
    with tempfile.TemporaryDirectory(prefix="amco-eval-", ignore_cleanup_errors=True) as folder:
        return _run_at(fixtures, queries, Path(folder) / "eval.sqlite3", k, now, options)