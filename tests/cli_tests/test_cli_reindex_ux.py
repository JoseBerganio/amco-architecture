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
def _wide(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _env(tmp_path: Path, **extra: str) -> dict[str, str]:
    return {"AMCO_DB_PATH": str(tmp_path / "u.sqlite3"), "AMCO_EMBED_MODEL": "fake-embed", **extra}


def _fill(tmp_path: Path, count: int) -> None:
    for i in range(count):
        add_memory(f"note number {i}", db_path=tmp_path / "u.sqlite3")


def test_reindex_announces_the_work_and_reports_progress_with_a_rate(tmp_path, monkeypatch):
    monkeypatch.setattr("amco.cli.memory.get_embedder", lambda: FakeEmbedder())
    _fill(tmp_path, 3)
    result = runner.invoke(
        app, ["memory", "reindex", "--vectors"], env=_env(tmp_path, AMCO_EMBED_BATCH="2")
    )
    assert result.exit_code == 0
    assert "Embedding 3 memories with fake-embed in batches of 2 (AMCO_EMBED_BATCH)" in result.output
    assert "embedded 2 of 3" in result.output and "embedded 3 of 3" in result.output
    assert "/s, about" in result.output and "Embedded 3 of 3" in result.output


def test_a_failed_run_says_how_to_continue_and_keeps_finished_batches(tmp_path, monkeypatch):
    flaky = FakeEmbedder(fail_with=ModelError("down"), fail_after=1)
    monkeypatch.setattr("amco.cli.memory.get_embedder", lambda: flaky)
    _fill(tmp_path, 3)
    result = runner.invoke(
        app, ["memory", "reindex", "--vectors"], env=_env(tmp_path, AMCO_EMBED_BATCH="2")
    )
    assert result.exit_code == 1
    assert "Stopped early: down" in result.output
    assert "1 memories still need vectors" in result.output and "finished batches are kept" in result.output
    assert vector_stats("fake-embed", db_path=tmp_path / "u.sqlite3").vectors == 2


def test_nothing_to_do_prints_no_progress(tmp_path, monkeypatch):
    embedder = FakeEmbedder()
    monkeypatch.setattr("amco.cli.memory.get_embedder", lambda: embedder)
    result = runner.invoke(app, ["memory", "reindex", "--vectors"], env=_env(tmp_path))
    assert result.exit_code == 0 and "already have vectors" in result.output
    assert embedder.calls == []