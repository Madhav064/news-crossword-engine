"""Offline tests: a fake model stands in, so these are free and repeatable."""
import re
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from crossword.creator.checks import clue_problem, tokens, word_problem
from crossword.creator.select import Idea, choose, spread
from crossword.grid import Candidate, BacktrackingGridBuilder
from crossword.learning.learner import ProposedLesson, Reflection, count, fault, learn
from crossword.learning.policy import Lesson, Policy, access
from crossword.llm import CachedLLM, LLMError
from crossword.creator import Creator, Made, WordRecord
from crossword.creator.agent import Proposal, Proposals, Review, Verdict
from crossword.models import Article, DayPack, Puzzle
from crossword.player import PERSONAS, ClueView, Referee, play
from crossword.player.agent import Guess, Turn, _plain, could_know, reading

SPORTS, ENT, NEWS = PERSONAS
SAMPLE = Puzzle.model_validate_json(
    (Path(__file__).parents[1] / "official" / "sample_puzzle.json").read_text(encoding="utf-8"))
DAY = date(2026, 12, 30)


def article(topic, title, body):
    return Article(title=title, url="https://x/" + title, published_date=DAY, section=topic, topic=topic, body=body)


PACK = DayPack(news_date=DAY, source="fake", articles=[
    article("sports", "Kohli returns", "SPORTSBODY Kohli scored a century in Rajkot."),
    article("entertainment", "New film out", "ENTBODY Rahman wrote the score."),
    article("current_affairs", "Bill passed", "NEWSBODY The Assembly voted.")])


class Fake:
    name = "fake"

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def ask(self, system, prompt, schema, model, salt=""):
        self.calls.append((system, prompt))
        r = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return r(prompt) if callable(r) else r


def turn(*items):
    """A reply covering every clue still open in the prompt, with blanks for those not given."""
    def reply(prompt):
        given = {w: (g, s) for w, g, s in items}
        ids = re.findall(r"^([0-9]+[AD]) \(", prompt, re.M)
        order = [w for w in given if w in ids] + [i for i in ids if i not in given]
        return Turn(guesses=[Guess(clue_id=i, guess=given.get(i, ("", 0))[0], how="common", quote="", sure=bool(given.get(i, ("", 0))[1]))
                             for i in order])
    return reply


# Player and referee

def test_player_prompt_never_contains_unsolved_answers_or_other_topics():
    llm = Fake(turn(("1D", "TRAILER", True)), turn())
    play(Referee(SAMPLE, SPORTS), SPORTS, PACK, llm, "m")
    first_system, first_prompt = llm.calls[0]
    assert "SPORTSBODY" in first_system and "Bill passed" in first_system
    assert "ENTBODY" not in first_system and "NEWSBODY" not in first_system
    assert not any(w.answer in first_system + first_prompt for w in SAMPLE.words)
    assert "3A (5 letters) A _ _ _ _" in llm.calls[1][1]      # crossing letter from TRAILER


@pytest.mark.parametrize("persona", PERSONAS)
def test_gives_up_exactly_at_the_limit(persona):
    result = play(Referee(SAMPLE, persona), persona, PACK, Fake(turn()), "m")
    assert (len(result.attempts), result.gave_up, result.words_solved) == (persona.miss_limit, True, 0)


def test_plays_pass_the_official_checker():
    from crossword.validate import check
    puzzle = SAMPLE.model_copy(deep=True)
    script = turn(("2D", "wicket", True), ("5D", "MEDAL", True), ("1D", "WRONG", True), ("3A", "ALBUM", True))
    puzzle.plays = [play(Referee(puzzle, p), p, PACK, Fake(script, turn()), "m") for p in PERSONAS]
    assert check(puzzle) == []


def test_each_word_gets_one_try():
    referee = Referee(SAMPLE, NEWS)
    referee.submit("1D", "NOPE")
    with pytest.raises(ValueError):
        referee.submit("1D", "TRAILER")


def test_malformed_reply_is_asked_again_and_never_scored():
    """Seen live: the model put answers where clue ids belong and lost 8 right answers."""
    with pytest.raises(ValidationError):
        Guess(clue_id="KAMRA", guess="KAMRA", how="common", quote="", sure=True)
    good = turn(*((w.id, w.answer, True) for w in SAMPLE.words))
    assert play(Referee(SAMPLE, SPORTS), SPORTS, PACK, Fake(Turn(guesses=[]), good), "m").words_solved == 8
    with pytest.raises(LLMError):
        play(Referee(SAMPLE, SPORTS), SPORTS, PACK, Fake(Turn(guesses=[])), "m")


