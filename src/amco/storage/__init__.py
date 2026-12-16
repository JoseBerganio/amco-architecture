# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""AMCO storage package: SQLite connection, memory records, hygiene and search.

Everything public is re-exported here, so `from amco.storage import ...` keeps working.
"""

from __future__ import annotations

from ..config import DEFAULT_DB, database_path
from .db import connect, rebuild_index, session
from .hygiene import (
    SIMILARITY_THRESHOLD,
    check_duplicates,
    restore_memory,
    supersede_memory,
)
from .memories import (
    DEFAULT_CONFIDENCE,
    VALID_KINDS,
    VALID_SOURCES,
    VALID_TYPES,
    add_memory,
    delete_memory,
    get_memory,
    list_memories,
    memory_status,
    record_usage,
    update_memory,
)
from .proposals import (
    DEFAULT_PROPOSAL_CONFIDENCE,
    MAX_CHARS_BY_KIND,
    VALID_PROPOSAL_STATUSES,
    ApprovalResult,
    ProposalError,
    ProposalOutcome,
    approve_proposal,
    content_fingerprint,
    create_proposal,
    get_proposal,
    get_proposal_for_memory,
    list_proposals,
    normalize_proposal_text,
    purge_proposals,
    reject_proposal,
)

from .search import MAX_QUERY_TERMS, search_candidates, search_memories
from .schema import SCHEMA_VERSION, SchemaError
from .text import STOPWORDS, extract_terms, normalize_content, term_similarity
from .vecmath import VectorError, content_hash
from .vectors import (
    VectorStats,
    memories_missing_vectors,
    upsert_vectors,
    vector_candidates,
    vector_stats,
    VectorCoverage,
    vector_coverage,
)

__all__ = [
    "DEFAULT_CONFIDENCE",
    "DEFAULT_DB",
    "MAX_QUERY_TERMS",
    "SCHEMA_VERSION",
    "SIMILARITY_THRESHOLD",
    "STOPWORDS",
    "SchemaError",
    "VALID_KINDS",
    "VALID_SOURCES",  
    "VALID_TYPES",
    "add_memory",
    "check_duplicates",
    "connect",
    "database_path",
    "delete_memory",
    "extract_terms",
    "get_memory",
    "list_memories",
    "memory_status",
    "normalize_content",
    "rebuild_index",
    "record_usage",
    "restore_memory",
    "search_candidates",
    "search_memories",
    "session",
    "supersede_memory",
    "term_similarity",
    "update_memory",
    "VectorError", 
    "VectorStats", 
    "content_hash", 
    "memories_missing_vectors", 
    "upsert_vectors", 
    "vector_candidates", 
    "VectorCoverage",
    "vector_coverage",
    "vector_stats",
    "ApprovalResult", 
    "DEFAULT_PROPOSAL_CONFIDENCE", 
    "MAX_CHARS_BY_KIND", 
    "ProposalError", "ProposalOutcome", 
    "VALID_PROPOSAL_STATUSES", 
    "approve_proposal", 
    "content_fingerprint", 
    "create_proposal",
    "get_proposal",
    "get_proposal_for_memory",
    "list_proposals",
    "normalize_proposal_text",
    "purge_proposals", 
    "reject_proposal"
]
