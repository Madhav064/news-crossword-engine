"""Command line: python -m crossword <command>"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path

from . import validate
from .config import FINAL_DAYS, LEARN_DAYS, RUN
from .learning import Policy
from .llm import CachedLLM, ClaudeCode, UsageLimit
from .news import IndianExpress, load_or_build
from .news.daypack import DATA
from .pipeline import compare, final_run, learn_rounds

RUNS = DATA.parent / "runs"


def last_policy(run: Path) -> Policy:
    files = sorted(run.glob("policy-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    if len(files) < 2:
        raise SystemExit(f"No learned policy in {run}. Run: python -m crossword learn")
    return Policy.model_validate_json(files[-1].read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(prog="crossword")
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch", help="download and freeze one or more days of news")
    fetch.add_argument("days", nargs="+", type=date.fromisoformat, metavar="YYYY-MM-DD")
    chk = sub.add_parser("check", help="run dubdub's checker on puzzle files")
    chk.add_argument("files", nargs="+")
    lrn = sub.add_parser("learn", help="run the self-improvement rounds (rerun to resume)")
    lrn.add_argument("--run", default=RUN, help="name of the run; a new name starts fresh")
    lrn.add_argument("--days", nargs="+", type=date.fromisoformat, default=LEARN_DAYS, metavar="YYYY-MM-DD")
    fin = sub.add_parser("final", help="make the submission puzzles with the learned creator, frozen")
    cmp = sub.add_parser("compare", help="round-0 creator against the learned one on the same days")
    cmp.add_argument("--replays", type=int, default=3)
    for p in (fin, cmp):
        p.add_argument("--run", default=RUN, help="learning run whose last policy is used")
        p.add_argument("--days", nargs="+", type=date.fromisoformat, default=FINAL_DAYS, metavar="YYYY-MM-DD")
    args = parser.parse_args()

    if args.command == "fetch":
        source = IndianExpress()
        for day in args.days:
            pack = load_or_build(source, day)
            print(day, len(pack.articles), "articles", dict(Counter(a.topic for a in pack.articles)))
        return 0
    if args.command != "check":
        llm, source, run = CachedLLM(ClaudeCode(), DATA / "llm_cache"), IndianExpress(), RUNS / args.run
        try:
            if args.command == "learn":
                learn_rounds(args.days, source, llm, run)
            elif args.command == "final":
                final_run(args.days, last_policy(run), source, llm, DATA.parent / "submission", args.run)
            else:
                compare(args.days, last_policy(run), source, llm, run, args.replays)
        except UsageLimit as e:
            print(f"Stopped at the usage limit: {e}\nRun the same command later to carry on from here.")
            return 2
        return 0
    failed = False
    for name in args.files:
        with open(name, encoding="utf-8") as f:
            errors = validate.check(json.load(f))
        failed |= bool(errors)
        print("FAIL" if errors else "PASS", name, *errors, sep="\n  - " if errors else " ")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
