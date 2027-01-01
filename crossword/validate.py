"""Runs dubdub's own checker, unmodified, so our idea of 'valid' cannot drift from theirs."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from .models import Puzzle

CHECKER = Path(__file__).resolve().parent.parent / "official" / "check_puzzle.py"


def _load():
    spec = importlib.util.spec_from_file_location("official_check_puzzle", CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_checker = _load()


def check(puzzle: Puzzle | dict) -> list[str]:
    """Return the checker's list of problems. Empty means the file passes."""
    data = puzzle.model_dump(mode="json") if isinstance(puzzle, Puzzle) else puzzle
    return _checker.check(data)
