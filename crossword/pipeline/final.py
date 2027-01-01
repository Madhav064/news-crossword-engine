"""The final run, and the comparison that shows whether learning helped.

Nothing here is ever fed back to the creator.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from statistics import mean

from ..config import CREATOR_MODEL
from ..creator import Creator
from ..learning.policy import Policy
from ..llm import LLM
from ..news import NewsSource, load_or_build
from .rounds import distance, make_and_play, play_all, save


def final_run(days: list[date], policy: Policy, source: NewsSource, llm: LLM, out: Path,
              run: str, say=print) -> None:
    """One puzzle per day with learning switched off. The first valid puzzle is the one we keep."""
    for n, day in enumerate(days, 1):
        path = out / f"final-{n}.json"
        if path.exists():
            say(f"{path.name} already exists, kept")
            continue
        made, plays = make_and_play(load_or_build(source, day), policy, f"final-{n}", llm, f"{run}/final/{day}")
        save(path, made.puzzle)
        say(f"final-{n} ({day}): " + ", ".join(f"{p.persona} {p.words_solved}/8" for p in plays))


def compare(days: list[date], learned: Policy, source: NewsSource, llm: LLM, out: Path,
            replays: int = 3, say=print) -> dict:
    """Round-0 creator against the learned one: same days, same player, several plays per puzzle.

    Replays separate a better puzzle from a lucky play.
    """
    rows = []
    for day in days:
        pack = load_or_build(source, day)
        for label, policy in (("before", Policy()), ("after", learned)):
            made = Creator(llm, CREATOR_MODEL).make(pack, policy, f"{label}-{day}", f"{out.name}/compare/{label}/{day}")
            for r in range(replays):
                solved = {p.persona: p.words_solved
                          for p in play_all(made, pack, llm, f"{out.name}/compare/{label}/{day}/play{r}")}
                rows.append({"day": str(day), "creator": label, "replay": r, "solved": solved,
                             "distance": sum(map(distance, solved.values()))})
            mine = [x for x in rows if x["day"] == str(day) and x["creator"] == label]
            say(f"{day} {label}: words off target per play {[x['distance'] for x in mine]}")
    summary = {}
    for label in ("before", "after"):
        mine = [x for x in rows if x["creator"] == label]
        scores = [s for x in mine for s in x["solved"].values()]
        summary[label] = {"mean_words_off_target": round(mean(x["distance"] for x in mine), 2),
                          "share_of_plays_on_target": round(mean(distance(s) == 0 for s in scores), 2),
                          "mean_solved": round(mean(scores), 2)}
    result = {"summary": summary, "plays": rows}
    out.mkdir(parents=True, exist_ok=True)
    (out / "comparison.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    say(json.dumps(summary, indent=2))
    return result
