# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""The temporary shims from Sprints 6 to 8 must stay gone."""

import importlib
from pathlib import Path

import pytest

import amco
import amco.engine as engine
import amco.storage as storage
from amco.storage import db as db_module

ROOT = Path(amco.__file__).parent


def test_model_shim_module_is_gone():
    assert not (ROOT / "model.py").exists()
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("amco.model")


def test_engine_no_longer_exposes_the_old_names():
    for name in ("ollama_chat", "context_settings"):
        assert not hasattr(engine, name), f"engine.{name} should be gone"


def test_storage_no_longer_exposes_the_fts_seam():
    assert not hasattr(storage, "_has_fts")
    assert not hasattr(db_module, "_fts_available")
    assert hasattr(db_module, "_has_fts")
