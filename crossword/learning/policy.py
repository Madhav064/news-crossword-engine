"""Everything the creator has learned. This is the only thing that changes between rounds."""
from __future__ import annotations

from math import exp, log
from typing import Literal

from pydantic import BaseModel

from ..models import Topic
from ..player.personas import Persona

# How openly a clue points at its answer. Which to use, and when, is for the creator to learn.
LEVELS = ("direct", "oblique", "insider")
Level = Literal["direct", "oblique", "insider"]

# What a persona can know about a word, using only the reading habits given in the assignment:
#   full      it read the whole article
#   headline  it saw only headlines, but the answer is in one of them
#   hidden    it saw only headlines, and the answer is in none of them
ACCESS = ("full", "headline", "hidden")

START = 0.5       # before any evidence, every kind of word is a coin toss
START_WEIGHT = 2  # how many observations a borrowed belief is worth
TILT = {"direct": 0.5, "oblique": 0.0, "insider": -0.5}   # untried levels are assumed to be in this order
SHARE = 4         # how strongly a persona borrows from the average of all three


def access(persona: Persona, topic: Topic, in_headline: bool) -> str:
    return "full" if topic in persona.reads else "headline" if in_headline else "hidden"


class Lesson(BaseModel):
    level: Level          # the only kind of clue it applies to
    text: str
    because: str
    learned_in_round: int


class Policy(BaseModel):
    version: int = 0
    # "persona/access/level" -> [solved, missed], older rounds counting for less
    counts: dict[str, list[float]] = {}
    lessons: list[Lesson] = []
    used: list[str] = []  # answers from earlier puzzles, not to be repeated

    def _mean(self, kind: str, prior: float) -> float:
        rows = [v for k, v in self.counts.items() if k.split("/", 1)[1].startswith(kind)]
        solved, total = sum(r[0] for r in rows), sum(sum(r) for r in rows)
        return (solved + prior * START_WEIGHT) / (total + START_WEIGHT)

    def _pooled(self, kind: str) -> float:
        """All personas together. A level with little evidence borrows from the other levels of the
        same access, so one round of headline words teaches something about every headline word."""
        how, level = kind.split("/")
        base = self._mean(f"{how}/", START)
        return self._mean(kind, 1 / (1 + exp(-(log(base / (1 - base)) + TILT[level]))))

    def chance(self, persona: str, how: str, level: str) -> float:
        """Estimated probability that this persona solves this kind of word."""
        kind = f"{how}/{level}"
        solved, missed = self.counts.get(f"{persona}/{kind}", (0.0, 0.0))
        return (solved + SHARE * self._pooled(kind)) / (solved + missed + SHARE)

    def table(self) -> dict[str, float]:
        """Pooled estimates, for the log."""
        return {f"{a}/{l}": round(self._pooled(f"{a}/{l}"), 2) for a in ACCESS for l in LEVELS}
