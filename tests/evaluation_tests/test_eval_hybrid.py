# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from support.fakes import FakeEmbedder

from amco.evaluation import (
    Ratio,
    RunError,
    SavedRun,
    collect_meta,
    compare_runs,
    dumps_run,
    loads_run,
    parse_fixtures,
    run_suite,
)
from amco.models import ModelError
from amco.retrieval import RetrievalOptions

pytestmark = pytest.mark.usefixtures("clean_env")


def _tiny():
    return parse_fixtures({
        "name": "tiny",
        "memories": [
            {"key": "db", "content": "The project database is SQLite"},
            {"key": "garden", "content": "The garden needs watering on Sundays"},
        ],
        "queries": [
            {"id": "q-para", "query": "Which datastore holds our records?", "expect": ["db"],
             "tags": ["paraphrase"], "split": "train"},
        ],
    })


def _hybrid(embedder=None, **kw) -> RetrievalOptions:
    kw.setdefault("min_vector_score", 0.5)
    return RetrievalOptions(mode="hybrid", embedder=embedder or FakeEmbedder(), **kw)


def test_fts_misses_the_paraphrase_and_hybrid_finds_it():
    assert run_suite(_tiny()).overall.candidates.hits == Ratio(0, 1)
    assert run_suite(_tiny(), options=_hybrid()).overall.candidates.hits == Ratio(1, 1)


def test_the_environment_cannot_switch_a_default_run_to_hybrid(monkeypatch):
    monkeypatch.setenv("AMCO_RETRIEVAL_MODE", "hybrid")
    assert run_suite(_tiny()).overall.candidates.hits == Ratio(0, 1)  # still plain full-text


def test_a_hybrid_run_never_touches_the_configured_database(tmp_path: Path, monkeypatch):
    configured = tmp_path / "configured.sqlite3"
    monkeypatch.setenv("AMCO_DB_PATH", str(configured))
    run_suite(_tiny(), options=_hybrid())
    assert not configured.exists()


def test_a_query_that_falls_back_makes_the_run_fail():
    flaky = FakeEmbedder(fail_with=ModelError("down"), fail_after=1)  # the benchmark embeds, queries fail
    with pytest.raises(RunError, match="fell back to full-text search"):
        run_suite(_tiny(), options=_hybrid(flaky))


def test_a_failure_while_embedding_the_benchmark_fails_the_run():
    with pytest.raises(RunError, match="Could not embed the benchmark memories"):
        run_suite(_tiny(), options=_hybrid(FakeEmbedder(fail_with=ModelError("down"))))


# --- Metadata and comparison ---------------------------------------------------------------


def test_meta_records_the_hybrid_settings_and_only_those():
    rrf = collect_meta(retrieval=_hybrid(), embed_model="fake-embed")
    assert (rrf.mode, rrf.embed_model, rrf.fusion, rrf.rrf_k) == ("hybrid", "fake-embed", "rrf", 60)
    assert (rrf.vector_weight, rrf.min_vector_score) == (None, 0.5)
    weighted = collect_meta(retrieval=_hybrid(fusion="weighted"), embed_model="fake-embed")
    assert (weighted.rrf_k, weighted.vector_weight) == (None, 0.5)
    plain = collect_meta()
    assert (plain.mode, plain.embed_model, plain.fusion, plain.min_vector_score) == ("fts", None, None, None)


def test_a_hybrid_run_survives_a_round_trip_and_compare_shows_the_differences():
    fts = SavedRun(collect_meta(), run_suite(_tiny()))
    options = _hybrid()
    hybrid = SavedRun(collect_meta(retrieval=options, embed_model="fake-embed"), run_suite(_tiny(), options=options))
    assert loads_run(dumps_run(hybrid)) == hybrid

    comparison = compare_runs(fts, hybrid, "fts", "hybrid")
    assert {"mode", "embed_model", "fusion", "rrf_k", "min_vector_score"} <= {
        d.field for d in comparison.settings
    }
    assert comparison.net("candidates") == 1  # the paraphrase flipped from miss to hit