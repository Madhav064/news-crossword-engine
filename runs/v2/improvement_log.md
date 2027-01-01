# Improvement log

Written by the engine after each round. Target: every persona solves 5 or 6 of 8.

| Round | News day | Sports | Entertainment | Current affairs | Words off target |
|---|---|---|---|---|---|
| 1 | 2026-12-25 | 8 | 8 | 8 | 6 |
| 2 | 2026-12-26 | 6 | 6 | 4 | 1 |
| 3 | 2026-12-27 | 8 | 8 | 7 | 5 |
| 4 | 2026-12-28 | 6 | 6 | 5 | 0 |
| 5 | 2026-12-29 | 6 | 5 | 6 | 0 |

## Round 1: 2026-12-25

- **Predicted before play:** sports_fan 5.0, entertainment_fan 5.0, current_affairs_fan 5.0
- **Solved:** sports_fan 8, entertainment_fan 8, current_affairs_fan 8
- **What it saw:** All eight clues were direct and every reader solved them, so each did its job; the 8 of 8 totals come from the mix of clue kinds, not from wording, so no lesson is needed.
- **Changed solve estimates:** full/direct 0.62 → 0.99, full/oblique 0.50 → 0.90, full/insider 0.38 → 0.85, headline/direct 0.62 → 0.99, headline/oblique 0.50 → 0.92, headline/insider 0.38 → 0.87, hidden/direct 0.62 → 0.98, hidden/oblique 0.50 → 0.88, hidden/insider 0.38 → 0.81
- Player fingerprint: `484be3fae5ab03aa`, engine fingerprint: `b58d1d5daa20680d`

## Round 2: 2026-12-26

- **Predicted before play:** sports_fan 6.8, entertainment_fan 6.7, current_affairs_fan 6.7
- **Solved:** sports_fan 6, entertainment_fan 6, current_affairs_fan 4
- **What it saw:** The only marked fault was one insider clue that both non-readers solved, apparently because it named a well-known relative and so could be answered from general knowledge without the article.
- **Changed solve estimates:** full/oblique 0.90 → 0.94, full/insider 0.85 → 0.98, headline/direct 0.99 → 0.98, headline/oblique 0.92 → 0.83, headline/insider 0.87 → 0.75, hidden/direct 0.98 → 0.90, hidden/oblique 0.88 → 0.53, hidden/insider 0.81 → 0.28
- **New lesson for insider clues:** Don't build the clue on a family tie or other well-known link to a named person that gives the answer from general knowledge. Leave that name out and rest the clue on a detail found only in the article. *(6A: both headline-only readers (sports_fan and current_affairs_fan) solved it, though the answer was only inside the article and the clue named the answer's sibling.)*
- Player fingerprint: `484be3fae5ab03aa`, engine fingerprint: `b58d1d5daa20680d`

## Round 3: 2026-12-27

- **Predicted before play:** sports_fan 5.4, entertainment_fan 5.5, current_affairs_fan 5.7
- **Solved:** sports_fan 8, entertainment_fan 8, current_affairs_fan 7
- **What it saw:** All the direct clues worked, but every insider clue was solved by at least one headline-only reader, mostly because the clue's own wording led to the answer through general knowledge.
- **Changed solve estimates:** full/oblique 0.94 → 0.95, full/insider 0.98 → 0.99, headline/direct 0.98 → 0.99, headline/oblique 0.83 → 0.88, headline/insider 0.75 → 0.76, hidden/direct 0.90 → 0.93, hidden/oblique 0.53 → 0.69, hidden/insider 0.28 → 0.64
- **New lesson for insider clues:** Leave out any wording that defines the answer or narrows it by general knowledge, such as its dictionary meaning, the sport or field it belongs to, a near-synonym of its category, or the route or geography around it. Point to it only through an incidental detail from the article, so that someone who hasn't read it is left with several plausible answers of the right length. *(1D: both headline-only readers solved it from the sport and the kind of place. 4D: both headline-only readers solved it from the route and weather. 6A: both headline-only readers solved it from a phrase that all but defines the word. 5D: a headline-only reader solved it from the job and the type of film.)*
- Player fingerprint: `484be3fae5ab03aa`, engine fingerprint: `b58d1d5daa20680d`

## Round 4: 2026-12-28

- **Predicted before play:** sports_fan 6.4, entertainment_fan 6.5, current_affairs_fan 5.9
- **Solved:** sports_fan 6, entertainment_fan 6, current_affairs_fan 5
- **What it saw:** The only faults were insider clues that headline-only readers could solve (DIWALI, BIRLA and HARARE), while the oblique clues and the other results need no change.
- **Changed solve estimates:** full/oblique 0.95 → 0.98, headline/oblique 0.88 → 0.89, headline/insider 0.76 → 0.85, hidden/direct 0.93 → 0.88, hidden/oblique 0.69 → 0.19, hidden/insider 0.64 → 0.62
- **New lesson for insider clues:** Don't use the story's main event, or any link that general knowledge can complete, such as what the holder of an office routinely does, a familiar cause and effect, or a family tie to a named person. Choose a side detail that reveals nothing about the answer's role or why it is in the news, and check that the headline plus the clue still doesn't give the answer. *(8A BIRLA was solved by both headline-only readers because the action described points to the office and so to its holder, and 4D DIWALI was solved by both from a familiar seasonal cause and effect.)*
- **Dropped lesson:** Don't build the clue on a family tie or other well-known link to a named person that gives the answer from general knowledge. Leave that name out and rest the clue on a detail found only in the article.
- Player fingerprint: `484be3fae5ab03aa`, engine fingerprint: `b58d1d5daa20680d`

## Round 5: 2026-12-29

- **Predicted before play:** sports_fan 6.1, entertainment_fan 5.5, current_affairs_fan 5.3
- **Solved:** sports_fan 6, entertainment_fan 5, current_affairs_fan 6
- **What it saw:** The only miss against purpose was one direct clue, whose answer appears only inside the article and whose clue gave headline-only readers too little to recognise it.
- **Changed solve estimates:** full/direct 0.99 → 1.00, full/oblique 0.98 → 0.99, headline/oblique 0.89 → 0.91, headline/insider 0.85 → 0.86, hidden/direct 0.88 → 0.57, hidden/oblique 0.19 → 0.30, hidden/insider 0.62 → 0.61
- **New lesson for direct clues:** When the answer isn't in the headline, make the clue solvable from general knowledge alone: lead with the single most famous thing the answer is known for, such as a well-known record, historical event or popular nickname, rather than relying only on its location, category or the article's details. *(5D: both headline-only readers left it blank when the clue gave only a description and a route; only the article reader solved it.)*
- Player fingerprint: `484be3fae5ab03aa`, engine fingerprint: `b58d1d5daa20680d`
