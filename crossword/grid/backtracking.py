"""Randomised backtracking search for a connected 8-word grid.

Every word after the first must cross a placed word, so the grid is always connected.
No two words may touch side by side or end to end, so the letters on the grid never
spell anything that is not in the word list.
"""
from __future__ import annotations

import random
import time

from .base import SIZE, WORDS, Candidate, Entry, Layout, Quotas

ACROSS, DOWN = 0, 1
STEP = {ACROSS: (0, 1), DOWN: (1, 0)}


class BacktrackingGridBuilder:
    def __init__(self, seconds: float = 30.0, crossing_bonus: float = 0.25,
                 branch: int = 6, nodes_per_start: int = 40, max_starts: int = 400):
        self.seconds = seconds              # safety net only; max_starts ends the search, so results repeat on any machine
        self.crossing_bonus = crossing_bonus
        self.branch = branch
        self.nodes_per_start = nodes_per_start
        self.max_starts = max_starts

    def build(self, candidates: list[Candidate], quotas: Quotas | None = None,
              top: int = 5, seed: int = 0) -> list[Layout]:
        pool = list({c.answer: c for c in candidates if 3 <= len(c.answer) <= SIZE}.values())
        for c in pool:
            if not (c.answer.isascii() and c.answer.isalpha() and c.answer.isupper()):
                raise ValueError(f"answers must be A-Z only: {c.answer!r}")
        search = _Search(pool, quotas or {}, random.Random(seed), self)
        deadline = time.monotonic() + self.seconds
        for _ in range(self.max_starts):
            if time.monotonic() > deadline or len(pool) < WORDS:
                break
            search.run_once()
        return sorted(search.found.values(), key=lambda l: (-l.score, l.grid))[:top]


class _Search:
    def __init__(self, pool, quotas, rng, cfg):
        self.pool, self.quotas, self.rng, self.cfg = pool, quotas, rng, cfg
        self.found: dict[frozenset[str], Layout] = {}   # best layout per set of words

    def run_once(self) -> None:
        self.cells: dict[tuple[int, int], str] = {}
        self.used: dict[tuple[int, int], set[int]] = {}
        self.placed: list[tuple[Candidate, int, int, int]] = []
        self.nodes = 0
        # A fresh random order each start, biased towards words the creator wants.
        self.rank = {c.answer: c.weight * self.rng.uniform(0.5, 1.5) for c in self.pool}
        first = max(self.pool, key=lambda c: self.rank[c.answer] * self.rng.random())
        d = self.rng.choice((ACROSS, DOWN))
        along, across = self.rng.randint(0, SIZE - len(first.answer)), self.rng.randrange(SIZE)
        r, c = (across, along) if d == ACROSS else (along, across)
        self._place(first, r, c, d)
        self._extend()

    def _extend(self) -> bool:
        if len(self.placed) == WORDS:
            self._record()
            return True
        self.nodes += 1
        if self.nodes > self.cfg.nodes_per_start or not self._quotas_reachable():
            return False
        moves = self._moves()
        for _, cand, r, c, d in moves[: self.cfg.branch]:
            undo = self._place(cand, r, c, d)
            if self._extend():
                return True
            self._undo(undo)
        return False

    def _moves(self):
        names = {p[0].answer for p in self.placed}
        groups = {p[0].group for p in self.placed if p[0].group}
        by_letter: dict[str, list[tuple[int, int]]] = {}
        for pos, ch in self.cells.items():
            if len(self.used[pos]) == 1:
                by_letter.setdefault(ch, []).append(pos)
        moves = []
        for cand in self.pool:
            if cand.answer in names or (cand.group and cand.group in groups) or self._over_quota(cand):
                continue
            for i, ch in enumerate(cand.answer):
                for (y, x) in by_letter.get(ch, ()):
                    d = DOWN if ACROSS in self.used[(y, x)] else ACROSS
                    dy, dx = STEP[d]
                    r, c = y - dy * i, x - dx * i
                    crossings = self._fits(cand.answer, r, c, d)
                    if crossings:
                        value = self.rank[cand.answer] + self.cfg.crossing_bonus * crossings
                        moves.append((value + 0.2 * self.rng.random(), cand, r, c, d))
        moves.sort(key=lambda m: -m[0])
        return moves

    def _fits(self, word: str, r: int, c: int, d: int) -> int:
        """Number of crossings if the word may go here, else 0."""
        dy, dx = STEP[d]
        end_r, end_c = r + dy * (len(word) - 1), c + dx * (len(word) - 1)
        if r < 0 or c < 0 or end_r >= SIZE or end_c >= SIZE:
            return 0
        if (r - dy, c - dx) in self.cells or (end_r + dy, end_c + dx) in self.cells:
            return 0
        crossings = 0
        for i, ch in enumerate(word):
            pos = (r + dy * i, c + dx * i)
            if pos in self.cells:
                if self.cells[pos] != ch or d in self.used[pos]:
                    return 0
                crossings += 1
            elif (pos[0] + dx, pos[1] + dy) in self.cells or (pos[0] - dx, pos[1] - dy) in self.cells:
                return 0
        return crossings

    def _place(self, cand, r, c, d):
        dy, dx = STEP[d]
        touched = []
        for i, ch in enumerate(cand.answer):
            pos = (r + dy * i, c + dx * i)
            self.cells[pos] = ch
            self.used.setdefault(pos, set()).add(d)
            touched.append(pos)
        self.placed.append((cand, r, c, d))
        return touched, d

    def _undo(self, undo) -> None:
        touched, d = undo
        for pos in touched:
            self.used[pos].discard(d)
            if not self.used[pos]:
                del self.used[pos], self.cells[pos]
        self.placed.pop()

    def _count(self, tag: str) -> int:
        return sum(tag in p[0].tags for p in self.placed)

    def _over_quota(self, cand: Candidate) -> bool:
        return any(t in self.quotas and self._count(t) >= self.quotas[t][1] for t in cand.tags)

    def _quotas_reachable(self) -> bool:
        left = WORDS - len(self.placed)
        return all(lo - self._count(t) <= left for t, (lo, _) in self.quotas.items())

    def _record(self) -> None:
        if any(not lo <= self._count(t) <= hi for t, (lo, hi) in self.quotas.items()):
            return
        crossings = sum(len(u) == 2 for u in self.used.values())
        score = sum(p[0].weight for p in self.placed) + self.cfg.crossing_bonus * crossings
        key = frozenset(p[0].answer for p in self.placed)
        if key not in self.found or score > self.found[key].score:
            self.found[key] = self._layout(crossings, score)

    def _layout(self, crossings: int, score: float) -> Layout:
        rows = tuple("".join(self.cells.get((r, c), "#") for c in range(SIZE)) for r in range(SIZE))
        starts = sorted({(r, c) for _, r, c, _ in self.placed})
        number = {pos: n for n, pos in enumerate(starts, 1)}
        entries = sorted(
            (Entry(f"{number[(r, c)]}{'AD'[d]}", ("across", "down")[d], r + 1, c + 1, cand.answer)
             for cand, r, c, d in self.placed),
            key=lambda e: (int(e.id[:-1]), e.id[-1]))
        return Layout(rows, tuple(entries), crossings, score)