@pytest.mark.parametrize("how, quote, pattern, allowed", [
    ("read", "Kohli scored a century", "_____", True),
    ("read", "Kohli hit a fifty", "_____", False),          # not what the article said
    ("read", "scored a century in Rajkot", "_____", False),  # does not contain the answer
    ("common", "", "_____", True),
    ("specialist", "", "KOHL_", False),
    ("letters", "", "K_HL_", True),
    ("letters", "", "K____", False)])
def test_only_guesses_this_person_could_make_count(how, quote, pattern, allowed):
    g = Guess(clue_id="1A", guess="KOHLI", how=how, quote=quote, sure=True)
    assert could_know(g, _plain(reading(SPORTS, PACK)), ClueView("1A", "c", 5, pattern)) is allowed


# Creator checks and choice

def test_word_must_come_from_the_article():
    a = PACK.articles[0]
    quote = "Kohli scored a century in Rajkot."
    assert word_problem("RAJKOT", quote, a) is None
    assert word_problem("MUMBAI", quote, a)
    assert word_problem("RAJKOT", "Kohli made a hundred in Rajkot", a)
    assert "MODI" in tokens("Modi’s plan") and "COVID" not in tokens("COVID19")


@pytest.mark.parametrize("clue", ["The century maker here", "He hit cen turies often", "Short"])
def test_leaky_or_short_clues_are_rejected(clue):
    assert clue_problem("CENTURY" if "maker" in clue else "CENTURIES" if "cen" in clue else "RAJKOT", clue)


def test_spread_is_a_probability():
    assert sum(spread([.2, .9, .5])) == pytest.approx(1)
    assert spread([1, 1, 0]) == pytest.approx([0, 0, 1, 0])


def test_choice_moves_towards_the_target_as_estimates_change():
    words = "WICKET MEDAL TRAILER ALBUM ACTOR SINGER BUDGET MERGER STADIUM CAPTAIN CENTURY BOWLER".split()
    topics = ["sports", "entertainment", "current_affairs"]
    ideas = {w: Idea(w, i, topics[i % 3], i % 2 == 0, "", 3, (("direct", "d"), ("insider", "i")))
             for i, w in enumerate(words)}
    layouts = BacktrackingGridBuilder(max_starts=60).build([Candidate(w) for w in words], top=30)
    easy = Policy(counts={f"{p.name}/{a}/direct": [30, 0] for p in PERSONAS for a in ("full", "headline", "hidden")}
                  | {f"{p.name}/{a}/insider": [5, 25] for p in PERSONAS for a in ("full", "headline", "hidden")})
    levels = list(choose(layouts, ideas, easy).levels.values())
    assert levels.count("direct") in (5, 6)      # sure solves mixed with hard ones, never all easy


def test_creator_recovers_when_a_whole_batch_fails_review():
    """Seen live: a learned lesson led to clues the fact-checker refused, until no words were left."""
    words = ("WICKET MEDAL TRAILER ALBUM ACTOR SINGER BUDGET MERGER STADIUM CAPTAIN CENTURY BOWLER STRIKER SEQUEL "
             "CONCERT DIRECTOR ELECTION MINISTER TARIFF STARTUP ROCKET CABINET INFLATION TENNIS").split()
    topics = ["sports", "entertainment", "current_affairs"]
    pack = DayPack(news_date=DAY, source="fake", articles=[
        article(topics[i % 3], f"Story {i}", f"This story is all about the {w.lower()} today.") for i, w in enumerate(words)])

    class Model:
        name, proposals = "fake", []

        def ask(self, system, prompt, schema, model, salt=""):
            if schema is Proposals:
                self.proposals.append(prompt)
                clue = "A plainly good clue" if "fact-checker" in prompt else "A made up claim"
                return Proposals(words=[Proposal(article=i, answer=w, evidence=pack.articles[i].body, quality=3, direct=clue,
                                                 oblique=clue, insider=clue) for i, w in enumerate(words)])
            ok = "made up" not in prompt
            return Review(verdicts=[Verdict(answer=w, ok=ok, reason="not in the article") for w in words])

    llm = Model()
    result = Creator(llm, "m", BacktrackingGridBuilder(max_starts=60)).make(pack, Policy(), "t")
    assert {w.clue for w in result.puzzle.words} == {"A plainly good clue"}
    assert "fact-checker" not in llm.proposals[0] and "not in the article" in llm.proposals[-1]


