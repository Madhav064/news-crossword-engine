"""Holds the answers so the player never has to be trusted with them."""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..models import Attempt, Play, Puzzle
from .personas import Persona


@dataclass(frozen=True)
class ClueView:
    """Everything a solver can see about one word."""
    id: str
    clue: str
    length: int
    pattern: str     # letters filled in by crossing words, _ for the rest


class Referee:
    def __init__(self, puzzle: Puzzle, persona: Persona):
        self._persona = persona
        self._answers = {w.id: w.answer for w in puzzle.words}
        self._clues = {w.id: w.clue for w in puzzle.words}
        self._cells = {
            w.id: [(w.row + i * (w.direction == "down"), w.col + i * (w.direction == "across"))
                   for i in range(len(w.answer))] for w in puzzle.words}
        self._filled: dict[tuple[int, int], str] = {}
        self._attempts: list[Attempt] = []
        self._solved = 0
        self._streak = 0

    @property
    def gave_up(self) -> bool:
        return self._streak >= self._persona.miss_limit

    def open_clues(self) -> list[ClueView]:
        """Words not tried yet. Each word gets one try."""
        tried = {a.word for a in self._attempts}
        return [ClueView(i, self._clues[i], len(cells),
                         "".join(self._filled.get(c, "_") for c in cells))
                for i, cells in self._cells.items() if i not in tried]

    def submit(self, word: str, guess: str) -> bool:
        if self.gave_up:
            raise RuntimeError("the persona has already given up")
        if word not in {c.id for c in self.open_clues()}:
            raise ValueError(f"{word} is not open")
        guess = re.sub(r"[^A-Z]", "", guess.upper())
        self._attempts.append(Attempt(word=word, guess=guess))
        if guess != self._answers[word]:
            self._streak += 1
            return False
        self._solved += 1
        self._streak = 0
        self._filled.update(zip(self._cells[word], guess))
        return True

    def result(self) -> Play:
        return Play(persona=self._persona.name, attempts=self._attempts,
                    gave_up=self.gave_up, words_solved=self._solved)
