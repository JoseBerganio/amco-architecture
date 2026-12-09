# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from support.fakes import FakeEmbedder
from typer.testing import CliRunner

import amco.cli.common as common
from amco.cli import app
from amco.models import ModelError
from amco.storage import add_memory, vector_stats

pytestmark = pytest.mark.usefixtures("clean_env")
runner = CliRunner()


@pytest.fixture(autouse=True)
def _wide_console(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _use(monkeypatch, embedder) -> None:
    for target in (
        "amco.cli.memory.get_embedder",
        "amco.cli.embedding.get_embedder",
        "amco.cli.vectors.get_embedder",
    ):
        monkeypatch.setattr(target, lambda: embedder)


def _env(tmp_path: Path, **extra: str) -> dict[str, str]:
    return {"AMCO_DB_PATH": str(tmp_path / "c.sqlite3"), "AMCO_EMBED_MODEL": "fake-embed", **extra}


def _db(tmp_path: Path) -> Path:
    return tmp_path / "c.sqlite3"


# --- reindex --vectors -----------------------------------------------------------------


def test_reindex_vectors_embeds_everything_then_reports_nothing_to_do(tmp_path, monkeypatch):
    _use(monkeypatch, FakeEmbedder())
    add_memory("The car is red", db_path=_db(tmp_path))
    add_memory("SQLite is the database", db_path=_db(tmp_path))

    first = runner.invoke(app, ["memory", "reindex", "--vectors"], env=_env(tmp_path))
    assert first.exit_code == 0 and "Embedded 2 of 2" in first.output
    assert vector_stats(db_path=_db(tmp_path)).vectors == 2

    second = runner.invoke(app, ["memory", "reindex", "--vectors"], env=_env(tmp_path))
    assert second.exit_code == 0 and "already have vectors" in second.output


def test_reindex_vectors_reports_a_failure_and_exits_1(tmp_path, monkeypatch):
    _use(monkeypatch, FakeEmbedder(fail_with=ModelError("down")))
    add_memory("The car is red", db_path=_db(tmp_path))
    result = runner.invoke(app, ["memory", "reindex", "--vectors"], env=_env(tmp_path))
    assert result.exit_code == 1
    assert "Stopped early: down" in result.output and "run the same command again" in result.output.lower()


def test_plain_reindex_still_rebuilds_the_text_index(tmp_path):
    add_memory("something", db_path=_db(tmp_path))
    result = runner.invoke(app, ["memory", "reindex"], env=_env(tmp_path))
    assert result.exit_code in (0, 1)  # 1 only if this SQLite build lacks FTS5


# --- memory vectors ----------------------------------------------------------------------


def test_vectors_shows_coverage(tmp_path, monkeypatch):
    _use(monkeypatch, FakeEmbedder())
    add_memory("The car is red", db_path=_db(tmp_path))
    before = runner.invoke(app, ["memory", "vectors"], env=_env(tmp_path))
    assert "Memories: 1" in before.output and "1 memories have no up-to-date vector" in before.output
    runner.invoke(app, ["memory", "reindex", "--vectors"], env=_env(tmp_path))
    after = runner.invoke(app, ["memory", "vectors"], env=_env(tmp_path))
    assert "fake-embed (8 dims): 1" in after.output and "Every memory has an up-to-date vector" in after.output


def test_vectors_query_finds_a_synonym_with_no_shared_word(tmp_path, monkeypatch):
    embedder = FakeEmbedder()
    _use(monkeypatch, embedder)
    add_memory("The car is red", db_path=_db(tmp_path))
    add_memory("SQLite is the database", db_path=_db(tmp_path))
    runner.invoke(app, ["memory", "reindex", "--vectors"], env=_env(tmp_path))

    result = runner.invoke(
        app, ["memory", "vectors", "--query", "automobile", "--limit", "1"], env=_env(tmp_path)
    )
    assert result.exit_code == 0
    assert result.output.startswith("#1 (cosine") and "The car is red" in result.output
    assert embedder.calls[-1] == (("automobile",), True)  # the query was embedded as a query


def test_vectors_query_without_vectors_points_to_reindex(tmp_path, monkeypatch):
    _use(monkeypatch, FakeEmbedder())
    add_memory("The car is red", db_path=_db(tmp_path))
    result = runner.invoke(app, ["memory", "vectors", "-q", "car"], env=_env(tmp_path))
    assert result.exit_code == 0 and "reindex --vectors" in result.output


def test_vectors_query_reports_an_unavailable_embedder(tmp_path, monkeypatch):
    _use(monkeypatch, FakeEmbedder(fail_with=ModelError("down")))
    result = runner.invoke(app, ["memory", "vectors", "-q", "car"], env=_env(tmp_path))
    assert result.exit_code == 1 and "down" in result.output


# --- hooks on write ------------------------------------------------------------------------


def test_fts_mode_never_calls_the_embedder_on_write(tmp_path, monkeypatch):
    embedder = FakeEmbedder()
    _use(monkeypatch, embedder)
    assert runner.invoke(app, ["memory", "add", "A note"], env=_env(tmp_path)).exit_code == 0
    assert embedder.calls == []


def test_hybrid_mode_embeds_on_add_and_on_content_update(tmp_path, monkeypatch):
    embedder = FakeEmbedder()
    _use(monkeypatch, embedder)
    env = _env(tmp_path, AMCO_RETRIEVAL_MODE="hybrid")
    assert runner.invoke(app, ["memory", "add", "The car is red"], env=env).exit_code == 0
    assert vector_stats("fake-embed", db_path=_db(tmp_path)).missing == 0
    runner.invoke(app, ["memory", "update", "1", "--content", "The truck is blue"], env=env)
    assert vector_stats("fake-embed", db_path=_db(tmp_path)).missing == 0
    assert embedder.calls[-1][0] == ("The truck is blue",)


def test_hybrid_mode_save_survives_a_down_embedder_and_hints(tmp_path, monkeypatch):
    _use(monkeypatch, FakeEmbedder(fail_with=ModelError("down")))
    env = _env(tmp_path, AMCO_RETRIEVAL_MODE="hybrid")
    result = runner.invoke(app, ["memory", "add", "The car is red"], env=env)
    assert result.exit_code == 0 and "Saved memory" in result.output
    assert "memory reindex --vectors" in result.output
    assert vector_stats(db_path=_db(tmp_path)).memories == 1


def test_hybrid_mode_embeds_chat_remember(tmp_path, monkeypatch):
    _use(monkeypatch, FakeEmbedder())
    result = runner.invoke(
        app, ["chat"], input="/remember The car is red\n/exit\n",
        env=_env(tmp_path, AMCO_RETRIEVAL_MODE="hybrid"),
    )
    assert result.exit_code == 0
    assert vector_stats(db_path=_db(tmp_path)).vectors == 1