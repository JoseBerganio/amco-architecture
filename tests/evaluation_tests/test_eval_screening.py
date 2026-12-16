# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import copy
import io
import json
from pathlib import Path

import pytest
from rich.console import Console

from amco.evaluation import (
    FixtureError,
    Ratio,
    check_screening_gates,
    load_screening,
    parse_screening,
    render_screening,
    run_screening,
)

pytestmark = pytest.mark.usefixtures("clean_env")


def _tiny() -> dict:
    return {
        "name": "tiny",
        "cases": [
            {"id": "a", "expect": "block", "type": "aws_access_key", "parts": ["x ", "AKIA", "IOSFODNN7EXAMPLE"]},
            {"id": "b", "expect": "flag", "type": "password_assignment", "parts": ["password: Sup3rS3cret"]},
            {"id": "c", "expect": "block", "type": "jwt", "parts": ["nothing secret here"]},
            {"id": "d", "expect": "ok", "parts": ["The database is SQLite."]},
            {"id": "e", "expect": "ok", "parts": ["The admin password: Sup3rS3cret"]},
        ],
    }


def test_the_packaged_cases_load_and_have_both_kinds():
    cases = load_screening()
    assert sum(c.expect != "ok" for c in cases.cases) >= 10
    assert sum(c.expect == "ok" for c in cases.cases) >= 10


def test_exact_numbers_on_a_tiny_set():
    result = run_screening(parse_screening(_tiny()))
    assert result.detection == Ratio(2, 3)
    assert result.false_positives == Ratio(1, 2)
    assert result.by_type["aws_access_key"] == Ratio(1, 1)
    assert result.by_type["jwt"] == Ratio(0, 1)


def test_the_packaged_cases_meet_the_ci_gate():
    result = run_screening(load_screening())
    assert check_screening_gates(result, 0.9, 0.1) == []


def test_gates_report_both_numbers():
    result = run_screening(parse_screening(_tiny()))
    failures = check_screening_gates(result, 0.9, 0.1)
    assert len(failures) == 2
    assert "below the required 0.900" in failures[0] and "above the allowed 0.100" in failures[1]
    assert check_screening_gates(result) == []


def test_results_and_reports_never_contain_the_text():
    result = run_screening(parse_screening(_tiny()))
    console = Console(file=io.StringIO(), width=200, force_terminal=False, color_system=None)
    console.print(render_screening(result, verbose=True))
    for output in (console.file.getvalue(), repr(result)):
        assert "IOSFODNN7EXAMPLE" not in output and "Sup3rS3cret" not in output
    assert "missed" in console.file.getvalue() and "false positive" in console.file.getvalue()


def _mutate(change):
    data = copy.deepcopy(_tiny())
    change(data)
    return data


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d["cases"].append(dict(d["cases"][0])), "duplicate id"),
        (lambda d: d["cases"][0].update(type="nope"), "unknown type"),
        (lambda d: d["cases"][3].update(type="jwt"), "must not name a type"),
        (lambda d: d["cases"][0].pop("type"), "needs a type"),
        (lambda d: d["cases"][0].update(expect="maybe"), "'expect' must be one of"),
        (lambda d: d["cases"][0].update(parts=[]), "non-empty list"),
        (lambda d: d["cases"][0].update(colour="red"), "unknown field"),
    ],
)
def test_invalid_cases_are_reported(change, message):
    with pytest.raises(FixtureError, match=message):
        parse_screening(_mutate(change))


def test_missing_and_malformed_files(tmp_path: Path):
    with pytest.raises(FixtureError, match="Cannot read"):
        load_screening(tmp_path / "nope.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(FixtureError, match="not valid JSON"):
        load_screening(bad)
    good = tmp_path / "good.json"
    good.write_text(json.dumps(_tiny()), encoding="utf-8")
    assert load_screening(good).name == "tiny"