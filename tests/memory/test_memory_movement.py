# SPDX-License-Identifier: GPL-2.0-or-later
#
# AMCO — Adaptive Memory Controller
# Copyright (C) 2026  Jose Berganio
#
# This program is free software; you can redistribute it and/or
# modify it under the terms of the GNU General Public License
# as published by the Free Software Foundation; either version 2
# of the License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, see
# <https://www.gnu.org/licenses/>.

"""One test per arrow of the movement table in amco.lifecycle (SPRINT.md K3)."""

import os
import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

import amco.ame as ame
import amco.cli.common as common
from amco.cli import app
from amco.lifecycle import apply_finding, review
from amco.storage import add_memory, get_memory, list_memories
from amco.summaries import Draft
from amco.working import WorkingMemory

runner = CliRunner()


@pytest.fixture(autouse=True)
def _isolated(monkeypatch):
    for name in list(os.environ):
        if name.startswith("AMCO_"):
            monkeypatch.delenv(name)
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _fake_answer(query, working=None):
    working.add("user", query)
    working.add("assistant", "ok")
    return "ok", []


def _chat(tmp_path: Path, monkeypatch, lines: list[str]) -> Path:
    db = tmp_path / "m.sqlite3"
    monkeypatch.setattr("amco.cli.answer", _fake_answer)
    monkeypatch.setattr("amco.cli.summarize", lambda working: Draft("We chose SQLite.", 2, 2))
    result = runner.invoke(
        app, ["chat"], input="\n".join(lines) + "\n/exit\n", env={"AMCO_DB_PATH": str(db)}
    )
    assert result.exit_code == 0
    return db


def _backdate(db: Path, memory_id: int, **columns) -> None:
    conn = sqlite3.connect(db)
    assignments = ", ".join(f"{name} = ?" for name in columns)
    conn.execute(f"UPDATE memories SET {assignments} WHERE id = ?", (*columns.values(), memory_id))
    conn.commit()
    conn.close()


def test_wm_to_pm_remember(tmp_path: Path, monkeypatch):
    db = _chat(tmp_path, monkeypatch, ["/remember We branch per sprint"])
    (item,) = list_memories(db_path=db)
    assert (item["kind"], item["memory_type"]) == ("fact", "persistent")


def test_wm_to_ltm_summary_command(tmp_path: Path, monkeypatch):
    db = _chat(tmp_path, monkeypatch, ["/summary We chose SQLite today"])
    (item,) = list_memories(db_path=db)
    assert (item["kind"], item["memory_type"], item["source"]) == ("summary", "long_term", "chat")


def test_wm_to_ltm_summarize_command(tmp_path: Path, monkeypatch):
    db = _chat(tmp_path, monkeypatch, ["we talked about storage", "/summarize", "y"])
    (item,) = list_memories(db_path=db)
    assert (item["kind"], item["memory_type"], item["source"]) == ("summary", "long_term", "summary")


def test_pm_to_ltm_review_archives_an_idle_fact(tmp_path: Path):
    db = tmp_path / "t.sqlite3"
    memory_id = add_memory("an old habit", db_path=db)
    _backdate(db, memory_id, created_at="2020-01-01 00:00:00", updated_at="2020-01-01 00:00:00")
    (finding,) = review(db_path=db)
    assert (finding.memory_id, finding.action) == (memory_id, "archive")
    assert apply_finding(finding, db_path=db) is True
    assert get_memory(memory_id, db_path=db)["memory_type"] == "long_term"


def test_ltm_to_pm_review_promotes_a_well_used_fact(tmp_path: Path):
    db = tmp_path / "t.sqlite3"
    memory_id = add_memory("often used note", memory_type="long_term", db_path=db)
    _backdate(db, memory_id, use_count=6)
    (finding,) = review(db_path=db)
    assert (finding.memory_id, finding.action) == (memory_id, "promote")
    assert apply_finding(finding, db_path=db) is True
    assert get_memory(memory_id, db_path=db)["memory_type"] == "persistent"


def test_ltm_to_wm_retrieval_brings_a_summary_into_the_prompt(tmp_path: Path, monkeypatch):
    db = tmp_path / "t.sqlite3"
    monkeypatch.setenv("AMCO_DB_PATH", str(db))
    memory_id = add_memory(
        "We settled on session cookies instead of JWT.", kind="summary", category="session",
        period_start="2026-11-19", period_end="2026-11-19", db_path=db,
    )
    working = WorkingMemory()
    prepared = ame.prepare("What did we decide last time about JWT?", working)
    assert [m["id"] for m in prepared.memories] == [memory_id]
    assert working.last_report.selected == [memory_id]
    assert "summary 2026-11-19" in prepared.messages[0]["content"]