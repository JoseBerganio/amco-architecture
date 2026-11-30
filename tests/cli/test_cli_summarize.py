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

import os
from pathlib import Path

import pytest
from typer.testing import CliRunner

import amco.cli.common as common
from amco.cli import app
from amco.cli.chat import _handle_chat_command
from amco.storage import add_memory, list_memories
from amco.summaries import DRAFT_CONFIDENCE, Draft
from amco.working import WorkingMemory

runner = CliRunner()
DRAFT_TEXT = "We chose SQLite for storage and agreed to keep summaries in long-term memory."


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


def _fake_answer_with_dropped_turns(query, working=None):
    working.dropped_turns = 3
    return _fake_answer(query, working)


def _draft(used: int = 2, total: int = 2) -> Draft:
    return Draft(DRAFT_TEXT, used, total)


def _db(tmp_path: Path) -> Path:
    return tmp_path / "s.sqlite3"


def _session(tmp_path, monkeypatch, lines, summarizer, *, answer=_fake_answer, exit_line=True, **env):
    monkeypatch.setattr("amco.cli.answer", answer)
    monkeypatch.setattr("amco.cli.summarize", summarizer)
    text = "\n".join(lines) + "\n" + ("/exit\n" if exit_line else "")
    result = runner.invoke(
        app, ["chat"], input=text, env={"AMCO_DB_PATH": str(_db(tmp_path)), **env}
    )
    assert result.exit_code == 0
    return result


# --- Approving, editing, declining -------------------------------------------------------


def test_an_approved_draft_is_saved_as_a_model_drafted_long_term_summary(tmp_path, monkeypatch):
    seen = []

    def summarizer(working):
        seen.append(len(working.turns))
        return _draft()

    result = _session(tmp_path, monkeypatch, ["we talked about storage", "/summarize", "y"], summarizer)

    (item,) = list_memories(db_path=_db(tmp_path))
    assert (item["kind"], item["memory_type"], item["source"]) == ("summary", "long_term", "summary")
    assert item["confidence"] == pytest.approx(DRAFT_CONFIDENCE)
    assert item["category"] == "session" and item["source_session"]
    assert item["period_start"] <= item["period_end"]
    assert item["content"] == DRAFT_TEXT
    assert seen == [2]
    assert "Draft summary" in result.output and "confidence is 0.80" in result.output


def test_declining_saves_nothing(tmp_path, monkeypatch):
    result = _session(tmp_path, monkeypatch, ["hello there", "/summarize", "n"], lambda w: _draft())
    assert list_memories(db_path=_db(tmp_path)) == []
    assert "Discarded" in result.output


def test_an_unrecognized_answer_counts_as_no(tmp_path, monkeypatch):
    _session(tmp_path, monkeypatch, ["hello there", "/summarize", "maybe"], lambda w: _draft())
    assert list_memories(db_path=_db(tmp_path)) == []


def test_editing_saves_the_users_own_words_at_full_confidence(tmp_path, monkeypatch):
    _session(
        tmp_path, monkeypatch,
        ["hello there", "/summarize", "e", "My own wording of the session"],
        lambda w: _draft(),
    )
    (item,) = list_memories(db_path=_db(tmp_path))
    assert (item["source"], item["confidence"]) == ("chat", 1.0)
    assert item["content"] == "My own wording of the session"
    assert item["kind"] == "summary" and item["memory_type"] == "long_term"


def test_a_blank_edit_is_cancelled(tmp_path, monkeypatch):
    result = _session(tmp_path, monkeypatch, ["hello there", "/summarize", "e", ""], lambda w: _draft())
    assert "Cancelled" in result.output
    assert list_memories(db_path=_db(tmp_path)) == []


def test_an_oversize_edit_is_refused(tmp_path, monkeypatch):
    result = _session(
        tmp_path, monkeypatch, ["hello there", "/summarize", "e", "word " * 80],
        lambda w: _draft(), AMCO_MEMORY_TOKENS="100",
    )
    assert "too long" in result.output
    assert list_memories(db_path=_db(tmp_path)) == []


def test_end_of_input_at_the_prompt_counts_as_no_and_chat_still_ends_cleanly(tmp_path, monkeypatch):
    _session(tmp_path, monkeypatch, ["hello there", "/summarize"], lambda w: _draft(), exit_line=False)
    assert list_memories(db_path=_db(tmp_path)) == []


def test_an_identical_summary_is_not_saved_twice(tmp_path, monkeypatch):
    add_memory(DRAFT_TEXT, kind="summary", db_path=_db(tmp_path))
    result = _session(tmp_path, monkeypatch, ["hello there", "/summarize", "y"], lambda w: _draft())
    assert "Already remembered" in result.output
    assert len(list_memories(db_path=_db(tmp_path))) == 1


# --- What the user is told ------------------------------------------------------------------


def test_nothing_to_summarize_does_not_call_the_model(tmp_path, monkeypatch):
    def must_not_run(working):
        raise AssertionError("the model must not be called without a conversation")

    result = _session(tmp_path, monkeypatch, ["/summarize"], must_not_run)
    assert "Nothing to summarize" in result.output


def test_dropped_and_cut_off_turns_are_reported(tmp_path, monkeypatch):
    result = _session(
        tmp_path, monkeypatch, ["hello there", "/summarize", "n"],
        lambda w: _draft(used=2, total=4), answer=_fake_answer_with_dropped_turns,
    )
    assert "3 older turn(s) were dropped" in result.output
    assert "Only the last 2 of 4 turns" in result.output


def test_the_command_is_listed_in_help(tmp_path, monkeypatch):
    result = _session(tmp_path, monkeypatch, ["/help"], lambda w: _draft())
    assert "/summarize" in result.output


def test_without_a_summarizer_the_command_says_so(capsys):
    _handle_chat_command("/summarize", WorkingMemory(), None)
    assert "not available" in capsys.readouterr().out


# --- Failures never crash the chat or save anything --------------------------------------


@pytest.mark.parametrize(
    "error, expected",
    [
        (RuntimeError("Ollama is down"), "Ollama is down"),
        (ValueError("The model's draft was rejected: too long"), "draft was rejected"),
        (KeyboardInterrupt(), "Cancelled"),
    ],
    ids=["model error", "unusable draft", "ctrl-c"],
)
def test_a_failed_draft_saves_nothing_and_the_chat_continues(tmp_path, monkeypatch, error, expected):
    def failing(working):
        raise error

    result = _session(tmp_path, monkeypatch, ["hello there", "/summarize", "/status"], failing)
    assert expected in result.output
    assert "Session:" in result.output  # the chat kept running
    assert list_memories(db_path=_db(tmp_path)) == []