# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Measure rule-based capture on labeled transcripts. Pure: no database, no model.

Metrics are per USER TURN: a turn labeled 'capture' should yield at least one safe
candidate, a turn labeled 'ignore' none. Candidates dropped by screening do not count as
produced. Results carry session ids and turn numbers, never the text.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

from ..capture import RULES, extract_candidates, rank_candidates, safe_candidates
from ..config import DEFAULT_CAPTURE_MAX_PROPOSALS
from ..working import Turn
from .fixture_types import FixtureError
from .metrics import Distribution, Ratio, describe

DEFAULT_CAPTURE_DATASET = "capture.json"
_TOP_FIELDS = {"name", "description", "sessions"}
_TURN_FIELDS = {"role", "text", "parts", "label", "rule"}


@dataclass(frozen=True)
class CaptureTurn:
    role: str
    text: str
    label: str | None
    rule: str | None


@dataclass(frozen=True)
class CaptureSession:
    id: str
    turns: tuple[CaptureTurn, ...]


@dataclass(frozen=True)
class CaptureSet:
    name: str
    description: str
    sessions: tuple[CaptureSession, ...]


@dataclass(frozen=True)
class RuleScore:
    precision: Ratio
    recall: Ratio


@dataclass(frozen=True)
class TurnProblem:
    session: str
    turn: int          # 1-based position in the session
    kind: str          # missed | false_positive
    rule: str | None   # the label's rule for a miss; None for a false positive
    produced: tuple[str, ...]


@dataclass(frozen=True)
class CaptureResult:
    name: str
    sessions: int
    user_turns: int
    precision: Ratio
    recall: Ratio
    f1: float | None
    by_rule: dict[str, RuleScore]
    per_session: Distribution    # proposals per session after the cap
    screened: int                # candidates dropped by screening
    from_assistant: int          # must be 0: candidates that came from assistant turns
    problems: tuple[TurnProblem, ...]


# --- Loading -----------------------------------------------------------------------


def _parse_turn(raw: Any, where: str) -> CaptureTurn:
    if not isinstance(raw, dict):
        raise FixtureError(f"{where}: expected an object")
    extra = sorted(set(raw) - _TURN_FIELDS)
    if extra:
        raise FixtureError(f"{where}: unknown field(s): {', '.join(extra)}")
    role = raw.get("role")
    if role not in ("user", "assistant"):
        raise FixtureError(f"{where}: 'role' must be user or assistant")
    if ("text" in raw) == ("parts" in raw):
        raise FixtureError(f"{where}: give exactly one of 'text' or 'parts'")
    if "text" in raw:
        text = raw["text"]
        if not isinstance(text, str):
            raise FixtureError(f"{where}: 'text' must be text")
    else:
        parts = raw["parts"]
        if not isinstance(parts, list) or not parts or not all(isinstance(p, str) for p in parts):
            raise FixtureError(f"{where}: 'parts' must be a non-empty list of text")
        text = "".join(parts)
    if not text.strip():
        raise FixtureError(f"{where}: the text is empty")
    label, rule = raw.get("label"), raw.get("rule")
    if role == "assistant":
        if label is not None or rule is not None:
            raise FixtureError(f"{where}: an assistant turn takes no label or rule")
    else:
        if label not in ("capture", "ignore"):
            raise FixtureError(f"{where}: a user turn needs label capture or ignore")
        if label == "capture" and rule not in RULES:
            raise FixtureError(f"{where}: a 'capture' turn needs a rule: {', '.join(RULES)}")
        if label == "ignore" and rule is not None:
            raise FixtureError(f"{where}: an 'ignore' turn takes no rule")
    return CaptureTurn(role, text, label, rule)


def parse_capture(data: Any) -> CaptureSet:
    """Validate raw JSON data. Raises FixtureError listing every problem found."""
    if not isinstance(data, dict):
        raise FixtureError("capture: expected an object")
    extra = sorted(set(data) - _TOP_FIELDS)
    if extra:
        raise FixtureError(f"capture: unknown field(s): {', '.join(extra)}")
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise FixtureError("capture: 'name' must be non-empty text")
    raw_sessions = data.get("sessions")
    if not isinstance(raw_sessions, list) or not raw_sessions:
        raise FixtureError("capture: 'sessions' must be a non-empty list")
    problems: list[str] = []
    sessions: list[CaptureSession] = []
    seen: set[str] = set()
    for i, raw in enumerate(raw_sessions):
        where = f"sessions[{i}]"
        if not isinstance(raw, dict) or set(raw) - {"id", "turns"}:
            problems.append(f"{where}: expected an object with 'id' and 'turns'")
            continue
        sid = raw.get("id")
        if not isinstance(sid, str) or not sid.strip():
            problems.append(f"{where}: 'id' must be non-empty text")
            continue
        where = f"{where} (id '{sid}')"
        if sid in seen:
            problems.append(f"{where}: duplicate id '{sid}'")
            continue
        seen.add(sid)
        raw_turns = raw.get("turns")
        if not isinstance(raw_turns, list) or not raw_turns:
            problems.append(f"{where}: 'turns' must be a non-empty list")
            continue
        turns: list[CaptureTurn] = []
        for j, raw_turn in enumerate(raw_turns):
            try:
                turns.append(_parse_turn(raw_turn, f"{where} turns[{j}]"))
            except FixtureError as exc:
                problems.append(str(exc))
        sessions.append(CaptureSession(sid, tuple(turns)))
    if problems:
        raise FixtureError(
            f"{len(problems)} problem(s) in the capture transcripts:\n"
            + "\n".join(f"  - {p}" for p in problems)
        )
    return CaptureSet(name.strip(), str(data.get("description") or ""), tuple(sessions))


