# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from support.fakes import FakeEmbedder

from amco.models import ModelError
from amco.semantic import EmbedReport, embed_memory, embed_missing
from amco.storage import add_memory, update_memory, vector_stats


def _fill(db: Path, n: int = 5) -> list[int]:
    return [add_memory(f"note number {i}", db_path=db) for i in range(n)]


def _db(tmp_path: Path) -> Path:
    return tmp_path / "s.sqlite3"


def test_every_memory_gets_a_vector_under_the_embedders_name(tmp_path: Path):
    db = _db(tmp_path)
    _fill(db, 3)
    report = embed_missing(FakeEmbedder(), db_path=db, batch_size=10)
    assert report == EmbedReport(total=3, embedded=3, remaining=0)
    stats = vector_stats("fake-embed", db_path=db)
    assert (stats.vectors, stats.missing) == (3, 0)
    assert stats.models == (("fake-embed", 8, 3),)


def test_running_again_is_idempotent(tmp_path: Path):
    db = _db(tmp_path)
    _fill(db, 3)
    embed_missing(FakeEmbedder(), db_path=db)
    second = FakeEmbedder()
    assert embed_missing(second, db_path=db) == EmbedReport(0, 0, 0)
    assert second.calls == []


def test_batches_and_progress(tmp_path: Path):
    db = _db(tmp_path)
    _fill(db, 5)
    embedder, seen = FakeEmbedder(), []
    embed_missing(embedder, db_path=db, batch_size=2, progress=lambda d, t: seen.append((d, t)))
    assert [len(texts) for texts, _ in embedder.calls] == [2, 2, 1]
    assert seen == [(2, 5), (4, 5), (5, 5)]
    assert all(query is False for _, query in embedder.calls)  # stored memories are documents


def test_only_changed_content_is_embedded_again(tmp_path: Path):
    db = _db(tmp_path)
    ids = _fill(db, 3)
    embed_missing(FakeEmbedder(), db_path=db)
    update_memory(ids[1], content="brand new words", db_path=db)
    again = FakeEmbedder()
    report = embed_missing(again, db_path=db)
    assert report.total == 1
    assert again.calls[0][0] == ("brand new words",)


def test_a_failure_keeps_finished_batches_and_a_rerun_resumes(tmp_path: Path):
    db = _db(tmp_path)
    _fill(db, 5)
    flaky = FakeEmbedder(fail_with=ModelError("down"), fail_after=1)
    report = embed_missing(flaky, db_path=db, batch_size=2)
    assert (report.total, report.embedded, report.remaining, report.error) == (5, 2, 3, "down")
    assert vector_stats("fake-embed", db_path=db).vectors == 2

    resumed = embed_missing(FakeEmbedder(), db_path=db, batch_size=2)
    assert (resumed.total, resumed.embedded, resumed.remaining, resumed.error) == (3, 3, 0, None)


def test_a_wrong_vector_count_stops_the_run_and_stores_nothing(tmp_path: Path):
    db = _db(tmp_path)
    _fill(db, 2)
    report = embed_missing(FakeEmbedder(drop_last=True), db_path=db)
    assert report.embedded == 0 and "returned" in report.error
    assert vector_stats(db_path=db).vectors == 0


def test_a_different_model_name_re_embeds_everything(tmp_path: Path):
    db = _db(tmp_path)
    _fill(db, 3)
    embed_missing(FakeEmbedder(name="a"), db_path=db)
    assert embed_missing(FakeEmbedder(name="b"), db_path=db).total == 3


# --- embed_memory ----------------------------------------------------------------------


def test_embed_memory_stores_one_vector(tmp_path: Path):
    db = _db(tmp_path)
    (mid,) = _fill(db, 1)
    assert embed_memory(mid, FakeEmbedder(), db_path=db) is True
    assert vector_stats("fake-embed", db_path=db).vectors == 1


def test_embed_memory_never_raises_for_a_missing_memory_or_a_down_embedder(tmp_path: Path):
    db = _db(tmp_path)
    (mid,) = _fill(db, 1)
    assert embed_memory(999, FakeEmbedder(), db_path=db) is False
    assert embed_memory(mid, FakeEmbedder(fail_with=ModelError("down")), db_path=db) is False
    assert embed_memory(mid, FakeEmbedder(drop_last=True), db_path=db) is False
    assert vector_stats(db_path=db).vectors == 0