"""What a grid builder takes and returns. Any solver that fits this can replace ours."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

SIZE = 9
WORDS = 8


@dataclass(frozen=True)
class Candidate:
    answer: str
    weight: float = 1.0          # how much the creator wants this word
    tags: frozenset[str] = field(default_factory=frozenset)  # counted by quotas
    group: str | None = None     # at most one word per group, e.g. one per article


@dataclass(frozen=True)
class Entry:
    id: str
    direction: str
    row: int                     # 1-based, as in the puzzle file
    col: int
    answer: str


@dataclass(frozen=True)
class Layout:
    grid: tuple[str, ...]
    entries: tuple[Entry, ...]
    crossings: int
    score: float

    @property
    def answers(self) -> frozenset[str]:
        return frozenset(e.answer for e in self.entries)


Quotas = dict[str, tuple[int, int]]  # tag -> (min, max) number of words


class GridBuilder(Protocol):
    def build(self, candidates: list[Candidate], quotas: Quotas | None = None,
              top: int = 5, seed: int = 0) -> list[Layout]:
        """Best layouts first. An empty list means no valid grid was found."""
        ...
