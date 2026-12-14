# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Contract: the names added in 0.7 stay importable."""

import importlib

import pytest

SURFACE = {
    "amco.config": [
        "embed_model_name", "retrieval_mode", "embed_batch_size",
        "embed_timeout_seconds", "embed_query_instruction",
        "DEFAULT_EMBED_MODEL", "VALID_RETRIEVAL_MODES", "embed_query_timeout_seconds", 
        "retrieval_fusion", "rrf_k", "vector_min_score",
        "DEFAULT_VECTOR_MIN_SCORE", "VALID_RETRIEVAL_FUSIONS", "depth_settings", "followup_assistant_chars",
        "fts_min_ratio", "vector_margin",
    ],
    "amco.retrieval": ["RetrievalOptions", "RetrievalResult", "find_candidates", "MODES", "FUSIONS"],
    "amco.ame": ["retrieve_full"],
    "amco.models": ["Embedder", "OllamaEmbedder", "EMBED_PROVIDERS", "get_embedder"],
    "amco.models.base": ["Embedder"],
    "amco.models.ollama_embed": ["OllamaEmbedder", "format_query"],
    "amco.storage": [
        "VectorError", "VectorStats", "content_hash", "memories_missing_vectors",
        "upsert_vectors", "vector_candidates", "vector_stats", "VectorCoverage", 
        "vector_coverage",
    ],
    "amco.storage.vecmath": ["VectorError", "content_hash", "normalize", "pack", "unpack", "dot"],
    "amco.storage.vectors": [
        "VectorStats", "memories_missing_vectors", "upsert_vectors",
        "vector_candidates", "vector_stats",
    ],
    "amco.semantic": ["EmbedReport", "embed_missing", "embed_memory"],
    "amco.evaluation": ["run_tune", "candidate_grid", "render_tune", "TuneResult"],
    
}

CASES = [(module, name) for module, names in SURFACE.items() for name in names]


@pytest.mark.parametrize("module, name", CASES)
def test_name_is_importable(module, name):
    assert hasattr(importlib.import_module(module), name), f"{module}.{name} is missing"