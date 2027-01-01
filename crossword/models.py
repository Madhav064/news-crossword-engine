"""Data shapes shared by every module. Modules exchange these and nothing else."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Topic = Literal["sports", "entertainment", "current_affairs", "other"]
Direction = Literal["across", "down"]
PersonaName = Literal["sports_fan", "entertainment_fan", "current_affairs_fan"]


class Article(BaseModel):
    title: str
    url: str
    published_date: date
    section: str
    topic: Topic
    body: str


class DayPack(BaseModel):
    """One day's news, frozen before the creator or player sees it."""
    news_date: date
    source: str
    articles: list[Article]


class Source(BaseModel):
    title: str
    url: str
    published_date: date


class PuzzleWord(BaseModel):
    id: str
    direction: Direction
    row: int
    col: int
    answer: str = Field(pattern=r"^[A-Z]{3,9}$")
    clue: str
    topic: Topic
    source: Source


class Attempt(BaseModel):
    word: str
    guess: str


class Play(BaseModel):
    persona: PersonaName
    attempts: list[Attempt]
    gave_up: bool
    words_solved: int


class Puzzle(BaseModel):
    """Exactly the submission format described in the assignment."""
    puzzle_id: str
    news_date: date
    grid: list[str]
    words: list[PuzzleWord]
    plays: list[Play] = []
