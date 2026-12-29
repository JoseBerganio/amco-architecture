# AMCO Sprint Plan: v0.6 to v1.0

Status: in progress (v0.7.0 released; Sprint 14 merged; Sprint 15 in progress)
Last updated: 2026-12-16
Starting point: v0.5.0 (modular release, tagged)
Target: v1.0.0

---

## 1. Goal of v1.0

AMCO v1.0 is the first release where the memory system works end to end and its quality is measured, not assumed.

| Feature | Priority | v1.0 outcome |
|---|---|---|
| Memory systems | Important | Real Working, Persistent and Long-Term memory. LTM holds session summaries and archived history, with defined promote and archive rules. |
| Retrieval | Important | Hybrid FTS5 plus optional embeddings, tuned ranking, follow-ups that use assistant turns, and a better task classifier. |
| Evaluation | Important | A benchmark, `amco eval`, and metrics (recall@k, MRR, memory tokens, latency). |
| Capture | Important | Proposed memories go to an inbox, are screened for secrets, and need user approval. |
| Conflicts | Standard | Classified as update, correction, exception or unresolved, with a resolution flow. |
| Maintenance | Standard | Near-duplicates in `review`, consolidation of related memories, summaries of dropped turns. |

AMCO only has to be worth a try. A measured result slightly below the original vision is shippable. An unmeasured result is not.

### Deferred to 1.1 and later

- Multi-runtime support and `amco models`
- Project scoping (memory namespaces)
- Backup, export and import commands (only the automatic pre-migration copy is in 1.0)
- TOML configuration, `amco config` and `amco stats`
- `amco doctor`
- Local API (FastAPI) and browser dashboard
- Coding-session support, multi-user support
- Rolling in-prompt summaries of dropped turns (1.0 only summarizes dropped turns into LTM proposals)
- A SQLite vector extension or numpy-based vector search (1.0 uses plain stored vectors)

---

## 2. Versioning

| Change | Version bump |
|---|---|
| A feature series is finished and released | Minor (0.6, 0.7, 0.8, 0.9) |
| Fix only, no new features, no schema change | Patch (0.6.1) |
| Release candidate | Git tag `v1.0.0-rc.1`, written `1.0.0rc1` in `pyproject.toml` (PEP 440) |
| Final release | `1.0.0` |

- Sprints inside a version are not tagged. Each lives on its own `sprint-N` branch (CI already runs on `sprint-*`, so `sprint-12a` works too) and merges to `main`.
- `__version__` in `src/amco/__init__.py` and `version` in `pyproject.toml` change only at release time, together.
- After 1.0: patch for fixes, minor for additive features and automatic migrations, major for anything breaking.

---

## 3. Flexible sprints

- Every version lists its planned sprints plus a reserve slot.
- A sprint that grows too big is split with letter suffixes (12 becomes 12a, 12b, 12c) so numbering never shifts.
- A feature that proves larger than expected gets more sprints inside its version. A version is released when its release criteria (section 8) are met, not when the planned sprints run out.
- Every split or addition goes in the change log (section 11) with the reason.
- Only deferred scope can move between versions, and only by a recorded decision.

---

## 4. Working agreements

### 4.1 Rules for every sprint

- Every sprint produces something demonstrably working, even if small.
- Work on a `sprint-N` branch and push it first. Never commit straight to `main`.
- All code is delivered in chat with explicit where-to-edit instructions and the design reason for each choice.
- Tests pass without Ollama. The chat model and the embedder are mocked.
- CI is green on Ubuntu and Windows, Python 3.11 and 3.13, before merging.
- `DEV_PROGRESS.md` is legacy (Sprints 1 to 9, releases 0.1 to 0.5) and is never edited again. `PROGRESS.md` is the per-sprint log from 0.6 onward. Detailed task records stay in this local `SPRINT.md`. README changes only when requested.
- Every new module gets an entry in `RANKS` in `tests/test_architecture.py` in the same commit. A module may import only modules with a lower rank, so give a new module a rank just above what it imports. Only relative order matters, so renumber freely.
- From Sprint 11 on, any sprint that touches retrieval or ranking runs `amco eval run` before and after, and records the difference in the sprint review.
- New tests live in `tests/<area>_tests/` (ame_tests, storage_tests, models_tests, semantic_tests, cli_tests, config_tests, evaluation_tests, retrieval_tests, fusion_tests, contract_tests). Shared fakes live in `tests/support/`, shared fixtures in `tests/conftest.py`. pytest runs with `--import-mode=importlib` and `tests/` on `pythonpath`. Old flat tests stay in `tests/` until migrated by hand.
- New source and test files carry the MIT SPDX header (`SPDX-FileCopyrightText: 2026 Jose Berganio`, `SPDX-License-Identifier: MIT`).

### 4.2 Standard close-out (the last tasks of every sprint)

- [ ] `pytest` passes locally and CI is green on the branch
- [ ] Demo commands run manually and behave as described
- [ ] Acceptance criteria checked one by one
- [ ] Unfinished work written down in `SPRINT.md`
- [ ] `PROGRESS.md` section for the sprint is complete (added, changed, fixed, tests, acceptance, what is next)
- [ ] Pull request opened, reviewed against the criteria, merged to `main`

### 4.3 Planned contract changes

The 0.5.0 contract tests pin the CLI tree, the schema and the storage SQL to v0.2.0 snapshots. That was right for a refactor. From 0.6 on they change on purpose.

- Regenerate a snapshot only inside the sprint that causes the change, with the reason in the commit message.
- Read the snapshot diff before committing. Never regenerate just to get a green test.
- Rename the "v0.2.0" wording in the contract tests to the version that introduced the change.
- Sprint 10 keeps copies of the old snapshots in `tests/snapshots/legacy/`, which the Sprint 18 upgrade tests use.

### 4.4 Planned layering changes (`RANKS`)

| Sprint | New module | Imports from (must rank lower) |
|---|---|---|
| 10a | `storage.schema`, `storage.backup` | stdlib only (rank 2, same as `storage.text`) |
| 10b | `evaluation` | `ame`, `storage`, `working`, `config` (rank 9, above `ame` and `lifecycle`, same as `engine`; `cli` at 10 imports it) |
| 11 | summaries | working at run time; models for typing only (rank 2) |
| 12a | `storage.vecmath` (rank 2, stdlib only), `storage.vectors` (rank 5), `semantic` (rank 8) | `storage`, `models`, `config` |
| 12b | `fusion` (rank 1, pure), `retrieval` (rank 8) | `storage`, `models`, `ranking`, `config`, `fusion`. `ame` moves to 9, `evaluation` and `engine` to 10, `cli` to 11 |
| 14 | `screening` (rank 1) | stdlib only |
| 14 | `storage.proposals` (rank 6) | `screening`, `storage.db`, `storage.memories`, `storage.hygiene`, `storage.text` |
| 15 | `capture` (rank 8), `session_summary` (rank 8) | `screening`, `storage`, `summaries`, `working`, `config`. The model is passed in, never imported. |
| 16 | `storage.conflicts`, `conflicts` | `storage`, `storage.text`, `ranking` |

---

## 5. Ship rules for measured features

- **Embeddings (Sprint 12):** kept if not worse than the FTS5 baseline by more than a tolerance set once the baseline exists (suggested starting point: no more than 0.02 lower on overall recall@5 and MRR, and a visible gain on the paraphrase subset). If they miss, they ship optional and off by default. If they cannot be made stable on Windows and Ubuntu, they move to 1.1. The comparison baseline for 12b is benchmarks/release-0.6.0.json (55 queries, candidate hits 34/45, MRR 0.756), not fts-baseline-0.6.json (47 queries).
- **Tuned weights and classifier (Sprint 13):** replace current defaults only if the benchmark improves on held-out queries, not only on the queries used for tuning.
- **Capture, conflicts, maintenance:** judged by whether they work and are safe, with precision recorded. They always propose and never silently write or delete.
- **Counting rule for every ship decision (decided in 10a):** judged by individual queries, with no more than 1 net query lost overall. Reports always show raw counts (for example `37/47`) next to any percentage. With 47 queries, one query is about 2 points, so percentages alone mislead.  
- **Outcome (12b):** hybrid with RRF and a 0.40 cosine floor met the rule against `benchmarks/release-0.6.0.json`: candidate hits 45/45 (34/45 before), all ten paraphrase queries found, noise 1 of 10 (the known `chat-04` classifier miss). It ships optional; `fts` stays the default. The committed run is `benchmarks/hybrid-0.7.json`.

---

## 6. Roadmap overview

| Version | Theme | Planned sprints |
|---|---|---|
| 0.6 | Measure and structure | 10 (10a, 10b), 11 (11a, 11b), reserve |
| 0.7 | Retrieval | 12 (12a, 12b, 12c), 13, reserve |
| 0.8 | Capture | 14, 15, reserve |
| 0.9 | Conflicts and maintenance | 16, 17, reserve |
| 1.0 | Release | 18, reserve |

---

## 7. Sprint details

# v0.6: Measure and structure

## Sprint 10: Evaluation harness, schema versioning, safe migrations

**Branch:** `sprint-10`

**Objective:** make quality measurable and schema changes safe, before anything else changes.

### Design decisions (settle first)

- **D1 Fixture format.** One JSON file. Memories are referenced by a stable `key`, never a database ID. Expiry is written as `expires_in_days` (relative to the run date, negative means already expired), never as an absolute date, so fixtures never rot.
- **D2 Where it lives.** New package `src/amco/evaluation/`: `fixture_types.py` (data), `fixture_parse.py` (validation), `fixtures.py` (loading and hashing), `metrics.py`, `runner.py`, `store.py`, `report.py`. Data files live in `evaluation/datasets/` (not `fixtures/`, which would shadow `fixtures.py`). CLI group in `src/amco/cli/evaluation.py`.
- **D3 What is measured.** Two views per query: the ranked candidates (retrieval quality, not subject to `forbid`) and the memories actually selected for the prompt (what the model sees, where `forbid` applies).
- **D4 Default k.** 5, which matches `DEFAULT_DEPTH`.
- **D5 Migration design.** `PRAGMA user_version` holds the schema version. Version 0 means "unversioned" (every 0.1 to 0.5 database). Migration 1 upgrades any unversioned database to the current 0.5 schema.
- **D6 Where baselines are kept.** The committed baseline result lives in `benchmarks/` in the repo. Ad hoc runs are saved under the local eval directory.
- **D7 Split.** Sprint 10 is split into 10a (S10-01 to S10-10, S10-26 to S10-29 for the storage parts: schema, backup, migrations) and 10b (fixtures, metrics, runner, store, report, CLI, baseline).
- **D8 Metric conventions.** Undefined is `None`, never 0 or 1, so negative queries drop out of recall, MRR and precision. A "hit" means every expected key is in the top k. Precision divides by results returned, not by k. Repeated keys count once. Rates are `Ratio` objects that always print raw counts.
- **D9 `forbid`.** Queries have an optional `forbid` list of keys that must not be selected. Without it, the `superseded`, `expired` and `duplicate` tags could only prove the right memory appeared.
- **D10 Freeze.** Fixtures are frozen at the end of 10b for the 0.6 version. Any later change needs a recorded re-baseline. After v1.0 the set is re-evaluated using paraphrased versions of real chat history.
- **D11 Split labels.** Every query is tagged `train` or `dev` now (about 30% dev), before anyone sees results, so Sprint 13's overfitting guard is honest and needs no re-baseline.

### Tasks

**10b delivery steps**

| Step | Tasks | Result |
|---|---|---|
| 1 | S10-11 to S10-14, `RANKS` | Fixtures load and validate; dataset packaged |
| 2 | S10-15, S10-16 | Pure metrics; `db_path` on the AME |
| 3 | S10-17 to S10-19 | `build_database()` and `run_suite()` produce numbers |
| 4 | S10-20 to S10-22 | Store, compare, report |
| 5 (5a, review, 5b) | S10-23 to S10-25, S10-27, S10-30, S10-31 | `amco eval` CLI, CI smoke step, label review, committed baseline |

