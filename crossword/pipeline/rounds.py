"""Runs the self-improvement loop with no human step between rounds."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from .. import validate
from ..config import CREATOR_MODEL, PLAYER_MODEL, TARGET
from ..creator import Creator, Made
from ..learning.learner import learn
from ..learning.policy import Policy
from ..llm import LLM
from ..models import DayPack, Play
from ..news import NewsSource, load_or_build
from ..player import PERSONAS, Referee, engine_fingerprint, fingerprint, play
from .log import RoundEntry, write_log


def distance(solved: int) -> int:
    """Words away from the 5-6 target."""
    return max(TARGET[0] - solved, solved - TARGET[1], 0)


def play_all(made: Made, pack: DayPack, llm: LLM, salt: str) -> list[Play]:
    with ThreadPoolExecutor(len(PERSONAS)) as pool:
        return list(pool.map(
            lambda p: play(Referee(made.puzzle, p), p, pack, llm, PLAYER_MODEL, f"{salt}/{p.name}"), PERSONAS))


def make_and_play(pack: DayPack, policy: Policy, puzzle_id: str, llm: LLM, salt: str) -> tuple[Made, list[Play]]:
    made = Creator(llm, CREATOR_MODEL).make(pack, policy, puzzle_id, salt)
    plays = play_all(made, pack, llm, salt)
    made.puzzle.plays = plays
    if problems := validate.check(made.puzzle):
        raise RuntimeError(f"{puzzle_id} fails the official checker: {problems}")
    return made, plays


def save(path: Path, model) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(model.model_dump_json(indent=2), encoding="utf-8")


def learn_rounds(days: list[date], source: NewsSource, llm: LLM, out: Path, say=print) -> Policy:
    policy, player, engine, log = Policy(), fingerprint(PLAYER_MODEL), engine_fingerprint(), []
    save(out / "policy-0.json", policy)
    for n, day in enumerate(days, 1):
        pack = load_or_build(source, day)
        salt = f"{out.name}/round{n}"
        made, plays = make_and_play(pack, policy, f"round-{n}", llm, salt)
        save(out / f"round-{n}.json", made.puzzle)
        save(out / f"round-{n}-notes.json", made)
        if engine_fingerprint() != engine:
            raise RuntimeError("the engine's code was edited during the run")
        policy, change = learn(policy, made, plays, n, llm, CREATOR_MODEL, salt)
        save(out / f"policy-{n}.json", policy)
        solved = {p.persona: p.words_solved for p in plays}
        log.append(RoundEntry(
            round=n, news_date=day, solved=solved, on_target=sum(distance(s) == 0 for s in solved.values()),
            distance=sum(map(distance, solved.values())), expected=made.expected, change=change,
            rejected=made.notes, player_fingerprint=player, engine_fingerprint=engine))
        write_log(out, log)
        say(f"round {n} ({day}): " + ", ".join(f"{k} {v}/8" for k, v in solved.items())
            + f" | distance from target {log[-1].distance} | {change.diagnosis}")
    return policy
