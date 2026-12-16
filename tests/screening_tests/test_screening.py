# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import ast
import time
from pathlib import Path

import pytest

import amco.screening as screening
from amco.screening import (
    BLOCK,
    FLAG,
    describe_findings,
    has_block,
    luhn_valid,
    plausible_card,
    screen,
    shannon_entropy,
)

# Fake secrets are built from parts so this file never contains a scannable token.
AWS = "AKIA" + "IOSFODNN7EXAMPLE"
GITHUB = "ghp_" + "R4nd0mT0kenValue0123456789abcdefghij"
SLACK = "xoxb-" + "123456789012-abcdefABCDEF"
API_KEY = "sk-" + "abcdefghijklmnopqrstuvwx12"
PEM = "-----BEGIN " + "RSA PRIVATE " + "KEY-----"
JWT = "eyJ" + "hbGciOiJIUzI1NiJ9" + ".eyJ" + "zdWIiOiIxMjM0NTY3ODkwIn0" + "." + "c2lnbmF0dXJlMTIzNDU2"
URL = "postgres://admin:" + "hunter2pass" + "@db.internal:5432/app"
VISA = "4111 " "1111 " "1111 " "1111"
AMEX = "3782-" "822463-" "10005"
RANDOM = "Zx9Kq2LmN8vB5tR7" + "yW3pA6sD4fG1hJ0c"

BLOCKS = [
    ("aws_access_key", AWS),
    ("github_token", GITHUB),
    ("slack_token", SLACK),
    ("api_key", API_KEY),
    ("private_key", PEM),
    ("jwt", JWT),
    ("url_credentials", URL),
    ("card_number", VISA),
    ("card_number", AMEX),
]

BENIGN = [
    "The project database is SQLite with FTS5 full-text search.",
    "AMCO_CONTEXT_TOKENS=2048 sets the context window.",
    "We decided to use session cookies instead of JWT after the security review.",
    "Commit 27d62fb7e1a9c4b8d0f3a6c2e5b8719a4d3c6f0e is the 0.7.0 release.",
    "Design notes live in docs/design/amco-architecture-notes-2026 inside the repository.",
    "Call +63 917 123 4567 for support.",
    "Exported at 1765800000000 milliseconds.",
    "Docs are at https://example.com:8080/docs/index.html for now.",
    "Password policy: rotate every ninety days.",
    "Request 123e4567-e89b-12d3-a456-426614174000 failed twice.",
    "Order number 4111111111111112 shipped.",
    "The API timeout for requests is 30 seconds.",
]


def test_the_module_imports_only_the_standard_library():
    tree = ast.parse(Path(screening.__file__).read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            imported.add((node.module or "").split(".")[0])
    assert imported <= {"__future__", "math", "re", "collections", "dataclasses"}


@pytest.mark.parametrize("kind, secret", BLOCKS)
def test_each_block_pattern_is_found(kind, secret):
    findings = screen(f"Note: {secret} was committed.")
    assert [(f.type, f.severity) for f in findings] == [(kind, BLOCK)]
    assert has_block(findings)


def test_password_assignments_are_flagged_not_blocked():
    for text in ("The admin password: Sup3rS3cret", "DB_PASSWORD=" + "tr0ub4dor3x"):
        findings = screen(text)
        assert [(f.type, f.severity) for f in findings] == [("password_assignment", FLAG)]
        assert not has_block(findings)


def test_a_numeric_value_is_not_a_password():
    assert screen("AMCO_CONTEXT_TOKENS=2048 sets the window") == []


def test_a_long_random_looking_string_is_flagged():
    findings = screen("Backup key: " + RANDOM)
    assert [(f.type, f.severity) for f in findings] == [("high_entropy", FLAG)]


def test_a_block_wins_over_a_flag_on_the_same_span():
    findings = screen("password: " + GITHUB)
    assert [(f.type, f.severity) for f in findings] == [("github_token", BLOCK)]


@pytest.mark.parametrize("text", BENIGN)
def test_benign_text_is_clean(text):
    assert screen(text) == []


def test_positions_are_one_based_and_describe_never_shows_the_text():
    (finding,) = screen("x " + AWS)
    assert (finding.start, finding.end) == (2, 2 + len(AWS))
    assert finding.describe() == f"AWS access key ID at characters 3-{2 + len(AWS)}"


@pytest.mark.parametrize("secret", [s for _, s in BLOCKS] + [RANDOM, "Sup3rS3cret"])
def test_no_finding_or_message_contains_the_secret(secret):
    findings = screen(f"Note: password: {secret} end")
    assert findings
    assert secret not in repr(findings)
    assert secret not in describe_findings(findings)


def test_luhn_and_card_plausibility():
    assert luhn_valid("4111111111111111") and not luhn_valid("4111111111111112")
    assert plausible_card("4111111111111111")
    assert plausible_card("378282246310005")
    assert plausible_card("5555555555554444")
    assert not plausible_card("1765800000000")
    assert not plausible_card("411111111111")


def test_entropy_values():
    assert shannon_entropy("") == 0.0 and shannon_entropy("aaaa") == 0.0
    assert shannon_entropy(RANDOM) > 4.9


def test_a_very_long_hyphenated_text_is_still_fast():
    started = time.perf_counter()
    screen("a-" * 20_000)
    assert time.perf_counter() - started < 5