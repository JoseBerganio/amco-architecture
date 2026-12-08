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