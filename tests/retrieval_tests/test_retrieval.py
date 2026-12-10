# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from support.fakes import FakeEmbedder

import amco.retrieval as retrieval
from amco.models import ModelError
from amco.ranking import RankingWeights
from amco.retrieval import RetrievalOptions, find_candidates
from amco.semantic import embed_missing
from amco.storage import add_memory, search_memories

pytestmark = pytest.mark.usefixtures("clean_env")

PARAPHRASE = "Which datastore holds our records?"  # shares no word with the database memory
LEXICAL = "sqlite storage database"


def _db(tmp_path: Path) -> Path:
    return tmp_path / "r.sqlite3"


def _seed(db: Path) -> dict[str, int]:
    return {
        "db": add_memory("The project database is SQLite", db_path=db),
        "garden": add_memory("The garden needs watering on Sundays", db_path=db),
        "ship": add_memory("Releases are tagged every two weeks", db_path=db),
    }


def _hybrid(db: Path, embedder=None, **kw) -> RetrievalOptions:
    kw.setdefault("min_vector_score", 0.5)
    return RetrievalOptions(mode="hybrid", db_path=db, embedder=embedder or FakeEmbedder(), **kw)


def _embedded(db: Path) -> dict[str, int]:
    ids = _seed(db)
    embed_missing(FakeEmbedder(), db_path=db)
    return ids


# --- Options ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kw",
    [
        {"mode": "semantic"}, {"fusion": "median"}, {"rrf_k": 0}, {"vector_weight": 1.5},
        {"min_vector_score": -0.1}, {"min_vector_score": 1.5}, {"pool": 0},
    ],
)
def test_invalid_options_are_rejected(kw):
    with pytest.raises(ValueError):
        RetrievalOptions(**kw)


def test_from_config_follows_the_environment_and_overrides_win(monkeypatch):
    monkeypatch.setenv("AMCO_RETRIEVAL_MODE", "hybrid")
    monkeypatch.setenv("AMCO_RETRIEVAL_FUSION", "weighted")
    monkeypatch.setenv("AMCO_RRF_K", "10")
    monkeypatch.setenv("AMCO_VECTOR_MIN_SCORE", "0.4")
    options = RetrievalOptions.from_config()
    assert (options.mode, options.fusion, options.rrf_k, options.min_vector_score) == (
        "hybrid", "weighted", 10, 0.4,
    )
    assert RetrievalOptions.from_config(mode="fts").mode == "fts"


# --- fts mode ----------------------------------------------------------------------------------


def test_fts_mode_matches_search_memories_and_never_touches_the_embedder(tmp_path: Path):
    db = _db(tmp_path)
    _seed(db)
    embedder = FakeEmbedder()
    result = find_candidates(
        LEXICAL, 8, False, RetrievalOptions(mode="fts", db_path=db, embedder=embedder)
    )
    expected = search_memories(LEXICAL, limit=8, db_path=db)
    assert [m["id"] for m in result.memories] == [m["id"] for m in expected]
    assert (result.mode, result.requested, result.notes, result.embed_ms) == ("fts", "fts", (), 0.0)
    assert embedder.calls == []


# --- hybrid mode ----------------------------------------------------------------------------------


def test_a_paraphrase_is_found_only_by_hybrid(tmp_path: Path):
    db = _db(tmp_path)
    ids = _embedded(db)
    assert find_candidates(PARAPHRASE, 8, False, RetrievalOptions(mode="fts", db_path=db)).memories == []

    embedder = FakeEmbedder()
    result = find_candidates(PARAPHRASE, 8, False, _hybrid(db, embedder))
    assert [m["id"] for m in result.memories] == [ids["db"]]
    assert (result.mode, result.requested) == ("hybrid", "hybrid")
    assert result.embed_ms >= 0.0 and result.notes == ()
    assert embedder.calls[-1] == ((PARAPHRASE,), True)  # embedded as a query


def test_a_memory_found_both_ways_appears_once_with_both_ranks(tmp_path: Path):
    db = _db(tmp_path)
    ids = _embedded(db)
    result = find_candidates(LEXICAL, 8, False, _hybrid(db))
    assert [m["id"] for m in result.memories].count(ids["db"]) == 1
    top = result.memories[0]
    assert top["id"] == ids["db"] and top["fts_rank"] == 1 and top["vector_rank"] == 1
    assert top["score"] > 0 and "score_parts" in top  # ranked once, normally


