# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from support.fakes import FakeEmbedder

from amco.evaluation import candidate_grid, parse_fixtures, run_tune
from amco.retrieval import RetrievalOptions

pytestmark = pytest.mark.usefixtures("clean_env")


def _tiny():
    return parse_fixtures({
        "name": "tiny",
        "memories": [
            {"key": "db", "content": "The project database is SQLite"},
            {"key": "lang", "content": "The backend is written in Python"},
            {"key": "garden", "content": "The garden needs watering on Sundays"},
        ],
        "queries": [
            {"id": "q-train", "query": "What database does the project use?", "expect": ["db"],
             "tags": ["exact"], "split": "train"},
            {"id": "q-dev", "query": "Which language is the backend written in?", "expect": ["lang"],
             "tags": ["exact"], "split": "dev"},
        ],
    })


def test_the_grid_is_normalized_unique_and_contains_the_defaults():
    grid = candidate_grid()
    assert len(grid) == len(set(grid))
    assert all(abs(sum(w) - 1.0) < 0.01 for w in grid)
    assert (0.65, 0.15, 0.05, 0.15) in grid


def test_tune_scores_both_splits_and_ties_go_to_the_defaults():
    result = run_tune(_tiny(), top=3)
    assert result.evaluated == len(candidate_grid())
    assert len(result.rows) == 3
    best = result.rows[0]
    assert (best.train.queries, best.dev.queries) == (1, 1)
    # Every setting finds both memories, so the smallest change (the defaults) wins the tie.
    assert best.weights == result.current.weights
    assert str(best.train.hits) == "1/1 (100.0%)" and str(best.dev.hits) == "1/1 (100.0%)"


def test_the_configured_database_is_never_created(tmp_path: Path, monkeypatch):
    configured = tmp_path / "configured.sqlite3"
    monkeypatch.setenv("AMCO_DB_PATH", str(configured))
    run_tune(_tiny(), top=1)
    assert not configured.exists()


def test_a_hybrid_grid_embeds_each_query_once():
    embedder = FakeEmbedder()
    options = RetrievalOptions(mode="hybrid", embedder=embedder, min_vector_score=0.5)
    run_tune(_tiny(), options=options, top=1)
    query_calls = [texts for texts, is_query in embedder.calls if is_query]
    assert len(query_calls) == 2  # two distinct queries, however many weight settings were tried