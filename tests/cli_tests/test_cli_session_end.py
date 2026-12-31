# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from typer.testing import CliRunner

import amco.cli.common as common
from amco.cli import app
from amco.storage import list_memories, list_proposals
from amco.summaries import DRAFT_CONFIDENCE, EXTRACTIVE_CONFIDENCE, Draft

pytestmark = pytest.mark.usefixtures("clean_env")
runner = CliRunner()
SECRET = "AKIA" + "IOSFODNN7EXAMPLE"
DECISION = "We decided to use SQLite for storage."
THREE = ["first message about storage", "second message about naming", "third message about tests"]


@pytest.fixture(autouse=True)
def _wide(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _db(tmp_path: Path) -> Path:
    return tmp_path / "e.sqlite3"


def _fake_answer(query, working=None):
    working.add("user", query)
    working.add("assistant", "ok")
    return "ok", []


def _never(working):
    raise AssertionError("the summarizer must not be called")


def _chat(tmp_path, monkeypatch, lines, *, summarizer=_never, interactive=False, **env):
    monkeypatch.setattr("amco.cli.answer", _fake_answer)
    monkeypatch.setattr("amco.cli.summarize", summarizer)
    monkeypatch.setattr("amco.cli.chat._stdin_is_interactive", lambda: interactive)
    result = runner.invoke(
        app, ["chat"], input="\n".join(lines) + "\n",
        env={"AMCO_DB_PATH": str(_db(tmp_path)), **env},
    )
    assert result.exit_code == 0
    return result


def _summaries(tmp_path: Path) -> list[dict]:
    return [p for p in list_proposals(db_path=_db(tmp_path)) if p["kind"] == "summary"]


# --- capture ---------------------------------------------------------------------------


def test_exit_proposes_what_the_user_said_and_saves_no_memory(tmp_path, monkeypatch):
    result = _chat(tmp_path, monkeypatch, [DECISION, "/exit"])
    assert "Capture: 1 proposal(s) pending" in result.output and "Goodbye." in result.output
    (item,) = list_proposals(db_path=_db(tmp_path))
    assert (item["content"], item["status"]) == (DECISION, "pending")
    assert list_memories(db_path=_db(tmp_path)) == []


def test_end_of_input_captures_too(tmp_path, monkeypatch):
    _chat(tmp_path, monkeypatch, [DECISION])
    assert len(list_proposals(db_path=_db(tmp_path))) == 1


def test_capture_then_exit_does_not_propose_twice(tmp_path, monkeypatch):
    result = _chat(tmp_path, monkeypatch, [DECISION, "/capture", "/exit"])
    assert result.output.count("proposal(s) pending") == 1
    assert len(list_proposals(db_path=_db(tmp_path))) == 1


def test_manual_mode_captures_only_on_demand(tmp_path, monkeypatch):
    _chat(tmp_path, monkeypatch, [DECISION, "/exit"], AMCO_CAPTURE="manual")
    assert list_proposals(db_path=_db(tmp_path)) == []
    _chat(tmp_path, monkeypatch, [DECISION, "/capture", "/exit"], AMCO_CAPTURE="manual")
    assert len(list_proposals(db_path=_db(tmp_path))) == 1


def test_off_mode_does_nothing_even_on_demand(tmp_path, monkeypatch):
    result = _chat(tmp_path, monkeypatch, [DECISION, "/capture", "/exit"], AMCO_CAPTURE="off")
    assert "turned off" in result.output
    assert list_proposals(db_path=_db(tmp_path)) == []


def test_a_secret_is_never_proposed_and_the_user_is_told(tmp_path, monkeypatch):
    result = _chat(tmp_path, monkeypatch, ["Remember that the key is " + SECRET + " for staging.", "/exit"])
    assert "look like secrets" in result.output and SECRET not in result.output
    assert list_proposals(db_path=_db(tmp_path)) == []


def test_a_capture_failure_never_breaks_the_exit(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("amco.cli.session_end.capture_session", boom)
    result = _chat(tmp_path, monkeypatch, [DECISION, "/exit"])
    assert "Capture skipped: boom" in result.output and "Goodbye." in result.output


def test_capture_with_nothing_said_explains_itself(tmp_path, monkeypatch):
    result = _chat(tmp_path, monkeypatch, ["/capture", "/exit"])
    assert "Nothing to capture yet" in result.output


# --- session summary --------------------------------------------------------------------


def test_ask_outside_a_terminal_behaves_as_off(tmp_path, monkeypatch):
    _chat(tmp_path, monkeypatch, [*THREE, "/exit"])
    assert _summaries(tmp_path) == []


def test_ask_in_a_terminal_proposes_on_yes_and_not_on_no(tmp_path, monkeypatch):
    seen: list[int] = []

    def summarizer(working):
        seen.append(len(working.turns))
        return Draft("We discussed storage, naming and tests.", 6, 6)

    result = _chat(tmp_path, monkeypatch, [*THREE, "/exit", "y"], summarizer=summarizer, interactive=True)
    assert "Summary: proposal #" in result.output and seen == [6]
    (item,) = _summaries(tmp_path)
    assert (item["source"], item["confidence"]) == ("summary", DRAFT_CONFIDENCE)
    assert item["period_start"] and item["source_session"]

    other = tmp_path / "no"
    other.mkdir()
    _chat(other, monkeypatch, [*THREE, "/exit", "n"], summarizer=summarizer, interactive=True)
    assert _summaries(other) == []


def test_auto_runs_without_a_terminal_and_off_never_does(tmp_path, monkeypatch):
    draft = lambda working: Draft("We discussed storage.", 6, 6)  # noqa: E731
    _chat(tmp_path, monkeypatch, [*THREE, "/exit"], summarizer=draft, AMCO_CAPTURE_SUMMARY="auto")
    assert len(_summaries(tmp_path)) == 1
    other = tmp_path / "off"
    other.mkdir()
    _chat(other, monkeypatch, [*THREE, "/exit"], AMCO_CAPTURE_SUMMARY="off")
    assert _summaries(other) == []


def test_a_model_failure_falls_back_to_the_extractive_summary(tmp_path, monkeypatch):
    def down(working):
        raise RuntimeError("Ollama is down")

    _chat(tmp_path, monkeypatch, [*THREE, "/exit"], summarizer=down, AMCO_CAPTURE_SUMMARY="auto")
    (item,) = _summaries(tmp_path)
    assert (item["source"], item["confidence"]) == ("capture", EXTRACTIVE_CONFIDENCE)


def test_ctrl_c_while_drafting_skips_the_summary_and_still_exits(tmp_path, monkeypatch):
    def interrupted(working):
        raise KeyboardInterrupt

    result = _chat(tmp_path, monkeypatch, [*THREE, "/exit"], summarizer=interrupted, AMCO_CAPTURE_SUMMARY="auto")
    assert "Summary not proposed: cancelled" in result.output and "Goodbye." in result.output
    assert _summaries(tmp_path) == []


def test_a_short_session_gets_no_summary(tmp_path, monkeypatch):
    _chat(tmp_path, monkeypatch, [THREE[0], THREE[1], "/exit"], AMCO_CAPTURE_SUMMARY="auto")
    assert _summaries(tmp_path) == []


def test_a_session_already_summarized_by_hand_gets_no_second_summary(tmp_path, monkeypatch):
    _chat(tmp_path, monkeypatch, [*THREE, "/summary Our own recap of this session", "/exit"],
          AMCO_CAPTURE_SUMMARY="auto")
    assert _summaries(tmp_path) == []
    assert [m["kind"] for m in list_memories(db_path=_db(tmp_path))] == ["summary"]