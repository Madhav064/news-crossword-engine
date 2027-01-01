"""Turns one round of play into the next policy.

Two parts. Counting is plain arithmetic: which kinds of words did each persona solve?
Reflection is a model reading the same record for what counting misses, such as clue wording.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from pydantic import BaseModel

from ..config import TARGET
from ..llm import LLM
from ..models import Play
from ..player.personas import PERSONAS
from .policy import LEVELS, Lesson, Level, Policy, access

if TYPE_CHECKING:
    from ..creator import Made

FADE = 0.8          # how much last round's evidence counts after a new one, since clue style shifts
PER_LEVEL = 2       # lessons kept for each kind of clue
MAX_NEW = 2         # small steps, so one odd round cannot rewrite everything

REFLECT = f"""You coach the setter of a daily news crossword. Three readers each played the same \
8-word puzzle. The goal is that EACH of them solves {TARGET[0]} or {TARGET[1]} of 8. Too hard is exactly as bad \
as too easy.

A separate system already counts how often each kind of word is solved and picks the mix. Your job is \
wording: making each kind of clue do the job it is meant to do.
- direct: everyone should solve it.
- oblique: takes thought. Those who read the article should solve it, others might.
- insider: those who read the article should solve it, others mostly should not.

The record marks each result that went against that purpose as TOO HARD or TOO EASY. Unmarked results \
are clues working as intended, so leave them alone.

Return the full list of lessons the setter should follow from now on, at most {PER_LEVEL} for each kind of clue.
- Every lesson belongs to one level and is about that kind of clue only.
- Fix whichever fault is marked. For TOO HARD, say what to add or make plainer. For TOO EASY, say \
what to leave out.
- Keep a current lesson word for word if it still holds. Drop it if it has pushed clues too far.
- Add at most {MAX_NEW} new ones, and none if nothing marked clearly supports one.
- Write each as an instruction that works on any day's news. Never name today's answers, people or stories.
- In because, name the word ids and what the readers did.
- diagnosis: one plain sentence on what this round showed."""


class ProposedLesson(BaseModel):
    level: Level
    text: str
    because: str


class Reflection(BaseModel):
    diagnosis: str
    lessons: list[ProposedLesson]


class Change(BaseModel):
    """What the creator changed after a round, in a form the log can show."""
    diagnosis: str
    lessons_added: list[Lesson]
    lessons_dropped: list[str]
    estimates_before: dict[str, float]
    estimates_after: dict[str, float]


def count(policy: Policy, made: Made, plays: list[Play]) -> dict[str, list[float]]:
    counts = {k: [round(v * FADE, 4) for v in row] for k, row in policy.counts.items()}
    words = {w.id: w for w in made.words}
    people = {p.name: p for p in PERSONAS}
    for play in plays:
        for a in play.attempts:      # words never reached after giving up say nothing about difficulty
            w = words[a.word]
            key = f"{play.persona}/{access(people[play.persona], w.topic, w.in_headline)}/{w.level}"
            counts.setdefault(key, [0.0, 0.0])[a.guess != w.answer] += 1
    return counts


def fault(level: str, how: str, solved: bool) -> str:
    """Whether a result went against what this kind of clue is for."""
    if not solved and (level == "direct" or how == "full"):
        return "  <- TOO HARD"
    if solved and level == "insider" and how == "hidden":
        return "  <- TOO EASY"
    return ""


def record(made: Made, plays: list[Play]) -> str:
    """The round as a readable table."""
    tried = {p.persona: {a.word: a.guess for a in p.attempts} for p in plays}
    lines = [f"{p.persona} solved {p.words_solved} of 8{', then gave up' if p.gave_up else ''}" for p in plays]
    for w in made.words:
        where = "answer is in a headline" if w.in_headline else "answer is only inside the article"
        lines.append(f"\n{w.id} {w.answer} [{w.topic}, {where}, {w.level} clue]\n  clue: {w.clue}")
        for person in PERSONAS:
            guess = tried[person.name].get(w.id)
            result = ("never reached" if guess is None else "solved" if guess == w.answer
                      else f"wrong: {guess}" if guess else "left blank")
            if guess is not None:
                result += fault(w.level, access(person, w.topic, w.in_headline), guess == w.answer)
            lines.append(f"  {person.name} ({'read the article' if w.topic in person.reads else 'headline only'}): {result}")
    return "\n".join(lines)


def learn(policy: Policy, made: Made, plays: list[Play], round_no: int, llm: LLM, model: str,
          salt: str = "") -> tuple[Policy, Change]:
    current = "\n".join(f"- [{l.level}] {l.text}" for l in policy.lessons) or "(none yet)"
    reply = llm.ask(REFLECT, f"Current lessons:\n{current}\n\nThis round:\n{record(made, plays)}",
                    Reflection, model, f"{salt}/reflect")
    known = {l.text: l for l in policy.lessons}
    answers = [w.answer.lower() for w in made.words]
    kept, added = [], []
    for l in reply.lessons:
        text = re.sub(r"^\[\w+\]\s*", "", l.text.strip())
        if text in known:
            kept.append(known[text])
        elif len(added) < MAX_NEW and not any(re.search(rf"\b{a}\b", text.lower()) for a in answers):
            added.append(Lesson(level=l.level, text=text, because=l.because.strip(), learned_in_round=round_no))
    # Newest first within each level, so a correction outlives the lesson it corrects.
    lessons = [l for level in LEVELS
               for l in sorted((x for x in kept + added if x.level == level),
                               key=lambda x: -x.learned_in_round)[:PER_LEVEL]]
    new = Policy(version=policy.version + 1, counts=count(policy, made, plays), lessons=lessons,
                 used=policy.used + [w.answer for w in made.words])
    texts = {l.text for l in lessons}
    return new, Change(diagnosis=reply.diagnosis, lessons_added=[l for l in added if l.text in texts],
                       lessons_dropped=[t for t in known if t not in texts],
                       estimates_before=policy.table(), estimates_after=new.table())
