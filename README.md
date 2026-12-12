# AMCO — Adaptive Memory Controller

A local-first memory layer for local LLMs. AMCO stores information outside the model, retrieves only what is relevant to the current question, and fits it into the model's context window.

**Status:** early prototype (v0.6.0). The CLI, SQLite storage with full-text search and ranking, Working Memory, the Adaptive Memory Engine pipeline, memory hygiene, lifecycle review, Ollama integration, safe database upgrades, a retrieval benchmark, and Long-Term Memory summaries (typed with `/summary` or drafted by the model with `/summarize`) work. Semantic search and automatic memory capture are still to come.

## Why AMCO

Local models have a limited context window and forget everything between sessions. AMCO sits between you and the model and decides what the model should see for the task at hand, rather than giving it everything it has ever stored. It does not retrain or modify the model.

## Features

- **Persistent memory in SQLite**: add, list, inspect, update, search, supersede, and delete memories, with category, type (`persistent` or `long_term`), confidence, source, expiry, and timestamps.
- **Long-Term Memory summaries**: a memory has a kind (`fact`, `summary` or `record`). `/summary <text>` saves a session summary to long-term memory with its session and period. Summaries are labelled in the prompt, retrieved by history questions, and never moved between tiers by `review`. `/summarize` asks the model for a draft that you approve, edit or discard.
- **Full-text search with ranking**: SQLite FTS5 finds memories by word (with stemming), then ranks them by relevance, confidence, freshness, and usefulness. Use `--explain` to see how each result was scored.
- **Adaptive Memory Engine (AME)**: every chat message goes through a pipeline that classifies the request, decides how much to retrieve, drops duplicates, flags overlapping memories, fits everything into the context budget, and builds the prompt. Greetings skip retrieval, and short follow-ups use your recent messages and pinned task. Type `/why` to see how the last answer's context was chosen.
- **Working Memory in chat**: conversation history, a pinned task, and a token-budgeted prompt that drops the oldest turns first when the context fills up.
- **Context budgeting**: retrieved memories are selected to fit a token budget, and a memory is skipped rather than cut short.
- **Memory hygiene**: identical memories are blocked, similar ones are flagged, outdated memories can be superseded (hidden but kept and restorable), and memories can expire.
- **Lifecycle review**: `amco memory review` suggests deleting expired or long-superseded memories, archiving idle ones, and promoting well-used ones. Nothing changes unless you pass `--apply`.
- **Safe database upgrades**: the schema is versioned. Before a real upgrade AMCO copies the database to `<name>.bak-v<old version>` next to it and never overwrites an existing backup. A failed upgrade rolls back, and a database made by a newer AMCO is refused with a clear message instead of being damaged.
- **Retrieval benchmark**: `amco eval run` runs a fixed benchmark (37 memories, 55 queries) through the real retrieval pipeline and reports hits, recall, MRR, precision, token use and latency, overall and per tag. Runs can be saved and compared, and `amco eval compare --check` exits with an error if retrieval quality drops by more than one query net. It never opens your memory database and does not need Ollama.
- **Local model through an adapter**: talks to Ollama by default (Qwen 2.5 3B, 4-bit quantized). The engine depends on a small `ChatModel` interface rather than on Ollama itself, so other runtimes can be added without touching the memory logic.
- **Memories are treated as data, not instructions**: the system prompt tells the model not to follow instructions found inside retrieved memories.
- **User control**: memories are saved only when you explicitly add them, and you can inspect, edit, supersede, and delete any of them.
- **Tests run without Ollama**: the model is mocked in the test suite.

## Requirements

