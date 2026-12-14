# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import pytest

import amco.ame as ame
import amco.config as config
from amco.working import WorkingMemory

pytestmark = pytest.mark.usefixtures("clean_env")


@pytest.mark.parametrize(
    "text",
    ["good morning", "great, thank you", "alright thanks a lot", "okay cool", "thanks!",
     "hello there", "Thank you so much"],
)
def test_greetings_and_acknowledgements_are_chitchat(text):
    analysis = ame.analyze_task(text, WorkingMemory())
    assert analysis.kind == "chitchat" and analysis.needs_retrieval is False


@pytest.mark.parametrize(
    "text",
    ["ok so?", "hello, what database do we use?", "thanks, now write the report",
     "Is it fast?", "good luck with the database"],
)
def test_real_requests_are_not_chitchat(text):
    assert ame.analyze_task(text, WorkingMemory()).kind != "chitchat"


@pytest.mark.parametrize(
    "text",
    ["Tell me about the nightly export", "I wonder what the default chat model is",
     "Let me know the API timeout", "Do you know the backup time"],
)
def test_question_like_statements_are_questions(text):
    assert ame.analyze_task(text, WorkingMemory()).kind == "question"


def test_instructions_are_unchanged():
    assert ame.analyze_task("Explain how photosynthesis works", WorkingMemory()).kind == "instruction"


# --- Assistant-turn borrowing -------------------------------------------------------------


def _talk() -> WorkingMemory:
    wm = WorkingMemory()
    wm.add("user", "Can you explain that setting?")
    wm.add("assistant", "The cache entries expire after fifteen minutes.")
    return wm


def test_the_assistant_reply_is_not_borrowed_when_off(monkeypatch):
    monkeypatch.setenv("AMCO_FOLLOWUP_ASSISTANT_CHARS", "0")
    analysis = ame.analyze_task("Why did we pick that?", _talk())
    assert analysis.borrowed_context and "fifteen" not in analysis.retrieval_query


def test_the_assistant_reply_is_borrowed_last_when_enabled(monkeypatch):
    monkeypatch.setenv("AMCO_FOLLOWUP_ASSISTANT_CHARS", "200")
    text = ame.analyze_task("Why did we pick that?", _talk()).retrieval_query
    assert text.startswith("Why did we pick that?")
    assert text.index("explain that setting") < text.index("fifteen minutes")


def test_the_borrowed_reply_is_cut_at_a_word_boundary(monkeypatch):
    monkeypatch.setenv("AMCO_FOLLOWUP_ASSISTANT_CHARS", "20")
    text = ame.analyze_task("Why did we pick that?", _talk()).retrieval_query
    assert "cache entries" in text and "fifteen" not in text


def test_a_detailed_question_borrows_nothing(monkeypatch):
    monkeypatch.setenv("AMCO_FOLLOWUP_ASSISTANT_CHARS", "200")
    query = "Please describe the context budget algorithm"
    assert ame.analyze_task(query, _talk()).retrieval_query == query


# --- Depth settings -------------------------------------------------------------------------


def test_depths_follow_the_settings(monkeypatch):
    assert ame.analyze_task("What database does AMCO use?", WorkingMemory()).limit == ame.DEFAULT_DEPTH
    monkeypatch.setenv("AMCO_DEFAULT_DEPTH", "3")
    monkeypatch.setenv("AMCO_DEEP_DEPTH", "6")
    assert ame.analyze_task("What database does AMCO use?", WorkingMemory()).limit == 3
    assert ame.analyze_task("What did we decide last time about storage?", WorkingMemory()).limit == 6


def test_the_depth_constants_match_the_config_defaults():
    assert (ame.DEFAULT_DEPTH, ame.DEEP_DEPTH) == (config.DEFAULT_RETRIEVAL_DEPTH, config.DEEP_RETRIEVAL_DEPTH)