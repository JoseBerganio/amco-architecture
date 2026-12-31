# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import pytest

import amco.config as config

pytestmark = pytest.mark.usefixtures("clean_env")


def test_defaults():
    assert config.capture_mode() == "auto"
    assert config.capture_summary_policy() == "ask"
    assert config.capture_max_proposals() == 5
    assert config.summary_min_turns() == 6


def test_overrides_ignore_case_and_spaces(monkeypatch):
    monkeypatch.setenv("AMCO_CAPTURE", " MANUAL ")
    monkeypatch.setenv("AMCO_CAPTURE_SUMMARY", "Auto")
    monkeypatch.setenv("AMCO_CAPTURE_MAX_PROPOSALS", "3")
    monkeypatch.setenv("AMCO_SUMMARY_MIN_TURNS", "10")
    assert config.capture_mode() == "manual"
    assert config.capture_summary_policy() == "auto"
    assert config.capture_max_proposals() == 3
    assert config.summary_min_turns() == 10


@pytest.mark.parametrize("bad", ["", "maybe", "on,off"])
def test_invalid_choices_fall_back_to_the_defaults(monkeypatch, bad):
    monkeypatch.setenv("AMCO_CAPTURE", bad)
    monkeypatch.setenv("AMCO_CAPTURE_SUMMARY", bad)
    assert config.capture_mode() == "auto"
    assert config.capture_summary_policy() == "ask"


@pytest.mark.parametrize("bad", ["0", "-2", "abc", ""])
def test_invalid_numbers_fall_back_to_the_defaults(monkeypatch, bad):
    monkeypatch.setenv("AMCO_CAPTURE_MAX_PROPOSALS", bad)
    monkeypatch.setenv("AMCO_SUMMARY_MIN_TURNS", bad)
    assert config.capture_max_proposals() == 5
    assert config.summary_min_turns() == 6