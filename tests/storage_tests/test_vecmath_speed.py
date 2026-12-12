# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import pytest

import amco.storage.vecmath as vecmath
from amco.storage.vecmath import VectorError, dot, make_unpacker, pack, unpack


def test_the_fast_decoder_matches_unpack():
    blob = pack([0.25, -1.5, 3.0])
    assert list(make_unpacker(3)(blob)) == unpack(blob)


def test_a_wrongly_sized_blob_decodes_to_none():
    decode = make_unpacker(3)
    assert decode(pack([1.0, 2.0])) is None
    assert decode(b"") is None


def test_the_decoder_needs_at_least_one_dimension():
    with pytest.raises(VectorError):
        make_unpacker(0)


def test_dot_rejects_vectors_of_different_lengths():
    with pytest.raises(VectorError):
        dot([1.0, 2.0], [1.0])


@pytest.mark.parametrize("use_sumprod", [True, False])
def test_both_dot_paths_agree(monkeypatch, use_sumprod):
    if not use_sumprod:
        monkeypatch.setattr(vecmath, "_sumprod", None)  # the Python 3.11 path
    a = [0.5, -1.25, 3.0, 2.0]
    b = [1.5, 2.0, -0.5, 4.0]
    assert dot(a, b) == pytest.approx(0.75 - 2.5 - 1.5 + 8.0)
    assert dot([1, 2, 3], [4, 5, 6]) == 32