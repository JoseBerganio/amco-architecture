# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import copy
import io

import pytest
from rich.console import Console

from amco.evaluation import (
    FixtureError,
    Ratio,
    check_capture_gates,
    load_capture,
    parse_capture,
    render_capture,
    run_capture_suite,
)

pytestmark = pytest.mark.usefixtures("clean_env")


def _tiny() -> dict:
    return {
        "name": "tiny",
        "sessions": [{"id": "s1", "turns": [
            {"role": "user", "text": "We decided to use SQLite for storage.", "label": "capture", "rule": "decision"},
            {"role": "user", "text": "Our host is in Singapore today.", "label": "capture", "rule": "fact"},
            {"role": "user", "text": "The weather is nice and warm today.", "label": "capture", "rule": "fact"},
            {"role": "user", "text": "We decided to keep it simple.", "label": "ignore"},
            {"role": "user", "text": "Can you explain the budget?", "label": "ignore"},
            {"role": "assistant", "text": "Remember that x is three for sure."},
        ]}],
    }


def test_exact_numbers_on_a_tiny_set():
    result = run_capture_suite(parse_capture(_tiny()))
    assert (result.sessions, result.user_turns) == (1, 5)
    assert result.precision == Ratio(2, 3) and result.recall == Ratio(2, 3)
    assert result.by_rule["decision"].precision == Ratio(1, 2)
    assert result.by_rule["decision"].recall == Ratio(1, 1)
    assert result.by_rule["fact"].precision == Ratio(1, 1)
    assert result.by_rule["fact"].recall == Ratio(1, 2)
    assert (result.screened, result.from_assistant) == (0, 0)
    assert [(p.turn, p.kind) for p in result.problems] == [(3, "missed"), (4, "false_positive")]
    assert result.per_session.maximum == 3.0


def test_the_cap_limits_proposals_per_session():
    assert run_capture_suite(parse_capture(_tiny()), cap=1).per_session.maximum == 1.0


def test_the_packaged_transcripts_meet_the_ci_gate_and_never_read_the_assistant():
    data = load_capture()
    assert len(data.sessions) >= 10
    result = run_capture_suite(data)
    assert check_capture_gates(result, 0.9, 0.8) == []
    assert result.from_assistant == 0 and result.screened >= 1


def test_gates_report_both_numbers():
    result = run_capture_suite(parse_capture(_tiny()))
    assert len(check_capture_gates(result, 0.9, 0.9)) == 2
    assert check_capture_gates(result) == []


def test_reports_never_show_the_transcript_text():
    result = run_capture_suite(parse_capture(_tiny()))
    console = Console(file=io.StringIO(), width=200, force_terminal=False, color_system=None)
    console.print(render_capture(result, verbose=True))
    output = console.file.getvalue()
    assert "Singapore" not in output and "SQLite" not in output
    assert "missed" in output and "false positive" in output and "s1 turn 3" in output


def _mutate(change):
    data = copy.deepcopy(_tiny())
    change(data)
    return data


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d["sessions"][0]["turns"][0].pop("label"), "needs label"),
        (lambda d: d["sessions"][0]["turns"][0].pop("rule"), "needs a rule"),
        (lambda d: d["sessions"][0]["turns"][0].update(rule="nope"), "needs a rule"),
        (lambda d: d["sessions"][0]["turns"][3].update(rule="fact"), "takes no rule"),
        (lambda d: d["sessions"][0]["turns"][5].update(label="ignore"), "takes no label"),
        (lambda d: d["sessions"][0]["turns"][0].update(parts=["x"]), "exactly one of"),
        (lambda d: d["sessions"][0]["turns"][0].update(role="robot"), "'role' must be"),
        (lambda d: d["sessions"].append(dict(d["sessions"][0])), "duplicate id"),
    ],
)
def test_invalid_transcripts_are_reported(change, message):
    with pytest.raises(FixtureError, match=message):
        parse_capture(_mutate(change))