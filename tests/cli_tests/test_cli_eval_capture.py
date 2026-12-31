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
    "sessions": [{"id": "s1", "turns": [
        {"role": "user", "text": "The weather is nice and warm today.", "label": "capture", "rule": "fact"},
    ]}],
}


@pytest.fixture(autouse=True)
def _wide(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _run(tmp_path: Path, *args: str):
    return runner.invoke(
        app, ["eval", "capture", *args], env={"AMCO_DB_PATH": str(tmp_path / "never.sqlite3")}
    )


def test_the_packaged_run_reports_and_never_opens_a_database(tmp_path: Path):
    result = _run(tmp_path, "--min-precision", "0.9", "--min-recall", "0.8")
    assert result.exit_code == 0
    assert "Precision" in result.output and "By rule class" in result.output
    assert not (tmp_path / "never.sqlite3").exists()


def test_a_failing_gate_sets_the_exit_code(tmp_path: Path):
    path = tmp_path / "tiny.json"
    path.write_text(json.dumps(TINY), encoding="utf-8")
    result = _run(tmp_path, "--fixtures", str(path), "--min-recall", "0.5", "--verbose")
    assert result.exit_code == 1 and "below the required" in result.output and "missed" in result.output


def test_bad_values_and_broken_files(tmp_path: Path):
    assert _run(tmp_path, "--min-recall", "2").exit_code == 2
    assert _run(tmp_path, "--cap", "0").exit_code == 2
    missing = _run(tmp_path, "--fixtures", str(tmp_path / "nope.json"))
    assert missing.exit_code == 1 and "Cannot read" in missing.output