**Setup**
- [x] S10-01 Create `sprint-10` from an up-to-date `main`. Run `pytest` and note the passing count (record it in PROGRESS.md).
- [x] S10-02 Housekeeping: in `tests/test_storage_modules.py` the last test is indented inside `test_package_init_only_re_exports`, so pytest never collects it. Un-nest it and run it. If it fails, record why instead of fixing it in this sprint.
- [x] S10-03 Copy `tests/snapshots/schema_fingerprint.json`, `storage_operations.json` and `cli_structure.json` into `tests/snapshots/legacy/` with a `_v0.5.0` suffix before anything is regenerated. Done in 10a (snapshots are in tests/snapshots/legacy/).


**Schema versioning and migrations**
- [x] S10-04 Create `src/amco/storage/schema.py` with `SCHEMA_VERSION = 1`, an ordered `MIGRATIONS` list (version, description, function taking a connection), `current_version(conn)` and `migrate(conn)`.
- [x] S10-05 Move the body of `db._migrate` into migration 1 unchanged. Keep the ALTER order identical (`updated_at`, `memory_type`, `confidence`, `use_count`, `superseded_by`, `superseded_at`, `expires_at`, `last_used_at`) so the fresh-database schema fingerprint stays byte-identical.
- [x] S10-06 Rewrite `db.connect`: note whether the `memories` table already existed, create the base table if needed, read `user_version`, run pending migrations, then `_ensure_fts`. Leave `_ensure_fts` outside the numbered migrations because FTS5 availability is detected at run time and `executescript` commits implicitly.
- [x] S10-07 Add `SchemaError` (a plain `Exception`, not `RuntimeError`, so chat does not label it a model error). If `user_version` is higher than `SCHEMA_VERSION`, raise it with a message telling the user the database was made by a newer AMCO. Re-export it from `amco.storage`.
- [x] S10-08 Run each migration inside an explicit transaction and set `user_version` in the same transaction. Roll back on error. Prove this with a deliberately failing migration in a test (confirm `user_version` and the data are unchanged afterward).
- [x] S10-09 Pre-migration backup: when the file existed, the `memories` table existed, and a migration is pending, copy the database with `sqlite3.Connection.backup()` to `<name>.bak-v<old version>` next to it. Never overwrite an existing backup (add a timestamp suffix instead). No copy for fresh databases or when nothing is pending.
- [x] S10-10 Surface `SchemaError` cleanly: add a small decorator in `cli/common.py` that prints the message to `err_console` and exits with code 1, apply it to commands that open the database, and add an `except SchemaError` branch in the chat loop.

**Evaluation fixtures**
- [x] S10-11 Fixture layer in three modules: `fixture_types.py` (frozen dataclasses, closed tag set, `FixtureError`), `fixture_parse.py` (validation), `fixtures.py` (`load_fixtures(path=None)`, `canonical_json()`, `fixture_hash()`). The hash covers memories and queries only, not `name` or `description`.
  - Memory fields: `key`, `content`, `category`, `memory_type`, `confidence`, `age_days`, `expires_in_days`, `supersedes` (a key), `use_count`.
  - Query fields: `id`, `query`, `expect`, `forbid`, `history`, `turns`, `task`, `tags`, `expect_kind`, `split`.
- [x] S10-12 Validation collects every problem and reports them together with locations (`queries[7] (id 'hist-02')`). Covers duplicate keys and ids, empty content, unknown keys in `expect`, `forbid` or `supersedes`, bad types, negative `age_days`, non-integer `expires_in_days`, unknown fields and tags, and labels that can never be satisfied (expecting a superseded or expired memory, `supersedes` pointing forward, two memories superseding the same one).
- [x] S10-13 `evaluation/datasets/default.json`: 30 memories and 47 queries (14 `dev`), 10 paraphrase queries, tags `exact`, `stem`, `multi-term`, `paraphrase`, `followup`, `assistant-followup`, `history`, `superseded`, `expired`, `duplicate`, `conflict`, `negative`, `chitchat`. A test proves paraphrase queries share no crudely stemmed terms with their targets. Two deliberate known misses: `follow-05` (topic only in an assistant reply, a Sprint 13 target) and `chat-04` ("okay cool", not matched by the greeting regex). Sprint 11 adds the `ltm` tag.
- [x] S10-14 Packaging: `[tool.setuptools.package-data]` with `amco = ["evaluation/datasets/*.json"]` in `pyproject.toml`, loaded via `importlib.resources`, with a test that checks the declaration and the packaged file.

**Metrics and runner**
- [x] S10-15 `evaluation/metrics.py` (standard library only, enforced by a test): `recall_at_k`, `is_hit`, `reciprocal_rank`, `precision_at_k`, `forbidden_hits`, `has_false_inclusion`, `percentile`, `mean_defined`, `describe`, and the `Ratio` type. Conventions are in D8.
- [x] S10-16 Optional trailing `db_path` on `ame.retrieve()` and `ame.prepare()`, passed to `search_memories`. Default behavior and storage SQL unchanged (contract snapshots stay identical). `engine.answer()` deliberately does not get it: the harness bypasses `answer()`, and Sprint 12 replaces the argument with `RetrievalOptions`.
- [x] S10-17 `evaluation/runner.py`, `build_database(fixtures, path)`: create memories with `add_memory`, resolve `supersedes` keys, and backdate `created_at` and `updated_at` from `age_days` with a documented `UPDATE` through `storage.session`. Return a `{key: id}` map.Delivered in five modules instead of one: results.py` (data), `scoring.py`, `aggregate.py` (both pure), `build.py` (database), `runner.py` (the only module that calls the AME).`
- [x] S10-18 `run_suite(fixtures, k, db_path=None)`: for each query create a fresh `WorkingMemory` (seed `turns` and `task`), call `ame.prepare`, map candidate and selected IDs back to keys, and record kind, memory tokens, prompt tokens, retrieval ms and total ms. Never call `ame.finish`, so `use_count` stays untouched and runs are repeatable. Candidate metrics are cut at k; selected-memory metrics judge the whole selected list; \forbid` applies to the selected view only; `tags` filters queries only, never memories; `db_path=None` uses a temporary database, a given path must be absent or empty.`
- [x] S10-19 Aggregate overall and per tag: recall@k and MRR for candidates and for selected memories, false-inclusion rate, classifier accuracy when `expect_kind` is present, mean and max memory tokens, and latency mean, p50 and p95.

**Storing and comparing runs**
- [x] S10-20 `config.py`: `eval_dir()` (`AMCO_EVAL_DIR`, default `<database folder>/eval`) and `set_amco_variables()` (names of set `AMCO_*` variables, never values).
- [x] S10-21 Run store in separate modules: `run_record.py` (types), `metadata.py`, `serialize.py` (pure), `store.py` (files). Saved runs hold per-query results; summaries are recomputed on load. Names match `[A-Za-z0-9][A-Za-z0-9._-]{0,63}` and must not end in `.json` (a tightening of the original rule: no `.`, `..` or hidden names). Saves are atomic, UTF-8, LF line endings, and refuse existing names unless overwrite is set. Metadata records version, Python, platform, SQLite, FTS5 availability, mode, ranking weights, half-life, context and follow-up settings, AME depths, tag filter, names of set `AMCO_*` variables, UTC time and an optional note.
- [x] S10-22 `compare.py` (pure) and `report.py` (Rich, Text cells only). Compare refuses different fixture hashes unless forced, lists settings that differ, reports flips in four views (candidates, selected, forbid, noise), and judges the ship rule on both hit views (at most 1 net query lost in each). Reports always show raw counts beside percentages.

**CLI**
- [x] S10-23 `cli/evaluation.py` (thin glue) with `eval run [--fixtures] [--k] [--tag] [--save] [--out] [--overwrite] [--note] [--verbose] [--json] [--min-recall] [--min-mrr]`, `eval compare A B [--force] [--check]` and `eval list`. Gates live in `evaluation/gates.py` and judge the candidates view; an undefined metric fails its gate. `run` preflights names, saves before gating, and `--json` prints pure JSON. `compare --check` exits 1 unless the ship rule is met (not judged counts as not met).
- [x] S10-24 Register the group in `cli/__init__.py` with `app.add_typer(eval_app, name="eval")`.
- [x] S10-25 Add a CI smoke step after the non-editable install: run `amco eval run` (FTS only, no Ollama). No thresholds yet. Set \--min-recall` and `--min-mrr` in CI after the baseline exists (suggested: 10 points below the committed candidate recall, so about 0.60).`

