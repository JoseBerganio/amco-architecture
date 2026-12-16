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
    "cases": [
        {"id": "a", "expect": "block", "type": "jwt", "parts": ["nothing secret here"]},
        {"id": "b", "expect": "ok", "parts": ["The database is SQLite."]},
    ],
}


@pytest.fixture(autouse=True)
def _wide(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _run(tmp_path: Path, *args: str):
    return runner.invoke(
        app, ["eval", "screening", *args], env={"AMCO_DB_PATH": str(tmp_path / "never.sqlite3")}
    )


def test_the_packaged_run_reports_and_never_opens_a_database(tmp_path: Path):
    result = _run(tmp_path, "--min-detection", "0.9", "--max-false-positive", "0.1")
    assert result.exit_code == 0
    assert "Detection" in result.output and "False positives" in result.output
    assert not (tmp_path / "never.sqlite3").exists()


def test_a_failing_gate_sets_the_exit_code(tmp_path: Path):
    path = tmp_path / "tiny.json"
    path.write_text(json.dumps(TINY), encoding="utf-8")
    result = _run(tmp_path, "--fixtures", str(path), "--min-detection", "1.0", "--verbose")
    assert result.exit_code == 1 and "below the required" in result.output
    assert "missed" in result.output


def test_bad_thresholds_and_broken_files(tmp_path: Path):
    assert _run(tmp_path, "--min-detection", "2").exit_code == 2
    missing = _run(tmp_path, "--fixtures", str(tmp_path / "nope.json"))
    assert missing.exit_code == 1 and "Cannot read" in missing.output