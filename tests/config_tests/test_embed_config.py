# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT
import pytest

import amco.config as config

pytestmark = pytest.mark.usefixtures("clean_env")


def test_defaults():
    assert config.embed_model_name() == "qwen3-embedding:0.6b"
    assert config.retrieval_mode() == "fts"
    assert config.embed_batch_size() == 16
    assert config.embed_timeout_seconds() == 120.0
    assert config.embed_query_instruction() == config.DEFAULT_EMBED_QUERY_INSTRUCTION


def test_retrieval_mode_accepts_hybrid_ignoring_case_and_spaces(monkeypatch):
    monkeypatch.setenv("AMCO_RETRIEVAL_MODE", "  HYBRID ")
    assert config.retrieval_mode() == "hybrid"


@pytest.mark.parametrize("bad", ["", "semantic", "fts,hybrid"])
def test_an_invalid_retrieval_mode_becomes_fts(monkeypatch, bad):
    monkeypatch.setenv("AMCO_RETRIEVAL_MODE", bad)
    assert config.retrieval_mode() == "fts"


def test_overrides_and_bad_numbers(monkeypatch):
    monkeypatch.setenv("AMCO_EMBED_MODEL", " other-model ")
    monkeypatch.setenv("AMCO_EMBED_BATCH", "4")
    monkeypatch.setenv("AMCO_EMBED_TIMEOUT_SECONDS", "30")
    monkeypatch.setenv("AMCO_EMBED_QUERY_INSTRUCTION", "Find it")
    assert config.embed_model_name() == "other-model"
    assert config.embed_batch_size() == 4
    assert config.embed_timeout_seconds() == 30.0
    assert config.embed_query_instruction() == "Find it"
    monkeypatch.setenv("AMCO_EMBED_BATCH", "zero")
    monkeypatch.setenv("AMCO_EMBED_TIMEOUT_SECONDS", "-5")
    assert config.embed_batch_size() == 16
    assert config.embed_timeout_seconds() == 120.0