def test_the_similarity_floor_drops_weak_semantic_matches(tmp_path: Path):
    db = _db(tmp_path)
    _embedded(db)
    result = find_candidates(PARAPHRASE, 8, False, _hybrid(db, min_vector_score=1.0))
    assert result.memories == [] and result.mode == "hybrid"


def test_weighted_fusion_also_finds_the_paraphrase(tmp_path: Path):
    db = _db(tmp_path)
    ids = _embedded(db)
    result = find_candidates(PARAPHRASE, 8, False, _hybrid(db, fusion="weighted"))
    assert [m["id"] for m in result.memories] == [ids["db"]]


def test_the_limit_is_respected(tmp_path: Path):
    db = _db(tmp_path)
    _embedded(db)
    assert len(find_candidates(LEXICAL, 1, False, _hybrid(db, min_vector_score=0.0)).memories) == 1


def test_weights_in_the_options_reach_the_ranking(tmp_path: Path, monkeypatch):
    db = _db(tmp_path)
    _seed(db)
    seen = {}

    def spy(candidates, weights=None, now=None, history=False):
        seen["weights"], seen["history"] = weights, history
        return candidates

    monkeypatch.setattr(retrieval, "rank_memories", spy)
    weights = RankingWeights(relevance=0, confidence=1, freshness=0, usefulness=0)
    find_candidates(LEXICAL, 5, True, RetrievalOptions(mode="fts", db_path=db, weights=weights))
    assert seen == {"weights": weights, "history": True}


# --- Fallbacks (E6) ----------------------------------------------------------------------------------


def _assert_fell_back(result, db: Path, note_part: str) -> None:
    fts_ids = [m["id"] for m in search_memories(LEXICAL, limit=8, db_path=db)]
    assert result.mode == "fts" and result.requested == "hybrid"
    assert [m["id"] for m in result.memories] == fts_ids
    assert any(note_part in note for note in result.notes), result.notes


def test_a_down_embedder_falls_back_with_a_note(tmp_path: Path):
    db = _db(tmp_path)
    _embedded(db)
    down = FakeEmbedder(fail_with=ModelError("down"))
    _assert_fell_back(find_candidates(LEXICAL, 8, False, _hybrid(db, down)), db, "unavailable (down)")


def test_an_embedder_that_returns_nothing_falls_back(tmp_path: Path):
    class Empty:
        name = "fake-embed"

        def embed(self, texts, *, query=False):
            return []

    db = _db(tmp_path)
    _embedded(db)
    _assert_fell_back(find_candidates(LEXICAL, 8, False, _hybrid(db, Empty())), db, "unavailable")


def test_no_vectors_yet_falls_back_and_says_how_to_fix_it(tmp_path: Path):
    db = _db(tmp_path)
    _seed(db)
    result = find_candidates(LEXICAL, 8, False, _hybrid(db))
    _assert_fell_back(result, db, "no vectors for fake-embed")
    assert "reindex --vectors" in result.notes[0]


def test_a_dimension_mismatch_falls_back(tmp_path: Path):
    class ThreeDims:
        name = "fake-embed"

        def embed(self, texts, *, query=False):
            return [[1.0, 0.0, 0.0] for _ in texts]

    db = _db(tmp_path)
    _embedded(db)  # stored with 8 dims
    _assert_fell_back(find_candidates(LEXICAL, 8, False, _hybrid(db, ThreeDims())), db, "dimension mismatch")


def test_an_unknown_provider_falls_back(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AMCO_PROVIDER", "nope")
    db = _db(tmp_path)
    _seed(db)
    result = find_candidates(LEXICAL, 8, False, RetrievalOptions(mode="hybrid", db_path=db))
    _assert_fell_back(result, db, "Unknown embedding provider")


def test_partial_coverage_stays_hybrid_and_adds_a_note(tmp_path: Path):
    db = _db(tmp_path)
    _embedded(db)
    add_memory("A brand new note", db_path=db)  # no vector yet
    result = find_candidates(PARAPHRASE, 8, False, _hybrid(db))
    assert result.mode == "hybrid"
    assert any("3 of 4 memories have vectors" in n for n in result.notes)