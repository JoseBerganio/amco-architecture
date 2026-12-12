# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Windows and Ubuntu must read the same data the same way (SPRINT.md S12c-01)."""

import shutil
from pathlib import Path

import pytest

import amco.storage.vecmath as vecmath
from amco.storage import add_memory, upsert_vectors, vector_candidates
from amco.storage.vecmath import dot, unpack

ROOT = Path(__file__).resolve().parents[2]


def test_a_blob_written_by_another_machine_reads_the_same():
    # float32 1.0 and -2.0, little-endian: a fixed byte string, never produced by this machine
    assert unpack(bytes.fromhex("0000803f000000c0")) == [1.0, -2.0]


def test_a_copied_database_file_gives_the_same_results(tmp_path: Path):
    db = tmp_path / "a.sqlite3"
    for i, vector in enumerate(([1.0, 0.0], [0.6, 0.8], [0.0, 1.0])):
        text = f"note {i}"
        upsert_vectors("m", [(add_memory(text, db_path=db), vector, text)], db_path=db)
    copy = tmp_path / "b.sqlite3"
    shutil.copy(db, copy)
    original = vector_candidates([1.0, 0.2], 3, "m", db_path=db)
    copied = vector_candidates([1.0, 0.2], 3, "m", db_path=copy)
    assert [m["id"] for m in original] == [m["id"] for m in copied]
    assert [m["vector_score"] for m in original] == [m["vector_score"] for m in copied]


def test_committed_benchmarks_use_lf_line_endings():
    files = sorted((ROOT / "benchmarks").glob("*.json"))
    assert files, "no committed benchmarks found"
    for path in files:
        assert b"\r" not in path.read_bytes(), f"{path.name} has CR characters"


def test_gitattributes_keeps_benchmarks_on_lf():
    assert "benchmarks/*.json text eol=lf" in (ROOT / ".gitattributes").read_text(encoding="utf-8")


def test_the_two_dot_paths_agree_on_awkward_numbers(monkeypatch):
    a = [0.1, -0.7, 1e-8, 3.3, -2.2, 0.9]
    b = [1.1, 0.4, 5e7, -0.3, 0.8, -1.5]
    with_sumprod = dot(a, b)
    monkeypatch.setattr(vecmath, "_sumprod", None)
    assert dot(a, b) == pytest.approx(with_sumprod, rel=1e-9, abs=1e-9)