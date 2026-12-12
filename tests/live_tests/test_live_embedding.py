# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Live check against a real Ollama. Run with:  RUN_LIVE_OLLAMA_TESTS=1 pytest -m ollama

It uses your real settings (no clean_env), so set AMCO_EMBED_MODEL first if your tag differs.
"""

import os

import pytest

from amco.config import DEFAULT_VECTOR_MIN_SCORE
from amco.models import OllamaEmbedder
from amco.storage.vecmath import dot, normalize

pytestmark = [
    pytest.mark.ollama,
    pytest.mark.skipif(
        os.environ.get("RUN_LIVE_OLLAMA_TESTS") != "1",
        reason="set RUN_LIVE_OLLAMA_TESTS=1 to run tests against a live Ollama",
    ),
]

DOCS = {
    "db": "The project database is SQLite with FTS5 full-text search.",
    "ship": "Releases are tagged every two weeks on a Friday.",
    "garden": "The garden needs watering on Sundays.",
}
PARAPHRASES = [
    ("Which datastore holds our records?", "db"),
    ("How often do we ship new versions?", "ship"),
]
NEGATIVE = "What is the capital of Australia?"


def _cosines(embedder, query: str) -> dict[str, float]:
    doc_vectors = embedder.embed(list(DOCS.values()))
    query_vector = normalize(embedder.embed([query], query=True)[0])
    return {
        key: dot(query_vector, normalize(vector))
        for key, vector in zip(DOCS, doc_vectors)
    }


def test_the_model_answers_with_a_sensible_shape():
    vectors = OllamaEmbedder().embed(["hello"])
    assert len(vectors) == 1 and len(vectors[0]) >= 32


def test_paraphrases_beat_unrelated_memories_and_clear_the_floor(capsys):
    embedder = OllamaEmbedder()
    lines = [f"model {embedder.name}, floor {DEFAULT_VECTOR_MIN_SCORE}"]
    for query, expected in PARAPHRASES:
        scores = _cosines(embedder, query)
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        lines.append(f"{query!r}: " + ", ".join(f"{k}={v:.3f}" for k, v in ranked))
        assert ranked[0][0] == expected
        assert scores[expected] >= DEFAULT_VECTOR_MIN_SCORE
    negative = _cosines(embedder, NEGATIVE)
    lines.append(f"{NEGATIVE!r}: best {max(negative.values()):.3f} (printed, not asserted)")
    with capsys.disabled():
        print("\n" + "\n".join(lines))