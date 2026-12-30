# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import pytest

from amco.summaries import EXTRACTIVE_PREFIX, extractive_summary
from amco.working import Turn

TURNS = [
    Turn("user", "We moved the demo. It is on Friday."),
    Turn("assistant", "Noted."),
    Turn("user", "Budget stays flat"),
]


def test_it_uses_the_first_sentence_of_each_user_turn():
    assert extractive_summary(TURNS, 200) == EXTRACTIVE_PREFIX + "We moved the demo. Budget stays flat."


def test_it_stops_at_the_budget_without_cutting_a_sentence():
    assert extractive_summary(TURNS, 20) == EXTRACTIVE_PREFIX + "We moved the demo."


def test_nothing_that_fits_or_no_user_turns_is_an_error():
    with pytest.raises(ValueError):
        extractive_summary(TURNS, 14)
    with pytest.raises(ValueError):
        extractive_summary([Turn("assistant", "Only me.")], 200)