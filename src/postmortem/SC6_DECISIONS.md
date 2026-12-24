# Which changes go forward (SC-6)

*Decided by the owner on December 23, 2026, before any of the changes was scored. The candidates are those of `SC5_SHORTLIST.md` and the lessons those of `LESSONS.md`.*

Three answers are possible. A *yes* is adopted without a test, a *no* is closed for 2028, and *test first* goes to a card with a rule fixed beforehand in `BACKTEST.md`. No change to an expected margin or a spread gets a yes here, since the adoption rule asks
for a gain on history first.

## The shortlist

| # | Change | Decision | Card | Reason |
|---|---|---|---|---|
| A1 | House: last result against par | Test first | CM-11 | Passed on 1954 to 2004 by the widest margin, but the harness adds polls, which may already hold it |
| A2 | House: weight on district polls | Test first | CM-11 | The cause is found: two cycles, a 60-day window and sampling noise counted twice. The harness has only the third |
| A3 | House: lasting regional tilts | Test first | CM-5 | Seen on the cycles that score it |
| A4 | House: demographic traits | Test first | CM-5 | In sample only, and one slope changes sign |
| A5 | Senate: a fitted incumbency premium | Test first, in unless harm | CM-13 | The constant of 2.0 was never estimated, and the Senate has too few races to prove a better one |
| B1 | House-wide error | Test first, in unless harm | CM-12 | Established on 1962 to 2004 |
| B2 | Region layer re-estimated | Test first | CM-6 | Exploratory size |
| B3 | State error layer | Test first, in unless harm | CM-2 | Established by the owner's judgement, on clusters in 10 of 10 cycles |
| B4 | Error shared by Senate races only | Test first, once CM-3 has written a rule | CM-3 | No single chamber's seats can see it |
| C1 | District spread from three cycles | Test first, after step B | CM-6 | A narrower spread alone makes the seat range worse |
| C2 | Normal tails for House districts | Test first, after step B | CM-6 | Passed on old years and did worse in 2026 |
| | Two repairs to the harness | Yes | CM-1 | Faults in the code, not changes to the model |
| | Bias adjustment, all four pieces | Recommended for retirement | CM-7 | Past misses give the size of the next one and not its direction. The decision is CM-7's |
| | "What if the polls miss by X?" | Yes, as a tool for readers | SI-7 | It changes no forecast |
| | Did firms with newer fixes miss by more? | Handed on | DA-10 | Its method is written before any accuracy by firm is read |

The ideas under "Dropped" in the shortlist are each a no, for the reasons given there.

## The lessons

| | Lesson | Goes to | What is left to do |
|---|---|---|---|
| 1 | The national miss | CM-7 | Centre on the polls and keep the national spread wide |
| 2 | The bias adjustment, piece by piece | CM-7 | The same decision |
| 3 | The House missed by more than its national error explains | CM-12 | The House-wide error (B1) |
| 4 | The chambers moved alike without the independent races | CM-3, then CM-8 | The Senate's own shared error (B4) and joint outcomes. The assumed ratio stays |
| 5 | Races with an independent | CM-9 | Rules for such races in both chambers, tested on earlier races if there are enough. No item of the shortlist covers this lesson |
| 6 | One-sided upsets, and incumbents | Closed | No change of its own. CM-6 checks the finished set against the upset count and its direction |
| 7 | Same-state error in the House | CM-2, CM-5 | The state layer (B3) and the traits (A4) |
| 8 | Race-level spread by group | CM-6 | The window and the tails (C1, C2) for the House. The Senate's spread, also too wide, is not on the shortlist and stays with CM-6's own re-estimate |
| 9 | District polls helped | CM-11 | The weight (A2) |
| 10 | The fundamentals helped | Closed | They stay. CM-6 keeps its test of a wider spread when an input leaves its range |
| 11 | A second poll source | OP-2 | Two sources and a blocklist. DA-10 takes the question of quality |
| 12 | Scoring rules | OP-4, OP-5 | Margins on party totals where a race has several candidates of one party, and official sources for certified counts |
| 13 | Two scores, and joint outcomes | CM-1 | The seat-total score is part of the harness from step B |
| 14 | What held up | CM-10 | The list of what to leave alone at the freeze |

For the electoral college freeze (EC-9), the reviewer's reading in `LESSONS.md` is confirmed: lessons 1, 2, 8, 10, 11 and 13 carry to a presidential model, and lessons 3, 5, 6 and 7 do not.
The post-mortem page (SI-4) can be written from the lessons and this table.
