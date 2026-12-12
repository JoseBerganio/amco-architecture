# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

import pytest
from support.fakes import FakeEmbedder

from amco.config import DEFAULT_EMBED_QUERY_INSTRUCTION
from amco.evaluation import SavedRun, collect_meta, dumps_run, loads_run, parse_fixtures, run_suite
from amco.retrieval import RetrievalOptions

pytestmark = pytest.mark.usefixtures("clean_env")


def _options() -> RetrievalOptions:
    return RetrievalOptions(mode="hybrid", embedder=FakeEmbedder(), min_vector_score=0.5)


def test_a_hybrid_run_records_the_instruction_and_a_plain_run_does_not():
    assert collect_meta(retrieval=_options(), embed_model="m").embed_instruction == (
        DEFAULT_EMBED_QUERY_INSTRUCTION
    )
    assert collect_meta().embed_instruction is None


def test_a_changed_instruction_is_recorded(monkeypatch):
    monkeypatch.setenv("AMCO_EMBED_QUERY_INSTRUCTION", "Find the answer")
    assert collect_meta(retrieval=_options(), embed_model="m").embed_instruction == "Find the answer"


def test_the_instruction_survives_a_round_trip():
    fixtures = parse_fixtures({
        "name": "tiny",
        "memories": [{"key": "db", "content": "The project database is SQLite"}],
        "queries": [{"id": "q", "query": "Which datastore holds our records?", "expect": ["db"],
                     "tags": ["paraphrase"], "split": "train"}],
    })
    options = _options()
    run = SavedRun(
        collect_meta(retrieval=options, embed_model="fake-embed"), run_suite(fixtures, options=options)
    )
    assert loads_run(dumps_run(run)) == run