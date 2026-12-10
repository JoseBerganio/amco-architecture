# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import pytest

from amco.storage.vecmath import VectorError, normalize


def test_huge_components_do_not_overflow_into_a_zero_vector():
    assert normalize([1e200, 1e200]) == pytest.approx([2**-0.5, 2**-0.5])


def test_tiny_components_still_normalize():
    assert normalize([1e-300, 0.0]) == pytest.approx([1.0, 0.0])


def test_zero_is_still_rejected():
    with pytest.raises(VectorError):
        normalize([0.0, 0.0])