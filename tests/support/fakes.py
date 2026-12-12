# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT
"""Deterministic fakes. No network, no Ollama."""

from __future__ import annotations

import re
import zlib

DIM = 8

# Words that mean the same thing share a dimension, so synonyms land close together.
CONCEPTS = {
    "car": 0, "automobile": 0, "vehicle": 0, "truck": 0,
    "database": 1, "datastore": 1, "sqlite": 1, "storage": 1, "records": 1,
    "python": 2, "language": 2, "dialect": 2,
    "release": 3, "ship": 3, "versions": 3, "tag": 3,
}


def _vector(text: str) -> list[float]:
    vec = [0.0] * DIM
    vec[7] = 0.01  # a bias, so no text ever maps to the zero vector
    for token in re.findall(r"[a-z0-9]+", text.lower()):
        if token in CONCEPTS:
            vec[CONCEPTS[token]] += 1.0
        else:
            vec[4 + zlib.crc32(token.encode()) % 3] += 0.05
    return vec


class FakeEmbedder:
    """Satisfies the Embedder protocol.

    fail_with:  raise this exception once `fail_after` calls have succeeded.
    drop_last:  return one vector too few, to test count validation.
    calls:      list of (texts, query_flag) for assertions.
    timeouts:   the timeout each call asked for (None when not given).
    """

    def __init__(self, name="fake-embed", fail_with=None, fail_after=0, drop_last=False):
        self.name = name
        self.fail_with = fail_with
        self.fail_after = fail_after
        self.drop_last = drop_last
        self.calls: list[tuple[tuple[str, ...], bool]] = []
        self.timeouts: list[float | None] = []

    def embed(self, texts, *, query=False, timeout=None):
        self.calls.append((tuple(texts), query))
        self.timeouts.append(timeout)
        if self.fail_with is not None and len(self.calls) > self.fail_after:
            raise self.fail_with
        vectors = [_vector(t) for t in texts]
        return vectors[:-1] if self.drop_last and vectors else vectors