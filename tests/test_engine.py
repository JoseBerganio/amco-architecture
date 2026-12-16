# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

from amco.storage import add_memory
import amco.engine as engine
from types import SimpleNamespace


def test_answer_passes_retrieved_memories_to_model(tmp_path: Path, monkeypatch):
    db = tmp_path / "test.sqlite3"
    monkeypatch.setenv("AMCO_DB_PATH", str(db))
    add_memory("The project codename is AMCO", db_path=db)

    seen = {}
    def fake_chat(messages):
        seen["messages"] = messages
        return "The project codename is AMCO."

    monkeypatch.setattr(engine, "get_model", lambda: SimpleNamespace(chat=fake_chat))
    response, used = engine.answer("What is the project codename?")
    assert response == "The project codename is AMCO."
    assert len(used) == 1
    assert "The project codename is AMCO" in seen["messages"][0]["content"]
