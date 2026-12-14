# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from support.fakes import FakeEmbedder

import amco.config as config
from amco.retrieval import RetrievalOptions, find_candidates
from amco.semantic import embed_missing
from amco.storage import add_memory

pytestmark = pytest.mark.usefixtures("clean_env")


def _db(tmp_path: Path) -> Path:
    return tmp_path / "c.sqlite3"


def test_invalid_cutoffs_are_rejected():
    for kw in ({"fts_min_ratio": -0.1}, {"fts_min_ratio": 1.5}, {"vector_margin": 0.0}, {"vector_margin": 1.5}):
        with pytest.raises(ValueError):
            RetrievalOptions(**kw)


def test_the_cutoff_settings_default_to_off_and_follow_the_environment(monkeypatch):
    assert (config.fts_min_ratio(), config.vector_margin()) == (0.0, None)
    monkeypatch.setenv("AMCO_FTS_MIN_RATIO", "0.4")
    monkeypatch.setenv("AMCO_VECTOR_MARGIN", "0.15")
    options = RetrievalOptions.from_config()
    assert (options.fts_min_ratio, options.vector_margin) == (0.4, 0.15)
    monkeypatch.setenv("AMCO_FTS_MIN_RATIO", "9")
    assert config.fts_min_ratio() == config.DEFAULT_FTS_MIN_RATIO


def test_a_relative_cutoff_drops_weak_full_text_matches(tmp_path: Path):
    db = _db(tmp_path)
    strong = add_memory("The sqlite database is the storage engine", db_path=db)
    weak = add_memory("Garden storage notes", db_path=db)
    for filler in ("Lunch is at noon.", "The printer is broken.", "Parking is full."):
        add_memory(filler, db_path=db)  # keeps the idf of the shared words positive
    query = "sqlite database storage"
    everything = find_candidates(query, 8, False, RetrievalOptions(mode="fts", db_path=db))
    assert {strong, weak} <= {m["id"] for m in everything.memories}
    cut = find_candidates(query, 8, False, RetrievalOptions(mode="fts", db_path=db, fts_min_ratio=0.6))
    assert [m["id"] for m in cut.memories] == [strong]


def test_a_vector_margin_drops_matches_far_below_the_best(tmp_path: Path):
    db = _db(tmp_path)
    close = add_memory("The project database is SQLite", db_path=db)        # cosine about 1.0
    farther = add_memory("SQLite and Python are used", db_path=db)          # cosine about 0.7
    embed_missing(FakeEmbedder(), db_path=db)
    query = "Which datastore holds our records?"
    plain = RetrievalOptions(mode="hybrid", db_path=db, embedder=FakeEmbedder(), min_vector_score=0.5)
    both = find_candidates(query, 8, False, plain)
    assert [m["id"] for m in both.memories][:2] == [close, farther]
    narrowed = RetrievalOptions(
        mode="hybrid", db_path=db, embedder=FakeEmbedder(), min_vector_score=0.5, vector_margin=0.2
    )
    assert [m["id"] for m in find_candidates(query, 8, False, narrowed).memories] == [close]