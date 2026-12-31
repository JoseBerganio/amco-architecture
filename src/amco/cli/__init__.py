# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from __future__ import annotations

import typer

from ..engine import answer, summarize
from .chat import run_chat
from .evaluation import eval_app
from .memory import memory_app
from .system import init, version

app = typer.Typer(help="AMCO — Adaptive Memory Controller", no_args_is_help=True)
app.add_typer(memory_app, name="memory")
app.add_typer(eval_app, name="eval")


@app.callback()
def main() -> None:
    """AMCO local-first memory orchestration prototype."""


app.command()(version)
app.command()(init)


@app.command(name="chat")
def chat_command() -> None:
    """Start a memory-enabled interactive chat with Ollama."""
    run_chat(answer, summarize)
