# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from __future__ import annotations

import math
import os
from pathlib import Path

DEFAULT_MODEL = "qwen2.5:3b"
DEFAULT_OLLAMA_URL = "http://localhost:11434"

DEFAULT_CONTEXT_TOKENS = 4096
DEFAULT_RESERVED_OUTPUT_TOKENS = 512
DEFAULT_MEMORY_TOKENS = 1024
DEFAULT_TIMEOUT_SECONDS = 300

DEFAULT_FRESHNESS_HALF_LIFE_DAYS = 180.0
DEFAULT_FOLLOWUP_MIN_TERMS = 3
DEFAULT_FOLLOWUP_TURNS = 2

DEFAULT_STALE_DAYS = 90
DEFAULT_PROMOTE_USES = 5
DEFAULT_SUPERSEDED_RETENTION_DAYS = 30

DEFAULT_DB = Path.home() / ".amco" / "amco.sqlite3"
DEFAULT_PROVIDER = "ollama"

DEFAULT_WEIGHT_RELEVANCE = 0.65
DEFAULT_WEIGHT_CONFIDENCE = 0.15
DEFAULT_WEIGHT_FRESHNESS = 0.05
DEFAULT_WEIGHT_USEFULNESS = 0.15

DEFAULT_EMBED_MODEL = "qwen3-embedding:0.6b"
DEFAULT_EMBED_BATCH = 16
DEFAULT_EMBED_TIMEOUT_SECONDS = 120  # the first call also loads the model
DEFAULT_RETRIEVAL_MODE = "fts"
VALID_RETRIEVAL_MODES = ("fts", "hybrid")
# Qwen3-Embedding is instruction-aware: queries get a task line, documents do not.
DEFAULT_EMBED_QUERY_INSTRUCTION = (
    "Given a question about a project, retrieve the stored memories that answer it"
)
DEFAULT_EMBED_QUERY_TIMEOUT_SECONDS = 20  # a chat turn must not wait 120 s for a hung embedder
DEFAULT_EMBED_WRITE_TIMEOUT_SECONDS = 30  # embedding one memory while the user waits to save
DEFAULT_RETRIEVAL_FUSION = "rrf"
VALID_RETRIEVAL_FUSIONS = ("rrf", "weighted")
DEFAULT_RRF_K = 60
DEFAULT_VECTOR_WEIGHT = 0.5
# Chosen in Sprint 12b (S12b-09): 0.40 found all ten paraphrases with 1 of 10 noisy queries.
DEFAULT_VECTOR_MIN_SCORE = 0.40
DEFAULT_RETRIEVAL_DEPTH = 5
DEEP_RETRIEVAL_DEPTH = 8
# Sprint 13: decided by measurement (R5). 0 means a follow-up borrows no assistant text.
DEFAULT_FOLLOWUP_ASSISTANT_CHARS = 0
DEFAULT_FTS_MIN_RATIO = 0.0   # 0 = off
DEFAULT_VECTOR_MARGIN = 0.0   # 0 = off
DEFAULT_CAPTURE_MODE = "auto"
VALID_CAPTURE_MODES = ("auto", "manual", "off")
DEFAULT_CAPTURE_SUMMARY = "ask"
VALID_CAPTURE_SUMMARY = ("ask", "auto", "off")
DEFAULT_CAPTURE_MAX_PROPOSALS = 5
DEFAULT_SUMMARY_MIN_TURNS = 6

def model_name() -> str:
    return os.getenv("AMCO_MODEL", DEFAULT_MODEL)


def ollama_url() -> str:
    return os.getenv("AMCO_OLLAMA_URL", DEFAULT_OLLAMA_URL).rstrip("/")


def int_env(name: str, default: int) -> int:
    try:
        value = int(os.getenv(name, ""))
    except ValueError:
        return default
    return value if value > 0 else default


def float_env(name: str, default: float) -> float:
    """Read a non-negative, finite float from the environment."""
    try:
        value = float(os.getenv(name, ""))
    except ValueError:
        return default
    return value if math.isfinite(value) and value >= 0 else default


def context_settings() -> tuple[int, int, int]:
    """Return (context limit, reserved output tokens, memory token cap)."""
    return (
        int_env("AMCO_CONTEXT_TOKENS", DEFAULT_CONTEXT_TOKENS),
        int_env("AMCO_RESERVED_OUTPUT_TOKENS", DEFAULT_RESERVED_OUTPUT_TOKENS),
        int_env("AMCO_MEMORY_TOKENS", DEFAULT_MEMORY_TOKENS),
    )


