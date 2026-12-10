# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import ast
from pathlib import Path

import pytest

import amco.fusion as fusion
from amco.fusion import fuse_rrf, fuse_weighted


def _f(id, score):  # a full-text hit
    return {"id": id, "match_score": score}


def _v(id, cosine):  # a semantic hit
    return {"id": id, "vector_score": cosine}


def test_the_module_imports_only_the_standard_library():
    tree = ast.parse(Path(fusion.__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module in {"__future__", "collections.abc", "typing"}
        elif isinstance(node, ast.Import):
            pytest.fail("unexpected import")


def test_rrf_arithmetic_and_order():
    fused = fuse_rrf([_f(1, 9.0), _f(2, 5.0)], [_v(2, 0.9), _v(3, 0.8)], k=60)
    scores = {m["id"]: m["match_score"] for m in fused}
    assert scores[1] == pytest.approx(1 / 61)
    assert scores[2] == pytest.approx(1 / 62 + 1 / 61)
    assert scores[3] == pytest.approx(1 / 62)
    assert [m["id"] for m in fused] == [2, 1, 3]


def test_rrf_deduplicates_and_keeps_diagnostics():
    fused = fuse_rrf([_f(1, 9.0), _f(2, 5.0)], [_v(2, 0.9)])
    assert len(fused) == 2
    both = next(m for m in fused if m["id"] == 2)
    assert (both["fts_rank"], both["vector_rank"]) == (2, 1)
    assert both["fts_score"] == 5.0 and both["vector_score"] == 0.9
    only_fts = next(m for m in fused if m["id"] == 1)
    assert "vector_rank" not in only_fts


def test_rrf_with_one_empty_list_keeps_the_other_in_order():
    assert [m["id"] for m in fuse_rrf([_f(5, 3.0), _f(4, 2.0)], [])] == [5, 4]
    assert [m["id"] for m in fuse_rrf([], [_v(7, 0.9), _v(6, 0.8)])] == [7, 6]
    assert fuse_rrf([], []) == []


def test_inputs_are_not_changed():
    fts, vec = [_f(1, 9.0)], [_v(1, 0.9)]
    fuse_rrf(fts, vec)
    fuse_weighted(fts, vec)
    assert fts == [{"id": 1, "match_score": 9.0}] and vec == [{"id": 1, "vector_score": 0.9}]


def test_rrf_rejects_a_bad_k():
    with pytest.raises(ValueError):
        fuse_rrf([], [], k=0)


def test_weighted_arithmetic_and_order():
    fused = fuse_weighted([_f(1, 4.0), _f(2, 2.0)], [_v(2, 0.8), _v(3, 0.6)], vector_weight=0.5)
    scores = {m["id"]: m["match_score"] for m in fused}
    assert scores[1] == pytest.approx(0.5)
    assert scores[2] == pytest.approx(0.5 * 0.5 + 0.5 * 0.8)
    assert scores[3] == pytest.approx(0.5 * 0.6)
    assert [m["id"] for m in fused] == [2, 1, 3]


def test_weighted_extremes():
    fts, vec = [_f(1, 4.0)], [_v(2, 0.7)]
    assert [m["id"] for m in fuse_weighted(fts, vec, 0.0)] == [1]   # vector-only scores 0 and drops out
    assert [m["id"] for m in fuse_weighted(fts, vec, 1.0)] == [2]
    with pytest.raises(ValueError):
        fuse_weighted(fts, vec, 1.5)