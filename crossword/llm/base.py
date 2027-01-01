"""The one door to any model. Another provider only needs `ask`."""
from __future__ import annotations

from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


class UsageLimit(LLMError):
    """The free allowance is used up for now. Rerunning later resumes from the cache."""


class LLM(Protocol):
    name: str

    def ask(self, system: str, prompt: str, schema: type[T], model: str, salt: str = "") -> T: ...
