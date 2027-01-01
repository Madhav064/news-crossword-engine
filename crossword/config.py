"""Settings fixed before round 1. Nothing here changes while the engine runs."""
from datetime import date

CREATOR_MODEL = "claude-sonnet-5-6"
PLAYER_MODEL = "claude-haiku-5-5"

LEARN_DAYS = [date(2026, 12, d) for d in range(25, 30)]
FINAL_DAYS = [date(2026, 12, 30), date(2026, 12, 31), date(2027, 1, 1)]

TARGET = (5, 6)

RUN = "v2"      # name of the learning run the final puzzles use; runs/v1 is kept as a record
