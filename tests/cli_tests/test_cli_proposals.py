# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from typer.testing import CliRunner

import amco.cli.common as common
from amco.cli import app
from amco.storage import create_proposal, get_memory, list_memories, list_proposals

pytestmark = pytest.mark.usefixtures("clean_env")
runner = CliRunner()
SECRET = "AKIA" + "IOSFODNN7EXAMPLE"
PASSWORD = "The admin password: Sup3rS3cret"


@pytest.fixture(autouse=True)
def _wide(monkeypatch):
    monkeypatch.setattr(common.console, "_width", 200)
    monkeypatch.setattr(common.err_console, "_width", 200)


def _db(tmp_path: Path) -> Path:
    return tmp_path / "c.sqlite3"


def _run(tmp_path: Path, *args: str, **env: str):
    return runner.invoke(
        app, list(args), env={"AMCO_DB_PATH": str(_db(tmp_path)), **env}
    )


def test_propose_list_approve_inspect_flow(tmp_path: Path):
    proposed = _run(tmp_path, "memory", "propose", "We decided to use SQLite", "--reason", "planning")
    assert proposed.exit_code == 0 and "Proposal #1 is pending" in proposed.output
    assert list_memories(db_path=_db(tmp_path)) == []          # nothing remembered yet

    listed = _run(tmp_path, "memory", "proposals")
    assert "We decided to use SQLite" in listed.output and "pending" in listed.output

    approved = _run(tmp_path, "memory", "approve", "1")
    assert approved.exit_code == 0 and "saved as memory #1" in approved.output
    memory = get_memory(1, db_path=_db(tmp_path))
    assert (memory["source"], memory["content"]) == ("capture", "We decided to use SQLite")
    assert "Proposal:   #1" in _run(tmp_path, "memory", "inspect", "1").output
    assert "No proposals to show." in _run(tmp_path, "memory", "proposals").output


def test_a_blocked_secret_is_not_stored_and_not_echoed(tmp_path: Path):
    result = _run(tmp_path, "memory", "propose", "Deploy key " + SECRET)
    assert result.exit_code == 1 and SECRET not in result.output
    assert "Not stored" in result.output
    assert "No proposals to show." in _run(tmp_path, "memory", "proposals", "--status", "all").output


def test_a_flagged_proposal_needs_force_to_approve(tmp_path: Path):
    assert _run(tmp_path, "memory", "propose", PASSWORD).exit_code == 0
    refused = _run(tmp_path, "memory", "approve", "1")
    assert refused.exit_code == 1 and "--force" in refused.output
    assert list_memories(db_path=_db(tmp_path)) == []
    assert _run(tmp_path, "memory", "approve", "1", "--force").exit_code == 0


def test_rejecting_remembers_the_rejection(tmp_path: Path):
    _run(tmp_path, "memory", "propose", "We use SQLite.")
    assert "Rejected proposal #1" in _run(tmp_path, "memory", "reject", "1").output
    again = _run(tmp_path, "memory", "propose", "we use sqlite")
    assert again.exit_code == 0 and "rejected earlier" in again.output
    assert len(list_proposals(db_path=_db(tmp_path))) == 1


def test_missing_ids_fail_cleanly(tmp_path: Path):
    for command in (["approve", "9"], ["reject", "9"]):
        result = _run(tmp_path, "memory", *command)
        assert result.exit_code == 1 and "No proposal found" in result.output


def test_an_edited_approval_and_supersedes(tmp_path: Path):
    _run(tmp_path, "memory", "add", "Storage uses JSON files")
    _run(tmp_path, "memory", "propose", "Storage uses SQL")
    result = _run(
        tmp_path, "memory", "approve", "1", "--content", "Storage uses SQLite", "--supersedes", "1"
    )
    assert result.exit_code == 0 and "Memory #1 is now superseded by #2" in result.output
    assert get_memory(2, db_path=_db(tmp_path))["content"] == "Storage uses SQLite"


def test_an_oversize_summary_proposal_is_refused(tmp_path: Path):
    result = _run(
        tmp_path, "memory", "propose", "word " * 80, "--kind", "summary", AMCO_MEMORY_TOKENS="100"
    )
    assert result.exit_code != 0
    assert list_proposals(db_path=_db(tmp_path)) == []


def test_purge_needs_an_explicit_decided_status(tmp_path: Path):
    assert _run(tmp_path, "memory", "proposals", "--purge").exit_code != 0
    _run(tmp_path, "memory", "propose", "A note to reject")
    _run(tmp_path, "memory", "reject", "1")
    result = _run(
        tmp_path, "memory", "proposals", "--purge", "--status", "rejected",
        "--older-than", "0", "--yes",
    )
    assert result.exit_code == 0 and "Purged 1 proposal(s)." in result.output


def test_chat_shows_pending_proposals(tmp_path: Path):
    empty = runner.invoke(
        app, ["chat"], input="/proposals\n/exit\n", env={"AMCO_DB_PATH": str(_db(tmp_path))}
    )
    assert "No pending proposals." in empty.output
    create_proposal("We branch per sprint.", db_path=_db(tmp_path))
    filled = runner.invoke(
        app, ["chat"], input="/proposals\n/exit\n", env={"AMCO_DB_PATH": str(_db(tmp_path))}
    )
    assert "1 proposal(s) pending" in filled.output and "We branch per sprint." in filled.output