# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""The `amco eval` command group: run the benchmark, compare saved runs, list them.

Thin glue only. Running, scoring, saving, comparing and rendering all live in
amco.evaluation, and these commands never open the user's memory database.
"""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any, Callable, List, Optional

import typer

from ..config import eval_dir
from ..evaluation import (
    DEFAULT_K,
    FixtureError,
    RunError,
    SavedRun,
    check_gates,
    collect_meta,
    compare_runs,
    dumps_run,
    list_runs,
    load_fixtures,
    load_run_file,
    render_comparison,
    render_run,
    render_run_list,
    resolve_run,
    run_path,
    run_suite,
    save_run,
    select_queries,
    write_run_file,
    render_perf,
    run_perf,
    render_tune,
    run_tune,
    check_screening_gates,
    load_screening,
    render_screening,
    run_screening,
    check_capture_gates, 
    load_capture, 
    render_capture, 
    run_capture_suite,
)

from ..models import ModelError, OllamaEmbedder, get_embedder
from ..retrieval import MODES, RetrievalOptions

from .common import console, err_console

eval_app = typer.Typer(
    help="Measure retrieval quality on a fixed benchmark.", no_args_is_help=True
)

_NOTE_TIP = (
    'Tip: add --note with the git commit (for example --note "$(git rev-parse --short HEAD)") '
    "so this run can be traced to its code."
)


def handle_eval_errors(command: Callable[..., Any]) -> Callable[..., Any]:
    """Turn fixture and run-file problems into one clear message and exit code 1.

    Only these two error types are caught, so a genuine bug still shows a traceback.
    """

    @functools.wraps(command)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return command(*args, **kwargs)
        except (FixtureError, RunError) as exc:
            err_console.print(str(exc), markup=False, highlight=False)
            raise typer.Exit(code=1) from exc

    return wrapper


def _refuse_existing(path: Path, what: str, overwrite: bool) -> None:
    if path.exists() and not overwrite:
        raise RunError(f"{what} already exists ({path}). Choose another name, or pass --overwrite.")


def _preflight(save: Optional[str], out: Optional[Path], overwrite: bool) -> None:
    """Fail on a bad or taken name BEFORE spending time on a run."""
    if save is not None:
        _refuse_existing(run_path(save), f"A saved run named '{save}'", overwrite)
    if out is not None:
        _refuse_existing(Path(out), "The output file", overwrite)

def _retrieval_setup(
    mode: str,
    embed_model: Optional[str],
    min_vector_score: Optional[float],
    fusion: Optional[str],
    fts_min_ratio: Optional[float] = None,
    vector_margin: Optional[float] = None,
):
    """Turn the retrieval flags into options (and the embedder, for hybrid)."""
    mode = mode.strip().casefold()
    if mode not in MODES:
        raise typer.BadParameter(f"Unknown mode '{mode}'. Use fts or hybrid.", param_hint="--mode")
    if mode == "fts":
        extras = [
            name
            for name, value in (
                ("--embed-model", embed_model),
                ("--min-vector-score", min_vector_score),
                ("--fusion", fusion),
                ("--vector-margin", vector_margin),
            )
            if value is not None
        ]
        if extras:
            raise typer.BadParameter(
                f"{', '.join(extras)} only applies with --mode hybrid.", param_hint="--mode"
            )
        try:
            return RetrievalOptions(mode="fts", fts_min_ratio=fts_min_ratio or 0.0), None
        except ValueError as exc:
            raise RunError(str(exc)) from exc
    overrides: dict = {}
    if min_vector_score is not None:
        overrides["min_vector_score"] = min_vector_score
    if fusion is not None:
        overrides["fusion"] = fusion.strip().casefold()
    if fts_min_ratio is not None:
        overrides["fts_min_ratio"] = fts_min_ratio
    if vector_margin:  # 0 means off
        overrides["vector_margin"] = vector_margin
    try:
        embedder = OllamaEmbedder(model=embed_model) if embed_model else get_embedder()
        options = RetrievalOptions.from_config(mode="hybrid", embedder=embedder, **overrides)
    except (ModelError, ValueError) as exc:
        raise RunError(str(exc)) from exc
    return options, embedder

@eval_app.command("run")
@handle_eval_errors
def eval_run(
    fixtures: Optional[Path] = typer.Option(
        None, "--fixtures", help="Fixtures file (default: the packaged benchmark)."
    ),
    k: int = typer.Option(DEFAULT_K, "--k", min=1, help="Top-k cut-off for retrieval metrics."),
    tag: Optional[List[str]] = typer.Option(
        None, "--tag", help="Only run queries with this tag (repeatable)."
    ),
    save: Optional[str] = typer.Option(
        None, "--save", help="Save the run under this name in the eval folder."
    ),
    out: Optional[Path] = typer.Option(
        None, "--out", help="Also write the run to this file (for example a committed baseline)."
    ),
    overwrite: bool = typer.Option(
        False, "--overwrite", help="Replace an existing saved run or --out file."
    ),
    note: Optional[str] = typer.Option(
        None, "--note", help="Free text stored with the run, such as a git commit."
    ),
    verbose: bool = typer.Option(
        False, "--verbose", help="List every query that needs attention."
    ),
    as_json: bool = typer.Option(
        False, "--json", help="Print the run as JSON instead of tables."
    ),
    min_recall: Optional[float] = typer.Option(
        None, "--min-recall", min=0.0, max=1.0,
        help="Exit with code 1 if candidate recall@k is below this.",
    ),
    min_mrr: Optional[float] = typer.Option(
        None, "--min-mrr", min=0.0, max=1.0,
        help="Exit with code 1 if candidate MRR is below this.",
    ),
    mode: str = typer.Option(
        "fts", "--mode",
        help="Retrieval mode: fts or hybrid (hybrid needs the embedding model in Ollama).",
    ),
    embed_model: Optional[str] = typer.Option(
        None, "--embed-model", help="Embedding model for --mode hybrid (default: AMCO_EMBED_MODEL)."
    ),
    min_vector_score: Optional[float] = typer.Option(
        None, "--min-vector-score", min=0.0, max=1.0,
        help="Weakest cosine similarity a semantic match may have (hybrid only).",
    ),
    fusion: Optional[str] = typer.Option(
        None, "--fusion", help="How to combine text and semantic results: rrf or weighted (hybrid only)."
    ),
    fts_min_ratio: Optional[float] = typer.Option(
        None, "--fts-min-ratio", min=0.0, max=1.0,
        help="Drop full-text matches scoring below this share of the best match.",
    ),
    vector_margin: Optional[float] = typer.Option(
        None, "--vector-margin", min=0.0, max=1.0,
        help="Drop semantic matches more than this far below the best cosine (hybrid only).",
    ),
) -> None:
    """Run the benchmark through the real retrieval pipeline and report the results."""
    _preflight(save, out, overwrite)
    fixture_set = load_fixtures(fixtures)
    tags = list(tag) if tag else None
    try:
        select_queries(fixture_set, tags)
    except ValueError as exc:
        raise typer.BadParameter(str(exc), param_hint="--tag") from exc
    
    options, embedder = _retrieval_setup(mode, embed_model, min_vector_score, fusion, fts_min_ratio, vector_margin)

    suite = run_suite(fixture_set, k=k, tags=tags, options=options)
    run = SavedRun(
        collect_meta(
            tags=tags, note=note, retrieval=options,
            embed_model=embedder.name if embedder is not None else None,
        ),
        suite,
    )

    notices: list[str] = []
    if save is not None:  # saved before the gates, so a failing run is still recorded
        notices.append(f"Saved run '{save}' to {save_run(save, run, overwrite=overwrite)}")
    if out is not None:
        notices.append(f"Wrote run to {write_run_file(out, run)}")
    if notices and note is None:
        notices.append(_NOTE_TIP)

    if as_json:
        typer.echo(dumps_run(run), nl=False)
    else:
        console.print(render_run(run, name=save, verbose=verbose))
    notice_console = err_console if as_json else console
    for line in notices:
        notice_console.print(line, markup=False, highlight=False)

    failures = check_gates(suite.overall, min_recall, min_mrr)
    for message in failures:
        err_console.print(message, markup=False, highlight=False)
    if failures:
        raise typer.Exit(code=1)


@eval_app.command("compare")
@handle_eval_errors
def eval_compare(
    a: str = typer.Argument(..., help="Run before: a saved name or a file path."),
    b: str = typer.Argument(..., help="Run after: a saved name or a file path."),
    force: bool = typer.Option(
        False, "--force", help="Compare even if the runs used different fixtures."
    ),
    check: bool = typer.Option(
        False, "--check", help="Exit with code 1 unless the ship rule is met."
    ),
) -> None:
    """Compare two saved runs: metric changes and which queries flipped."""
    path_a, path_b = resolve_run(a), resolve_run(b)
    label_a, label_b = path_a.stem, path_b.stem
    if label_a == label_b:
        label_a, label_b = f"{label_a} (A)", f"{label_b} (B)"
    comparison = compare_runs(
        load_run_file(path_a), load_run_file(path_b), label_a, label_b, force=force
    )
    console.print(render_comparison(comparison))
    if check and comparison.ship_rule_ok is not True:
        reason = (
            "the runs used different fixtures, so it cannot be judged"
            if comparison.ship_rule_ok is None
            else "more than 1 net query was lost"
        )
        err_console.print(f"Ship rule not met: {reason}.", markup=False, highlight=False)
        raise typer.Exit(code=1)


@eval_app.command("list")
@handle_eval_errors
def eval_list() -> None:
    """List saved evaluation runs."""
    folder = eval_dir()
    console.print(render_run_list(list_runs(folder), folder))
    
    
@eval_app.command("perf")
@handle_eval_errors
def eval_perf(
    sizes: str = typer.Option("1000,5000,10000", "--sizes", help="Comma-separated collection sizes."),
    dim: int = typer.Option(1024, "--dim", min=2, help="Vector dimensions (Qwen3-Embedding-0.6B is 1024)."),
    queries: int = typer.Option(20, "--queries", min=1, help="Timed queries per size."),
    pool: int = typer.Option(20, "--pool", min=1, help="Candidates fetched per result list."),
    seed: int = typer.Option(7, "--seed", help="Seed for the synthetic data."),
) -> None:
    """Time retrieval on synthetic collections (no Ollama): full-text, vector scan and hybrid."""
    try:
        counts = [int(part) for part in sizes.split(",") if part.strip()]
        rows = run_perf(
            counts, dim=dim, queries=queries, pool=pool, seed=seed,
            progress=lambda message: console.print(message, markup=False),
        )
    except ValueError as exc:
        raise typer.BadParameter(str(exc), param_hint="--sizes") from exc
    console.print(render_perf(rows))
    

@eval_app.command("tune")
@handle_eval_errors
def eval_tune(
    fixtures: Optional[Path] = typer.Option(
        None, "--fixtures", help="Fixtures file (default: the packaged benchmark)."
    ),
    k: int = typer.Option(DEFAULT_K, "--k", min=1, help="Top-k cut-off for retrieval metrics."),
    top: int = typer.Option(5, "--top", min=1, max=50, help="How many of the best settings to show."),
    mode: str = typer.Option("fts", "--mode", help="Retrieval mode: fts or hybrid."),
    embed_model: Optional[str] = typer.Option(
        None, "--embed-model", help="Embedding model for --mode hybrid (default: AMCO_EMBED_MODEL)."
    ),
) -> None:
    """Try a grid of ranking weights: scored on the train split, checked on dev. Applies nothing."""
    fixture_set = load_fixtures(fixtures)
    options, _ = _retrieval_setup(mode, embed_model, None, None)
    result = run_tune(
        fixture_set, options=options, k=k, top=top,
        progress=lambda message: console.print(message, markup=False),
    )
    console.print(render_tune(result))
    

@eval_app.command("screening")
@handle_eval_errors
def eval_screening(
    fixtures: Optional[Path] = typer.Option(
        None, "--fixtures", help="Screening cases file (default: the packaged cases)."
    ),
    verbose: bool = typer.Option(
        False, "--verbose", help="List every missed secret and false positive."
    ),
    min_detection: Optional[float] = typer.Option(
        None, "--min-detection", min=0.0, max=1.0,
        help="Exit with code 1 if the detection rate is below this.",
    ),
    max_false_positive: Optional[float] = typer.Option(
        None, "--max-false-positive", min=0.0, max=1.0,
        help="Exit with code 1 if the false-positive rate is above this.",
    ),
) -> None:
    """Measure secret screening on labeled strings. Opens no database."""
    result = run_screening(load_screening(fixtures))
    console.print(render_screening(result, verbose=verbose))
    failures = check_screening_gates(result, min_detection, max_false_positive)
    for message in failures:
        err_console.print(message, markup=False, highlight=False)
    if failures:
        raise typer.Exit(code=1)
    

@eval_app.command("capture")
@handle_eval_errors
def eval_capture(
    fixtures: Optional[Path] = typer.Option(
        None, "--fixtures", help="Capture transcripts file (default: the packaged transcripts)."
    ),
    cap: Optional[int] = typer.Option(
        None, "--cap", min=1, help="Proposals per session (default: the built-in 5)."
    ),
    verbose: bool = typer.Option(
        False, "--verbose", help="List every missed turn and false positive."
    ),
    min_precision: Optional[float] = typer.Option(
        None, "--min-precision", min=0.0, max=1.0, help="Exit with code 1 if precision is below this."
    ),
    min_recall: Optional[float] = typer.Option(
        None, "--min-recall", min=0.0, max=1.0, help="Exit with code 1 if recall is below this."
    ),
) -> None:
    """Measure rule-based capture on labeled transcripts. Opens no database and no model."""
    result = run_capture_suite(load_capture(fixtures), cap=cap)
    console.print(render_capture(result, verbose=verbose))
    failures = check_capture_gates(result, min_precision, min_recall)
    for message in failures:
        err_console.print(message, markup=False, highlight=False)
    if failures:
        raise typer.Exit(code=1)