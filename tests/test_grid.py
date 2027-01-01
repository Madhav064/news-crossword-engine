import random

import pytest

from crossword.grid import BacktrackingGridBuilder, Candidate
from crossword.models import Puzzle
from crossword.validate import check

WORDS = """WICKET MEDAL TRAILER ALBUM ACTOR SINGER BUDGET MERGER STADIUM CAPTAIN CENTURY BOWLER
STRIKER SEQUEL CONCERT DIRECTOR ELECTION MINISTER TARIFF STARTUP ROCKET CABINET INFLATION
TENNIS PODIUM COACH LEAGUE SATELLITE""".split()


def as_puzzle(layout):
    """The smallest file that lets the official checker judge the grid itself."""
    source = {"title": "t", "url": "https://example.com", "published_date": "2026-12-30"}
    words = [dict(id=e.id, direction=e.direction, row=e.row, col=e.col, answer=e.answer,
                  clue="?", topic="other", source=source) for e in layout.entries]
    first = words[0]["id"]
    limits = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}
    plays = [dict(persona=p, attempts=[{"word": first, "guess": ""}] * n, gave_up=True, words_solved=0)
             for p, n in limits.items()]
    return Puzzle(puzzle_id="t", news_date="2026-12-30", grid=list(layout.grid), words=words, plays=plays)


@pytest.mark.parametrize("seed", range(12))
def test_every_layout_passes_the_official_checker(seed):
    pool = random.Random(seed).sample(WORDS, 20)
    layouts = BacktrackingGridBuilder().build([Candidate(w) for w in pool], seed=seed)
    assert layouts
    for layout in layouts:
        assert check(as_puzzle(layout)) == []


def test_quotas_and_groups_are_respected():
    pool = [Candidate(w, tags=frozenset({"a" if i % 2 else "b"}), group=f"g{i // 2}")
            for i, w in enumerate(WORDS)]
    group = {c.answer: c.group for c in pool}
    tagged = {c.answer for c in pool if "a" in c.tags}
    layouts = BacktrackingGridBuilder(max_starts=150).build(pool, quotas={"a": (3, 3)})
    assert layouts
    for layout in layouts:
        assert len(layout.answers & tagged) == 3
        assert len({group[a] for a in layout.answers}) == 8


def test_same_seed_gives_same_grid():
    pool = [Candidate(w) for w in WORDS]
    a, b = (BacktrackingGridBuilder(seconds=60, max_starts=20).build(pool, seed=7) for _ in range(2))
    assert a == b


def test_impossible_pool_returns_nothing():
    assert BacktrackingGridBuilder().build([Candidate("AAA"), Candidate("BBB")]) == []


def test_rejects_answers_that_are_not_plain_letters():
    with pytest.raises(ValueError):
        BacktrackingGridBuilder().build([Candidate("T20")])
