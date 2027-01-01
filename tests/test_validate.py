import copy
import json
from pathlib import Path

from crossword.models import Puzzle
from crossword.validate import check

SAMPLE = json.loads((Path(__file__).parents[1] / "official" / "sample_puzzle.json").read_text(encoding="utf-8"))


def test_sample_survives_our_models_unchanged():
    puzzle = Puzzle.model_validate(SAMPLE)
    assert puzzle.model_dump(mode="json") == SAMPLE
    assert check(puzzle) == []


def test_checker_catches_a_bad_file():
    bad = copy.deepcopy(SAMPLE)
    bad["plays"][0]["words_solved"] = 8
    assert check(bad)
