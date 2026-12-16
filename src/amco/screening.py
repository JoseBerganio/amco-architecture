# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Best-effort screening for secrets in text that is about to become a memory.

Standard library only. screen(text) returns findings with a type, a severity and a
position. It never returns, logs or formats the matched text, so no message built from a
finding can leak the secret.

    block  high-confidence secrets: key formats, private keys, JWTs, passwords inside
           URLs and Luhn-valid card numbers. The proposals inbox stores none of these.
    flag   hints: password assignments and long random-looking strings. They are stored
           with a marker and need --force to approve.

This is a heuristic. It misses secrets written as prose, obfuscated, or in formats it
does not know, and it has false positives. `amco eval screening` measures both.
Every quantifier is bounded or anchored on a literal prefix, so a very long pasted text
cannot make the scan quadratic.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

BLOCK = "block"
FLAG = "flag"

ENTROPY_MIN_LENGTH = 24
ENTROPY_MIN_BITS = 4.0

LABELS = {
    "private_key": "private key header",
    "aws_access_key": "AWS access key ID",
    "github_token": "GitHub token",
    "slack_token": "Slack token",
    "api_key": "API key (sk- style)",
    "jwt": "JSON Web Token",
    "url_credentials": "password inside a URL",
    "card_number": "payment card number",
    "password_assignment": "password or secret assignment",
    "high_entropy": "long random-looking string",
}


@dataclass(frozen=True)
class ScreenFinding:
    """One thing the screen noticed. Positions are 0-based offsets into the text."""

    type: str
    severity: str
    start: int
    end: int

    def describe(self) -> str:
        """A human message with a 1-based character range and never the matched text."""
        label = LABELS.get(self.type, self.type)
        return f"{label} at characters {self.start + 1}-{self.end}"


_BLOCK_RULES = (
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA|AGPA|AIDA|AROA|AIPA|ANPA|ANVA)[A-Z0-9]{16}\b")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("api_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    (
        "url_credentials",
        re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]{0,30}://[^\s/:@]{1,128}:[^\s/@]{1,256}@"),
    ),
)
_CARD_RE = re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")
_PASSWORD_RE = re.compile(
    r"\b[\w-]{0,40}(?:password|passwd|pwd|secret|token|api[_-]?key|apikey)[\w-]{0,40}"
    r"\s*[:=]\s*(?!\d+\b)\S{6,}",
    re.IGNORECASE,
)
_ENTROPY_RE = re.compile(r"[A-Za-z0-9+/_-]{24,}")


def luhn_valid(digits: str) -> bool:
    """The Luhn checksum used by payment card numbers."""
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def plausible_card(digits: str) -> bool:
    """A real brand prefix with a real length. Luhn alone flags about 10% of random numbers."""
    n = len(digits)
    if not digits.isdigit() or not 13 <= n <= 19:
        return False
    if digits[0] == "4":
        return n in (13, 16, 19)
    two, three, four = int(digits[:2]), int(digits[:3]), int(digits[:4])
    if 51 <= two <= 55 or 2221 <= four <= 2720:
        return n == 16
    if two in (34, 37):
        return n == 15
    if four == 6011 or two == 65 or 644 <= three <= 649:
        return 16 <= n <= 19
    return False


def shannon_entropy(text: str) -> float:
    """Bits per character of `text` (0.0 for an empty text)."""
    if not text:
        return 0.0
    total = len(text)
    return -sum(c / total * math.log2(c / total) for c in Counter(text).values())


def _looks_random(token: str) -> bool:
    return (
        len(token) >= ENTROPY_MIN_LENGTH
        and any(c.islower() for c in token)
        and any(c.isupper() for c in token)
        and any(c.isdigit() for c in token)
        and shannon_entropy(token) >= ENTROPY_MIN_BITS
    )


def screen(text: str) -> list[ScreenFinding]:
    """Findings in `text`, ordered by position. A block wins over a flag on the same span."""
    accepted: list[ScreenFinding] = []

    def add(kind: str, severity: str, start: int, end: int) -> None:
        if not any(start < f.end and f.start < end for f in accepted):
            accepted.append(ScreenFinding(kind, severity, start, end))

    for kind, pattern in _BLOCK_RULES:
        for match in pattern.finditer(text):
            add(kind, BLOCK, match.start(), match.end())
    for match in _CARD_RE.finditer(text):
        digits = re.sub(r"\D", "", match.group())
        if plausible_card(digits) and luhn_valid(digits):
            add("card_number", BLOCK, match.start(), match.end())
    for match in _PASSWORD_RE.finditer(text):
        add("password_assignment", FLAG, match.start(), match.end())
    for match in _ENTROPY_RE.finditer(text):
        if _looks_random(match.group()):
            add("high_entropy", FLAG, match.start(), match.end())
    accepted.sort(key=lambda f: (f.start, f.end))
    return accepted


def has_block(findings: Sequence[ScreenFinding]) -> bool:
    return any(f.severity == BLOCK for f in findings)


def describe_findings(findings: Sequence[ScreenFinding]) -> str:
    """One sentence naming each finding by type and position. Never the matched text."""
    return "Screening found: " + "; ".join(f.describe() for f in findings) + "."