# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT
import ast
from pathlib import Path

import pytest

import amco.storage.vecmath as vecmath
from amco.storage.vecmath import VectorError, content_hash, dot, normalize, pack, unpack


def test_the_module_imports_only_the_standard_library():
    tree = ast.parse(Path(vecmath.__file__).read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            imported.add((node.module or "").split(".")[0])
        assert imported <= {"__future__", "hashlib", "math", "operator", "struct", "collections"}


def test_pack_is_little_endian_float32():
    assert pack([1.0]) == bytes([0x00, 0x00, 0x80, 0x3F])
    assert len(pack([1.0, -2.0, 0.5])) == 12


def test_round_trip():
    assert unpack(pack([0.1, -0.5, 3.0])) == pytest.approx([0.1, -0.5, 3.0], rel=1e-6)


@pytest.mark.parametrize("blob", [b"", b"abc", b"abcde"])
def test_unpack_rejects_damaged_blobs(blob):
    with pytest.raises(VectorError):
        unpack(blob)


def test_pack_rejects_values_float32_cannot_hold():
    with pytest.raises(VectorError):
        pack([1e39])


def test_normalize_gives_unit_length_and_keeps_direction():
    unit = normalize([3.0, 4.0])
    assert unit == pytest.approx([0.6, 0.8])
    assert dot(unit, unit) == pytest.approx(1.0)


@pytest.mark.parametrize("bad", [[], [0.0, 0.0], [float("nan"), 1.0], [float("inf")]])
def test_normalize_rejects_unusable_vectors(bad):
    with pytest.raises(VectorError):
        normalize(bad)


def test_content_hash_is_stable_and_sensitive():
    assert content_hash("a") == content_hash("a")
    assert content_hash("a") != content_hash("b")
    assert len(content_hash("a")) == 64


def test_dot():
    assert dot([1, 2, 3], [4, 5, 6]) == 32