"""Rules a word must pass, enforced by code rather than by asking a model nicely."""
from __future__ import annotations

import re

from ..models import Article, DayPack

MAX_CLUE = 100


def _plain(text: str) -> str:
    text = text.translate(str.maketrans("‘’“”–—", "''\"\"--")).lower()
    return re.sub(r"\s+", " ", text).strip()


def tokens(text: str) -> set[str]:
    """Whole words as they would sit in a grid: MODI from "Modi's", COVID but not COVID19."""
    return {t.upper() for t in re.findall(r"(?<![\w])[a-z]+(?![a-z0-9])", _plain(text)) if len(t) >= 3}


def in_headline(answer: str, pack: DayPack) -> bool:
    return any(answer in tokens(a.title) for a in pack.articles)


def word_problem(answer: str, evidence: str, article: Article) -> str | None:
    if not re.fullmatch(r"[A-Z]{3,9}", answer):
        return "answer is not 3-9 letters A-Z"
    if answer not in tokens(article.title) | tokens(article.body):
        return "answer is not a word in the article"
    evidence = re.sub(r"_{2,}", answer, evidence)      # the model sometimes blanks the answer out of its quote
    if len(evidence) < 20 or _plain(evidence) not in _plain(f"{article.title} {article.body}"):
        return "evidence is not a quote from the article"
    return None


def clue_problem(answer: str, clue: str) -> str | None:
    if not 10 <= len(clue) <= MAX_CLUE:
        return "clue is too short or too long"
    if answer.lower() in re.sub(r"[^a-z]", "", clue.lower()):
        return "clue contains the answer"
    stem = answer[:5]
    if len(answer) >= 5 and any(t.startswith(stem) for t in tokens(clue)):
        return "clue contains a form of the answer"
    return None
