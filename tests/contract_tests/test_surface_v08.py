# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Contract: the names added in 0.8 stay importable."""

import importlib

import pytest

SURFACE = {
    "amco.screening": [
        "BLOCK", "FLAG", "LABELS", "ScreenFinding", "screen", "has_block",
        "describe_findings", "luhn_valid", "plausible_card", "shannon_entropy",
    ],
    "amco.storage": [
        "ApprovalResult", "DEFAULT_PROPOSAL_CONFIDENCE", "MAX_CHARS_BY_KIND", "ProposalError",
        "ProposalOutcome", "VALID_PROPOSAL_STATUSES", "approve_proposal", "content_fingerprint",
        "create_proposal", "get_proposal", "get_proposal_for_memory", "list_proposals",
        "normalize_proposal_text", "purge_proposals", "reject_proposal",
    ],
    "amco.storage.proposals": [
        "ApprovalResult", "ProposalError", "ProposalOutcome", "approve_proposal",
        "create_proposal", "get_proposal", "list_proposals", "purge_proposals", "reject_proposal",
    ],
    "amco.storage.memories": ["NewMemory", "build_memory"],
        "amco.evaluation": [
        "ScreeningCase", "ScreeningSet", "ScreeningResult", "load_screening", "parse_screening",
        "run_screening", "check_screening_gates", "render_screening",
    ],
    "amco.config": [
        "capture_mode", "capture_summary_policy", "capture_max_proposals", "summary_min_turns",
        "VALID_CAPTURE_MODES", "VALID_CAPTURE_SUMMARY", "DEFAULT_CAPTURE_MAX_PROPOSALS",
    ],
    "amco.capture": [
        "RULES", "CONFIDENCE", "CAPTURE_CATEGORY", "Candidate", "CaptureReport", "CaptureTracker",
        "extract_candidates", "rank_candidates", "safe_candidates", "capture_session",
    ],
    "amco.session_summary": ["SummaryOutcome", "session_has_summary", "propose_session_summary"],
    "amco.summaries": ["extractive_summary", "EXTRACTIVE_CONFIDENCE", "EXTRACTIVE_PREFIX"],
    "amco.working": ["MAX_DROPPED_TURNS"],
    "amco.evaluation": [
        "ScreeningCase", "ScreeningSet", "ScreeningResult", "load_screening", "parse_screening",
        "run_screening", "check_screening_gates", "render_screening",
        "CaptureSet", "CaptureResult", "load_capture", "parse_capture", "run_capture_suite",
        "check_capture_gates", "render_capture",
    ],
}

CASES = [(module, name) for module, names in SURFACE.items() for name in names]


@pytest.mark.parametrize("module, name", CASES)
def test_name_is_importable(module, name):
    assert hasattr(importlib.import_module(module), name), f"{module}.{name} is missing"