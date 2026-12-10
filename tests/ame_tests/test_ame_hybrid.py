# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from support.fakes import FakeEmbedder

import amco.ame as ame
from amco.models import ModelError
from amco.retrieval import RetrievalOptions
from amco.semantic import embed_missing
from amco.storage import add_memory
from amco.working import WorkingMemory

pytestmark = pytest.mark.usefixtures("clean_env")

PARAPHRASE = "Which datastore holds our records?"


def _db(tmp_path: Path) -> tuple[Path, int]:
    db = tmp_path / "a.sqlite3"
    memory_id = add_memory("The project database is SQLite", db_path=db)
    add_memory("The garden needs watering on Sundays", db_path=db)
    embed_missing(FakeEmbedder(), db_path=db)
    return db, memory_id


def _hybrid(db: Path, embedder=None) -> RetrievalOptions:
    return RetrievalOptions(
        mode="hybrid", db_path=db, embedder=embedder or FakeEmbedder(), min_vector_score=0.5
    )


def test_prepare_in_hybrid_mode_retrieves_a_paraphrase_and_reports_it(tmp_path: Path):
    db, memory_id = _db(tmp_path)
    prepared = ame.prepare(PARAPHRASE, WorkingMemory(), options=_hybrid(db))
    assert [m["id"] for m in prepared.memories] == [memory_id]
    assert prepared.report.mode == "hybrid"
    assert "Retrieval: hybrid" in "\n".join(prepared.report.lines())


def test_a_fallback_is_reported_in_why_and_prepare_still_works(tmp_path: Path):
    db, _ = _db(tmp_path)
    down = FakeEmbedder(fail_with=ModelError("down"))
    prepared = ame.prepare("sqlite storage database", WorkingMemory(), options=_hybrid(db, down))
    assert prepared.report.mode == "fts" and prepared.memories  # full-text still answered
    text = "\n".join(prepared.report.lines())
    assert "Note: semantic search unavailable (down)" in text and "Retrieval: hybrid" not in text


def test_fts_options_print_no_retrieval_line_and_no_notes(tmp_path: Path):
    db, _ = _db(tmp_path)
    prepared = ame.prepare(
        "sqlite storage database", WorkingMemory(), options=RetrievalOptions(mode="fts", db_path=db)
    )
    text = "\n".join(prepared.report.lines())
    assert prepared.report.mode == "fts" and "Retrieval:" not in text and "Note:" not in text


def test_chitchat_never_embeds_even_in_hybrid_mode(tmp_path: Path):
    db, _ = _db(tmp_path)
    embedder = FakeEmbedder()
    ame.prepare("thanks!", WorkingMemory(), options=_hybrid(db, embedder))
    assert embedder.calls == []


def test_db_path_still_works_beside_options(tmp_path: Path):
    db, memory_id = _db(tmp_path)
    prepared = ame.prepare(
        "sqlite storage database", WorkingMemory(), db_path=db, options=RetrievalOptions(mode="fts")
    )
    assert [m["id"] for m in prepared.memories] == [memory_id]


def test_retrieve_still_returns_a_plain_list(tmp_path: Path):
    db, memory_id = _db(tmp_path)
    analysis = ame.analyze_task(PARAPHRASE, WorkingMemory())
    found = ame.retrieve(analysis, options=_hybrid(db))
    assert isinstance(found, list) and found[0]["id"] == memory_id
    assert ame.retrieve_full(analysis, options=_hybrid(db)).mode == "hybrid"