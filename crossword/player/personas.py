"""The three readers from the assignment. More can be added as data."""
from __future__ import annotations

from dataclasses import dataclass

from ..models import PersonaName, Topic


@dataclass(frozen=True)
class Persona:
    name: PersonaName
    about: str
    reads: frozenset[Topic]     # full articles on these topics, headlines on the rest
    miss_limit: int


PERSONAS = (
    Persona("sports_fan", "a sports fan who follows cricket, football and other sports",
            frozenset({"sports"}), 3),
    Persona("entertainment_fan", "an entertainment fan who follows films, music and celebrities",
            frozenset({"entertainment"}), 4),
    Persona("current_affairs_fan", "a current affairs fan who follows politics, business and tech",
            frozenset({"current_affairs"}), 6),
)
