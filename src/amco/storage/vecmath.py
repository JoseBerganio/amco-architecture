# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Pure vector helpers. Standard library only, so it sits at the bottom of the layering.

Vectors are stored as little-endian float32 (an explicit byte order, so a database
copied between machines stays valid) and normalized to unit length at write time,
which makes cosine similarity a plain dot product.
"""

from __future__ import annotations

import hashlib
import math
import struct
from collections.abc import Sequence


class VectorError(ValueError):
    """A vector or its stored form is unusable."""


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize(vector: Sequence[float]) -> list[float]:
    """Scale to unit length. Rejects empty, non-finite and zero vectors."""
    values = [float(x) for x in vector]
    if not values:
        raise VectorError("A vector cannot be empty.")
    if not all(math.isfinite(x) for x in values):
        raise VectorError("A vector cannot contain NaN or infinite values.")
    scale = max(abs(x) for x in values)
    if scale == 0.0:
        raise VectorError("A vector cannot have zero length.")
    scaled = [x / scale for x in values]  # dividing first keeps the squares below from overflowing
    norm = math.sqrt(sum(x * x for x in scaled))
    return [x / norm for x in scaled]


def pack(vector: Sequence[float]) -> bytes:
    try:
        return struct.pack(f"<{len(vector)}f", *vector)
    except (struct.error, OverflowError) as exc:
        raise VectorError(f"Cannot pack vector: {exc}") from exc


def unpack(blob: bytes) -> list[float]:
    if not blob or len(blob) % 4:
        raise VectorError("A stored vector must be a non-empty multiple of 4 bytes.")
    return list(struct.unpack(f"<{len(blob) // 4}f", blob))


def dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))