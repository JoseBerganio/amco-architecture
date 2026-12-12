# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import ast
from pathlib import Path

import httpx
import pytest

import amco.models.ollama_embed as embed_module
from amco.config import DEFAULT_EMBED_QUERY_INSTRUCTION
from amco.models import Embedder, ModelError, OllamaEmbedder, get_embedder

pytestmark = pytest.mark.usefixtures("clean_env")

URL = "http://localhost:11434/api/embed"


def _response(status: int, **kwargs) -> httpx.Response:
    return httpx.Response(status, request=httpx.Request("POST", URL), **kwargs)


def _ok(rows) -> httpx.Response:
    return _response(200, json={"embeddings": rows})


def _patch_post(monkeypatch, result, captured=None):
    def post(url, json, timeout):
        if captured is not None:
            captured.update(url=url, json=json, timeout=timeout)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(embed_module.httpx, "post", post)


def test_default_request_shape(monkeypatch):
    captured: dict = {}
    _patch_post(monkeypatch, _ok([[1, 0.5], [0, 1]]), captured)
    assert OllamaEmbedder().embed(["a", "b"]) == [[1.0, 0.5], [0.0, 1.0]]
    assert captured == {
        "url": URL,
        "json": {"model": "qwen3-embedding:0.6b", "input": ["a", "b"]},
        "timeout": 120.0,
    }


def test_queries_get_the_instruction_and_documents_do_not(monkeypatch):
    captured: dict = {}
    _patch_post(monkeypatch, _ok([[1.0]]), captured)
    OllamaEmbedder().embed(["What db?"], query=True)
    assert captured["json"]["input"] == [
        f"Instruct: {DEFAULT_EMBED_QUERY_INSTRUCTION}\nQuery:What db?"
    ]
    OllamaEmbedder().embed(["What db?"])
    assert captured["json"]["input"] == ["What db?"]


def test_settings_change_the_request(monkeypatch):
    monkeypatch.setenv("AMCO_EMBED_MODEL", "other")
    monkeypatch.setenv("AMCO_OLLAMA_URL", "http://example.test:9999/")
    monkeypatch.setenv("AMCO_EMBED_QUERY_TIMEOUT_SECONDS", "7")
    monkeypatch.setenv("AMCO_EMBED_QUERY_INSTRUCTION", "Find it")
    captured: dict = {}
    _patch_post(monkeypatch, _ok([[1.0]]), captured)
    OllamaEmbedder().embed(["q"], query=True)
    assert captured["url"] == "http://example.test:9999/api/embed"
    assert captured["json"]["model"] == "other"
    assert captured["json"]["input"] == ["Instruct: Find it\nQuery:q"]
    assert captured["timeout"] == 7.0


def test_an_empty_list_makes_no_request(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("no request expected")

    monkeypatch.setattr(embed_module.httpx, "post", boom)
    assert OllamaEmbedder().embed([]) == []


def _error(monkeypatch, result) -> str:
    _patch_post(monkeypatch, result)
    with pytest.raises(ModelError) as info:
        OllamaEmbedder().embed(["x"])
    return str(info.value)


def test_error_messages(monkeypatch):
    assert _error(monkeypatch, httpx.ConnectError("boom")) == (
        "Cannot connect to Ollama at http://localhost:11434. "
        "Start Ollama and confirm it is running."
    )
    assert _error(monkeypatch, _response(404, text="nope")) == (
        "Embedding model 'qwen3-embedding:0.6b' was not found. "
        "Run: ollama pull qwen3-embedding:0.6b"
    )
    assert _error(monkeypatch, _response(500, text="x" * 600)) == (
        "Ollama returned HTTP 500: " + "x" * 500
    )
    assert "did not answer within 120 s" in _error(monkeypatch, httpx.ReadTimeout("slow"))


@pytest.mark.parametrize(
    "response",
    [
        _response(200, json={"other": 1}),
        _response(200, text="not json"),
        _response(200, json=[1, 2]),
        _response(200, json={"embeddings": "nope"}),
        _response(200, json={"embeddings": []}),                  # wrong count
        _response(200, json={"embeddings": [[]]}),                # empty vector
        _response(200, json={"embeddings": [["a"]]}),             # not numbers
        _response(200, json={"embeddings": [[True]]}),            # bools are not numbers
    ],
)
def test_unexpected_formats_are_model_errors(monkeypatch, response):
    assert "unexpected embedding response format" in _error(monkeypatch, response)


def test_ragged_vectors_are_rejected(monkeypatch):
    _patch_post(monkeypatch, _ok([[1.0, 2.0], [1.0]]))
    with pytest.raises(ModelError, match="unexpected"):
        OllamaEmbedder().embed(["a", "b"])


def test_factory_and_protocol():
    assert isinstance(get_embedder(), OllamaEmbedder)
    assert isinstance(OllamaEmbedder(), Embedder)


def test_unknown_provider_gives_a_clear_error(monkeypatch):
    monkeypatch.setenv("AMCO_PROVIDER", "nope")
    with pytest.raises(ModelError, match="Unknown embedding provider 'nope'"):
        get_embedder()


def test_the_adapter_depends_only_on_config_and_base():
    tree = ast.parse(Path(embed_module.__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 2:
            assert node.module == "config"
        if isinstance(node, ast.ImportFrom) and node.level == 1:
            assert node.module == "base"