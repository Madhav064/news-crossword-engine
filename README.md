# Crossword engine that learns

Two agents: one turns a day's news into a 9×9 crossword, the other plays it as three
personas. The creator improves itself using only how the player plays.

## Setup

Needs Python 3.10+ and [Claude Code](https://code.claude.com/docs) signed in with a Claude plan. No API key is used.

```
npm install -g @anthropic-ai/claude-code
claude                                  # sign in once, then close it
python -m pip install -r requirements.txt
python -m pytest                        # offline, no model calls
```

## Run it

```
python -m crossword learn               # all 5 learning rounds, one command
python -m crossword final               # 3 submission puzzles, creator frozen
python -m crossword compare             # round-0 creator against the learned one
python -m crossword check submission/final-1.json   # checks any puzzle files you name
```

If the plan's usage limit is reached, run the same command again later. Every model reply is
cached, so it carries on from where it stopped.

## How it works

1. **News.** A day's articles are fetched once and frozen, balanced across topics.
2. **Create.** A model proposes about 36 words, each with a direct, an oblique and an insider clue. Code rejects
   any word that is not in its article or whose clue leaks the answer. A backtracking search builds
   grids, and the creator picks the grid and clue levels its estimates say will put every persona on
   5 or 6. A separate call then fact-checks each clue against its article.
3. **Play.** Each persona gets its own reading, the clues and the crossing letters. A referee object
   holds the answers and says only right or wrong. Each word gets one try.
4. **Learn.** Code counts which kinds of words each persona solved and updates the estimates. A model
   reads the same record, with every result that missed its clue's purpose marked too hard or too easy,
   and adds at most two lessons on wording, each tied to one kind of clue. Both are saved as the next
   policy, the only thing that changes between rounds.

## Layout

| Path | Job | Swap it by |
|---|---|---|
| `crossword/news/` | Fetch and freeze a day of news | implementing `NewsSource` |
| `crossword/llm/` | Every model call, sealed off and cached | implementing `LLM.ask` |
| `crossword/grid/` | Build connected 8-word grids | implementing `GridBuilder` |
| `crossword/creator/` | Propose, check, choose and review words | |
| `crossword/player/` | Personas, player and referee | adding a `Persona` |
| `crossword/learning/` | The policy and how it updates | replacing `learn` |
| `crossword/pipeline/` | Rounds, log, final run, comparison | |
| `official/` | dubdub's checker and sample, unmodified | |
| `runs/`, `submission/` | Logs, policies and puzzles written by the engine | |

## News days

| Use | Days |
|---|---|
| Building and debugging | 22–24 Dec 2026 |
| Five learning rounds | 25–29 Dec 2026 |
| Before/after comparison | 18–21 and 30 Dec 2026 |
| Final run | 30 Dec, 31 Dec 2026 and 1 Jan 2027 |

`runs/v2` is the learning run behind the final puzzles. `runs/v1` is an earlier version, kept as a
record. See [WRITEUP.md](WRITEUP.md) for what changed and why.
