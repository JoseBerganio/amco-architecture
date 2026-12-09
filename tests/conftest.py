# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT
"""Shared fixtures. New test files opt in with pytest.mark.usefixtures("clean_env")."""

import os

import pytest


@pytest.fixture
def clean_env(monkeypatch):
    """Remove every AMCO_* setting so a test never inherits yours."""
    for name in list(os.environ):
        if name.startswith("AMCO_"):
            monkeypatch.delenv(name)