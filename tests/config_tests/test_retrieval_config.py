# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import pytest

import amco.config as config

pytestmark = pytest.mark.usefixtures("clean_env")


def test_defaults():
    assert config.retrieval_fusion() == "rrf"
    assert config.rrf_k() == 60
    assert config.vector_min_score() == config.DEFAULT_VECTOR_MIN_SCORE
    assert config.embed_query_timeout_seconds() == 20.0


def test_overrides(monkeypatch):
    monkeypatch.setenv("AMCO_RETRIEVAL_FUSION", " WEIGHTED ")
    monkeypatch.setenv("AMCO_RRF_K", "10")
    monkeypatch.setenv("AMCO_VECTOR_MIN_SCORE", "0")
    assert config.retrieval_fusion() == "weighted"
    assert config.rrf_k() == 10
    assert config.vector_min_score() == 0.0


@pytest.mark.parametrize("bad", ["", "median", "rrf,weighted"])
def test_an_invalid_fusion_becomes_rrf(monkeypatch, bad):
    monkeypatch.setenv("AMCO_RETRIEVAL_FUSION", bad)
    assert config.retrieval_fusion() == "rrf"


def test_a_floor_above_one_or_unreadable_falls_back_to_the_default(monkeypatch):
    for bad in ("1.5", "abc", "-0.2"):
        monkeypatch.setenv("AMCO_VECTOR_MIN_SCORE", bad)
        assert config.vector_min_score() == config.DEFAULT_VECTOR_MIN_SCORE