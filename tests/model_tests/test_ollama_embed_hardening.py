# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import httpx
import pytest

import amco.models.ollama_embed as embed_module
from amco.models import ModelError, OllamaEmbedder

pytestmark = pytest.mark.usefixtures("clean_env")


def _serve(monkeypatch, rows=None, error=None) -> dict:
    captured: dict = {}

    def post(url, json, timeout):
        captured.update(url=url, json=json, timeout=timeout)
        if error is not None:
            raise error
        request = httpx.Request("POST", url)
        return httpx.Response(200, request=request, json={"embeddings": rows or [[1.0, 0.0]]})

    monkeypatch.setattr(embed_module.httpx, "post", post)
    return captured


def test_a_timeout_says_which_setting_to_raise(monkeypatch):
    _serve(monkeypatch, error=httpx.ReadTimeout(""))
    with pytest.raises(ModelError) as info:
        OllamaEmbedder().embed(["x"])
    message = str(info.value)
    assert "did not answer within 120 s" in message
    assert "AMCO_EMBED_TIMEOUT_SECONDS" in message and "AMCO_EMBED_BATCH" in message


def test_other_transport_errors_keep_their_generic_message(monkeypatch):
    _serve(monkeypatch, error=httpx.RemoteProtocolError("bad"))
    with pytest.raises(ModelError, match="Ollama request failed: bad"):
        OllamaEmbedder().embed(["x"])


def test_an_explicit_timeout_is_used(monkeypatch):
    captured = _serve(monkeypatch)
    OllamaEmbedder().embed(["x"], timeout=5.0)
    assert captured["timeout"] == 5.0


def test_keep_alive_is_sent_only_when_set(monkeypatch):
    captured = _serve(monkeypatch)
    OllamaEmbedder().embed(["x"])
    assert "keep_alive" not in captured["json"]
    monkeypatch.setenv("AMCO_EMBED_KEEP_ALIVE", "30m")
    OllamaEmbedder().embed(["x"])
    assert captured["json"]["keep_alive"] == "30m"
    monkeypatch.setenv("AMCO_EMBED_KEEP_ALIVE", "-1")
    OllamaEmbedder().embed(["x"])
    assert captured["json"]["keep_alive"] == -1


def test_shortened_embeddings_keep_the_first_components_and_change_the_identity(monkeypatch):
    monkeypatch.setenv("AMCO_EMBED_DIMENSIONS", "2")
    captured = _serve(monkeypatch, rows=[[3.0, 4.0, 0.0, 0.0]])
    adapter = OllamaEmbedder()
    assert adapter.name == "qwen3-embedding:0.6b@2"
    assert adapter.embed(["x"]) == [[3.0, 4.0]]
    assert adapter.embed(["x"], query=True) == [[3.0, 4.0]]
    assert captured["json"]["model"] == "qwen3-embedding:0.6b"  # the real tag is what Ollama sees


def test_a_model_that_returns_fewer_dimensions_than_requested_is_an_error(monkeypatch):
    monkeypatch.setenv("AMCO_EMBED_DIMENSIONS", "8")
    _serve(monkeypatch, rows=[[1.0, 0.0, 0.0, 0.0]])
    with pytest.raises(ModelError, match="fewer than AMCO_EMBED_DIMENSIONS=8"):
        OllamaEmbedder().embed(["x"])