def load_capture(path: Path | str | None = None) -> CaptureSet:
    """Load the packaged transcripts, or a file. utf-8-sig tolerates a Windows BOM."""
    if path is None:
        label = f"packaged dataset '{DEFAULT_CAPTURE_DATASET}'"
        resource = files("amco.evaluation").joinpath("datasets", DEFAULT_CAPTURE_DATASET)
        read = lambda: resource.read_text(encoding="utf-8-sig")  # noqa: E731
    else:
        label = f"capture file {path}"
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
        return parse_capture(data)
    except FixtureError as exc:
        raise FixtureError(f"{label}: {exc}") from exc


# --- Running -----------------------------------------------------------------------


def _f1(precision: Ratio, recall: Ratio) -> float | None:
    p, r = precision.value, recall.value
    if p is None or r is None or p + r == 0:
        return None
    return 2 * p * r / (p + r)


def run_capture_suite(data: CaptureSet, cap: int | None = None) -> CaptureResult:
    """Score the extractor. `cap` defaults to the built-in 5, not the environment."""
    limit = DEFAULT_CAPTURE_MAX_PROPOSALS if cap is None else cap
    tp = fp = fn = 0
    screened = from_assistant = user_turns = 0
    produced_total = {rule: 0 for rule in RULES}   # turns where the rule produced a candidate
    produced_good = {rule: 0 for rule in RULES}    # ...and the turn was labeled capture
    labeled = {rule: 0 for rule in RULES}          # turns labeled capture with this rule
    found = {rule: 0 for rule in RULES}            # ...where that rule produced a candidate
    per_session: list[float] = []
    problems: list[TurnProblem] = []
    for session in data.sessions:
        turns = [Turn(t.role, t.text) for t in session.turns]
        candidates = extract_candidates(turns)
        from_assistant += sum(1 for c in candidates if turns[c.turn_index].role != "user")
        safe, dropped = safe_candidates(candidates)
        screened += len(dropped)
        per_session.append(float(len(rank_candidates(safe, limit))))
        rules_by_turn: dict[int, set[str]] = {}
        for candidate in safe:
            rules_by_turn.setdefault(candidate.turn_index, set()).add(candidate.rule)
        for index, turn in enumerate(session.turns):
            if turn.role != "user":
                continue
            user_turns += 1
            produced = rules_by_turn.get(index, set())
            wanted = turn.label == "capture"
            for rule in produced:
                produced_total[rule] += 1
                produced_good[rule] += 1 if wanted else 0
            if wanted:
                labeled[turn.rule] += 1
                found[turn.rule] += 1 if turn.rule in produced else 0
            if wanted and produced:
                tp += 1
            elif wanted:
                fn += 1
                problems.append(TurnProblem(session.id, index + 1, "missed", turn.rule, ()))
            elif produced:
                fp += 1
                problems.append(
                    TurnProblem(session.id, index + 1, "false_positive", None, tuple(sorted(produced)))
                )
    precision, recall = Ratio(tp, tp + fp), Ratio(tp, tp + fn)
    by_rule = {
        rule: RuleScore(
            Ratio(produced_good[rule], produced_total[rule]), Ratio(found[rule], labeled[rule])
        )
        for rule in RULES
    }
    return CaptureResult(
        name=data.name, sessions=len(data.sessions), user_turns=user_turns,
        precision=precision, recall=recall, f1=_f1(precision, recall), by_rule=by_rule,
        per_session=describe(per_session), screened=screened, from_assistant=from_assistant,
        problems=tuple(problems),
    )


def check_capture_gates(
    result: CaptureResult, min_precision: float | None = None, min_recall: float | None = None
) -> list[str]:
    """Reasons the suite fails its thresholds. An empty list means it passes."""
    failures: list[str] = []
    for label, ratio_value, minimum in (
        ("precision", result.precision.value, min_precision),
        ("recall", result.recall.value, min_recall),
    ):
        if minimum is None:
            continue
        if ratio_value is None:
            failures.append(f"Gate failed: {label} is undefined, so {minimum:.3f} cannot be met.")
        elif ratio_value + 1e-9 < minimum:
            failures.append(
                f"Gate failed: {label} {ratio_value:.3f} is below the required {minimum:.3f}."
            )
    return failures