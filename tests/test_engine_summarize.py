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
from types import SimpleNamespace

import pytest

import amco.engine as engine
from amco.models import ModelError
from amco.working import WorkingMemory


@pytest.fixture(autouse=True)
def _clean_amco_environment(monkeypatch):
    for name in list(os.environ):
        if name.startswith("AMCO_"):
            monkeypatch.delenv(name)


class FakeModel:
    name = "fake"

    def __init__(self, reply: str = "We chose SQLite for storage.") -> None:
        self.reply = reply
        self.calls: list = []

    def chat(self, messages):
        self.calls.append(messages)
        return self.reply


def _conversation() -> WorkingMemory:
    wm = WorkingMemory()
    wm.add("user", "Which database should we use?")
    wm.add("assistant", "SQLite fits a local-first tool.")
    return wm


def test_summarize_uses_an_injected_model_and_changes_nothing():
    wm = _conversation()
    model = FakeModel()
    draft = engine.summarize(wm, model=model)
    assert draft.text == "We chose SQLite for storage."
    assert (draft.turns_used, draft.turns_total) == (2, 2)
    assert len(model.calls) == 1
    assert len(wm.turns) == 2  # nothing recorded or dropped


def test_summarize_without_a_model_uses_the_configured_adapter(monkeypatch):
    seen = {}

    def fake_chat(messages):
        seen["messages"] = messages
        return "Via the seam."

    monkeypatch.setattr(engine, "get_model", lambda: SimpleNamespace(chat=fake_chat))
    assert engine.summarize(_conversation()).text == "Via the seam."
    assert seen["messages"][0]["role"] == "system"


def test_a_small_context_keeps_only_the_newest_turns(monkeypatch):
    # 720 - 512 reserved - ~106 system prompt - 80 framing = ~22 input tokens.
    # Fits the two newest turns (~13 tokens) while dropping the two older turns.
    monkeypatch.setenv("AMCO_CONTEXT_TOKENS", "720")
    monkeypatch.setenv("AMCO_RESERVED_OUTPUT_TOKENS", "512")
    wm = WorkingMemory()
    wm.add("user", "old " * 200)  # about 200 tokens: cannot fit
    wm.add("assistant", "older still " * 20) # ~63 tokens: exceeds remaining budget
    wm.add("user", "Which database?")
    wm.add("assistant", "SQLite.")
    draft = engine.summarize(wm, model=FakeModel())
    assert (draft.turns_used, draft.turns_total) == (2, 4)


def test_the_summary_limit_follows_the_settings(monkeypatch):
    # 710 leaves ~12 input tokens (enough for _conversation()) and sets
    # summary_limit(710, 512, 1024) = int((710 - 512) * 0.25) = 49 tokens,
    # so a 200-character (~50-token) reply is rejected.
    monkeypatch.setenv("AMCO_CONTEXT_TOKENS", "710")
    monkeypatch.setenv("AMCO_RESERVED_OUTPUT_TOKENS", "512")
    with pytest.raises(ValueError, match="too long"):
        engine.summarize(_conversation(), model=FakeModel("x" * 200))


def test_model_errors_pass_through():
    class Failing:
        name = "failing"

        def chat(self, messages):
            raise ModelError("Cannot connect to Ollama")

    with pytest.raises(RuntimeError, match="Cannot connect"):
        engine.summarize(_conversation(), model=Failing())