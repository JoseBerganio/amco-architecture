# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest

from amco.storage import VALID_SOURCES, add_memory, get_memory, session
from amco.storage.memories import NewMemory, _insert_memory, build_memory


def test_capture_is_a_valid_source():
    assert "capture" in VALID_SOURCES


def test_build_memory_applies_the_same_rules_as_add_memory():
    new = build_memory("  A note  ", category="  ", kind="summary", source=" Capture ")
    assert isinstance(new, NewMemory)
    assert (new.content, new.category, new.memory_type) == ("A note", "general", "long_term")
    assert (new.kind, new.source, new.confidence) == ("summary", "capture", 1.0)


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"content": "  "}, "cannot be empty"),
        ({"content": "x", "kind": "diary"}, "Memory kind"),
        ({"content": "x", "memory_type": "working"}, "Memory type"),
        ({"content": "x", "source": "robot"}, "Memory source"),
        ({"content": "x", "confidence": 2}, "Confidence"),
        ({"content": "x", "expires_at": "soon"}, "Expiry"),
        ({"content": "x", "period_start": "2026-11-20", "period_end": "2026-11-19"}, "cannot be after"),
    ],
)
def test_build_memory_rejects_bad_input(kwargs, message):
    with pytest.raises(ValueError, match=message):
        build_memory(**kwargs)


def test_insert_memory_joins_a_caller_transaction(tmp_path: Path):
    db = tmp_path / "t.sqlite3"
    with pytest.raises(RuntimeError):
        with session(db) as conn:
            _insert_memory(conn, build_memory("rolled back"))
            raise RuntimeError("boom")
    assert add_memory("after", db_path=db) == 1
    assert get_memory(1, db_path=db)["content"] == "after"