def freshness_half_life_days() -> float:
    value = float_env("AMCO_FRESHNESS_HALF_LIFE_DAYS", DEFAULT_FRESHNESS_HALF_LIFE_DAYS)
    return value if value > 0 else DEFAULT_FRESHNESS_HALF_LIFE_DAYS


def followup_settings() -> tuple[int, int]:
    """Return (min meaningful terms before history is skipped, user turns to borrow)."""
    return (
        int_env("AMCO_FOLLOWUP_MIN_TERMS", DEFAULT_FOLLOWUP_MIN_TERMS),
        int_env("AMCO_FOLLOWUP_TURNS", DEFAULT_FOLLOWUP_TURNS),
    )
    

def lifecycle_settings() -> tuple[int, int, int]:
    """Return (idle days before archiving, uses before promotion, days to keep superseded memories)."""
    return (
        int_env("AMCO_STALE_DAYS", DEFAULT_STALE_DAYS),
        int_env("AMCO_PROMOTE_USES", DEFAULT_PROMOTE_USES),
        int_env("AMCO_SUPERSEDED_RETENTION_DAYS", DEFAULT_SUPERSEDED_RETENTION_DAYS),
    )    
    
    
def database_path() -> Path:
    raw = os.getenv("AMCO_DB_PATH")
    return Path(raw).expanduser() if raw else DEFAULT_DB


