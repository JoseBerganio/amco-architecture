# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""AMCO evaluation harness: fixtures, metrics, runner, saved runs, comparison and reports.

The `amco eval` CLI arrives in Step 5. Everything public is re-exported here.
"""

from __future__ import annotations

from .aggregate import (
    build_suite_result,
    summarize,
    summarize_by_split,
    summarize_by_tag,
)
from .build import build_database
from .compare import Comparison, Flip, MetricDelta, SettingDiff, compare_runs
from .fixture_parse import parse_fixtures
from .fixture_types import (
    KNOWN_TAGS,
    FixtureError,
    FixtureMemory,
    FixtureQuery,
    FixtureSet,
    FixtureTurn,
)
from .fixtures import canonical_json, fixture_hash, load_fixtures
from .gates import check_gates
from .metadata import collect_meta, fts5_available
from .metrics import (
    Distribution,
    Ratio,
    describe,
    forbidden_hits,
    has_false_inclusion,
    is_hit,
    mean_defined,
    percentile,
    precision_at_k,
    ratio,
    recall_at_k,
    reciprocal_rank,
)
from .report import (
    query_problems,
    render_comparison,
    render_problems,
    render_run,
    render_run_list,
    render_perf,
    render_tune
)
from .results import (
    Observation,
    QueryResult,
    SuiteResult,
    Summary,
    ViewScores,
    ViewSummary,
)
from .capture_report import render_capture
from .capture_suite import (
    CaptureResult,
    CaptureSession,
    CaptureSet,
    CaptureTurn,
    RuleScore,
    TurnProblem,
    check_capture_gates,
    load_capture,
    parse_capture,
    run_capture_suite,
)
from .run_record import RunError, RunMeta, SavedRun
from .runner import DEFAULT_K, run_query, run_suite, select_queries
from .scoring import score_query
from .serialize import FORMAT_VERSION, dumps_run, loads_run
from .store import (
    RunListing,
    check_name,
    list_runs,
    load_run,
    load_run_file,
    resolve_run,
    run_path,
    save_run,
    saved_names,
    write_run_file,
)
from .screening_report import render_screening
from .screening_suite import (
    CaseResult,
    ScreeningCase,
    ScreeningResult,
    ScreeningSet,
    check_screening_gates,
    load_screening,
    parse_screening,
    run_screening,
)
from .perf import PerfRow, run_perf
from .tune import SplitScore, TuneResult, TuneRow, candidate_grid, run_tune

__all__ = [
    "DEFAULT_K",
    "FORMAT_VERSION",
    "KNOWN_TAGS",
    "Comparison",
    "Distribution",
    "FixtureError",
    "FixtureMemory",
    "FixtureQuery",
    "FixtureSet",
    "FixtureTurn",
    "Flip",
    "MetricDelta",
    "Observation",
    "QueryResult",
    "Ratio",
    "RunError",
    "RunListing",
    "RunMeta",
    "SavedRun",
    "SettingDiff",
    "SuiteResult",
    "Summary",
    "ViewScores",
    "ViewSummary",
    "build_database",
    "build_suite_result",
    "canonical_json",
    "check_gates",
    "check_name",
    "collect_meta",
    "compare_runs",
    "describe",
    "dumps_run",
    "fixture_hash",
    "forbidden_hits",
    "fts5_available",
    "has_false_inclusion",
    "is_hit",
    "list_runs",
    "load_fixtures",
    "load_run",
    "load_run_file",
    "loads_run",
    "mean_defined",
    "parse_fixtures",
    "percentile",
    "precision_at_k",
    "query_problems",
    "ratio",
    "recall_at_k",
    "reciprocal_rank",
    "render_comparison",
    "render_problems",
    "render_run",
    "render_run_list",
    "resolve_run",
    "run_path",
    "run_query",
    "run_suite",
    "save_run",
    "saved_names",
    "score_query",
    "select_queries",
    "summarize",
    "summarize_by_split",
    "summarize_by_tag",
    "write_run_file",
    "PerfRow",
    "render_perf",
    "run_perf",
    "SplitScore", 
    "TuneResult", 
    "TuneRow", 
    "candidate_grid", 
    "render_tune", 
    "run_tune",
    "CaseResult",
    "ScreeningCase",
    "ScreeningResult",
    "ScreeningSet",
    "check_screening_gates",
    "load_screening",
    "parse_screening",
    "render_screening",
    "run_screening",
    "CaptureResult", 
    "CaptureSession", 
    "CaptureSet", 
    "CaptureTurn", 
    "RuleScore", 
    "TurnProblem", 
    "check_capture_gates", 
    "load_capture", 
    "parse_capture", 
    "render_capture", 
    "run_capture_suite"
]