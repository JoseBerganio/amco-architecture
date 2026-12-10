# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import json
from pathlib import Path

import pytest
from support.fakes import FakeEmbedder
from typer.testing import CliRunner

import amco.cli.common as common
from amco.cli import app
from amco.evaluation import load_run_file
from amco.models import ModelError
import re

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

pytestmark = pytest.mark.usefixtures("clean_env")
runner = CliRunner()

TINY = {
    "name": "tiny",
    "memories": [
        {"key": "db", "content": "The project database is SQLite"},
        {"key": "garden", "content": "The garden needs watering on Sundays"},
    ],
    "queries": [
        {"id": "q-para", "query": "Which datastore holds our records?", "expect": ["db"],
         "tags": ["paraphrase"], "split": "train"},
    ],
}


@pytest.fixture(autouse=True)
def _wide_console(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _plain(text: str) -> str:
    no_ansi = _ANSI_RE.sub("", text).replace("│", " ")
    return " ".join(no_ansi.split())

def _run(tmp_path: Path, *args: str):
    fixtures = tmp_path / "tiny.json"
    fixtures.write_text(json.dumps(TINY), encoding="utf-8")
    env = {
        "AMCO_EVAL_DIR": str(tmp_path / "runs"),
        "AMCO_DB_PATH": str(tmp_path / "never.sqlite3"),
        "COLUMNS": "200",
        "NO_COLOR": "1",
        "TERM": "dumb",
    }
    return runner.invoke(app, ["eval", "run", "--fixtures", str(fixtures), *args], env=env)


def test_a_hybrid_run_reports_its_mode_finds_the_paraphrase_and_records_its_settings(tmp_path, monkeypatch):
    monkeypatch.setattr("amco.cli.evaluation.get_embedder", lambda: FakeEmbedder())
    result = _run(tmp_path, "--mode", "hybrid", "--min-vector-score", "0.5", "--save", "h")
    assert result.exit_code == 0
    assert "mode=hybrid" in result.output and "1/1 (100.0%)" in result.output
    saved = load_run_file(tmp_path / "runs" / "h.json")
    assert (saved.meta.mode, saved.meta.embed_model) == ("hybrid", "fake-embed")
    assert (saved.meta.fusion, saved.meta.min_vector_score) == ("rrf", 0.5)
    assert not (tmp_path / "never.sqlite3").exists()


def test_the_default_run_is_fts_and_misses_the_paraphrase(tmp_path):
    result = _run(tmp_path)
    assert result.exit_code == 0 and "mode=fts" in result.output and "0/1 (0.0%)" in result.output


def test_a_failing_embedder_gives_one_clear_line(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "amco.cli.evaluation.get_embedder", lambda: FakeEmbedder(fail_with=ModelError("down"))
    )
    result = _run(tmp_path, "--mode", "hybrid")
    assert result.exit_code == 1
    assert "Could not embed the benchmark memories" in result.output and "down" in result.output
    assert "Traceback" not in result.output


def test_hybrid_only_flags_are_refused_in_fts_mode(tmp_path):
    for flag, value in (("--embed-model", "x"), ("--min-vector-score", "0.4"), ("--fusion", "rrf")):
        result = _run(tmp_path, flag, value)
        assert result.exit_code == 2 and "only applies with --mode hybrid" in _plain(result.output)

def test_an_unknown_mode_is_refused(tmp_path):
    result = _run(tmp_path, "--mode", "semantic")
    assert result.exit_code == 2 and "Unknown mode" in result.output


def test_an_unknown_fusion_is_a_clear_error(tmp_path, monkeypatch):
    monkeypatch.setattr("amco.cli.evaluation.get_embedder", lambda: FakeEmbedder())
    result = _run(tmp_path, "--mode", "hybrid", "--fusion", "median")
    assert result.exit_code == 1 and "Unknown fusion" in result.output