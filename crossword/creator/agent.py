"""The creator: propose words, check them in code, build a grid, have the result fact-checked."""
from __future__ import annotations

from dataclasses import replace

from pydantic import BaseModel

from ..grid import BacktrackingGridBuilder, Candidate, GridBuilder
from ..learning.policy import LEVELS, Policy
from ..llm import LLM
from ..models import DayPack, Puzzle, PuzzleWord, Source, Topic
from .checks import MAX_CLUE, clue_problem, in_headline, word_problem
from .select import Choice, Idea, choose

ASK_FOR = 36          # words requested per call
ENOUGH = 20           # usable words wanted before building a grid
EXCERPT = 1800        # characters of each article shown when proposing words
QUOTAS = {"sports": (1, 4), "entertainment": (1, 4), "current_affairs": (1, 4), "other": (0, 1)}

PROPOSE = """You set a daily news crossword for Indian readers. It should be fun: lively, fair clues \
with one clear answer, about people, places, things and events worth knowing.

For each word give:
- article: the article's number
- answer: ONE word of 3 to 9 letters, copied from that article (no spaces, digits or hyphens). \
Prefer names, places and vivid nouns. Avoid dull filler words.
- evidence: one sentence copied exactly from the article, answer included, that proves the clue
- direct: a clue that points plainly at the answer, so almost anyone gets it
- oblique: a clue to the same answer that takes more thought, using a less obvious true detail
- insider: a clue built on a detail from inside the article, which someone who saw only the headline \
could not settle from general knowledge, but someone who read the story would enjoy recalling. \
Use the story's most memorable detail, not a minor one, and say plainly what kind of thing the answer is
- quality: 1 to 5, how much a solver would enjoy it

Clue rules
- At most {max_clue} characters. True according to the article, and leading to only this answer.
- Never use the answer or a form of it. Do not write "in the news", "article" or "headline".
- Make sense on its own to someone who has not read the article today.
- Leave out deaths, sexual violence and other cruelty. This is a morning puzzle.
{lessons}"""

LESSONS = """
What you have learned from how people played your earlier puzzles. Each point applies only to \
the kind of clue it is listed under:
{items}
"""

FAILED = """

Your last batch could not be printed because the fact-checker turned down too many clues:
{items}
Put those faults right. Every fact in a clue must be stated in its article, even in an easy clue, and \
this comes before anything you have learned about difficulty."""

REVIEW = """You check a news crossword before it is printed. For each word, compare the clue with \
its article and set ok to false if:
- the article does not support what the clue says
- someone who read the article could fairly argue for a different answer of the same length. Other words \
fitting for people who did not read it is fine, because crossing letters settle that
- the clue gives the answer away, is ungrammatical, or does not say what kind of thing the answer is
- it makes light of a death, violence or cruelty
Otherwise set ok to true. Do not judge difficulty. Give the reason in a few words."""


class Proposal(BaseModel):
    article: int
    answer: str
    evidence: str
    direct: str
    oblique: str
    insider: str
    quality: int


class Proposals(BaseModel):
    words: list[Proposal]


class Verdict(BaseModel):
    answer: str
    ok: bool
    reason: str


class Review(BaseModel):
    verdicts: list[Verdict]


class WordRecord(BaseModel):
    """What the creator remembers about a word it used, for learning from later."""
    id: str
    answer: str
    clue: str
    topic: Topic
    level: str
    in_headline: bool


class Made(BaseModel):
    puzzle: Puzzle
    words: list[WordRecord]
    expected: dict[str, float]
    on_target: dict[str, float]
    notes: list[str]


class CreatorError(RuntimeError):
    pass


