"""Chooses the grid and clue levels most likely to land every persona on 5 or 6 words."""
from __future__ import annotations

from dataclasses import dataclass

from ..config import TARGET
from ..grid import Layout
from ..learning.policy import ACCESS, LEVELS, Policy, access
from ..models import Topic
from ..player.personas import PERSONAS


@dataclass(frozen=True)
class Idea:
    """A word that passed every check, with a clue for each usable level."""
    answer: str
    article: int
    topic: Topic
    in_headline: bool
    evidence: str
    quality: float
    clues: tuple[tuple[str, str], ...]     # (level, clue)

    def clue(self, level: str) -> str:
        return dict(self.clues)[level]


@dataclass(frozen=True)
class Choice:
    layout: Layout
    levels: dict[str, str]                 # answer -> level
    expected: dict[str, float]             # persona -> words expected to be solved
    on_target: dict[str, float]            # persona -> chance of landing on target


def spread(chances: list[float]) -> list[float]:
    """Probability of solving exactly 0, 1, 2... words."""
    out = [1.0]
    for p in chances:
        out = [(out[i] if i < len(out) else 0) * (1 - p) + (out[i - 1] * p if i else 0)
               for i in range(len(out) + 1)]
    return out


def choose(layouts: list[Layout], ideas: dict[str, Idea], policy: Policy) -> Choice | None:
    chance = {(p.name, a, l): policy.chance(p.name, a, l) for p in PERSONAS for a in ACCESS for l in LEVELS}
    best, best_score = None, float("-inf")
    for layout in layouts:
        words = [ideas[e.answer] for e in layout.entries]
        seen = {p.name: [access(p, w.topic, w.in_headline) for w in words] for p in PERSONAS}
        options = [[l for l, _ in w.clues] for w in words]

        def rate(levels: list[str]) -> float:
            hits = [_on_target([chance[n, a, l] for a, l in zip(kinds, levels)]) for n, kinds in seen.items()]
            # The worst-off persona counts extra: all three must land, not just the average.
            return sum(hits) / len(hits) + min(hits) + 0.02 * layout.score    # style only breaks near-ties

        # Start from each end of the difficulty range and change one clue at a time while it helps.
        for start in (0, -1):
            levels = [o[start] for o in options]
            score, improved = rate(levels), True
            while improved:
                improved = False
                for i, choices in enumerate(options):
                    for level in choices:
                        trial = levels[:i] + [level] + levels[i + 1:]
                        if (new := rate(trial)) > score + 1e-9:
                            levels, score, improved = trial, new, True
            if score > best_score + 1e-9:
                best_score = score
                chances = {n: [chance[n, a, l] for a, l in zip(kinds, levels)] for n, kinds in seen.items()}
                best = Choice(layout, dict(zip((w.answer for w in words), levels)),
                              {n: round(sum(c), 2) for n, c in chances.items()},
                              {n: round(_on_target(c), 2) for n, c in chances.items()})
    return best


def _on_target(chances: list[float]) -> float:
    return sum(spread(chances)[TARGET[0]:TARGET[1] + 1])
