"""The improvement log, written by code after every round as JSON and Markdown."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from ..learning.learner import Change


class RoundEntry(BaseModel):
    round: int
    news_date: date
    solved: dict[str, int]
    on_target: int                 # personas that landed on 5 or 6
    distance: int                  # total words away from target, 0 is perfect
    expected: dict[str, float]     # what the creator predicted before anyone played
    change: Change
    rejected: list[str]
    player_fingerprint: str
    engine_fingerprint: str        # identical every round: no code, prompt or setting was edited


def write_log(out: Path, entries: list[RoundEntry]) -> None:
    (out / "improvement_log.json").write_text(
        json.dumps([e.model_dump(mode="json") for e in entries], indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# Improvement log", "", "Written by the engine after each round. Target: every persona solves 5 or 6 of 8.",
             "", "| Round | News day | Sports | Entertainment | Current affairs | Words off target |", "|---|---|---|---|---|---|"]
    for e in entries:
        s = e.solved
        lines.append(f"| {e.round} | {e.news_date} | {s['sports_fan']} | {s['entertainment_fan']} "
                     f"| {s['current_affairs_fan']} | {e.distance} |")
    for e in entries:
        c = e.change
        moved = [f"{k} {c.estimates_before[k]:.2f} → {v:.2f}" for k, v in c.estimates_after.items()
                 if abs(v - c.estimates_before[k]) >= 0.01]
        lines += ["", f"## Round {e.round}: {e.news_date}", "",
                  "- **Predicted before play:** " + ", ".join(f"{k} {v:.1f}" for k, v in e.expected.items()),
                  "- **Solved:** " + ", ".join(f"{k} {v}" for k, v in e.solved.items()),
                  f"- **What it saw:** {c.diagnosis}",
                  "- **Changed solve estimates:** " + (", ".join(moved) or "none")]
        lines += [f"- **New lesson for {l.level} clues:** {l.text} *({l.because})*" for l in c.lessons_added]
        lines += [f"- **Dropped lesson:** {t}" for t in c.lessons_dropped]
        lines.append(f"- Player fingerprint: `{e.player_fingerprint}`, engine fingerprint: `{e.engine_fingerprint}`")
    (out / "improvement_log.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
