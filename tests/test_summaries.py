# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import pytest

from amco.summaries import check_summary, period_label, summary_limit


def test_default_settings_allow_512_tokens():
    assert summary_limit(4096, 512, 1024) == 512


def test_a_small_context_lowers_the_limit():
    # usable = 512, memories get half = 256, a summary gets half of that
    assert summary_limit(1024, 512, 1024) == 128


def test_a_small_memory_cap_lowers_the_limit():
    assert summary_limit(4096, 512, 100) == 50


def test_the_limit_never_drops_below_one():
    assert summary_limit(100, 200, 1024) == 1


def test_whitespace_is_collapsed():
    assert check_summary("  We chose\nSQLite \t today  ", 100) == "We chose SQLite today"


def test_an_empty_summary_is_rejected():
    with pytest.raises(ValueError, match="empty"):
        check_summary("  \n ", 100)


def test_the_limit_is_inclusive():
    assert check_summary("x" * 40, 10) == "x" * 40  # exactly 10 tokens
    with pytest.raises(ValueError, match="too long"):
        check_summary("x" * 41, 10)  # 11 tokens
        

def test_a_single_day_period_shows_one_day():
    assert period_label("summary", "2026-11-19 09:00:00", "2026-11-19 10:00:00") == "summary 2026-11-19"


def test_a_multi_day_period_shows_both_ends():
    assert period_label("record", "2026-11-19", "2026-11-21") == "record 2026-11-19..2026-11-21"


def test_one_known_bound_is_shown_alone():
    assert period_label("summary", "2026-11-19", None) == "summary 2026-11-19"
    assert period_label("summary", None, "2026-11-21 08:00:00") == "summary 2026-11-21"


def test_no_period_shows_only_the_kind():
    assert period_label("summary", None, None) == "summary"
    assert period_label("summary", "  ", "") == "summary"
