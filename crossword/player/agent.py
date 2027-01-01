"""The player. It sees its own reading, the open clues and the crossing letters, nothing else.

A language model knows far more than any one reader. So each guess must say how this person would
know it, and code throws out guesses the person could not have made.
"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from ..llm import LLM, LLMError
from ..models import DayPack, Play
from .personas import Persona
from .referee import ClueView, Referee

SYSTEM = """You are {about}, solving a small news crossword.

This morning you read the news below: full articles on the topics you follow, and only the \
headlines for everything else. You are one ordinary person, not an encyclopedia. For each guess, \
say honestly how you know it:
- read: the answer is in something you read this morning. Copy the words containing it into quote.
- common: almost any adult in India would know it, or it is well known to people who follow your topics.
- letters: you do not know it, but the letters in the grid and the clue suggest it.
- specialist: you would need to follow a topic you do not follow, or know trivia, minor names, old \
records or inside details. This person would not know it, however obvious it seems to you.

Rules
- Each word gets one try. You learn only whether it was right.
- A right answer fills in letters that help with words crossing it, so begin with what you know best.
- Answers are single words with no spaces, and must match the length and the letters shown.

HEADLINES
{headlines}

ARTICLES YOU READ IN FULL
{articles}
"""

PROMPT = """Open clues (_ is an unknown letter):
{clues}

{history}List a guess for every open clue, best known first. Set sure to true only if you would \
write it in now, without waiting for more letters. Use an empty guess if nothing comes to mind."""


class Guess(BaseModel):
    clue_id: str = Field(pattern=r"^[0-9]+[AD]$", description="the clue's number and direction, such as 4D")
    guess: str = Field(description="the answer to write in, or empty")
    how: Literal["read", "common", "letters", "specialist"]
    quote: str = Field(description="for read: the words you read that contain the answer; otherwise empty")
    sure: bool


class Turn(BaseModel):
    guesses: list[Guess]


def reading(persona: Persona, pack: DayPack) -> str:
    return SYSTEM.format(
        about=persona.about,
        headlines="\n".join(f"- {a.title}" for a in pack.articles),
        articles="\n\n".join(f"{a.title}\n{a.body}" for a in pack.articles if a.topic in persona.reads))


def _describe(c: ClueView) -> str:
    return f"{c.id} ({c.length} letters) {' '.join(c.pattern)} : {c.clue}"


def _plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower().replace("’", "'").replace("'s", "")).strip()


def could_know(g: Guess, read: str, clue: ClueView) -> bool:
    """Whether this person could really have made this guess. Checked by code, not taken on trust."""
    if g.how == "read":
        quote = _plain(g.quote)
        return _plain(g.guess) in quote.split() and quote in read
    if g.how == "letters":
        return clue.pattern.count("_") <= len(clue.pattern) / 2     # at least half the word is showing
    return g.how == "common"


def _ask(llm: LLM, system: str, prompt: str, model: str, salt: str, open_ids: set[str]) -> list[Guess]:
    """One guess per open clue. A malformed reply is asked again, never scored as a miss."""
    for attempt in range(3):
        found: dict[str, Guess] = {}
        for g in llm.ask(system, prompt, Turn, model, f"{salt}/retry{attempt}" if attempt else salt).guesses:
            if g.clue_id in open_ids:
                found.setdefault(g.clue_id, g)
        if found.keys() == open_ids:
            return list(found.values())
    raise LLMError(f"the player did not answer every open clue: {sorted(open_ids - found.keys())}")


def play(referee: Referee, persona: Persona, pack: DayPack, llm: LLM, model: str, salt: str = "") -> Play:
    system = reading(persona, pack)
    read = _plain(system.split("HEADLINES", 1)[1])
    history: list[str] = []
    while (clues := referee.open_clues()) and not referee.gave_up:
        prompt = PROMPT.format(
            clues="\n".join(map(_describe, clues)),
            history=f"Your tries so far: {', '.join(history)}\n\n" if history else "")
        view = {c.id: c for c in clues}
        guesses = [g for g in _ask(llm, system, prompt, model, salt, set(view))
                   if could_know(g, read, view[g.clue_id])]
        # Write in everything it is sure of; otherwise risk one best guess; otherwise it is stuck.
        tries = ([g for g in guesses if g.sure and g.guess] or [g for g in guesses if g.guess][:1]
                 or [Guess(clue_id=c.id, guess="", how="common", quote="", sure=False) for c in clues])
        for g in tries:
            if referee.gave_up:
                break
            right = referee.submit(g.clue_id, g.guess)
            history.append(f"{g.clue_id} {g.guess or '(blank)'} {'right' if right else 'wrong'}")
    return referee.result()
