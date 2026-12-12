# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

import amco.cli.common as common
from amco.cli import app

pytestmark = pytest.mark.usefixtures("clean_env")
runner = CliRunner()

NOTE = "semantic search unavailable (down); used full-text search only"


@pytest.fixture(autouse=True)
def _wide(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _chat(tmp_path: Path, monkeypatch, answer, lines: list[str]):
    monkeypatch.setattr("amco.cli.answer", answer)
    return runner.invoke(
        app, ["chat"], input="\n".join(lines) + "\n/exit\n",
        env={"AMCO_DB_PATH": str(tmp_path / "c.sqlite3")},
    )


def test_a_retrieval_note_is_shown_once_per_session(tmp_path, monkeypatch):
    def answer(query, working=None):
        working.last_report = SimpleNamespace(notes=[NOTE])
        return "ok", []

    result = _chat(tmp_path, monkeypatch, answer, ["first", "second", "third"])
    assert result.exit_code == 0
    assert result.output.count("Note: semantic search unavailable") == 1


def test_a_new_note_is_shown_even_after_an_old_one(tmp_path, monkeypatch):
    notes = iter([[NOTE], [NOTE, "3 of 4 memories have vectors; run: amco memory reindex --vectors"]])

    def answer(query, working=None):
        working.last_report = SimpleNamespace(notes=next(notes))
        return "ok", []

    result = _chat(tmp_path, monkeypatch, answer, ["first", "second"])
    assert result.output.count("Note: ") == 2


def test_no_notes_means_no_extra_output(tmp_path, monkeypatch):
    def answer(query, working=None):
        working.last_report = SimpleNamespace(notes=[])
        return "ok", []

    assert "Note:" not in _chat(tmp_path, monkeypatch, answer, ["first"]).output