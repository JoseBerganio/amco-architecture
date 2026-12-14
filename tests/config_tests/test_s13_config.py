# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import pytest

import amco.config as config

pytestmark = pytest.mark.usefixtures("clean_env")


def test_depth_defaults_and_overrides(monkeypatch):
    assert config.depth_settings() == (5, 8)
    monkeypatch.setenv("AMCO_DEFAULT_DEPTH", "3")
    monkeypatch.setenv("AMCO_DEEP_DEPTH", "oops")
    assert config.depth_settings() == (3, 8)


def test_followup_assistant_chars_accepts_zero_and_rejects_junk(monkeypatch):
    assert config.followup_assistant_chars() == config.DEFAULT_FOLLOWUP_ASSISTANT_CHARS
    monkeypatch.setenv("AMCO_FOLLOWUP_ASSISTANT_CHARS", "0")
    assert config.followup_assistant_chars() == 0
    monkeypatch.setenv("AMCO_FOLLOWUP_ASSISTANT_CHARS", "200")
    assert config.followup_assistant_chars() == 200
    for bad in ("-5", "abc", ""):
        monkeypatch.setenv("AMCO_FOLLOWUP_ASSISTANT_CHARS", bad)
        assert config.followup_assistant_chars() == config.DEFAULT_FOLLOWUP_ASSISTANT_CHARS