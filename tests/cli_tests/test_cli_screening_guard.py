# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from typer.testing import CliRunner

import amco.cli.common as common
from amco.cli import app
from amco.storage import add_memory, get_memory, list_memories

pytestmark = pytest.mark.usefixtures("clean_env")
runner = CliRunner()
SECRET = "AKIA" + "IOSFODNN7EXAMPLE"
PASSWORD = "The admin password: Sup3rS3cret"


@pytest.fixture(autouse=True)
def _wide(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _db(tmp_path: Path) -> Path:
    return tmp_path / "g.sqlite3"


def _run(tmp_path: Path, *args: str):
    return runner.invoke(app, list(args), env={"AMCO_DB_PATH": str(_db(tmp_path))})


def _chat(tmp_path: Path, *lines: str):
    result = runner.invoke(
        app, ["chat"], input="\n".join(lines) + "\n/exit\n",
        env={"AMCO_DB_PATH": str(_db(tmp_path))},
    )
    assert result.exit_code == 0
    return result


def test_add_refuses_a_likely_secret_without_echoing_it(tmp_path: Path):
    result = _run(tmp_path, "memory", "add", "Deploy key " + SECRET)
    assert result.exit_code == 1
    assert SECRET not in result.output
    assert "Likely secret" in result.output and "--force" in result.output
    assert list_memories(db_path=_db(tmp_path)) == []


def test_add_force_saves_it(tmp_path: Path):
    result = _run(tmp_path, "memory", "add", "Deploy key " + SECRET, "--force")
    assert result.exit_code == 0
    assert len(list_memories(db_path=_db(tmp_path))) == 1


def test_a_flag_only_warns_and_still_saves(tmp_path: Path):
    result = _run(tmp_path, "memory", "add", PASSWORD)
    assert result.exit_code == 0 and "Possible secret" in result.output
    assert len(list_memories(db_path=_db(tmp_path))) == 1


def test_update_content_is_screened_too(tmp_path: Path):
    add_memory("original note", db_path=_db(tmp_path))
    refused = _run(tmp_path, "memory", "update", "1", "--content", "Deploy key " + SECRET)
    assert refused.exit_code == 1 and SECRET not in refused.output
    assert get_memory(1, db_path=_db(tmp_path))["content"] == "original note"
    forced = _run(tmp_path, "memory", "update", "1", "--content", "Deploy key " + SECRET, "--force")
    assert forced.exit_code == 0


def test_chat_remember_refuses_a_likely_secret(tmp_path: Path):
    result = _chat(tmp_path, "/remember Deploy key " + SECRET)
    assert "Likely secret" in result.output and "amco memory add --force" in result.output
    assert SECRET not in result.output
    assert list_memories(db_path=_db(tmp_path)) == []


def test_chat_summary_refuses_a_likely_secret(tmp_path: Path):
    result = _chat(tmp_path, "/summary We stored " + SECRET + " in the vault")
    assert "Likely secret" in result.output
    assert list_memories(db_path=_db(tmp_path)) == []


def test_clean_text_is_untouched(tmp_path: Path):
    _chat(tmp_path, "/remember AMCO uses SQLite")
    assert [m["content"] for m in list_memories(db_path=_db(tmp_path))] == ["AMCO uses SQLite"]