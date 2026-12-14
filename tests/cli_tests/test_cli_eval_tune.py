# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

import amco.cli.common as common
from amco.cli import app

pytestmark = pytest.mark.usefixtures("clean_env")
runner = CliRunner()

TINY = {
    "name": "tiny",
    "memories": [
        {"key": "db", "content": "The project database is SQLite"},
        {"key": "lang", "content": "The backend is written in Python"},
    ],
    "queries": [
        {"id": "q-train", "query": "What database does the project use?", "expect": ["db"],
         "tags": ["exact"], "split": "train"},
        {"id": "q-dev", "query": "Which language is the backend written in?", "expect": ["lang"],
         "tags": ["exact"], "split": "dev"},
    ],
}


@pytest.fixture(autouse=True)
def _wide(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def test_tune_prints_the_table_and_never_touches_the_database(tmp_path: Path):
    fixtures = tmp_path / "tiny.json"
    fixtures.write_text(json.dumps(TINY), encoding="utf-8")
    env = {"AMCO_DB_PATH": str(tmp_path / "never.sqlite3")}
    result = runner.invoke(app, ["eval", "tune", "--fixtures", str(fixtures), "--top", "3"], env=env)
    assert result.exit_code == 0
    assert "Current defaults" in result.output and "Train hits" in result.output
    assert "Nothing is applied automatically" in result.output
    assert not (tmp_path / "never.sqlite3").exists()


def test_an_unknown_mode_is_refused(tmp_path: Path):
    result = runner.invoke(app, ["eval", "tune", "--mode", "semantic"])
    assert result.exit_code == 2