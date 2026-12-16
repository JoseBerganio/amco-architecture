# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Measure secret screening on labeled strings. Pure: no database, no AME.

A case expects 'block' or 'flag' with a type (detected when the screen reports that type
at that severity), or 'ok' (a false positive is ANY finding). Results never carry the
case text, so reports cannot leak even a fake secret.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

from ..screening import BLOCK, FLAG, LABELS, screen
from .fixture_types import FixtureError
from .metrics import Ratio, ratio

DEFAULT_SCREENING_DATASET = "screening.json"
VALID_EXPECT = (BLOCK, FLAG, "ok")
_TOP_FIELDS = {"name", "description", "cases"}
_CASE_FIELDS = {"id", "expect", "type", "parts"}


@dataclass(frozen=True)
class ScreeningCase:
    id: str
    expect: str
    type: str | None
    text: str


@dataclass(frozen=True)
class ScreeningSet:
    name: str
    description: str
    cases: tuple[ScreeningCase, ...]


@dataclass(frozen=True)
class CaseResult:
    id: str
    expect: str
    type: str | None
    found: tuple[str, ...]            # "type:severity" strings, never text
    detected: bool | None             # None for 'ok' cases
    false_positive: bool | None       # None for block/flag cases


@dataclass(frozen=True)
class ScreeningResult:
    name: str
    cases: tuple[CaseResult, ...]
    detection: Ratio
    false_positives: Ratio
    by_type: dict[str, Ratio]


# --- Loading -----------------------------------------------------------------------


def parse_screening(data: Any) -> ScreeningSet:
    """Validate raw JSON data. Raises FixtureError listing every problem found."""
    if not isinstance(data, dict):
        raise FixtureError("screening: expected an object")
    unknown = sorted(set(data) - _TOP_FIELDS)
    if unknown:
        raise FixtureError(f"screening: unknown field(s): {', '.join(unknown)}")
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise FixtureError("screening: 'name' must be non-empty text")
    raw_cases = data.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise FixtureError("screening: 'cases' must be a non-empty list")

    problems: list[str] = []
    cases: list[ScreeningCase] = []
    seen: set[str] = set()
    for i, raw in enumerate(raw_cases):
        where = f"cases[{i}]"
        if not isinstance(raw, dict):
            problems.append(f"{where}: expected an object")
            continue
        extra = sorted(set(raw) - _CASE_FIELDS)
        if extra:
            problems.append(f"{where}: unknown field(s): {', '.join(extra)}")
            continue
        case_id = raw.get("id")
        if not isinstance(case_id, str) or not case_id.strip():
            problems.append(f"{where}: 'id' must be non-empty text")
            continue
        where = f"{where} (id '{case_id}')"
        if case_id in seen:
            problems.append(f"{where}: duplicate id '{case_id}'")
            continue
        seen.add(case_id)
        expect, kind, parts = raw.get("expect"), raw.get("type"), raw.get("parts")
        if expect not in VALID_EXPECT:
            problems.append(f"{where}: 'expect' must be one of {', '.join(VALID_EXPECT)}")
            continue
        if expect == "ok" and kind is not None:
            problems.append(f"{where}: an 'ok' case must not name a type")
            continue
        if expect != "ok" and kind is None:
            problems.append(f"{where}: a '{expect}' case needs a type")
            continue
        if kind is not None and kind not in LABELS:
            problems.append(f"{where}: unknown type '{kind}'")
            continue
        if not isinstance(parts, list) or not parts or not all(isinstance(p, str) for p in parts):
            problems.append(f"{where}: 'parts' must be a non-empty list of text")
            continue
        text = "".join(parts)
        if not text.strip():
            problems.append(f"{where}: 'parts' join to empty text")
            continue
        cases.append(ScreeningCase(case_id, expect, kind, text))
    if problems:
        raise FixtureError(
            f"{len(problems)} problem(s) in the screening cases:\n"
            + "\n".join(f"  - {p}" for p in problems)
        )
    return ScreeningSet(name.strip(), str(data.get("description") or ""), tuple(cases))


def load_screening(path: Path | str | None = None) -> ScreeningSet:
    """Load the packaged cases, or a file. utf-8-sig tolerates a Windows BOM."""
    if path is None:
        label = f"packaged dataset '{DEFAULT_SCREENING_DATASET}'"
        resource = files("amco.evaluation").joinpath("datasets", DEFAULT_SCREENING_DATASET)
        read = lambda: resource.read_text(encoding="utf-8-sig")  # noqa: E731
    else:
        label = f"screening file {path}"
        read = lambda: Path(path).read_text(encoding="utf-8-sig")  # noqa: E731
    try:
        text = read()
    except OSError as exc:
        raise FixtureError(f"Cannot read {label}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise FixtureError(f"{label} is not valid JSON: {exc}") from exc
    try:
        return parse_screening(data)
    except FixtureError as exc:
        raise FixtureError(f"{label}: {exc}") from exc


# --- Running -----------------------------------------------------------------------


def run_screening(cases: ScreeningSet) -> ScreeningResult:
    results: list[CaseResult] = []
    for case in cases.cases:
        findings = screen(case.text)
        found = tuple(f"{f.type}:{f.severity}" for f in findings)
        if case.expect == "ok":
            results.append(CaseResult(case.id, case.expect, None, found, None, bool(findings)))
        else:
            hit = any(f.type == case.type and f.severity == case.expect for f in findings)
            results.append(CaseResult(case.id, case.expect, case.type, found, hit, None))
    types = sorted({r.type for r in results if r.type})
    by_type = {
        kind: Ratio(
            sum(1 for r in results if r.type == kind and r.detected),
            sum(1 for r in results if r.type == kind),
        )
        for kind in types
    }
    return ScreeningResult(
        name=cases.name,
        cases=tuple(results),
        detection=ratio(r.detected for r in results),
        false_positives=ratio(r.false_positive for r in results),
        by_type=by_type,
    )


def check_screening_gates(
    result: ScreeningResult,
    min_detection: float | None = None,
    max_false_positive: float | None = None,
) -> list[str]:
    """Reasons the suite fails its thresholds. An empty list means it passes."""
    failures: list[str] = []
    if min_detection is not None:
        value = result.detection.value
        if value is None:
            failures.append("Gate failed: detection rate is undefined (no secret cases).")
        elif value + 1e-9 < min_detection:
            failures.append(
                f"Gate failed: detection rate {value:.3f} is below the required {min_detection:.3f}."
            )
    if max_false_positive is not None:
        value = result.false_positives.value
        if value is not None and value - 1e-9 > max_false_positive:
            failures.append(
                f"Gate failed: false-positive rate {value:.3f} is above the allowed "
                f"{max_false_positive:.3f}."
            )
    return failures