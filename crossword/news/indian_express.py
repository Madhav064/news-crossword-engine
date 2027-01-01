"""Indian Express: a sitemap for every date, and full text in each page's JSON-LD."""
from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, timedelta, timezone
from urllib.robotparser import RobotFileParser

import httpx

from ..models import Article, Topic
from .base import Listing

IST = timezone(timedelta(hours=5, minutes=30))
AGENT = "crossword-engine"
BASE = "https://indianexpress.com"

SECTION_TOPIC: dict[str, Topic] = {
    "sports": "sports",
    "entertainment": "entertainment",
    "india": "current_affairs",
    "world": "current_affairs",
    "business": "current_affairs",
    "technology": "current_affairs",
    "political-pulse": "current_affairs",
    "cities": "other",
    "education": "other",
    "lifestyle": "other",
}


class IndianExpress:
    name = "indianexpress.com"

    def __init__(self, client: httpx.Client | None = None):
        self.client = client or httpx.Client(
            headers={"User-Agent": f"Mozilla/5.0 (compatible; {AGENT}/0.1)"},
            timeout=20, follow_redirects=True)
        self._robots: RobotFileParser | None = None

    def _get(self, url: str) -> str:
        if self._robots is None:
            robots = RobotFileParser()
            robots.parse(self.client.get(f"{BASE}/robots.txt").raise_for_status().text.splitlines())
            self._robots = robots
        if not self._robots.can_fetch(AGENT, url):
            raise PermissionError(f"robots.txt does not allow {url}")
        return self.client.get(url).raise_for_status().text

    def list_day(self, day: date) -> list[Listing]:
        xml = self._get(f"{BASE}/sitemap.xml?yyyy={day:%Y}&mm={day:%m}&dd={day:%d}")
        listings = {}
        for url in re.findall(r"<loc>\s*(.*?)\s*</loc>", xml):
            m = re.match(rf"{re.escape(BASE)}/article/([^/]+)/", url)
            if m and m[1] in SECTION_TOPIC:
                url = html.unescape(url)
                listings[url] = Listing(url, m[1], SECTION_TOPIC[m[1]])
        return list(listings.values())

    def fetch(self, listing: Listing) -> Article | None:
        return parse_article(self._get(listing.url), listing)


def _nodes(data):
    if isinstance(data, list):
        for item in data:
            yield from _nodes(item)
    elif isinstance(data, dict):
        yield data
        yield from _nodes(data.get("@graph", []))


def _clean(text: str) -> str:
    text = html.unescape(html.unescape(text))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def parse_article(page: str, listing: Listing) -> Article | None:
    for block in re.findall(r"<script[^>]*ld\+json[^>]*>(.*?)</script>", page, re.S):
        try:
            data = json.loads(block, strict=False)
        except ValueError:
            continue
        for node in _nodes(data):
            if node.get("articleBody") and node.get("headline") and node.get("datePublished"):
                when = datetime.fromisoformat(node["datePublished"].replace("Z", "+00:00"))
                if when.tzinfo:
                    when = when.astimezone(IST)
                return Article(title=_clean(node["headline"]), url=listing.url,
                               published_date=when.date(), section=listing.section,
                               topic=listing.topic, body=_clean(node["articleBody"]))
    return None
