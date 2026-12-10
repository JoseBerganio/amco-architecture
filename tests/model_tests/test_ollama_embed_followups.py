# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import httpx
import pytest

import amco.models.ollama_embed as embed_module
from amco.models import OllamaEmbedder

pytestmark = pytest.mark.usefixtures("clean_env")


def _capture(monkeypatch) -> dict:
    captured: dict = {}

    def post(url, json, timeout):
        captured.update(url=url, json=json, timeout=timeout)
        request = httpx.Request("POST", url)
        return httpx.Response(200, request=request, json={"embeddings": [[1.0]]})

    monkeypatch.setattr(embed_module.httpx, "post", post)
    return captured


def test_a_model_given_to_the_adapter_beats_the_environment(monkeypatch):
    monkeypatch.setenv("AMCO_EMBED_MODEL", "from-env")
    captured = _capture(monkeypatch)
    adapter = OllamaEmbedder(model=" explicit ")
    assert adapter.name == "explicit"
    adapter.embed(["x"])
    assert captured["json"]["model"] == "explicit"


def test_without_an_override_the_name_follows_the_environment(monkeypatch):
    adapter = OllamaEmbedder()
    monkeypatch.setenv("AMCO_EMBED_MODEL", "first")
    assert adapter.name == "first"
    monkeypatch.setenv("AMCO_EMBED_MODEL", "second")
    assert adapter.name == "second"
    assert OllamaEmbedder(model="  ").name == "second"  # a blank override is ignored


def test_queries_use_the_short_timeout_and_documents_the_long_one(monkeypatch):
    captured = _capture(monkeypatch)
    OllamaEmbedder().embed(["x"], query=True)
    assert captured["timeout"] == 20.0
    OllamaEmbedder().embed(["x"])
    assert captured["timeout"] == 120.0
    monkeypatch.setenv("AMCO_EMBED_QUERY_TIMEOUT_SECONDS", "3")
    OllamaEmbedder().embed(["x"], query=True)
    assert captured["timeout"] == 3.0