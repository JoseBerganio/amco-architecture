# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

from __future__ import annotations

from typing import Protocol, runtime_checkable


class ModelError(RuntimeError):
    """Raised by a model adapter when a request cannot be completed.

    It subclasses RuntimeError so every existing `except RuntimeError` handler
    (and test) keeps working.
    """


@runtime_checkable
class ChatModel(Protocol):
    """The contract every model adapter follows."""

    @property
    def name(self) -> str: ...

    def chat(self, messages: list[dict[str, str]]) -> str: ...
    

@runtime_checkable
class Embedder(Protocol):
    """The contract every embedding adapter follows.

    `query=True` marks search queries, which some models embed differently
    from stored documents. One call is one request; callers do the batching.
    """

    @property
    def name(self) -> str: ...

    def embed(
        self, texts: list[str], *, query: bool = False, timeout: float | None = None
    ) -> list[list[float]]: ...