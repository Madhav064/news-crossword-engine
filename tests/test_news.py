import json
from datetime import date

import pytest

from crossword.models import Article
from crossword.news.base import Listing
from crossword.news.daypack import build, load_or_build
from crossword.news.indian_express import parse_article

DAY = date(2026, 12, 22)
ITEM = Listing("https://indianexpress.com/article/sports/x-1/", "sports", "sports")


def page(**over):
    node = {"@type": "NewsArticle", "headline": "India&#8217;s win", "articleBody": "Line one\n<b>two</b> &amp; three",
            "datePublished": "2026-12-22T20:00:00+05:30", **over}
    return f'<script type="application/ld+json">{json.dumps({"@graph": [node]})}</script>'


def test_parses_and_cleans_an_article():
    a = parse_article(page(), ITEM)
    assert (a.title, a.body, a.published_date) == ("India’s win", "Line one two & three", DAY)


def test_date_is_the_indian_date():
    assert parse_article(page(datePublished="2026-12-22T20:00:00Z"), ITEM).published_date == date(2026, 12, 23)


def test_page_without_article_data_is_skipped():
    assert parse_article("<html></html>", ITEM) is None


class FakeSource:
    name = "fake"

    def list_day(self, day):
        return [Listing(f"https://x/{t}/{i}", t, t) for t in ("sports", "other") for i in range(6)]

    def fetch(self, item):
        n = int(item.url[-1])
        return Article(title=item.url, url=item.url, section=item.section, topic=item.topic, body="x" * 700,
                       published_date=DAY if n else date(2026, 12, 21))


def test_pack_is_balanced_and_drops_other_days():
    pack = build(FakeSource(), DAY, {"sports": 4, "other": 2})
    assert [a.topic for a in pack.articles].count("sports") == 4
    assert all(a.published_date == DAY for a in pack.articles)


def test_too_little_news_is_an_error():
    with pytest.raises(RuntimeError):
        build(FakeSource(), DAY, {"sports": 20})


def test_unfinished_day_is_refused():
    with pytest.raises(ValueError):
        build(FakeSource(), date(2999, 1, 1))


def test_existing_pack_is_never_refetched(tmp_path, monkeypatch):
    monkeypatch.setattr("crossword.news.daypack.build", lambda s, d: build(s, d, {"sports": 4}))
    first = load_or_build(FakeSource(), DAY, tmp_path)
    monkeypatch.setattr("crossword.news.daypack.build", lambda *a: pytest.fail("refetched"))
    assert load_or_build(FakeSource(), DAY, tmp_path) == first
