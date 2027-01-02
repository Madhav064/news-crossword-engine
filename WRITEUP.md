# Crossword engine: one-page summary

**How it works.** The creator proposes about 36 words from a day's news, each with a direct, an oblique
and an insider clue. Code checks every word against its article, a search builds valid grids, and the
creator picks the grid and clue types it expects will put all three personas on 5 or 6. The player reads
only what its persona reads. After each round, the creator updates its policy file and nothing else.

**Key choices**
- **Learning in two parts.** Counting estimates how often each persona solves each kind of word. A
  model then writes short lessons on wording. Counting is steady on little data; the model explains why.
- **Code for rules, models for language.** Grid search, answer checks and scoring are plain code.
- **The player cannot cheat.** A referee holds the answers and says only right or wrong. Each guess must
  say how the persona would know it, and code checks any claim to have read it.
- **Claude Sonnet 5.6 creates, Claude Haiku 5.5 plays,** through a Claude subscription, with no paid API.
- **Indian Express** has a page list for every date, full text and Indian topics.

**What I rejected.** Fine-tuning (about 120 word attempts is too little data), letting a model draw the
grid (unreliable), and test-playing puzzles before a round (the creator may learn only from real play).

**What the creator learned.** Everyone reads headlines, so answers found in one are almost always solved.
Words found only inside an article mostly go to the persona who read it. Balancing the two is what
moves the score. It also wrote itself lessons on wording, such as not
hinting at a story's main event in the hardest clues.

**Did it improve?** Yes, but unevenly. Words off target per round, summed over the personas: 6, 1, 5, 0, 0.
Because each round uses different news, I also ran the untrained and trained creators on the same five
unseen days, playing each puzzle three times:

| | Untrained | Trained |
|---|---|---|
| Average words off target | 4.5 | 2.3 |
| Persona plays landing on 5 or 6 | 11% | 44% |

The trained creator did better on all five days, though on 21 December it was still 4.3 words off.

**Final puzzles.** Learning is switched off, and the first valid puzzle for each day is kept, whatever it scores.

| News day | Sports fan | Entertainment fan | Current affairs fan |
|---|---|---|---|
| 30 December | 8 | 5 | 5 |
| 31 December | 6 | 6 | 6 |
| 1 January | 7 | 7 | 7 |

Five of the nine plays landed on 5 or 6. The misses were all too easy. Some easy clues still give away half
a name, such as "James ___" for BOND.

**What went wrong**
- **I tuned the design on real news.** Trial runs on 22–24 December shaped the code before the five rounds.
- **This is version 2.** Version 1 (`runs/v1`) also improved, 4.7 to 1.9 over three unseen days, but all its
  lessons pushed towards harder clues and its first final puzzle scored 5, 3 and 3. I made lessons work in
  both directions and repeated all five rounds from zero. I had seen version 1's results on 25–30 December
  when I did. On the three days both were tested, version 2 was not closer to the target (2.4 against 1.9).
- **It learned a shortcut.** After round 5 it told itself to make some clues solvable from general knowledge
  alone, which breaks the news-only rule. The fact-checker refused them and no puzzle came out. I added a
  step that makes the creator read the rejections and try again. That code came after the five rounds;
  replaying them with it gives identical puzzles and policies.

**Where the player is unlike a real person.** It remembers every article perfectly, never gets tired or
bored, and knows more trivia than any one reader. It gets one try per word and plays almost the same way
each time. It cannot say whether a clue was fun, so the engine learns difficulty, not enjoyment.