class Creator:
    def __init__(self, llm: LLM, model: str, grids: GridBuilder | None = None):
        self.llm, self.model = llm, model
        self.grids = grids or BacktrackingGridBuilder()

    def make(self, pack: DayPack, policy: Policy, puzzle_id: str, salt: str = "") -> Made:
        notes: list[str] = []
        for batch in range(3):
            # A later batch happens only when every try with the last one failed. It is told why,
            # and starts clean, because the words left over came from the same faulty batch.
            ideas: dict[str, Idea] = {}
            self._propose(ideas, pack, policy, f"{salt}/again{batch}" if batch else salt, notes)
            for attempt in range(8):
                choice = self._choose(ideas, policy, attempt)
                if choice is None:
                    notes.append(f"no valid grid from {len(ideas)} words")
                    break
                bad = self._review(choice, ideas, pack, salt)
                if not bad:
                    return self._finish(choice, ideas, pack, puzzle_id, notes)
                for answer, reason in bad.items():
                    level = choice.levels[answer]
                    notes.append(f"dropped {level} clue for {answer}: {reason}")
                    left = tuple(c for c in ideas[answer].clues if c[0] != level)
                    if left:
                        ideas[answer] = replace(ideas[answer], clues=left)
                    else:
                        del ideas[answer]
        raise CreatorError(f"{pack.news_date}: clues kept failing review: {notes}")

    def _propose(self, ideas: dict[str, Idea], pack: DayPack, policy: Policy, salt: str, notes: list[str]) -> None:
        """Add newly proposed words that pass every check to `ideas`."""
        groups = [f"{level} clues\n" + "\n".join(f"- {l.text}" for l in policy.lessons if l.level == level)
                  for level in LEVELS if any(l.level == level for l in policy.lessons)]
        lessons = LESSONS.format(items="\n".join(groups)) if groups else ""
        system = PROPOSE.format(max_clue=MAX_CLUE, lessons=lessons)
        news = "\n\n".join(f"[{i}] ({a.topic}) {a.title}\n{a.body[:EXCERPT]}" for i, a in enumerate(pack.articles))
        dropped = [n for n in notes if n.startswith("dropped")][-12:]
        why = FAILED.format(items="\n".join(f"- {n}" for n in dropped)) if dropped else ""
        for call in range(3):
            taken = f" Do not reuse: {', '.join(sorted(ideas))}." if ideas else ""
            prompt = (f"{news}\n\nPropose {ASK_FOR} words. Spread them evenly over sports, entertainment and "
                      f"current_affairs, and over as many articles as you can. Make about half of them words "
                      f"that appear in a headline and half words that do not.{taken}{why}")
            for p in self.llm.ask(system, prompt, Proposals, self.model, f"{salt}/propose{call}").words:
                idea, problem = self._vet(p, pack)
                if idea and idea.answer in policy.used:
                    notes.append(f"rejected {idea.answer}: used in an earlier puzzle")
                elif idea and idea.answer not in ideas:
                    ideas[idea.answer] = idea
                elif problem:
                    notes.append(f"rejected {p.answer}: {problem}")
            if len(ideas) >= ENOUGH:
                break

    @staticmethod
    def _vet(p: Proposal, pack: DayPack) -> tuple[Idea | None, str | None]:
        if not 0 <= p.article < len(pack.articles):
            return None, "no such article"
        article, answer = pack.articles[p.article], p.answer.strip().upper()
        if problem := word_problem(answer, p.evidence, article):
            return None, problem
        clues = tuple((l, getattr(p, l).strip()) for l in LEVELS if not clue_problem(answer, getattr(p, l).strip()))
        if not clues:
            return None, "every clue breaks the rules"
        return Idea(answer, p.article, article.topic, in_headline(answer, pack), p.evidence,
                    min(max(p.quality, 1), 5), clues), None

    def _choose(self, ideas: dict[str, Idea], policy: Policy, attempt: int) -> Choice | None:
        pool = [Candidate(i.answer, i.quality / 5, frozenset({i.topic}), f"article-{i.article}")
                for i in ideas.values()]
        return choose(self.grids.build(pool, QUOTAS, top=120, seed=attempt), ideas, policy)

    def _review(self, choice: Choice, ideas: dict[str, Idea], pack: DayPack, salt: str) -> dict[str, str]:
        blocks = []
        for answer, level in choice.levels.items():
            idea = ideas[answer]
            article = pack.articles[idea.article]
            blocks.append(f"ANSWER {answer} ({len(answer)} letters)\nCLUE {idea.clue(level)}\n"
                          f"ARTICLE {article.title}\n{article.body}")
        verdicts = self.llm.ask(REVIEW, "\n\n---\n\n".join(blocks), Review, self.model, f"{salt}/review").verdicts
        ruled = {v.answer.strip().upper(): v for v in verdicts}
        return {a: ruled[a].reason if a in ruled else "reviewer skipped it"
                for a in choice.levels if a not in ruled or not ruled[a].ok}

    @staticmethod
    def _finish(choice: Choice, ideas: dict[str, Idea], pack: DayPack, puzzle_id: str, notes: list[str]) -> Made:
        words, records = [], []
        for e in choice.layout.entries:
            idea, level = ideas[e.answer], choice.levels[e.answer]
            a = pack.articles[idea.article]
            words.append(PuzzleWord(
                id=e.id, direction=e.direction, row=e.row, col=e.col, answer=e.answer, clue=idea.clue(level),
                topic=idea.topic, source=Source(title=a.title, url=a.url, published_date=a.published_date)))
            records.append(WordRecord(id=e.id, answer=e.answer, clue=idea.clue(level), topic=idea.topic,
                                      level=level, in_headline=idea.in_headline))
        puzzle = Puzzle(puzzle_id=puzzle_id, news_date=pack.news_date, grid=list(choice.layout.grid), words=words)
        return Made(puzzle=puzzle, words=records, expected=choice.expected, on_target=choice.on_target, notes=notes)
