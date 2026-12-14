# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from amco.evaluation import load_fixtures
from amco.storage import extract_terms


def _stems(text: str) -> set[str]:
    return {term[:5] for term in extract_terms(text)}


def test_assistant_followup_topics_appear_only_in_the_assistant_turn():
    """Guards against follow-ups that are secretly lexical (crude 5-letter stems)."""
    fixtures = load_fixtures()
    by_key = {m.key: m for m in fixtures.memories}
    checked = 0
    for q in fixtures.queries:
        if "assistant-followup" not in q.tags:
            continue
        user_text = " ".join([q.query] + [t.content for t in q.turns if t.role == "user"])
        assistant_text = " ".join(t.content for t in q.turns if t.role == "assistant")
        for key in q.expect:
            target = f"{by_key[key].content} {by_key[key].category}"
            assert not _stems(user_text) & _stems(target), f"{q.id}: the topic is in the user's own words"
            assert _stems(assistant_text) & _stems(target), f"{q.id}: the assistant reply does not name the topic"
        checked += 1
    assert checked >= 3