**Architecture and contracts**
- [x] S10-26 `storage.schema` and `storage.backup` added to `RANKS` in 10a; `evaluation` added at rank 9 in 10b Step 1.
- [x] S10-27 Regenerate `storage_operations.json` and `cli_structure.json` deliberately. Expect the per-connect statement list to change: `PRAGMA table_info` and the `UPDATE ... updated_at` statement no longer run on every connect, and a `PRAGMA user_version` read appears. Update `test_command_names_and_order_are_stable` for the new group and its position (read the regenerated snapshot rather than guessing the order). (storage parts in 10a; CLI snapshot regenerated in 10b 5a: adds the \eval` group only).
- [x] S10-28 Verify `schema_fingerprint.json` is unchanged. `user_version` lives in the database header, not in `sqlite_master`, so a changed fingerprint means a bug.
- [x] S10-29 Update the public-surface contract tests with the new names (`SchemaError`, evaluation functions).

**Baseline and docs**
- [x] S10-30 Baseline `benchmarks/fts-baseline-0.6.json` committed (dataset hash `12b8330f241d`, k=5, FTS5, no `AMCO_*` settings). Headline: candidate hits 27/38 (71.1%), recall 0.711, MRR 0.711, selected precision 0.598, classifier 16/17, forbidden selected 0/4, false inclusion 0/9, history labels 47/47. `tests/test_eval_baseline.py` freezes the dataset to the newest FTS baseline in `benchmarks/` (re-baselining means adding a newer file) and guards current retrieval against it.
- [x] S10-31 How to extend the fixtures:
  1. Add the memory to `memories` in `evaluation/datasets/default.json` (stable lowercase `key`, never an ID; define a superseded memory before the one that replaces it).
  2. Add queries with `expect` (keys that should be retrieved) and, where absence matters, `forbid` (keys that must not reach the prompt). A query that expects nothing must be tagged `negative` or `chitchat`, or give `forbid`.
  3. Tag every query from the closed set in `fixture_types.py` (`KNOWN_TAGS`); add a new tag there first. Assign `train` or `dev` (about 30% dev) before looking at results.
  4. A `paraphrase` query must share no stemmed word with its target's content or category (the FTS5 index covers both). `test_eval_dataset_design.py` proves it with a real run.
  5. `turns` must start with a user turn.
  6. Run `pytest tests/test_eval_fixtures.py tests/test_eval_dataset_design.py`.
  7. After the freeze, any edit changes the dataset hash and fails `test_eval_baseline.py`. Re-baseline deliberately: `amco eval run --save <name> --out benchmarks/<name>.json --note "<git hash>"`, keep the old file as history, and add a change-log entry.

### Tests to add

- `tests/test_eval_metrics.py`: recall, MRR and precision edge cases (empty expected, duplicates, k larger than results), percentile maths.
- `tests/test_eval_fixtures.py`: every validation error, the packaged fixtures load, every `expect` key exists, hash is stable.
- `tests/test_eval_runner.py`: a tiny fixture end to end with exact expected numbers, superseded and expired memories never returned, `use_count` untouched after a run, FTS-fallback path.
- `tests/test_eval_store.py`: save, load, compare, bad names rejected, mismatched hash refused.
- `tests/test_migrations.py`: fresh database ends at the latest version, an unversioned Sprint 1 database migrates with its data, reopening does nothing, backup created exactly once and not for fresh databases, a newer-version database raises `SchemaError`, a failing migration rolls back.
- `tests/test_cli_eval.py`: `eval run` with a tiny `--fixtures` file, `--save` and `compare`, `--min-recall` exit code.
- `tests/test_ame_db_path.py`: the given database is used and the configured one is never opened, chitchat still skips retrieval, `prepare` alone never counts usage, default behavior unchanged.
- `tests/test_backup.py` and `tests/test_cli_schema.py` (delivered in 10a).
- Delivered in 10b: `test_eval_fixtures.py`, `test_eval_metrics.py`, `test_eval_scoring.py`, `test_eval_aggregate.py`, `test_eval_build.py`, `test_eval_runner.py`, `test_eval_config.py`, `test_eval_metadata.py`, `test_eval_serialize.py`, `test_eval_store.py`, `test_eval_compare.py`, `test_eval_report.py`, `test_eval_gates.py`, `test_cli_eval.py`, `test_eval_dataset_design.py`, `test_eval_baseline.py`.

### Acceptance criteria

1. `amco eval run` prints recall@k, MRR, tokens and latency, overall and per tag, and can save the run.
2. `amco eval compare` shows metric deltas and which queries flipped.
3. A 0.2 to 0.5 database migrates to versioned schema 1 without losing data.
4. A backup copy is made before a real migration and not when nothing changes.
5. The FTS5 baseline is committed and recorded in PROGRESS.md.
6. The schema fingerprint is unchanged, and the other changed snapshots were regenerated deliberately.
7. Tests pass without Ollama, and CI is green on all four combinations.

Criteria 3 and 4 were closed by Sprint 10a. Criteria 1, 2, 5 and 6 were closed by Sprint 10b. Criterion 7 was closed when CI went green on all four combinations on the merge commit.

**Demo:** `amco eval run --save baseline`, then `amco eval run --verbose` and read the paraphrase misses.

**Out of scope:** embeddings, tuning, new memory columns.

---

## Sprint 11: Memory systems (a real LTM)

**Branches:** `sprint-11a-ltm-data-model` (storage, chat commands, retrieval, CLI, LTM fixtures), then `sprint-11b-model-drafted-summaries` (lifecycle rules, model-drafted summaries). v0.6.0 is released after 11b.

**Objective:** turn Persistent and Long-Term memory from one type flag into two systems with different jobs and clear rules.

**Split Table**
| Part | Tasks |
|---|---|
| 11a | Done: S11-01 to S11-08, S11-08a, S11-11 to S11-21, S11-02a |
| 11b | S11-09, S11-10 (done), then release v0.6.0|

### Design decisions (settle first)

- **K1 Kinds.** `kind` is one of `fact` (a stable statement), `summary` (a condensation of a session or period) and `record` (a completed task or decision log). Archiving stays a tier move (`memory_type`), as in `lifecycle.apply_finding`.
- **K2 Storage.** Same `memories` table plus new columns: `kind` (NOT NULL DEFAULT `'fact'`), `source_session`, `period_start`, `period_end`. Search and ranking stay unchanged.
- **K3 Movement rules.** One table, documented in code and tested arrow by arrow:

| Move | Trigger | Who decides |
|---|---|---|
| WM to PM | `/remember` | User |
| WM to LTM | `/summary` or `/summarize` (kind `summary`) | User |
| PM to LTM | `review` archives persistent **facts** idle 90 days | User approves with `--apply` || LTM to PM | `review` promotes long-term `fact` memories used 5 or more times and still active | User approves with `--apply` |
| LTM to WM | Retrieval (history cues lift the long-term demotion) | AME |

- **K4 Promotion and archive scope.** Summaries and records are never promoted or archived by `review`. They change tier only through an explicit `memory update --type`. This keeps session summaries out of the stable-facts tier and keeps a summary you promoted from being archived again behind your back.
- **K5 Session identity.** Each `WorkingMemory` gets a `session_id` and `started_at`. `/clear` starts a new session.
- **K6 Summary tier.** Summaries and records default to `long_term`.
- **K7 Meaning of `source`.** `source` says who or what produced the memory: `user` (CLI `memory add`), `chat` (a chat slash command typed by the user), `summary` (drafted by the model, 11b). It is not the same as `kind`. Later sprints extend `VALID_SOURCES`.
- **K8 Tier default.** `add_memory(memory_type=None)` resolves from the kind: `summary` and `record` become `long_term`, `fact` becomes `persistent`. An explicit type always wins. The `--type` CLI default changes from `persistent` to none (the CLI snapshot changes).
- **K9 Migration 2 is idempotent**, like migration 1: it adds only the columns that are missing. A database stamped back to version 0 may already have them.
- **K10 Regression gate method (superseded by K14 and K15).** First plan: judge by the flip list with `compare --force`, because adding `ltm` fixtures changes the hash.
- **K11 Only facts move by rule.** `lifecycle.review` applies the archive and promote rules to `kind == 'fact'` only. Expiry and supersession cleanup still apply to every kind.
- **K12 Summary category.** `/summary` saves with category `session`. The category is indexed by FTS5, so a category such as `summary` would make every query containing that word match every summary.
- **K13 Summary size limit.** A summary may use at most half of the effective memory budget (`min(AMCO_MEMORY_TOKENS, usable context / 2)`). A larger memory is skipped by `select_within_budget` and would silently never be retrieved, so `/summary` refuses it at write time with a clear message.
- **K14 Regression gate (refines K10).** The committed `benchmarks/fts-baseline-0.6.json` is the pre-Sprint-11 reference (it lives in the repo, unlike the local `pre-sprint-11` run). Step 5 adds a test that runs the new dataset and asserts zero flips, against that baseline, for every query id present in both and not tagged `ltm`. The same test is the automated form of S11-20.
- **K15 Stable hash.** `canonical_json` leaves a new optional fixture field out while it holds its default, so the hash of a dataset that does not use the field, and its committed baseline, is unchanged.
- **K16 Label date.** The day in a summary's prompt label comes from the period start. A multi-day period shows both ends.
- **K17 One size rule.** `memory add --kind summary` and `/summary` both go through `check_summary` (and `/summarize` will in 11b).
- **K18 Draft confidence.** A model-drafted summary is saved with source `summary` and confidence 0.8 (`DRAFT_CONFIDENCE`), because a 3B model wrote it and the user only skimmed it. `memory update <id> --confidence 1` raises it.
- **K19 Approval.** `/summarize` shows the draft and asks y, n or e. Anything else, end of input or Ctrl+C discards. An edited version is the user's own text: source `chat`, confidence 1.
- **K20 Entry point.** `engine.summarize(working, model=None)` returns a `Draft`, saves nothing, and takes an injected model like `answer()`. `summaries` imports `working` at run time and `models` for typing only.
- **K21 Honest coverage.** `Draft` reports how many turns were summarized, and chat says so when old turns were cut off.
- **K22 Known limit.** Calling `/summarize` twice in a session summarizes overlapping turns; only an identical text is caught as a duplicate (Sprint 15 covers it).

### Tasks

**Setup and baseline**
- [x] S11-01 Branch from `main`. Run `amco eval run --save pre-sprint-11` as the regression reference.

**Schema and storage**
- [x] S11-02 Add migration 2 to `storage/schema.py`: add `kind` (NOT NULL DEFAULT 'fact'), `source_session`, `period_start`, `period_end`, each only if missing (K9). Existing rows become `kind='fact'`. The pre-migration backup from Sprint 10 should trigger automatically (verify, including the case of an unversioned 0.5 database: one backup, `bak-v0`).
- [x] S11-02a Make the migration tests independent of the latest version. `test_migrations.py` and `test_backup.py` append `Migration(2, ...)` and assert `user_version == 1`; both break once a real migration 2 exists. Use `schema.SCHEMA_VERSION` and `SCHEMA_VERSION + 1` instead. Do this in its own commit BEFORE adding migration 2.
- [x] S11-03 In `storage/memories.py` add `VALID_KINDS`, `_check_kind`, the new names in `_FIELDS` (appended), and keyword arguments on `add_memory`: `kind`, `source`, `source_session`, `period_start`, `period_end`. `memory_type` becomes `None` by default and resolves from the kind (K8). Validate periods (a date or `YYYY-MM-DD HH:MM:SS`, start not after end; a date-only end counts to the end of that day).
- [x] S11-04 Add `VALID_SOURCES` (`user`, `chat`, `summary`) and stop hardcoding `'user'` in the INSERT. Later sprints extend the tuple.
- [x] S11-05 `update_memory` accepts `kind`. Re-export `VALID_KINDS` from `amco.storage`.

**Working Memory and chat**
- [x] S11-06 `working.py`: add `session_id` (short uuid) and `started_at`, reset both in `clear()`. Extend `tests/test_working.py` without touching existing assertions.
- [x] S11-07 `/remember` saves with `source='chat'` and the current `source_session`.
- [x] S11-08 Add `/summary <text>` to `cli/chat.py` and `CHAT_HELP`. It saves the text (whitespace collapsed, size-checked by `check_summary`) as an LTM `summary` with category `session` (K12), source `chat`, the session id and the session period. No model involved. An exact duplicate is refused like `/remember`; near-duplicates are not hinted.
- [x] S11-08a Create `src/amco/summaries.py` with `summary_limit(context, reserved, memory_cap)` and `check_summary(text, max_tokens)` (K13). It imports only `working`. `/summary` uses both. 11b extends this module with `draft_summary`.
- [x] S11-09 Add `draft_summary()` to `src/amco/summaries.py`: a fixed prompt that treats the transcript as data, caps the input to the usable context, and returns a trimmed, length-limited summary or raises on empty output. The result is saved with `source='summary'` and a confidence below 1 (a 3B model drafted it), and goes through `check_summary`. (model passed in; result goes through check_summary; DRAFT_CONFIDENCE 0.8, K18)
- [x] S11-10 (11b) Add `/summarize`: draft with the model, show it, ask for approval, then save as in S11-08. Pass the summarizer into `run_chat` the same way `answer_fn` is passed, so tests can inject a fake.
- [x] S11-11 `/status` shows the session id.

**Retrieval and prompt**
- [x] S11-12 `ame.format_memory`: facts keep the current format exactly. Summaries and records show kind and period, for example `- [Memory 7 | summary 2026-10-20 | notes] ...`. Use `.get("kind")`, because existing tests pass memory dicts without that key.
- [x] S11-13 `ContextReport`: add `selected_kinds` (default empty) at the end of the dataclass and print kinds for non-fact memories in `/why`.
- [x] S11-14 Check the history path end to end: a history cue lifts the long-term demotion (`usefulness(..., history=True)`), so summaries compete fairly. Do not change ranking in this sprint. Measure first.

**Lifecycle rules (11b)**
- [x] S11-15 `lifecycle.review`: restrict BOTH the archive and the promote rule to `kind == 'fact'` (K11), and write the movement table (K3) as the module docstring. (Moved to 11a.)
- [x] S11-16 Tests that pin K11: no idle-time or use-count rule moves a summary or a record in either direction; expiry cleanup still applies to them. (Moved to 11a.)

**CLI**
- [x] S11-17 `memory add --kind`, `memory list --kind`, `memory update --kind`, a `Kind` column in `list`, and kind, session and period lines in `inspect`. Add `KIND_HELP` to `cli/common.py`. The --type default on memory add becomes None (K8); the CLI snapshot diff must show that default change.
- [x] S11-18 Regenerate the CLI tree snapshot and read the diff.

**Evaluation**
- [x] S11-19 Add LTM fixtures: summaries with periods, history-cue queries, non-history queries that must not prefer summaries, tag `ltm`. Adding \ltm` queries changes the dataset hash, so Sprint 11 must save a newer baseline into `benchmarks/` in the same commit, or `test_eval_baseline.py` fails by design. Add `ltm` to `KNOWN_TAGS` first, and update the `47 queries` assertion in `tests/test_cli_eval.py`.` Adding a kind field to FixtureMemory changes the hash of the whole dataset, so the new baseline is needed even before the ltm queries are counted.
- [x] S11-20 Add the regression test from K14 and run it. Queries not tagged `ltm` must show zero flips against `benchmarks/fts-baseline-0.6.json`. Record the LTM numbers.

**Contracts**
- [x] S11-21 Regenerate `schema_fingerprint.json` and `storage_operations.json` (new columns, new INSERT and SELECT lists). Update the public-surface tests.

### Tests to add

- Migration 1 to 2 with backup. Kind and period validation. Default tier for summaries.
- `add_memory` with `source` and `source_session`, `update_memory(kind=...)`.
- `test_working.py`: session id changes on `clear()`.
- Chat: `/summary` saves the right fields, `/remember` records the session, `/summarize` with an injected fake summarizer (approve and decline paths).
- `format_memory` for each kind, including a dict without `kind`.
- Lifecycle: each movement arrow (K3), summaries never promoted or archived by idle time.
- CLI: `--kind` on add, list and update, and the `inspect` output.

### Acceptance criteria

1. A summary can be saved to LTM from chat with its source session and period.
2. A later session asking a history question retrieves that summary, and `/why` shows its kind.
3. Persistent and LTM items are distinguishable in `list`, `inspect` and `/why`.
4. Every row of the movement table is implemented and covered by a test.
5. Older databases migrate through the Sprint 10 path with a backup.
6. Eval results for non-LTM queries are identical to `pre-sprint-11`.

Criteria 1, 2, 3, 5 and 6 were closed by Sprint 11a. Criterion 4 was closed by Sprint 11b (tests/test_memory_movement.py has one test per arrow)

**Demo:** run a chat, `/summary` something, `/exit`, start a new chat, ask "what did we decide last time about X?", then `/why`.

**Release:** cut v0.6.0 using section 9.

---

# v0.7: Retrieval

## Sprint 12: Embeddings and hybrid retrieval

**Branches:** `sprint-12a`, `sprint-12b`, `sprint-12c` (split from the start, because this is the riskiest sprint)

**Objective:** add semantic retrieval behind a setting and measure it against the FTS5 baseline.

### Design decisions (settle in 12a)

- **E1 Embedding model.** Qwen3-Embedding-0.6B through Ollama (`qwen3-embedding:0.6b`, 1024 dims). It is instruction-aware: queries are embedded as `Instruct: <task>\nQuery:<text>`, documents as plain text. No Qwen reranker. FTS5 remains the fallback whenever embedding inference is unavailable (E6).
- **E2 Vector storage.** A `memory_vectors` table with packed float32 blobs, normalized at write time so cosine similarity is a dot product. Pure Python, no numpy. Pack with an explicit byte order so a database copied between machines stays valid.
- **E3 Staleness.** Store the embedding model name, dimension and a content hash. Database triggers delete a vector when its memory is deleted or its content changes, so a stale vector can never be used.
- **E4 When to embed.** New memories are embedded best-effort at write time in hybrid mode. `memory reindex --vectors` catches everything else. Memories without a vector remain reachable through FTS.
- **E5 Fusion.** Reciprocal rank fusion (RRF) as the default, because it needs no score normalization. A weighted-sum variant is available for comparison.
- **E6 Failure.** An unreachable or missing embedder never breaks chat. Retrieval falls back to FTS and `/why` says so.
- **E7 Asymmetric embedding.** `Embedder.embed(texts, *, query=False)`; the adapter adds the instruction for queries.
- **E8 One request per call.** The adapter makes one HTTP request per `embed()` call. Batching, per-batch commits, progress and abort-on-failure live in `semantic.embed_missing`.
- **E9 What is embedded.** Every memory (including superseded and expired ones, so restore never leaves a hole), `content` only (not `category`; an experiment for Sprint 13).
- **E10 Race-safe writes.** `upsert_vectors` re-checks that the embedded text still equals the memory's content before storing.
- **E11 Module split.** Pure vector math in `storage/vecmath.py`, SQL in `storage/vectors.py`.
**Outcome (12b):** hybrid with RRF and a 0.40 cosine floor met the rule against `benchmarks/release-0.6.0.json`: candidate hits 45/45 (34/45 before), all ten paraphrase queries found, noise 1 of 10 (the known `chat-04` classifier miss). It ships optional; `fts` stays the default. The committed run is `benchmarks/hybrid-0.7.json`.
- **E12 Similarity floor.** `min_vector_score` is 0.40 (cosine). Sweep on the 55-query benchmark: 0.20 and 0.30 gave 7/10 and 4/10 false inclusions; 0.50 gave 0/10 but lost five paraphrase hits (para-02, 03, 04, 09, 10; 40/45); 0.40 gave 45/45 with 1/10 noise. RRF and weighted tied on hits at 0.40; RRF had the higher MRR (0.931 vs 0.926), so RRF stays the default.
- **E13 Shortened embeddings.** `AMCO_EMBED_DIMENSIONS=256` performed badly against `benchmarks/hybrid-0.7.json` at the 0.40 floor (the floor was calibrated at 1024 dimensions and was not re-swept). The full size (1024) matches hybrid-0.7. Default stays `None` (the model's own size); shortening stays an opt-in for storage-constrained setups.


### Sprint 12a: Embedder and vector store

**Branch:** `sprint-12a-embedder-and-vector-store`

- [x] S12a-01 Branch from `main`. Run `amco eval run --save pre-sprint-12`.
- [x] S12a-02 `config.py`: `embed_model_name()` (`AMCO_EMBED_MODEL`), `retrieval_mode()` (`AMCO_RETRIEVAL_MODE`, values `fts` or `hybrid`, invalid becomes `fts`), `embed_batch_size()` (`AMCO_EMBED_BATCH`), plus defaults.
- [x] S12a-03 `models/base.py`: add the `Embedder` protocol (`name`, `embed(texts) -> list[list[float]]`). `ChatModel` stays untouched. Signature is embed(texts, *, query=False).
- [x] S12a-04 `models/ollama_embed.py`: `OllamaEmbedder` with batching, a timeout from config, and `ModelError` messages that mirror the chat adapter ("Cannot connect to Ollama at ...", "Embedding model 'x' was not found. Run: ollama pull x", unexpected format). Keep `httpx` confined to the `models` package. One request per call (E8).
- [x] S12a-05 `models/__init__.py`: `get_embedder()` using the same provider setting, and update `__all__` and the models contract test.
- [x] S12a-06 Migration 3: create `memory_vectors(memory_id INTEGER PRIMARY KEY, model TEXT NOT NULL, dim INTEGER NOT NULL, vector BLOB NOT NULL, content_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)` and two triggers: delete the vector after a memory is deleted, and after its `content` is updated.
- [x] S12a-07 `storage/vectors.py`: `pack` and `unpack` (explicit little-endian float32), `normalize`, `upsert_vector`, `memories_missing_vectors(model)`, `vector_candidates(query_vec, pool, model)` (active memories only, with a `vector_score`), `vector_stats()`, and a guard against dimension mismatches. Split into vecmath.py and vectors.py; upsert_vector became upsert_vectors.
- [x] S12a-08 `src/amco/semantic.py`: `embed_missing(embedder, db_path, progress=None)` (batched, skips unchanged content via the hash) and `embed_memory(memory_id, embedder)` (best effort).
- [x] S12a-09 `memory reindex --vectors` (progress output, summary of embedded and failed counts) and best-effort embedding after `memory add` and `/remember` in hybrid mode, with a hint to run reindex if it fails. Also embeds on memory update --content and on /summary
- [x] S12a-10 Add `tests/fakes.py` with a deterministic `FakeEmbedder`. It maps words to dimensions through a small concept table, so synonyms such as "car" and "automobile" land close together.
- [x] S12a-11 `RANKS`: add `storage.vectors` and `semantic`. Regenerate the schema, storage-operations and CLI snapshots, and read the diffs.
- [x] S12a-12 Tests: pack and unpack round trip and byte order, normalization, both triggers, model change invalidates vectors, missing-vector listing, reindex is idempotent, embedder error messages, dimension mismatch guard.
- [x] S12a-13 amco memory vectors [--query] [--limit]: coverage stats and a semantic-match preview.

**Acceptance (12a):** vectors are created, stored and rebuilt on demand, stale vectors never survive an edit or delete, and nothing changes in default (`fts`) behavior. Eval results equal `pre-sprint-12`.


### Sprint 12b: Hybrid retrieval and measurement
**Status:** merged to main, CI green. S12b-09 outcome: floor 0.40, fusion rrf, saved as benchmarks/hybrid-0.**7.json. Default mode stays fts.
**Branch:** `sprint-12b`

Design decisions:
- **B1 Similarity floor.** A vector search always returns its top N, even for unrelated queries. Without a floor, hybrid would add junk to every query. `min_vector_score` (cosine) drops weak semantic matches before fusion. Provisional default 0.35, calibrated in S12b-09.
- **B2 No retrieval -> ame import.** `retrieval.find_candidates(query, limit, history, options)` takes plain values, not `TaskAnalysis`, so `retrieval` ranks below `ame`.
- **B3 Rank once.** Fusion produces one list with a positive `match_score`; `rank_memories` runs once on it.
- **B4 fts mode is byte-identical.** Same `search_candidates` call and same ranking, so snapshots and the baseline do not move.
- **B5 Fallbacks are explicit.** Embedder unreachable, no vectors for the model, dimension mismatch -> full-text results plus a note. Partial coverage stays hybrid plus a note.
- **B6 Eval never silently falls back.** A hybrid eval run raises `RunError` if any retrieving query fell back or if embedding the benchmark failed.
- **B7 Eval does not read the retrieval mode from the environment.** `amco eval run` is `fts` unless `--mode hybrid` is given.
- **B8 Query embedding has its own short timeout** (default 20 s), so a hung server cannot freeze a chat turn for 120 s.

Tasks:
- [x] S12b-01 `config.py`: retrieval_fusion, rrf_k, vector_min_score, embed_query_timeout_seconds.
- [x] S12b-02 `fusion.py` (pure): `fuse_rrf`, `fuse_weighted`.
- [x] S12b-03 `storage/vectors.py`: `vector_coverage`.
- [x] S12b-04 `retrieval.py`: `RetrievalOptions`, `RetrievalResult`, `find_candidates` with fallbacks and notes.
- [x] S12b-05 `ame.retrieve`, `retrieve_full` and `prepare` take options; `engine.answer` passes them through; `ContextReport` gains mode, embed_ms, notes; `/why` prints them.
- [x] S12b-06 Evaluation: `run_suite(options=...)`, run metadata records embed model and fusion settings, `compare` shows them, `eval run --mode --embed-model --min-vector-score --fusion`.
- [x] S12b-07 Paraphrase subset check: satisfied by the 10b guard (10 queries, test enforced); fixtures stay frozen.
- [x] S12b-08 Tests with `FakeEmbedder` (RRF arithmetic, dedupe, paraphrase found only by hybrid, fallback matrix, /why, eval in both modes).
- [x] S12b-09 Calibration sweep and ship decision against `benchmarks/release-0.6.0.json`. Record floor, fusion, numbers and decision.

Acceptance (12b): hybrid returns results, falls back to fts when the embedder is down, the eval reports both modes on the same fixtures, the ship-rule outcome is written down, and fts results equal `pre-sprint-12b`.


### Sprint 12c: Reliability and performance

**Branch:** `sprint-12c`
Status: merged to main, CI green. Hybrid eval equals hybrid-0.7; 256 dimensions rejected (E13).

Design decisions:
- **C1 Measure first.** `amco eval perf` times full-text, vector scan and hybrid on synthetic collections (no Ollama). It runs before and after the speedups.
- **C2 Speedups must not change results.** C-speed dot product (`math.sumprod` when available), no per-row dict building, a prebuilt struct decoder. Proven equal to a plain reference implementation, and the hybrid eval must equal `benchmarks/hybrid-0.7.json`.
- **C3 Shortened embeddings are opt-in.** `AMCO_EMBED_DIMENSIONS` truncates client-side (Matryoshka; works on any Ollama version). The dimension is part of the vector identity (`model@256`), so changing it makes old vectors missing, never mixed. Adopted only if the eval passes against hybrid-0.7.
- **C4 Timeouts per use.** Stored documents 120 s, a single save 30 s, a search query 20 s. A timeout message names the setting to raise.
- **C5 `keep_alive` pass-through** for the embedding model (optional).
- **C6 Fallbacks are visible in chat,** once per session, not only in /why.
- **C7 Real-model coverage** through an opt-in live test (`RUN_LIVE_OLLAMA_TESTS=1`). CI stays fake-only.
- **C8 Parity guards:** golden bytes, a copied database, LF benchmarks, both dot-product paths (CI covers Python 3.11 without sumprod and 3.13 with it).
- **C9 Run metadata records the query instruction.**
- **C10 Supported-scale rule.** The supported collection size is the largest one whose hybrid p95 stays at or below 250 ms on the author's machine; a vector extension (1.1) is triggered when that is exceeded on a real collection.

Tasks:
- [x] S12c-01 Parity guards and CI smoke step for `eval perf`.
- [x] S12c-02 `eval perf` harness; record before/after numbers at 1k, 5k, 10k.
- [x] S12c-03 Speedups (C2), proven against a reference.
- [x] S12c-04 Reindex UX: pre-count, ETA, batch and timeout guidance, resume message.
- [x] S12c-05 User-facing note (README block, applied when requested).
- [x] S12c-06 Per-use timeouts, keep_alive, shortened embeddings (C3 to C5).
- [x] S12c-07 Visible fallback notes in chat; instruction in run metadata (C6, C9).
- [x] S12c-08 Live smoke test (C7).
- [x] S12c-09 Measure shortened embeddings against hybrid-0.7 and record the decision.

Acceptance (12c): the perf numbers are recorded and the supported scale is written down; the speedups change no result (hybrid eval equals hybrid-0.7); reindex tells the user what is happening and how to continue; a hung embedder never blocks a save or a search for long; CI is green on all four combinations.

---

## Sprint 13: Ranking, follow-ups and classifier

**Branch:** `sprint-13`

**Objective:** improve retrieval quality using the benchmark, not guesses.

### Design decisions (settle first)

- **R1 Overfitting guard.** Every fixture query is tagged `train` or `dev` (about 70/30). Tune on `train`, accept changes only if `dev` also improves.
- **R2 Smallest change wins.** If two settings tie on `dev`, prefer the one closest to the current defaults.
- **R3 Weak-match handling.** The OR-joined FTS query lets one shared common term pull in a weak candidate, and relevance is normalized to the best candidate in the pool, so the top hit always scores 1.0. Two optional cutoffs are evaluated: a share of the best full-text score, and a margin below the best cosine.
- **R4 Fixtures first, then re-baseline with unchanged code.** Failure patterns are added to the fixtures, both modes are re-baselined with the current code, and every later change is measured against that same dataset.
- **R5 Adoption rule (fixed before measuring).** A change is adopted only if, against the Step 1 baseline: (a) no query is lost in the candidates or selected views, on train or dev; (b) it gains at least one query on dev, or improves selected precision by 0.05, or cuts mean memory tokens by 10%, with no loss; (c) false inclusion and forbidden-selected are not worse. Ties go to the smaller change (R2).
- **R6 Weights tuning is a sensitivity analysis.** Most benchmark queries return fewer candidates than the depth, so ordering rarely changes a hit. `eval tune` reports honestly when nothing moves. A new weight setting needs: train hits and dev hits not lower, dev MRR not lower, and train MRR or precision up by 0.02.
- **R7 Classifier changes are fixes, not tuning.** They are judged by classifier accuracy plus no lost query. Only the chitchat skip and follow-up borrowing change retrieval; the other kinds are labels.
- **R8 Depths become settings** (`AMCO_DEFAULT_DEPTH`, `AMCO_DEEP_DEPTH`) so the depth sweep can run; the defaults stay 5 and 8 unless R5 says otherwise.

### Failure analysis (S13-02), from `release-0.6.0.json` and `hybrid-0.7.json`

| Group | Queries | Evidence | Owner |
|---|---|---|---|
| Vocabulary gap | para-01 to para-10 | fts 0/10, hybrid 10/10 | Done in 12b |
| Assistant-only topic | follow-05 | fts miss; hybrid hit at rank 3 | S13-07 |
| Classifier | chat-04 | "okay cool" sent to retrieval; hybrid adds junk (rec-migration, sum-onboarding) | S13-08 |
| Ranking order | para-02 (rr 0.25), para-06 (0.33), para-08 (0.5), follow-03 (0.5) | hybrid MRR 0.931 | S13-05 |
| Noise inside correct queries | exact-01 (5 selected, 1 right), multi-01, multi-04 | selected precision about 0.2; hybrid roughly doubles memory tokens (ltm-04 56 to 236, follow-03 38 to 192) | S13-06 |
| Weak lexical match | para-06, para-10 (fts) | one incidental word retrieves an unrelated memory | S13-06 |
| Length effect | long summaries | BM25 favours short facts (11a finding); fixtures only had 1 to 2 sentence summaries | S13-03 |
| Latency | all hybrid queries | retrieval about 3 s, dominated by the query embedding call | P31 (documented) |

### Tasks

- [ ] S13-01 Branch from `main`. Run `amco eval run --save pre-sprint-13` and the hybrid equivalent.
- [ ] S13-02 Failure analysis (table above).
- [ ] S13-03 Grow the fixtures (11 queries, 4 memories incl. a long summary), keep train/dev about 30% dev, re-baseline both modes with unchanged code.
- [ ] S13-04 Thread `weights` through `RetrievalOptions` (done in 12b; used by `eval tune`).
- [ ] S13-05 `amco eval tune`: coarse grid over the four weights, train score with dev beside it, never applied.
- [ ] S13-06 Relative cutoffs (`fts_min_ratio`, `vector_margin`) and the depth sweep; report hits against memory tokens.
- [ ] S13-07 Follow-ups borrow a short piece of the last assistant reply (`AMCO_FOLLOWUP_ASSISTANT_CHARS`).
- [ ] S13-08 Classifier: multi-word greetings and acknowledgements, question-like statements; confusion table in the report.
- [ ] S13-09 Apply only the changes that pass R5 and R6.
- [ ] S13-10 Before/after table in PROGRESS.md (overall, per tag, dev only).
- [ ] S13-11 Tests for every change.
- [ ] S13-12 Release v0.7.0 (section 9).

### Acceptance criteria

1. A before and after table of eval scores is recorded, overall and on `dev`.
2. New defaults replace old ones only if R5 or R6 says so.
3. A follow-up whose topic appeared only in the assistant's reply retrieves correctly (when adopted).
4. Each classifier change has a test.

**Demo:** `amco eval compare benchmarks/fts-baseline-0.7.json <your run>`

**Release:** cut v0.7.0 using section 9.

---

# v0.8: Capture

## Sprint 14: Proposals inbox and secret screening

**Branch:** `sprint-14-proposals-inbox`

**Objective:** a safe place for candidate memories before they become real memories.

### Design decisions (settle first)

- **P1 Separate store.** A `proposals` table, never mixed into `memories`.
- **P2 Screening.** Runs before anything is stored. High-confidence secrets (private keys, known token formats, card-like numbers that pass the Luhn check, credentials in connection strings) are blocked and not stored at all. Lower-confidence flags (password assignments, long high-entropy strings) are stored with a flag and need `--force` to approve.
- **P3 Manual path.** `memory add` and `/remember` get the same screening: warn, and require `--force` for high-confidence matches. This updates the `--force` help text.
- **P4 Rejections are remembered.** A rejected proposal's fingerprint (hash of the normalized content) stops the same candidate being proposed again.
- **P5 Provenance and confidence.** Approved proposals become memories with `source='capture'`, a link back to the proposal, and the proposal's confidence (default 0.8, editable at approval).
- **P6 Normalization.** Proposal text is collapsed to one line and length-capped (500 characters), so captured text cannot fake prompt sections with newlines.
- **P7 Policy by path (as built).** Inbox create: a block is not stored at all, a flag is stored with a marker. Approve: any finding needs `--force`. Direct writes (`memory add`, `memory update --content`, `/remember`, `/summary`): a block needs `--force` (chat has none), a flag only warns. This resolves the P2/P3 disagreement.
- **P8 Caps per kind.** Fact 500 characters, summary and record 2048. Over the cap a proposal is refused, never truncated, because the AME never cuts a memory short and a flat 500 would make summary proposals impossible.
- **P9 Link direction.** The link is `proposals.memory_id`. There is no `memories.proposal_id` column. A trigger clears the link when the memory is deleted. `memory inspect` shows `Proposal: #N` by reverse lookup.
- **P10 One command per suite.** `amco eval screening` replaces the planned `eval run --suite`. Same for `eval capture` (S15-13) and `eval conflicts` (S16-12), because `eval run` has 16 retrieval-only flags.
- **P11 Fixtures without scannable tokens.** Fake secrets are stored as `parts` and joined at load time, so no committed line looks like a real token.
- **P12 Card rule.** A card number must be Luhn-valid, 13 to 19 digits, and have a real brand prefix and length. Luhn alone flags about 10% of random long numbers.

### Tasks

**Setup and schema**
- [x] S14-01 Branch from `main`.
- [x] S14-02 Migration 4: `proposals(id, content, category, memory_type, kind, confidence, status, source, source_session, reason, flags, fingerprint, created_at, decided_at, memory_id)`. Status is `pending`, `approved` or `rejected` (CHECK constraint). Index on `fingerprint` and `status`.
- [x] S14-03 Add `'capture'` to `VALID_SOURCES`.

**Screening**
- [x] S14-04 Create `src/amco/screening.py` (stdlib only). `screen(text)` returns findings with `type`, `severity` (`block` or `flag`) and position, never the matched text. Patterns: AWS access key IDs, GitHub tokens, Slack tokens, `sk-` style API keys, PEM private key headers, JWTs, `user:password@` in URLs, Luhn-valid 13 to 19 digit numbers, `password`, `secret` and `token` assignments, and long high-entropy strings (Shannon entropy plus length).
- [x] S14-05 Document that screening is best-effort with expected false positives and misses.
- [x] S14-06 Make sure no message, log or exception ever includes the matched value (show only the type and a position).

**Storage**
- [x] S14-07 Refactor `add_memory` into an internal `_insert(conn, ...)` plus the public wrapper, with no SQL change (the storage snapshot proves it). `approve_proposal` needs to insert the memory and update the proposal in one transaction.
- [x] S14-08 `storage/proposals.py`: `create_proposal` (normalize, screen, fingerprint, skip rejected and pending duplicates), `list_proposals(status)`, `get_proposal`, `approve_proposal(id, edits, supersedes, force)`, `reject_proposal(id)`, `purge_proposals(older_than_days, status)`. Approval re-runs screening on the final text and runs `check_duplicates`.
- [x] S14-09 Approval rules: an exact duplicate cannot be approved (the proposal is rejected with the reason), similar memories are listed with a `--supersedes` hint, and the memory insert and proposal update commit together or not at all.

**CLI**
- [x] S14-10 `memory propose "text" [-c] [-t] [--kind] [--reason]` (manual creation, used for demos and tests), `memory proposals [--status]`, `memory approve <id> [--content TEXT] [--supersedes ID] [--force]`, `memory reject <id>`, `memory proposals --purge`.
- [x] S14-11 Screening on `memory add` and `/remember` (P3). Regenerate the CLI snapshot and read the diff.
- [x] S14-12 Chat: `/proposals` shows the pending count and the first few.

**Architecture and eval**
- [x] S14-13 `RANKS`: `screening`, `storage.proposals`. Update contract tests.
- [x] S14-14 Add a screening mini-suite to the eval fixtures: a labeled list of secret-like and benign strings, reporting detection rate and false-positive rate.

### Tests to add

- `tests/test_screening.py`: each pattern (using obviously fake values built in the test), Luhn pass and fail, benign text, and a check that findings never contain the value.
- `tests/test_proposals.py`: create, list, approve, reject, rejected fingerprint blocks re-proposal, blocked secret not stored, flagged secret needs `--force`, duplicate handling, atomic approval (simulate a failure mid-approve), edited approval, `--supersedes`, purge.
- CLI tests for the new commands and for `memory add` screening.
- A test that nothing reaches `memories` without an explicit approve.

### Acceptance criteria

1. A proposal can be created, listed, approved and rejected from the CLI.
2. Approving writes a normal memory with `source='capture'` and a link back to the proposal.
3. Likely secrets are blocked or flagged with a clear message that never prints the secret.
4. Exact duplicates are caught at approval time, and rejected candidates stay rejected.
5. Nothing reaches `memories` without an explicit approve.

Criteria 1 to 5 were closed by Sprint 14 (merged, CI green on all four combinations; retrieval eval showed no flips between `pre-sprint-14` and `post-sprint-14`).

**Delivered as built, with deviations from the task list**

- S14-02: migration 4 also adds two indexes and the `proposals_on_memory_delete` trigger. `memory_type` is NULL until approval so the tier follows the kind (K8).
- S14-04: card rule is Luhn plus brand prefix and length; password rule needs a non-numeric value of 6 or more characters; every quantifier is bounded or prefix-anchored.
- S14-07: `add_memory` is split into `build_memory` (validation) and `_insert_memory(conn, ...)` (SQL). Storage snapshot unchanged.
- S14-08: refusal instead of truncation; `ProposalOutcome` statuses are created, blocked, pending_duplicate, rejected_before.
- S14-10: commands live in `cli/proposals.py`; `--purge` needs an explicit `--status approved|rejected` and confirmation.
- S14-11: also screens `memory update --content` (new `--force` option), `/summary` and so `/summarize`.
- S14-14: delivered as `amco eval screening` with `--min-detection` and `--max-false-positive`, gated in CI at 0.9 and 0.1.
- Chores: duplicate `reindex` registration and duplicate `ame` import removed; MIT SPDX headers enforced by `scripts/add_spdx_headers.py` and a contract test (closes the header half of P30).

**Demo:** `amco memory propose "We decided to use SQLite"`, `amco memory proposals`, `amco memory approve 1`, `amco memory search SQLite`.

---

## Sprint 15: Capture from chat, summaries of dropped turns

**Branch:** `sprint-15-chat-capture` (15a rule-based capture and eval, 15b session-end summaries; 15c is deferred, see C14)

**Objective:** make capture happen during real use, still without silent writes.

### Design decisions (settle first)

- **C1 Extraction.** Rule-based first, from user turns only (assistant text can contain hallucinated "facts"). Model-assisted extraction is an optional stretch, off by default.
- **C2 Trigger.** At session end (`/exit`, end of input, Ctrl+C) and on demand with `/capture`.
- **C3 Noise cap.** At most 5 proposals per session, highest confidence first.
- **C4 Summary policy.** Setting `AMCO_CAPTURE_SUMMARY` with values `ask` (default), `auto` and `off`. Non-interactive input behaves as `off`. Summaries are model-drafted at session end only, never per turn.
- **C5 Fallback.** If the model fails, an extractive summary (first sentence of each dropped or kept user turn, length-capped) is proposed instead. If that also fails, nothing is proposed and chat still exits normally.
- **C6 Scope.** Rolling in-prompt summaries are deferred to 1.1.
- **C7 Category.** Captured proposals use the category `captured`. FTS5 indexes the category, so a word people put in questions (K12) would match every captured memory.
- **C8 The automatic path drops flags too.** Capture drops candidates with a block or a flag finding. Only the manual path may store a flagged text, and only with a warning. Automatic capture must not create work that needs `--force`.
- **C9 One cap per session.** A `CaptureTracker` counts proposals created and sentences already seen, so `/capture` followed by `/exit` never exceeds 5 and never proposes the same sentence twice.
- **C10 Summaries are proposals, never memories.** Policy `AMCO_CAPTURE_SUMMARY`: `ask` (needs an interactive terminal, otherwise it behaves as `off`), `auto` (runs, interactive or not), `off`. Summary proposals have source `summary` (model) or `capture` (extractive).
- **C11 Migration 5.** Adds `period_start` and `period_end` to `proposals`, so a summary proposal keeps its period through approval. The conflicts migration (S16-02) becomes migration 6.
- **C12 What the draft covers.** The draft reads `dropped + kept` turns through a temporary Working Memory. A session that already has a summary (memory or pending proposal) is skipped. This partly closes K22 at session end.
- **C13 Mode setting.** `AMCO_CAPTURE=auto|manual|off`. `auto`: session end plus `/capture`. `manual`: `/capture` only. `off`: nothing.
- **C14 Model-assisted extraction (S15-14) is deferred to 1.1.** A 3B model's JSON reliability is unproven, and the rule-based numbers must first show a recall problem in real use (S18-13 trial). Reopen if rule recall in the trial is below 0.6.

### Tasks

**Setup**
- [ ] S15-01 Branch from `main`. Run `amco eval run --save pre-sprint-15` to guard retrieval against regressions.

**Working Memory**
- [ ] S15-02 `WorkingMemory`: keep a bounded buffer of dropped turns (`dropped`), filled by `trim()`, reset by `clear()`. Existing return values and counters stay the same. Add tests alongside the current `test_working.py` cases.
- [ ] S15-02a Migration 5: period_start and period_end on proposals; create_proposal accepts them and approve_proposal passes them to the memory (C11).

**Rule-based extraction**
- [ ] S15-03 `src/amco/capture.py`: `extract_candidates(turns)` returning candidates with text, kind, memory type, confidence, the rule that matched and the source turn.
- [ ] S15-04 Sentence splitting. Skip questions, requests to the assistant ("write a ..."), code blocks, and anything outside 20 to 300 characters. Deduplicate within the session.
- [ ] S15-05 Rule classes with starting confidences (to be pruned by the precision measurement): explicit instruction ("remember that", "note that", "keep in mind", 0.9), decision ("we decided", "let's go with", "we'll use", 0.7), preference ("I prefer", "I always", "from now on", "please always/never", 0.7), possessive facts ("my/our X is Y", 0.5).
- [ ] S15-06 Pipeline per candidate: screen, normalize, check against existing memories (`check_duplicates`) and rejected fingerprints, then `create_proposal` with the reason naming the rule. Apply the C3 cap.

**Chat integration**
- [ ] S15-07 In `run_chat`, run extraction at session end and on `/capture`. Print a short result ("3 proposals pending, review with `amco memory proposals`"). Wrap everything in a guard so a capture failure never breaks the exit.
- [ ] S15-08 Update `CHAT_HELP` and add `/capture`.

**Summaries of dropped turns**
- [ ] S15-09 `config.py`: `AMCO_CAPTURE_SUMMARY`, `AMCO_SUMMARY_MIN_TURNS` (default 6), and a cap on summary length. Also AMCO_CAPTURE (C13) and AMCO_CAPTURE_MAX_PROPOSALS (default 5, C3)
- [ ] S15-10 At session end, if the session is long enough (kept plus dropped turns) and the policy allows, draft a summary with `summaries.draft_summary` from the Sprint 11 work, using dropped turns plus the remaining history. Create an LTM proposal (`kind='summary'`, period from `started_at` to now, session id). Handle Ctrl+C during drafting as "skip".
- [ ] S15-11 Implement the extractive fallback from C5 and test both paths.

**Evaluation**
- [ ] S15-12 Add `evaluation/fixtures/capture.json`: 10 or more sample transcripts, each user turn labeled `capture` or `ignore`, with some deliberately tricky ones (questions, requests, secrets, assistant-only facts).
- [ ] S15-13 `amco eval capture`: precision, recall and F1 overall and per rule class, plus proposals per session (noise). Record the numbers and prune or lower any rule class with poor precision.

**Optional stretch (15c)**
- [ ] S15-14 Deferred (C14). Model-assisted extraction behind `AMCO_CAPTURE_MODEL`: a prompt that requests a JSON list, strict parsing and validation, a hard cap, source `capture`, confidence 0.5, and the same screening and duplicate checks. A parse failure produces zero proposals, not an error. Measure it on the same transcripts and keep it only if it adds recall without hurting precision.

**Contracts**
- [ ] S15-15 `RANKS`: `capture`. Regenerate the CLI snapshot if options changed. Update the public-surface tests.

### Tests to add

- `tests/test_capture.py`: each rule class, skipped sentence types, length bounds, cap, duplicates, rejected fingerprints, screening of candidates.
- Chat tests with injected fakes: proposals appear after `/exit`, a failing extractor does not break exit, summary `ask`/`auto`/`off`, non-interactive input skips the prompt.
- `test_working.py`: dropped buffer fill, bound and reset.
- Eval suite smoke test on a tiny transcript file.

### Acceptance criteria

1. Ending a chat produces proposals, and they are shown to the user.
2. Dropped-turn summaries appear as LTM proposals under the C4 policy.
3. Capture precision on the sample transcripts is recorded, and weak rules are pruned.
4. A failed extraction or summary never loses a reply or breaks the chat.
5. Everything still passes through the Sprint 14 safeguards (screening, duplicates, rejection memory, explicit approval).
6. Retrieval eval results are unchanged from `pre-sprint-15`.

**Demo:** chat about a project decision ("we decided to use SQLite"), `/exit`, then `amco memory proposals`.

**Release:** cut v0.8.0 using section 9.

---

# v0.9: Conflicts and maintenance

## Sprint 16: Conflict classification and resolution

**Branch:** `sprint-16`

**Objective:** replace the term-overlap hint with something that can be classified, stored and resolved.

### Design decisions (settle first)

- **F1 Kinds.** `update` (newer value replaces older), `correction` (the older was wrong), `exception` (both true, one under special conditions), `unresolved` (not enough evidence).
- **F2 Detection.** Rule-based. Candidate pairs come from term similarity at or above `SIMILARITY_THRESHOLD`. Signals: differing numbers or dates in otherwise identical text, negation flips ("not", "no longer", "never"), and cue words for each kind (update: "now", "switched to", "instead", "changed to"; correction: "actually", "correction", "I meant", "wrong"; exception: "except", "unless", "only when", "for X only"). Newer timestamp and higher confidence support an update. With no cue the pair is `unresolved`.
- **F3 Complementary facts.** Overlapping memories with no differing values and no negation ("uses SQLite for storage" and "uses SQLite for search") are not conflicts and must not be flagged. The eval measures this false-positive rate.
- **F4 Storage.** A `conflicts` table, one row per pair, with a status.
- **F5 Resolution actions.** `update`: supersede the older with the newer. `correction`: supersede and raise the winner's confidence to 1.0. `exception`: keep both, record the pair so retrieval notes the relationship. `unresolved`: leave open and keep flagging it in the prompt. `dismiss`: mark as not a conflict so it is never raised again.
- **F6 Prompt wording.** Unresolved notes keep the phrase "may disagree", so `test_prepare_adds_conflict_note_to_prompt` still describes real behavior.

### Tasks

**Setup and schema**
- [ ] S16-01 Branch from `main`. Run `amco eval run --save pre-sprint-16`.
- [ ] S16-02 Migration 6: `conflicts(id, memory_a, memory_b, kind, status, similarity, reason, detected_at, resolved_at, resolution)` with a unique pair constraint (lower ID in `memory_a`), status `open`, `resolved` or `dismissed`, and a trigger that deletes a memory's conflict rows when the memory is deleted.
- [ ] S16-03 `storage/conflicts.py`: create (ignoring an existing pair, including dismissed ones), list by status, get, resolve, dismiss.

**Classification**
- [ ] S16-04 `src/amco/conflicts.py` (pure functions): `diff_terms(a, b)` separating numeric tokens from words, a negation check, cue-word matching, and `classify(a, b) -> Classification(kind, reason, confidence)`. Keep each rule small and covered by its own test.
- [ ] S16-05 `detect_for(memory_id)`: compare a memory against active memories (candidates through term overlap, limited by an inverted term index so cost stays low), classify, and store new conflicts.
- [ ] S16-06 Hook detection after `memory add` and after proposal approval, printing a one-line pointer ("Possible conflict with #4 (update): run `amco memory conflicts`").
- [ ] S16-07 `memory conflicts --scan` to check all active memories in bulk.

**Resolution flow**
- [ ] S16-08 `memory conflicts [--status open|resolved|all]` with a table of the pair, kind, reason and similarity.
- [ ] S16-09 `memory resolve <conflict-id> [--keep A|B|both] [--as update|correction|exception|dismiss]`. Without flags it prompts step by step. Flags make it scriptable. Each action applies F5 using the existing `supersede_memory` and `update_memory`, in one transaction where possible.

**Retrieval**
- [ ] S16-10 `ame.detect_conflicts` consults stored conflicts for the selected memories first, then falls back to the existing overlap heuristic for unstored pairs. Notes use the stored kind: update and correction name the preferred memory, exception describes the relationship, unresolved keeps the "may disagree" wording. Keep `MAX_CONFLICT_NOTES = 2`.
- [ ] S16-11 `ContextReport` conflicts include their kind, and `/why` prints it.

**Evaluation**
- [ ] S16-12 Add `evaluation/fixtures/conflicts.json`: labeled pairs for each kind, complementary pairs (F3), unrelated-but-similar pairs. `eval run --suite conflicts` reports classification accuracy, a confusion table and the false-positive rate on complementary pairs. Record the numbers, including honest weaknesses.

**Contracts**
- [ ] S16-13 `RANKS`: `storage.conflicts`, `conflicts`. Regenerate the schema, storage-operations and CLI snapshots, and read the diffs.

### Tests to add

- `tests/test_conflicts_rules.py`: numeric change, negation, each cue kind, complementary pair not flagged, no-cue pair is unresolved.
- Storage: unique pair, dismissed pair not re-created, trigger cleanup on delete.
- Resolution: each F5 action changes exactly the intended data and is atomic.
- AME: stored conflicts appear in notes with the right wording, the old "may disagree" test still passes.
- CLI: `conflicts`, `--scan` and `resolve` (flags and prompts).

### Acceptance criteria

1. Conflicting memories are detected and classified, with the reason shown.
2. Each resolution path changes the data as described and is tested.
3. Unresolved conflicts are still surfaced in the prompt.
4. Complementary memories are not flagged, and the measured false-positive rate is recorded.
5. Retrieval eval results are unchanged from `pre-sprint-16`.

**Demo:** add "The API timeout is 30 seconds" and "The API timeout is now 60 seconds", run `amco memory conflicts`, then `amco memory resolve 1 --as update`.

---

## Sprint 17: Near-duplicates and consolidation

**Branch:** `sprint-17` (suggested split: 17a near-duplicate findings, 17b merge proposals)

**Objective:** keep memory healthy as it grows.

### Design decisions (settle first)

- **M1 Near-duplicate threshold.** A separate setting `AMCO_NEARDUP_THRESHOLD` (suggested start 0.75, below exact and above the 0.6 "similar" warning). Tune with fixtures.
- **M2 Conflicts are not duplicates.** Pairs the Sprint 16 classifier marks as conflicting go to the conflicts flow, never to consolidation.
- **M3 Two tiers.** Tier one needs no model: the best memory (by the existing precedence of confidence, then recency, then ID) survives, and the rest are superseded. Tier two is optional: a model drafts a merged text, which becomes a proposal.
- **M4 Reversibility.** Consolidation only supersedes, never deletes. Undo is deleting the merged memory (`delete_memory` revives what it replaced) or restoring originals one by one with `restore`.
- **M5 Apply rules.** Only `review --apply` changes anything, as with the other lifecycle actions.

### Tasks

**Setup**
- [ ] S17-01 Branch from `main`.
- [ ] S17-02 `config.py`: `AMCO_NEARDUP_THRESHOLD` and a cluster size cap (default 5).

**Near-duplicate detection (17a)**
- [ ] S17-03 `lifecycle.py`: find pairs with similarity at or above the threshold that are not exact duplicates and not conflicting (M2), using an inverted term index to avoid comparing every pair.
- [ ] S17-04 Group pairs into clusters (connected components), capped by size. Pick the survivor with the existing precedence rule.
- [ ] S17-05 Emit `supersede` findings for the non-survivors with a reason such as "near-duplicate of #3 (82% similar)". Reuse `apply_finding` unchanged.
- [ ] S17-06 Show open conflicts as a count line in `review` output ("2 open conflicts: run `amco memory conflicts`"), without changing them.
- [ ] S17-07 Performance check on 2,000 synthetic memories. Record the time and keep `review` under a few seconds.

**Merge proposals (17b, optional)**
- [ ] S17-08 Extend `Finding` with a trailing `members: tuple[int, ...] = ()` field. Keep the existing positional order so `test_lifecycle.py` still passes.
- [ ] S17-09 Add a `merge` finding type. `review` can draft merged text with the model when one is available, through a fixed prompt that treats the memories as data. Without a model, merge findings are simply not produced.
- [ ] S17-10 `apply_finding` for `merge` creates a proposal (Sprint 14 inbox) with `source='consolidation'`, the member IDs in the reason, and `--supersedes` handled at approval so the originals are superseded atomically.
- [ ] S17-11 Document undo (M4) and add `amco memory unmerge <id>` only if the plain delete turns out confusing. Otherwise keep the documented behavior.
- [ ] S17-12 Add `'consolidation'` to `VALID_SOURCES`.

**Evaluation and contracts**
- [ ] S17-13 Fixtures for near-duplicates: paraphrase pairs that should group, near-miss pairs that must not, and conflicting pairs that must be excluded. Report precision and recall of grouping, with zero tolerance for wrong merges in the release gate.
- [ ] S17-14 Update lifecycle docs, `RANKS` if modules were added, and any changed snapshots.

### Tests to add

- Near-duplicate clusters (including size cap), survivor choice, exact duplicates still handled by the existing rule, conflicting pairs excluded.
- `apply_finding` for `supersede` with a near-duplicate, undo by `restore` and by deleting the survivor.
- `merge` findings with a fake model, proposal creation, atomic approval that supersedes the members.
- Nothing changes without `--apply` (CLI test).

### Acceptance criteria

1. `review` lists near-duplicates with their similarity, and conflicting pairs are excluded.
2. Consolidation supersedes the non-survivors and never deletes them.
3. A consolidation can be undone (M4) and the undo is tested.
4. Nothing changes without `--apply`.
5. Grouping precision and recall are recorded, with no wrong merges on the fixtures.

**Demo:** add two paraphrased memories, run `amco memory review`, then `amco memory review --apply`.

**Release:** cut v0.9.0 using section 9.

---

# v1.0: Release

## Sprint 18: Final evaluation, hardening and release

**Branches:** `sprint-18`, then `release-1.0` (reserve sprints 19+ only if the release candidate finds real problems)

**Objective:** verify, document and ship.

### Tasks

**Final evaluation**
- [ ] S18-01 Run every suite (`retrieval`, `capture`, `conflicts`, near-duplicate grouping, screening) and save the results as `v1.0-final`.
- [ ] S18-02 Write the full results table, from the 0.6 baseline to 1.0, into PROGRESS.md, plus a short honest "known limits" list.
- [ ] S18-03 Scale check: time retrieval, `review` and a conflict scan on synthetic collections (1k, 5k, 10k memories). Record the numbers and document the supported scale.

**Hardening**
- [ ] S18-04 Prompt-injection tests: a memory whose text says "ignore previous instructions" or imitates prompt sections ("Conflict notes:", a fake task line) must stay inside its own memory line. Make `format_memory` collapse internal newlines, apply the same to stored proposals, and test that no memory can create a new section in the system message. Also cap the length of `/remember` and `memory add` content against the memory budget. A memory larger than the budget is skipped by retrieval and never seen again (found in Sprint 11a; `/summary` already has the check).
- [ ] S18-05 Secrets: confirm screening runs on every write path (`add`, `/remember`, `propose`, `approve`, consolidation) and that no output or saved eval run contains a matched secret.
- [ ] S18-06 Failure handling review: embedder down, model down, schema newer than code, locked database, corrupt FTS index (`reindex` recovers), full disk during a backup. Each must give a clear message and never lose a reply.
- [ ] S18-07 Document retention: superseded memories (30-day default), rejected proposal fingerprints (kept, purgeable), saved eval runs, pre-migration backups (never deleted automatically), where files live, and what leaves the machine (nothing, apart from calls to the configured local Ollama server).

**Upgrade safety**
- [ ] S18-08 Upgrade tests from fixtures built with the legacy snapshots in `tests/snapshots/legacy/`: a Sprint 1 database, a 0.2 database and a 0.5 database each migrate to the final schema with data intact and a backup created.
- [ ] S18-09 Test the downgrade guard: a 1.0 database opened by a 0.5 build (simulated by `SCHEMA_VERSION`) gives the "newer AMCO" error.

**Contracts and release**
- [ ] S18-10 Regenerate and freeze all snapshots as the 1.0 contract (CLI tree, schema, storage SQL, public imports). Rename the contract-test docstrings to 1.0 wording.
- [ ] S18-11 Update README and PROGRESS.md (summary only): features, commands, configuration table, limits, upgrade guide, privacy notes. README changes only when you ask.
- [ ] S18-12 Bump to `1.0.0rc1` (`pyproject.toml` and `__version__`), merge, and tag `v1.0.0-rc.1`.
- [ ] S18-13 Real-use trial of the release candidate: use AMCO for your own work for a set period. Log issues. Fix only real defects and regressions (no features).
- [ ] S18-14 Bump to `1.0.0`, tag `v1.0.0`, write the GitHub release notes.

### Acceptance criteria

1. Benchmark results and known limits are written down.
2. Upgrades from 0.1 to 0.5 databases work and keep their data.
3. The contract tests describe the 1.0 interface and pass.
4. Injection and secret-handling tests pass.
5. CI is green on all four platform and Python combinations.
6. `v1.0.0` is tagged.

---

## 8. Version release criteria

| Version | Released when |
|---|---|
| 0.6.0 | Baseline recorded, schema versioned, migrations safe, LTM works and its movement rules are tested |
| 0.7.0 | Hybrid retrieval shipped or consciously deferred under the ship rule, tuned results recorded |
| 0.8.0 | Capture works from chat into the inbox, secret screening active, no silent writes |
| 0.9.0 | Conflicts classified and resolvable, `review` handles near-duplicates and consolidation |
| 1.0.0 | Sprint 18 acceptance criteria met |

---

## 9. Release checklist (every version)

- [ ] All sprints of the version merged and CI green on `main`
- [ ] Version release criteria (section 8) met
- [ ] Full `amco eval run` saved and compared with the previous release
- [ ] Upgrade tested on a copy of a real database (the automatic backup appears)
- [ ] `version` bumped in `pyproject.toml` and `src/amco/__init__.py` together
- [ ] `PROGRESS.md` summarized for the version, README updated if requested
- [ ] Tag `vX.Y.Z` pushed and GitHub release notes written (including rollback point and any new settings)

---

## 10. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Sprint 12 (embedder, vector store, two platforms) | Could delay 0.7 | Split 12a, 12b, 12c from the start; fallback is shipping 0.7 on tuning alone and moving semantic search to 1.1 |
| Small fixture set misleads tuning | Wrong defaults | `train` and `dev` split, minimal-change rule, grow fixtures with every failure |
| 3B model unreliable for summaries and extraction | Poor capture quality | Rule-based extraction first, extractive fallback, proposals only, precision measured |
| Schema changes pile up (five migrations) | Migration bugs | Versioned migrations, transactional steps, automatic backup, legacy upgrade tests |
| Contract snapshots regenerated carelessly | Real regressions hidden | Read every snapshot diff, regenerate only in the causing sprint |
| Pure-Python vector scan too slow at scale | Slow chat in hybrid mode | Measure in 12c, document supported scale, vector extension planned for 1.1 |
| Scope creep from the deferred list | 1.0 slips | Deferred items need a recorded decision to return |
| Hybrid adds noise (vector search has no natural cutoff) | False inclusion rises, prompts fill with junk | Similarity floor calibrated on the benchmark; eval reports false inclusion; default stays fts unless the ship rule clearly passes |
| Embedding service latency and model swapping next to the chat model | Slow chat turns | Short query timeout, fallback to fts, measured in 12c |
| Hybrid adds one embedding call per chat turn (about 3s seen in hybrid-0.7) | Slow chat turns on small machines | Opt-in; short query timeout; keep_alive; documented in the README |

---

## 11. Change log (this plan)

| Date | Change | Reason |
|---|---|---|
| 2026-10-24 | Plan created | v0.5.0 released; scope narrowed to memory systems, retrieval, evaluation, capture, conflicts, maintenance |
| 2026-10-24 | Multi-runtime and project scoping moved to 1.1+ | Not needed for the six core features |
| 2026-10-24 | Sprint 11 (real LTM) added | Memory systems needed its own sprint |
| 2026-10-24 | Flexible sprints per version | Allows splitting heavy work such as Sprint 12 without changing scope |
| 2026-10-24 | Detailed task lists added to every sprint | Needed for sprint planning and tracking |
| 2026-10-24 | `kind` values changed to `fact`, `summary`, `record` | Archiving is already a tier move in `lifecycle.apply_finding` |
| 2026-10-24 | Consolidation undo changed to "delete the merged memory or restore originals" | `restore_memory` revives one memory at a time, while `delete_memory` revives everything the deleted memory replaced |
| 2026-10-24 | Eval harness takes `db_path` instead of setting an environment variable | `test_only_config_reads_the_environment` forbids `os.environ` outside `config.py` |
| 2026-10-24 | Sprint 12 pre-split into 12a, 12b, 12c | Riskiest sprint; split keeps each branch demonstrable |
| 2026-10-30 | Sprint 10 split into 10a (schema, migrations, backup) and 10b (evaluation) | Each half is demonstrable and mergeable alone |
| 2026-10-30 | Ship counting rule: judged by individual queries, at most 1 net query lost, raw counts beside percentages | 47 queries means one query is about 2 points |
| 2026-10-30 | Fixture expiry is `expires_in_days` (relative); fixtures frozen per version at the end of 10b | Fixtures must not rot; changes after the freeze need a recorded re-baseline |
| 2026-10-30 | Query field `forbid` added | `superseded`, `expired` and `duplicate` cases must assert absence |
| 2026-10-30 | Dataset folder `evaluation/datasets/` instead of `evaluation/fixtures/` | Avoids shadowing `fixtures.py` |
| 2026-10-30 | `train`/`dev` split assigned in 10b instead of Sprint 13 | Splitting before results are seen keeps the overfitting guard honest and avoids a re-baseline |
| 2026-10-30 | Fixture layer split into `fixture_types.py`, `fixture_parse.py`, `fixtures.py` | One job per module |
| 2026-10-30 | Metric conventions fixed: undefined is `None`; a hit needs every expected key in the top k; precision divides by returned results | Negatives must drop out of averages; the ship rule needs a binary per query |
| 2026-10-30 | `db_path` added to `ame.retrieve()` and `ame.prepare()` only, not `engine.answer()` | The harness bypasses `answer()`; Sprint 12 replaces the argument with `RetrievalOptions` |
| 2026-11-12 | `PROGRESS.md` introduced as the 0.6 to 1.0 sprint log | `DEV_PROGRESS.md` stays as the Sprints 1 to 9 history |
| 2026-11-12 | Fixture `turns` must start with a user turn (parser rule); `WorkingMemory.trim()` left unchanged | Real chat history always starts with a user turn, so the `trim()` quirk cannot occur outside fixtures |
| 2026-11-13 | `para-09` reworded; paraphrase guard now includes the target's category | The FTS5 index covers `category`, so "legal" matched `license` and the query was not a real paraphrase |
| 2026-11-13 | Run names must start with a letter or digit and must not end in `.json` | Blocks `.`, `..` and hidden-file names |
| 2026-11-13 | Run store split into `run_record`, `metadata`, `serialize`, `store`; summaries recomputed on load | One job per module; a saved file cannot disagree with itself |
| 2026-11-13 | Ship rule judged on both hit views (candidates and selected) | Strict reading of "net query lost"; `forbid` and `noise` flips are reported but excluded from the net |
| 2026-11-14 | Freeze test uses the newest FTS baseline in `benchmarks/`, not a fixed file name | Lets Sprint 11 add `ltm` fixtures by adding a newer baseline instead of deleting history |
| 2026-11-14 | `eval run` gates judge the candidates view; `compare --check` treats "not judged" as not met | A gate that cannot verify must not pass |
| 2026-11-16 | Label review of the first real run: 12 of 47 queries flagged, 0 labels changed | All 12 are real weaknesses (10 paraphrases, `follow-05`, `chat-04`), owned by Sprints 12 and 13 |
| 2026-11-17 | `DEV_PROGRESS.md` declared legacy and frozen; `PROGRESS.md` is the only sprint log from 0.6 on | DEV_PROGRESS covers Sprints 1 to 9 and is complete |
| 2026-11-19 | Sprint 11 split formally into 11a (storage, chat, retrieval, CLI, fixtures) and 11b (lifecycle, model-drafted summaries) | 11b needs the summarizer and lifecycle rules; 11a is demonstrable alone |
| 2026-11-19 | K7 to K10 added; S11-02a added | Source semantics, tier default, idempotent migration 2, and a regression-gate method that works with a changed fixture hash |
| 2026-11-19 | DEV_PROGRESS references in S13-10, S18-02, S18-11 and Sprint 10 criterion 5 changed to PROGRESS.md | DEV_PROGRESS is frozen |
| 2026-11-19 | S11-15 and S11-16 moved from 11b to 11a; K4 widened to "never promoted or archived"; K11 added | Archiving an idle persistent summary would undo an explicit promotion; the guard is 3 lines and testable now |
| 2026-11-19 | K12 to K14 added; S11-08a added | FTS5 indexes the category; oversize memories are silently skipped; the regression gate must work with a changed fixture hash |
| 2026-11-19 | Regression reference changed from the local `pre-sprint-11` run to the committed `benchmarks/fts-baseline-0.6.json` | A local run is not reproducible in CI; the committed baseline is |
| 2026-11-22 | Sprint 11a Step 2 delivered: sessions, /summary, summaries.py, lifecycle guard | S11-06 to S11-08, S11-08a, S11-11, S11-15, S11-16 done; K11 to K14 in force |
| 2026-11-23 | Sprint 11a Steps 3 to 5 delivered; 11a complete | S11-12 to S11-14, S11-17 to S11-21 done; the 11a regression gate holds (zero flips on the 47 original queries) |
| 2026-11-23 | K15 (stable fixture hash) replaces the K10 plan | New optional fields no longer change the hash of an unchanged dataset, so the existing baseline stayed valid until the dataset changed |
| 2026-11-23 | K16, K17 added; `summaries` layering row corrected to `working` only | Label date source; one size rule for every way a summary is saved |
| 2026-11-23 | Long-summary fixtures added to S13-03 | The 11a fixtures use short summaries and may understate the BM25 length effect |
| 2026-11-30 | Sprint 11b delivered; branch renamed `sprint-11b-model-drafted-summaries` | The lifecycle half of 11b moved into 11a, so the old name was wrong |
| 2026-11-30 | K18 to K22 added | Draft confidence, approval flow, entry point, coverage reporting, known limit |
| 2026-11-30 | v0.6.0 released | Release criteria met: baseline recorded, schema versioned, migrations safe, LTM works and its movement rules are tested |
| 2026-12-09 | v0.7 embedding model set to Qwen3-Embedding-0.6B; no reranker; FTS5 stays as fallback | User decision |
| 2026-12-09 | License is MIT; new files carry the MIT SPDX header | User decision |
| 2026-12-09 | Embedder.embed gained a query flag | Qwen3-Embedding is instruction-aware |
| 2026-12-09 | Adapter makes one request per call; batching moved to semantic | Per-batch commits and abort need the caller's view |
| 2026-12-09 | storage/vecmath.py split from storage/vectors.py | One job per module |
| 2026-12-09 | amco memory vectors added to 12a | A demonstrable sprint |
| 2026-12-09 | Tests moved to <area>_tests/ with importlib import mode | User decision |
| 2026-12-09 | Sprint 12a merged | Embedder, vector store, reindex --vectors, hybrid-mode write hooks |
| 2026-12-09 | 12b design: similarity floor, fixed fallback rules, eval never silently falls back, query timeout | Problems found in the 12a review (PROGRESS.md) |
| 2026-12-09 | 12b comparison baseline changed to benchmarks/release-0.6.0.json | fts-baseline-0.6.json has 47 queries and is outdated |
| 2026-12-11 | Sprint 12b merged | Hybrid retrieval, fusion, fallbacks, eval support |
| 2026-12-11 | Floor 0.40 and rrf chosen; hybrid is opt-in, default mode stays fts | Sweep result recorded in E12 |
| 2026-12-11 | Sprint 12c scope extended: eval perf harness, shortened embeddings (opt-in), per-use timeouts, keep_alive, live test, parity guards | Open pushbacks from 12a and 12b (PROGRESS.md) |
| 2026-12-13 | Sprint 12c merged; 256 dimensions rejected, default stays the model's own size | E13 |
| 2026-12-13 | Sprint 13: fixtures grow first (66 queries, 41 memories), then both modes are re-baselined with unchanged code | R4; every later change is measured on the same dataset |
| 2026-12-13 | Adoption rule R5 and weights rule R6 written before measuring | Same discipline as the 12b decision rule |
| 2026-12-13 | Depths become settings; weights tuning is declared a sensitivity analysis | Most queries return fewer candidates than the depth |
| 2026-12-13 | The 11a regression gate is replaced by a zero-loss gate against fts-baseline-0.7 | The dataset changed on purpose |
| 2026-12-15 | v0.7.0 released | Release criteria met: hybrid shipped as an optional mode under the ship rule; tuned results recorded |.
| 2026-12-16 | Sprint 14 merged | Proposals inbox, secret screening, `eval screening`; CI green; 0 flips against pre-sprint-14 |
| 2026-12-16 | One command per eval suite: `eval screening`, `eval capture`, `eval conflicts` replace `eval run --suite` | `eval run` has 16 retrieval-only flags (P53) |
| 2026-12-16 | Proposal text caps are per kind and refuse instead of truncate | A flat 500 cap blocks summary proposals; the AME never truncates |
| 2026-12-16 | Automatic capture drops flagged candidates as well as blocked ones | Automatic writes must not create work needing --force |
| 2026-12-16 | Migration 5 (proposal period columns) added to Sprint 15; conflicts migration becomes 6 | A summary proposal must keep its period |
| 2026-12-16 | `AMCO_CAPTURE=auto|manual|off` added | User control over automatic capture |
| 2026-12-16 | S15-14 (model-assisted extraction) deferred to 1.1 | C14 |
| 2026-12-16 | Branch names follow `sprint-#-<short title>` | User decision |