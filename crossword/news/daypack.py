"""Builds a balanced day pack once, then always reuses the frozen copy."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from itertools import chain, zip_longest
from pathlib import Path

import httpx

from ..models import Article, DayPack
from .base import Listing, NewsSource
from .indian_express import IST

DATA = Path(__file__).resolve().parents[2] / "data"
PER_TOPIC = {"sports": 12, "entertainment": 12, "current_affairs": 14, "other": 6}
MIN_BODY = 600      # shorter pieces are photo captions and live-blog stubs
WORKERS = 4         # polite to the publisher


def interleave(listings: list[Listing]) -> list[Listing]:
    """Alternate sections so no single one fills a topic. Order never depends on our code's taste."""
    sections = defaultdict(list)
    for item in listings:
        sections[item.section].append(item)
    return [x for x in chain.from_iterable(zip_longest(*sections.values())) if x]


def build(source: NewsSource, day: date, per_topic: dict[str, int] = PER_TOPIC) -> DayPack:
    if day >= datetime.now(IST).date():
        raise ValueError(f"{day} is not over yet in India, so its news is incomplete")
    by_topic = defaultdict(list)
    for item in source.list_day(day):
        by_topic[item.topic].append(item)

    def fetch(item: Listing) -> Article | None:
        try:
            return source.fetch(item)
        except (httpx.HTTPError, PermissionError):
            return None

    articles: list[Article] = []
    with ThreadPoolExecutor(WORKERS) as pool:
        for topic, wanted in per_topic.items():
            queue, kept = interleave(by_topic[topic]), []
            while queue and len(kept) < wanted:
                n = wanted - len(kept)
                batch, queue = queue[:n], queue[n:]
                kept += [a for a in pool.map(fetch, batch)
                         if a and a.published_date == day and len(a.body) >= MIN_BODY]
            if len(kept) < wanted / 2:
                raise RuntimeError(f"{day}: only {len(kept)} usable {topic} articles, wanted {wanted}")
            articles += kept
    return DayPack(news_date=day, source=source.name, articles=articles)


def load_or_build(source: NewsSource, day: date, data: Path = DATA) -> DayPack:
    path = data / "daypacks" / f"{day}.json"
    if path.exists():
        return DayPack.model_validate_json(path.read_text(encoding="utf-8"))
    pack = build(source, day)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(pack.model_dump_json(indent=1), encoding="utf-8")
    manifest = data / "manifests" / f"{day}.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({
        "news_date": str(day), "source": pack.source,
        "articles": [{"title": a.title, "url": a.url, "topic": a.topic,
                      "sha256": hashlib.sha256(a.body.encode()).hexdigest()} for a in pack.articles],
    }, indent=1, ensure_ascii=False), encoding="utf-8")
    return pack
