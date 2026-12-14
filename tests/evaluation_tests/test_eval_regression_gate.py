# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Sprint 13 gate: no query may be lost against the pre-change baseline on the same dataset.

A deliberate loss needs a recorded re-baseline (a newer file in benchmarks/).
"""

from pathlib import Path

import pytest

from amco.evaluation import (
    SavedRun,
    collect_meta,
    compare_runs,
    fts5_available,
    load_fixtures,
    load_run_file,
    run_suite,
)

pytestmark = [
    pytest.mark.usefixtures("clean_env"),
    pytest.mark.skipif(not fts5_available(), reason="SQLite build has no FTS5"),
]

BASELINE = Path(__file__).resolve().parents[2] / "benchmarks" / "fts-baseline-0.7.json"


def test_no_query_is_lost_against_the_pre_sprint_13_baseline():
    baseline = load_run_file(BASELINE)
    now = SavedRun(collect_meta(), run_suite(load_fixtures()))
    comparison = compare_runs(baseline, now, "pre-sprint-13", "now")
    lost = [(f.view, f.id) for f in comparison.flips if f.view in ("candidates", "selected") and not f.after]
    assert lost == [], f"queries lost: {lost}"
    assert comparison.only_in_a == () and comparison.only_in_b == ()