# Learning

def made(level="direct"):
    return Made(puzzle=SAMPLE, expected={}, on_target={}, notes=[], words=[
        WordRecord(id=w.id, answer=w.answer, clue=w.clue, topic=w.topic, level=level, in_headline=False)
        for w in SAMPLE.words])


def test_counting_ignores_words_never_reached_and_fades_old_rounds():
    quit_early = play(Referee(SAMPLE, SPORTS), SPORTS, PACK, Fake(turn()), "m")
    counts = count(Policy(counts={"sports_fan/hidden/direct": [10, 0]}), made(), [quit_early])
    assert sum(map(sum, counts.values())) == pytest.approx(8 + 3)


def test_estimates_follow_the_evidence():
    p = Policy(counts={"sports_fan/full/direct": [6, 0]})
    assert p.chance("sports_fan", "full", "direct") > p.chance("entertainment_fan", "full", "direct") > 0.5
    assert p.chance("sports_fan", "hidden", "oblique") == 0.5
    assert access(SPORTS, "sports", False) == "full" and access(SPORTS, "other", True) == "headline"


def test_lessons_change_in_small_steps_and_never_name_answers():
    reply = Reflection(diagnosis="d", lessons=[ProposedLesson(level="direct", text=t, because="b") for t in
                       ("Avoid clues like the one for TRAILER", "one", "two", "three")])
    policy, change = learn(Policy(), made(), SAMPLE.plays, 1, Fake(reply), "m")
    assert [l.text for l in policy.lessons] == ["one", "two"]
    assert policy.version == 1 and change.lessons_added == policy.lessons


def test_headline_evidence_teaches_every_headline_level_but_not_hidden_words():
    p = Policy(counts={f"{x.name}/headline/direct": [6, 0] for x in PERSONAS})
    assert p.chance("sports_fan", "headline", "insider") > 0.85
    assert p.chance("sports_fan", "hidden", "insider") < 0.5 < p.chance("sports_fan", "hidden", "direct")


@pytest.mark.parametrize("level, how, solved, mark", [
    ("direct", "hidden", False, "TOO HARD"), ("insider", "full", False, "TOO HARD"),
    ("insider", "hidden", True, "TOO EASY"), ("insider", "hidden", False, ""), ("direct", "full", True, "")])
def test_clues_are_judged_by_who_they_were_meant_for(level, how, solved, mark):
    assert mark in fault(level, how, solved) and bool(fault(level, how, solved)) == bool(mark)


def test_a_new_lesson_replaces_the_oldest_of_its_own_level_only():
    old = [Lesson(level=l, text=f"{l}{r}", because="", learned_in_round=r) for l in ("direct", "insider") for r in (1, 2)]
    reply = Reflection(diagnosis="d", lessons=[ProposedLesson(level=l.level, text=l.text, because="") for l in old]
                       + [ProposedLesson(level="direct", text="new", because="")])
    policy, change = learn(Policy(lessons=old, used=["OLD"]), made(), SAMPLE.plays, 3, Fake(reply), "m")
    assert [l.text for l in policy.lessons] == ["new", "direct2", "insider2", "insider1"]
    assert change.lessons_dropped == ["direct1"]
    assert policy.used[0] == "OLD" and "TRAILER" in policy.used


def test_a_quote_with_the_answer_blanked_out_is_still_checked():
    a = PACK.articles[0]
    assert word_problem("RAJKOT", "Kohli scored a century in ___.", a) is None
    assert word_problem("RAJKOT", "Kohli scored a duck in ___, sadly.", a)


# Cache

def test_cache_answers_once_per_salt(tmp_path):
    inner = Fake(Turn(guesses=[]))
    llm = CachedLLM(inner, tmp_path)
    for salt in ("a", "a", "b"):
        llm.ask("s", "p", Turn, "m", salt)
    assert len(inner.calls) == 2
