# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import pytest

import amco.config as config

pytestmark = pytest.mark.usefixtures("clean_env")


def test_defaults():
    assert config.DEFAULT_VECTOR_MIN_SCORE == 0.40
    assert config.embed_write_timeout_seconds() == 30.0
    assert config.embed_dimensions() is None
    assert config.embed_keep_alive() is None
    assert config.embed_identity() == "qwen3-embedding:0.6b"


def test_dimensions_become_part_of_the_identity(monkeypatch):
    monkeypatch.setenv("AMCO_EMBED_DIMENSIONS", "256")
    assert config.embed_dimensions() == 256
    assert config.embed_identity() == "qwen3-embedding:0.6b@256"
    assert config.embed_identity("other") == "other@256"


@pytest.mark.parametrize("bad", ["", "abc", "0", "-5"])
def test_unusable_dimensions_mean_the_models_own_size(monkeypatch, bad):
    monkeypatch.setenv("AMCO_EMBED_DIMENSIONS", bad)
    assert config.embed_dimensions() is None
    assert config.embed_identity("m") == "m"


def test_keep_alive_is_text_or_whole_seconds(monkeypatch):
    monkeypatch.setenv("AMCO_EMBED_KEEP_ALIVE", " 30m ")
    assert config.embed_keep_alive() == "30m"
    monkeypatch.setenv("AMCO_EMBED_KEEP_ALIVE", "-1")
    assert config.embed_keep_alive() == -1
    monkeypatch.setenv("AMCO_EMBED_KEEP_ALIVE", "  ")
    assert config.embed_keep_alive() is None


def test_write_timeout_override_and_bad_value(monkeypatch):
    monkeypatch.setenv("AMCO_EMBED_WRITE_TIMEOUT_SECONDS", "5")
    assert config.embed_write_timeout_seconds() == 5.0
    monkeypatch.setenv("AMCO_EMBED_WRITE_TIMEOUT_SECONDS", "soon")
    assert config.embed_write_timeout_seconds() == 30.0