def timeout_seconds() -> float:
    """Model request timeout in seconds."""
    return float(int_env("AMCO_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS))


def provider_name() -> str:
    """Which model adapter to use (AMCO_PROVIDER, default 'ollama')."""
    return os.getenv("AMCO_PROVIDER", "").strip().casefold() or DEFAULT_PROVIDER


def ranking_weight_settings() -> tuple[float, float, float, float]:
    """Return (relevance, confidence, freshness, usefulness) ranking weights."""
    return (
        float_env("AMCO_WEIGHT_RELEVANCE", DEFAULT_WEIGHT_RELEVANCE),
        float_env("AMCO_WEIGHT_CONFIDENCE", DEFAULT_WEIGHT_CONFIDENCE),
        float_env("AMCO_WEIGHT_FRESHNESS", DEFAULT_WEIGHT_FRESHNESS),
        float_env("AMCO_WEIGHT_USEFULNESS", DEFAULT_WEIGHT_USEFULNESS),
    )    


def eval_dir() -> Path:
    """Where saved evaluation runs live (AMCO_EVAL_DIR, default: an 'eval' folder next to the database)."""
    raw = os.getenv("AMCO_EVAL_DIR")
    return Path(raw).expanduser() if raw else database_path().parent / "eval"


def set_amco_variables() -> tuple[str, ...]:
    """Names (never values) of the AMCO_* settings that are currently set.

    Saved evaluation runs record this, because any of them can change the numbers.
    """
    return tuple(sorted(name for name in os.environ if name.startswith("AMCO_")))


def embed_model_name() -> str:
    return os.getenv("AMCO_EMBED_MODEL", "").strip() or DEFAULT_EMBED_MODEL


def retrieval_mode() -> str:
    """'fts' or 'hybrid' (AMCO_RETRIEVAL_MODE). Anything else becomes 'fts'."""
    value = os.getenv("AMCO_RETRIEVAL_MODE", "").strip().casefold()
    return value if value in VALID_RETRIEVAL_MODES else DEFAULT_RETRIEVAL_MODE


def embed_batch_size() -> int:
    return int_env("AMCO_EMBED_BATCH", DEFAULT_EMBED_BATCH)


def embed_timeout_seconds() -> float:
    return float(int_env("AMCO_EMBED_TIMEOUT_SECONDS", DEFAULT_EMBED_TIMEOUT_SECONDS))


def embed_query_instruction() -> str:
    return (
        os.getenv("AMCO_EMBED_QUERY_INSTRUCTION", "").strip()
        or DEFAULT_EMBED_QUERY_INSTRUCTION
    )
    

def embed_query_timeout_seconds() -> float:
    return float(int_env("AMCO_EMBED_QUERY_TIMEOUT_SECONDS", DEFAULT_EMBED_QUERY_TIMEOUT_SECONDS))


def retrieval_fusion() -> str:
    """'rrf' or 'weighted' (AMCO_RETRIEVAL_FUSION). Anything else becomes 'rrf'."""
    value = os.getenv("AMCO_RETRIEVAL_FUSION", "").strip().casefold()
    return value if value in VALID_RETRIEVAL_FUSIONS else DEFAULT_RETRIEVAL_FUSION


def rrf_k() -> int:
    return int_env("AMCO_RRF_K", DEFAULT_RRF_K)


def vector_min_score() -> float:
    """The weakest cosine similarity a semantic match may have (0 to 1)."""
    value = float_env("AMCO_VECTOR_MIN_SCORE", DEFAULT_VECTOR_MIN_SCORE)
    return value if value <= 1.0 else DEFAULT_VECTOR_MIN_SCORE


def embed_write_timeout_seconds() -> float:
    return float(int_env("AMCO_EMBED_WRITE_TIMEOUT_SECONDS", DEFAULT_EMBED_WRITE_TIMEOUT_SECONDS))


def embed_dimensions() -> int | None:
    """Shorten embeddings to this many dimensions (AMCO_EMBED_DIMENSIONS). None: the model's own size."""
    return int_env("AMCO_EMBED_DIMENSIONS", 0) or None


def embed_keep_alive() -> str | int | None:
    """How long Ollama keeps the embedding model loaded (AMCO_EMBED_KEEP_ALIVE), or None for its default.

    A whole number is sent as seconds (-1 keeps it loaded), anything else as text such as '30m'.
    """
    raw = os.getenv("AMCO_EMBED_KEEP_ALIVE", "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return raw


def embed_identity(model: str | None = None) -> str:
    """The name vectors are stored under: the model, plus '@<dims>' when shortened.

    Putting the dimension in the name means vectors of different sizes can never be mixed.
    """
    name = (model or "").strip() or embed_model_name()
    dims = embed_dimensions()
    return f"{name}@{dims}" if dims else name


def depth_settings() -> tuple[int, int]:
    """Return (ordinary depth, deep depth for history questions and pinned tasks)."""
    return (
        int_env("AMCO_DEFAULT_DEPTH", DEFAULT_RETRIEVAL_DEPTH),
        int_env("AMCO_DEEP_DEPTH", DEEP_RETRIEVAL_DEPTH),
    )


def followup_assistant_chars() -> int:
    """How many characters of the last assistant reply a thin follow-up borrows (0 = none)."""
    try:
        value = int(os.getenv("AMCO_FOLLOWUP_ASSISTANT_CHARS", ""))
    except ValueError:
        return DEFAULT_FOLLOWUP_ASSISTANT_CHARS
    return value if value >= 0 else DEFAULT_FOLLOWUP_ASSISTANT_CHARS


def fts_min_ratio() -> float:
    """Keep full-text matches scoring at least this share of the best one (0 = off)."""
    value = float_env("AMCO_FTS_MIN_RATIO", DEFAULT_FTS_MIN_RATIO)
    return value if value <= 1.0 else DEFAULT_FTS_MIN_RATIO


def vector_margin() -> float | None:
    """Keep semantic matches within this cosine margin of the best one (None = off)."""
    value = float_env("AMCO_VECTOR_MARGIN", DEFAULT_VECTOR_MARGIN)
    return value if 0.0 < value <= 1.0 else None


def capture_mode() -> str:
    """'auto' (session end and /capture), 'manual' (/capture only) or 'off' (AMCO_CAPTURE)."""
    value = os.getenv("AMCO_CAPTURE", "").strip().casefold()
    return value if value in VALID_CAPTURE_MODES else DEFAULT_CAPTURE_MODE


def capture_summary_policy() -> str:
    """'ask', 'auto' or 'off' (AMCO_CAPTURE_SUMMARY): a session summary proposal at session end."""
    value = os.getenv("AMCO_CAPTURE_SUMMARY", "").strip().casefold()
    return value if value in VALID_CAPTURE_SUMMARY else DEFAULT_CAPTURE_SUMMARY


def capture_max_proposals() -> int:
    """Most proposals one chat session may create (AMCO_CAPTURE_MAX_PROPOSALS)."""
    return int_env("AMCO_CAPTURE_MAX_PROPOSALS", DEFAULT_CAPTURE_MAX_PROPOSALS)


def summary_min_turns() -> int:
    """Turns (kept plus dropped) a session needs before a summary is proposed."""
    return int_env("AMCO_SUMMARY_MIN_TURNS", DEFAULT_SUMMARY_MIN_TURNS)