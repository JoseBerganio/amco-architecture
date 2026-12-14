# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import json
from pathlib import Path

import re

import pytest
from typer.testing import CliRunner

import amco.cli.common as common
from amco.cli import app
from amco.evaluation import load_run_file

pytestmark = pytest.mark.usefixtures("clean_env")
runner = CliRunner()

TINY = {
    "name": "tiny",
    "memories": [{"key": "db", "content": "The project database is SQLite"}],
    "queries": [{"id": "q", "query": "What database does the project use?", "expect": ["db"],
                 "tags": ["exact"], "split": "train"}],
}

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

def _plain(text: str) -> str:
    cleaned = _ANSI_RE.sub("", text).replace("\u2502", " ")
    return " ".join(cleaned.split())

@pytest.fixture(autouse=True)
def _wide(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _run(tmp_path: Path, *args: str):
    fixtures = tmp_path / "tiny.json"
    fixtures.write_text(json.dumps(TINY), encoding="utf-8")
    env = {"AMCO_EVAL_DIR": str(tmp_path / "runs"), "AMCO_DB_PATH": str(tmp_path / "never.sqlite3"), "NO_COLOR": "1", "COLUMNS": "200",}
    return runner.invoke(app, ["eval", "run", "--fixtures", str(fixtures), *args], env=env)


def test_an_fts_cutoff_is_allowed_and_recorded(tmp_path):
    result = _run(tmp_path, "--fts-min-ratio", "0.5", "--save", "c")
    assert result.exit_code == 0
    assert load_run_file(tmp_path / "runs" / "c.json").meta.fts_min_ratio == 0.5


def test_the_default_run_records_no_cutoff(tmp_path):
    _run(tmp_path, "--save", "d")
    assert load_run_file(tmp_path / "runs" / "d.json").meta.fts_min_ratio is None


def test_a_vector_margin_needs_hybrid_mode(tmp_path):
    result = _run(tmp_path, "--vector-margin", "0.1")
    assert result.exit_code == 2 and "only applies with --mode hybrid" in _plain(result.output)