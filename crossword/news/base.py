"""What a news source must provide. Another publisher only needs these two methods."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from ..models import Article, Topic


@dataclass(frozen=True)
class Listing:
    url: str
    section: str
    topic: Topic


class NewsSource(Protocol):
    name: str

    def list_day(self, day: date) -> list[Listing]: ...

    def fetch(self, listing: Listing) -> Article | None:
        """The full article, or None if it cannot be read."""
        ...
