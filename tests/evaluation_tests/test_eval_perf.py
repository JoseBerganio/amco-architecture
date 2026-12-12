# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import io
from pathlib import Path

import pytest
from rich.console import Console
from typer.testing import CliRunner

import amco.cli.common as common
from amco.cli import app
from amco.evaluation import render_perf, run_perf

pytestmark = pytest.mark.usefixtures("clean_env")
runner = CliRunner()


def test_each_size_gets_a_row_with_timings():
    rows = run_perf([30, 60], dim=8, queries=2, pool=5)
    assert [r.size for r in rows] == [30, 60]
    for r in rows:
        assert r.dim == 8 and r.db_megabytes > 0 and r.build_seconds >= 0
        assert r.fts.count == r.scan.count == r.hybrid.count == 2
        assert r.scan.p50 is not None and r.hybrid.p95 is not None


def test_progress_messages_are_reported():
    seen = []
    run_perf([20], dim=4, queries=1, progress=seen.append)
    assert any("Building 20 memories" in m for m in seen) and any("Timing 1 queries" in m for m in seen)


@pytest.mark.parametrize(
    "kwargs",
    [{"sizes": []}, {"sizes": [0]}, {"sizes": [100_001]}, {"sizes": [10], "dim": 1},
     {"sizes": [10], "queries": 0}, {"sizes": [10], "pool": 0}],
)
def test_bad_arguments_are_rejected(kwargs):
    with pytest.raises(ValueError):
        run_perf(**kwargs)


def test_the_configured_database_is_never_created(tmp_path: Path, monkeypatch):
    configured = tmp_path / "configured.sqlite3"
    monkeypatch.setenv("AMCO_DB_PATH", str(configured))
    run_perf([20], dim=4, queries=1)
    assert not configured.exists()


def test_the_table_renders_every_size():
    console = Console(file=io.StringIO(), width=200, force_terminal=False, color_system=None)
    console.print(render_perf(run_perf([25], dim=4, queries=1)))
    out = console.file.getvalue()
    assert "Memories" in out and "Hybrid p95" in out and "25" in out


# --- CLI ---------------------------------------------------------------------------------------


@pytest.fixture
def _wide(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def test_the_command_runs_without_ollama(_wide, tmp_path: Path):
    env = {"AMCO_DB_PATH": str(tmp_path / "never.sqlite3")}
    result = runner.invoke(
        app, ["eval", "perf", "--sizes", "30,60", "--dim", "8", "--queries", "2", "--pool", "5"], env=env
    )
    assert result.exit_code == 0
    assert "Building 30 memories" in result.output and "Scan p95" in result.output
    assert not (tmp_path / "never.sqlite3").exists()


@pytest.mark.parametrize("sizes", ["abc", "0", "200000", ""])
def test_bad_sizes_are_a_parameter_error(_wide, sizes):
    result = runner.invoke(app, ["eval", "perf", "--sizes", sizes])
    assert result.exit_code == 2