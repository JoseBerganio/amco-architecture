# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import amco.working as working_module
from amco.working import WorkingMemory


def _turn(role: str, i: int) -> str:
    return f"{role[0]}{i}" + "z" * 38  # 40 characters, 10 tokens


def _filled(pairs: int) -> WorkingMemory:
    wm = WorkingMemory()
    for i in range(pairs):
        wm.add("user", _turn("user", i))
        wm.add("assistant", _turn("assistant", i))
    return wm


def test_trim_keeps_what_it_drops_oldest_first():
    wm = _filled(3)  # 60 tokens
    assert wm.trim(25) == 4
    assert [t.content[:2] for t in wm.dropped] == ["u0", "a0", "u1", "a1"]
    assert [t.content[:2] for t in wm.turns] == ["u2", "a2"]


def test_a_leading_assistant_turn_removed_to_keep_a_user_start_is_kept_too():
    wm = _filled(2)  # 40 tokens
    assert wm.trim(35) == 2
    assert [t.role for t in wm.dropped] == ["user", "assistant"]


def test_the_buffer_is_bounded_and_keeps_the_newest(monkeypatch):
    monkeypatch.setattr(working_module, "MAX_DROPPED_TURNS", 3)
    wm = _filled(3)
    wm.trim(0)
    assert [t.content[:2] for t in wm.dropped] == ["a1", "u2", "a2"]


def test_clear_empties_the_buffer():
    wm = _filled(2)
    wm.trim(0)
    wm.clear()
    assert wm.dropped == []