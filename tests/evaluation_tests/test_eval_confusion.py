# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

# for _plain helper purposes: '│' <- unicode box drawing character.

import io

from rich.console import Console

from amco.evaluation import (
    FixtureQuery,
    Observation,
    SavedRun,
    build_suite_result,
    collect_meta,
    render_run,
    score_query,
)

def _plain(text: str) -> str: 
    return " ".join(text.replace("│", " ").split())

def _result(id: str, expect_kind: str | None, got: str):
    observation = Observation(
        kind=got, wants_history=False, borrowed=False, depth=5, search_text="q",
        candidates=(), selected=(), skipped=(), conflicts=(),
        memory_tokens=0, prompt_tokens=0, retrieval_ms=0.0, total_ms=0.0,
    )
    query = FixtureQuery(id=id, query=id, tags=("negative",), split="train", expect_kind=expect_kind)
    return score_query(query, observation, 5)


def _text(run) -> str:
    console = Console(file=io.StringIO(), width=200, force_terminal=False, color_system=None)
    console.print(render_run(run))
    return console.file.getvalue()


def test_the_confusion_table_counts_label_against_choice():
    results = [
        _result("a", "chitchat", "chitchat"),
        _result("b", "chitchat", "statement"),
        _result("c", "question", "question"),
    ]
    out = _text(SavedRun(collect_meta(), build_suite_result("fx", "f" * 64, 5, results)))
    assert "Classifier confusion" in out
    lines =[_plain(line) for line in out.splitlines()]
    chitchat_row = next(line for line in lines if line.startswith("chitchat"))
    assert chitchat_row.split()[1:] == ["1", "0", "1"]  # chitchat, question, statement columns


def test_no_labels_means_no_confusion_table():
    results = [_result("a", None, "question")]
    out = _text(SavedRun(collect_meta(), build_suite_result("fx", "f" * 64, 5, results)))
    assert "Classifier confusion" not in out