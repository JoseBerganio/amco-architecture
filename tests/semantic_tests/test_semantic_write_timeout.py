# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from support.fakes import FakeEmbedder

from amco.semantic import embed_memory
from amco.storage import add_memory

pytestmark = pytest.mark.usefixtures("clean_env")


def test_embedding_one_memory_uses_the_short_write_timeout(tmp_path: Path, monkeypatch):
    db = tmp_path / "w.sqlite3"
    memory_id = add_memory("The car is red", db_path=db)
    embedder = FakeEmbedder()
    assert embed_memory(memory_id, embedder, db_path=db) is True
    assert embedder.timeouts == [30.0]

    monkeypatch.setenv("AMCO_EMBED_WRITE_TIMEOUT_SECONDS", "4")
    embed_memory(memory_id, embedder, db_path=db)
    assert embedder.timeouts[-1] == 4.0