- Python 3.11 or newer
- [Ollama](https://ollama.com) installed and running
- A pulled model (the default is `qwen2.5:3b`)

## Install

```bash
git clone https://github.com/JoseBerganio/amco-architecture.git
cd amco-architecture
python -m venv .venv
```

Activate the virtual environment:

- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- macOS/Linux: `source .venv/bin/activate`

Then install and set up:

```bash
python -m pip install -e ".[dev]"
ollama pull qwen2.5:3b
amco init
```

### Upgrading

**From 0.2.x to 0.5.0:** no action needed. Version 0.5 does not change the database, the commands, or their output.

**From 0.5.x to 0.6.0:** no action needed. The first time an older database is opened, AMCO adds the new columns and saves a backup named `<database file>.bak-v<old version>` next to it; backups are never deleted automatically. 0.5 builds refuse the upgraded database with a "newer AMCO" message. To go back to 0.5, restore the backup.

```bash
cp ~/.amco/amco.sqlite3 ~/.amco/amco.sqlite3.bak                      # macOS/Linux
Copy-Item $HOME\.amco\amco.sqlite3 $HOME\.amco\amco.sqlite3.bak       # Windows PowerShell
```

## Quick start

```bash
amco memory add "My Project uses Python and SQLite for its prototype." --type persistent
amco memory list
amco memory search "storage" --explain
amco chat
```

Then ask something in the chat, such as `What does AMCO use for storage?`. After each answer, AMCO shows which memory IDs it retrieved.


## Semantic search (optional)

Full-text search matches words. Semantic search also finds memories that mean the same thing in different words. It needs a local embedding model and is off by default.

```bash
ollama pull qwen3-embedding:0.6b
amco memory reindex --vectors          # embed every stored memory (safe to re-run)
amco memory vectors                    # coverage check
amco memory vectors --query "Which datastore holds our records?"   # preview matches
AMCO_RETRIEVAL_MODE=hybrid amco chat   # use it in chat (PowerShell: $env:AMCO_RETRIEVAL_MODE="hybrid")
```

If the embedding model is not available, AMCO falls back to full-text search and says so (`/why` shows the details). New memories are embedded when you save them in hybrid mode; anything missed is picked up by `amco memory reindex --vectors`.


To measure retrieval quality:

```bash
amco eval run --verbose
amco eval run --save mine --note "$(git rev-parse --short HEAD)"
amco eval compare mine mine --check
```

Baselines are kept in `benchmarks/`. Clear any `AMCO_*` settings before a run, because they change the numbers.


## CLI reference

| Command | Purpose |
|---------|---------|
| `amco version` | Show the version |
| `amco init` | Create the workspace and database |
| `amco chat` | Interactive chat with memory retrieval |
| `amco memory add "text" [-c category] [-t type] [-k kind] [--confidence 0-1] [--expires DATE] [--supersedes ID] [--force]` | Save a memory (blocks exact duplicates unless `--force`; the type follows the kind unless `-t` is given; a summary is size-checked) |
| `amco memory list [-t type] [-k kind] [--all]` | List active memories (`--all` includes superseded and expired) |
| `amco memory update <id> [--content ...] [-c ...] [-t ...] [-k ...] [--confidence ...] [--expires DATE\|none]` | Edit a memory |
| `amco memory inspect <id>` | Show one memory in full |
| `amco memory supersede <old-id> <new-id>` | Replace a memory with another (the old one is hidden, not deleted) |
| `amco memory restore <id>` | Bring a superseded memory back |
| `amco memory review [--apply] [--yes]` | Suggest (or apply) lifecycle changes |
| `amco memory search "words" [--limit N] [--explain]` | Ranked full-text search |
| `amco memory reindex` | Rebuild the search index |
| `amco memory delete <id> [--yes]` | Delete a memory |
| `amco eval run [--fixtures PATH] [--k N] [--tag TAG] [--save NAME] [--out FILE] [--overwrite] [--note TEXT] [--verbose] [--json] [--min-recall X] [--min-mrr X]` | Run the retrieval benchmark and report the results |
| `amco eval compare <A> <B> [--force] [--check]` | Compare two saved runs (names or file paths) |
| `amco eval list` | List saved runs |

### Chat commands

| Command | Purpose |
|---------|---------|
| `/task <text>` | Set the current task (kept in Working Memory) |
| `/task` | Show the current task |
| `/task clear` | Clear the current task |
| `/remember <text>` | Save text to Persistent Memory |
| `/summary <text>` | Save a session summary to Long-Term Memory |
| `/summarize` | Draft a summary with the model, then approve, edit or discard it |
| `/status` | Show Working Memory, session and context usage |
| `/clear` | Reset Working Memory (history, task and a new session) |
| `/why` | Explain how the last answer's memories were chosen |
| `/help` | List chat commands |
| `/exit` | Quit |

## Configuration

Settings come from environment variables.

| Variable | Default | Purpose |
|----------|---------|---------|
| `AMCO_DB_PATH` | `~/.amco/amco.sqlite3` | Database location |
| `AMCO_OLLAMA_URL` | `http://localhost:11434` | Ollama server |
| `AMCO_MODEL` | `qwen2.5:3b` | Model name |
| `AMCO_PROVIDER` | `ollama` | Model adapter to use (only `ollama` exists so far) |
| `AMCO_CONTEXT_TOKENS` | `4096` | Context window, also sent to Ollama as `num_ctx` |
| `AMCO_RESERVED_OUTPUT_TOKENS` | `512` | Space kept free for the model's reply |
| `AMCO_MEMORY_TOKENS` | `1024` | Cap on tokens spent on retrieved memories |
| `AMCO_TIMEOUT_SECONDS` | `300` | Model request timeout |
| `AMCO_WEIGHT_RELEVANCE` | `0.65` | Ranking weight for relevance |
| `AMCO_WEIGHT_CONFIDENCE` | `0.15` | Ranking weight for confidence |
| `AMCO_WEIGHT_FRESHNESS` | `0.05` | Ranking weight for freshness |
| `AMCO_WEIGHT_USEFULNESS` | `0.15` | Ranking weight for usefulness |
| `AMCO_FRESHNESS_HALF_LIFE_DAYS` | `180` | Days for the freshness score to halve |
| `AMCO_FOLLOWUP_MIN_TERMS` | `3` | Fewer meaningful terms than this triggers history-aware retrieval |
| `AMCO_FOLLOWUP_TURNS` | `2` | User turns borrowed for follow-up retrieval |
| `AMCO_STALE_DAYS` | `90` | Idle days before `review` suggests archiving a persistent memory |
| `AMCO_PROMOTE_USES` | `5` | Uses before `review` suggests promoting a long-term memory |
| `AMCO_SUPERSEDED_RETENTION_DAYS` | `30` | Days a superseded memory is kept before `review` suggests deleting it |
| `AMCO_EVAL_DIR` | `<database folder>/eval` | Where `amco eval --save` stores runs |
| `AMCO_RETRIEVAL_MODE` | `fts` | `fts` or `hybrid` (full-text plus semantic) |
| `AMCO_EMBED_MODEL` | `qwen3-embedding:0.6b` | Embedding model served by Ollama |
| `AMCO_RETRIEVAL_FUSION` | `rrf` | How text and semantic results are combined: `rrf` or `weighted` |
| `AMCO_RRF_K` | `60` | RRF constant |
| `AMCO_VECTOR_MIN_SCORE` | `0.40` | Weakest cosine similarity a semantic match may have |
| `AMCO_EMBED_BATCH` | `16` | Memories per embedding request when reindexing |
| `AMCO_EMBED_TIMEOUT_SECONDS` | `120` | Timeout for embedding stored memories |
| `AMCO_EMBED_WRITE_TIMEOUT_SECONDS` | `30` | Timeout for embedding one memory while saving |
| `AMCO_EMBED_QUERY_TIMEOUT_SECONDS` | `20` | Timeout for embedding a search query |
| `AMCO_EMBED_QUERY_INSTRUCTION` | (built in) | Task line added to queries for the embedding model |
| `AMCO_EMBED_DIMENSIONS` | (model size) | Shorten embeddings to this many dimensions (reindex after changing it) |
| `AMCO_EMBED_KEEP_ALIVE` | (Ollama default) | How long Ollama keeps the embedding model loaded, for example `30m` |

Ranking weights are starting defaults and have not been tuned yet.

Example (PowerShell):

```powershell
$env:AMCO_CONTEXT_TOKENS="2048"; amco chat
```

Set `AMCO_CONTEXT_TOKENS` to a value your machine can handle. A larger context window uses more RAM and slows responses.

## Testing

```bash
pytest
```

The tests use temporary databases and a mocked model, so Ollama does not need to be running.

GitHub Actions runs the suite on Ubuntu and Windows with Python 3.11 and 3.13. Contract tests guard the command tree, the database schema, and the public imports.

```
src/amco/
├── ame.py         # Adaptive Memory Engine: analysis, conflicts, budgeting, assembly
├── config.py      # All environment-based settings
├── engine.py      # Public answer() entry point (AME plus the model call)
├── lifecycle.py   # Memory review: expiry, supersession, archive, promote
├── ranking.py     # Scoring formula
├── summaries.py   # Size rule and prompt labels for long-term summaries
├── working.py     # Working Memory and token estimation
├── cli/           # Typer commands: system, memory group, chat loop
├── evaluation/    # Benchmark: fixtures, metrics, runner, saved runs, comparison, reports
│   └── datasets/  # Packaged default benchmark (default.json)
├── models/        # Model adapter interface and the Ollama adapter
└── storage/       # SQLite: connection, schema versioning, backups, records, hygiene, search
tests/             # pytest suite, including contract tests and snapshots
benchmarks/        # Committed retrieval baselines (frozen per version)
.github/workflows/ci.yml   # CI on Ubuntu and Windows, Python 3.11 and 3.13
```

## Roadmap

| Version | Focus | Status |
|---------|-------|--------|
| 0.1 to 0.5 | Foundation, storage, Working Memory, search and ranking, AME, hygiene, modular refactor | Done |
| 0.6 | Measure and structure: safe migrations, evaluation harness and baseline, real Long-Term Memory | Done |
| 0.7 | Embeddings and hybrid retrieval, tuned ranking, better follow-ups and classifier | Next |
| 0.8 | Capture: proposals inbox, secret screening, capture from chat | Planned |
| 0.9 | Conflict classification and resolution, near-duplicates and consolidation | Planned |
| 1.0 | Final evaluation, hardening, release | Planned |

See [PROGRESS.md](PROGRESS.md) for the 0.6 to 1.0 development log. [DEV_PROGRESS.md](/legacy_md_files/DEV_PROGRESS.md) is the frozen history of Sprints 1 to 9.

## Known limitations

- Search matches words and their stems, not meaning; semantic search is not implemented yet.
- Overlapping memories are flagged to the model using a term-overlap heuristic, which cannot tell a contradiction from a complementary fact.
- The request classifier is rule-based and English-only.
- Short follow-up questions borrow terms from your recent messages and pinned task, but not from the model's replies.
- Ranking weights are untuned defaults (tuning is planned for 0.7, using the benchmark).
- Token counts are estimates (about 4 characters per token).
- Older chat turns are dropped, not summarized.
- Memories are never saved automatically; use `amco memory add` or `/remember`.
- A 3B model may sometimes ignore or misuse retrieved memories. Use `/why` and the retrieved IDs shown after each answer to tell retrieval problems from model problems.
- Only the Ollama adapter is implemented so far; the adapter interface is in place for others.
- Retrieval quality is measured (**35 of 45** benchmark queries answered under full-text search; the 55-query benchmark may read 34 of 45 if every long-term query hits, so confirm it against your run), but all 10 paraphrase queries miss, because search matches words and not meaning. That is the target for embeddings in 0.7.
- Backups are only made automatically before a schema upgrade. There are no export or import commands yet.
- A long summary can rank below a short fact for the same words, because full-text ranking favours short documents. It has not been tuned yet.
- A model-drafted summary is saved at confidence 0.8, and only the turns still in Working Memory can be summarized.

## Privacy

Everything runs locally: the database lives on your machine (by default in `~/.amco/`), and the model runs through your local Ollama server. Local does not automatically mean private, though. Check where your logs, backups, and any synced folders end up.


## License

AMCO — Adaptive Memory Controller
Copyright (c) 2026 Jose Berganio

AMCO is licensed under the MIT License.

You are free to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of this software, subject to the conditions of the MIT License.

The software is provided "AS IS", without warranty of any kind, express or implied. The full license text is in [LICENSE](LICENSE).
