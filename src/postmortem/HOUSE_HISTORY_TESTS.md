# House tests on 1954 to 2004 (SC-5)

*Rules approved by the owner on December 23, 2026, after two drafts and a design review by a Neon agent, and committed before the script read any
result. The script is `house_history_tests.py`. Each test runs once.*

## Results

Run once on December 23, 2026, after the rules and the script were committed. The figures are in `data/postmortem/house_history_tests.json`. The rules below were not
changed afterwards.

**The House's leftover error is a standing feature of House elections.** Its typical size, less the noise, is 3.2 points from 1984 to 2004 and 4.3 from 1962 to 1982, against
3.4 from 2006 to 2024 by the same measure. The mark for a standing feature was 1.5. The recent miss is therefore not larger than the earlier ones, and the simulation
needs a shared House error. These figures are above the 2.4 quoted elsewhere, since they use no polls and a wider set of districts, and since each one
includes the error of a constant fitted on four cycles.

| Test | Weighted t | Cycles won, 1984 to 2004 | 2006 to 2024 | Result |
|---|---|---|---|---|
| T5 Last result against par | 7.6 | 8 of 8 | Better | **Pass** |
| T6 Tail shape: normal over a t with 4 degrees of freedom | 4.6 | 8 of 10 | Better | **Pass** |
| T3 District spread from three cycles, not five | 1.9 | 7 of 10 | Better | **Pass** |
| T4 Carried state miss | 1.9 | 6 of 9, where 7 were needed | Better | Fail, by one cycle |
| T7 Unopposed seats | -1.4, where -1.5 was needed | Right sign | Wrong sign | Fail, narrowly |
| T2 Premium from two cycles | 0.9 | 5 of 10 | Better | Fail |
| T1 Higher loading in near-even seats | -2.1 | Wrong sign | Not used | Fail |
| Break contest | 0.5 | 6 of 10 | Much worse | Fail |

**The break map** finds two breaks, in 1966 and 1978, both well beyond chance. The premium rose from about 15 points before 1966 to 26 after and stayed near 25 to 2004. The
lean slope fell from 0.62 to 0.35 in 1966 and returned to 0.63 in 1978. Three periods explain 56% of the variation in the lean slope, against 21% for a quadratic, so
that change looks sudden. For the premium the two are close, at 73% and 69%, so sudden and gradual cannot be told apart. We would note that the lean from 1966 to 1976 rests on the presidential votes of
1964, 1968 and 1972, which were two landslides and a three-way race. The dip in the lean slope may therefore lie in the measure and not in the voters.

There are three points to keep in mind.

- T1's slope is negative from 1962 to 2004 and positive from 2006 to 2024. The pattern that suggested a higher loading did not hold in the earlier years. The test is weak, but the
  sign is against the idea.
- T3's gain is small before 2006, and larger since. Its margin over the pass mark is thin.
- T6 passes, but in 2026 the t with fat tails did better, a year in which three districts missed by 25 to 29 points.

## Is the error shared by all kinds of seats?

*Exploratory. The owner asked this after T0 had been read, so the years were already seen. The reading was fixed before the script ran. Script: `house_error_groups.py`.
Output: `data/postmortem/house_error_groups.json`.*

T0 shows that the average seat misses by more than state and district errors explain. It does not show that every kind of seat misses together. For groups of seats $A$ and
$B$ with mean errors $c_{A,y}$ and $c_{B,y}$ in cycle $y$, the variance that they share is the mean over cycles of $c_{A,y} \times c_{B,y}$, since an error that belongs to
one group averages out of the product. An error counts as shared if that variance exceeds the groups' own, net of state and district noise, and the groups correlate above 0.5.

| Split, 1984 to 2024 | Shared SD | Groups' own SD | Mean correlation |
|---|---|---|---|
| State size: up to 5 seats, 6 to 15, 16 or more | 3.2 | 1.0 | 0.71 |
| State type: close, leaning, safe | 3.4 | 0.0 | 0.74 |
| Region | 3.1 | 2.3 | 0.56 |
| District lean: from near even to over 35 points | 3.1 | 2.3 | 0.65 |

The error is mostly shared, with two exceptions.

First, regions have an error of their own. Part of it is lasting: from 1984 to 2024 the South ran 1.9 points more Democratic than the other regions against the model, and the Northeast 2.2
points more Republican. Without these offsets the regional SD is 1.8, where the forecast assumed 0.48. From 1984 to 2004 alone, the correlation between regions is 0.48, just under the mark.

Second, the error fades in safe seats. From 2006 to 2024, seats within 10 points of even moved 1.9 points for each point of the other groups' error, and seats beyond 35 points moved 0.1. That split
does not meet the mark from 2006 to 2024 alone, for the same reason.

Before 1984 the splits by state still show a shared error, while those by region and by district lean do not.

These results suggest the form

```math
e_i = f(\text{lean}_i) \times H_y + r_{g(i),y} + s_{j(i),y} + \varepsilon_i,
```

in which a House-wide error $H$ fades with lean, $r$ is a wider layer for the district's region $g(i)$, $s$ is a layer for its state $j(i)$, and $\varepsilon_i$ is the district's own error. The sizes above are descriptions. CM-6 would estimate them as of each cycle.

## Why these years

The ideas from findings 1 to 5 were all found by reading 2006 to 2026, so those years cannot decide them. Gary Jacobson's file has
districts from 1954, and most of the ideas need no polls. Only district counts have been read for this draft.

**Not fully blind.** Three things have been seen: the district spread and the incumbency premium by cycle since 1954 (exploratory scripts in the SC-5 session), and the districts of 1998 to 2004, which the harness trains on. T2 and T3 are the tests affected.

## What is scored

The real national margin `M` is given to the model, so the national error is zero and no polls are needed:

    prior_i = a + b * lean_i + p * inc_i + g * M,     e_i = result_i - prior_i,     c = mean(e_i)

`a`, `b` and `p` come from the four usable cycles before, and `g` from every earlier cycle, as `house_fit` does now. This is the baseline.
Scored districts have a lean within 20 points, two major-party candidates and a known lean. They are chosen by lean and not by the
fitted margin, because the choice by fitted margin produced a false result in the last round.

Usable cycles: 23 from 1954 to 2004. 1968, 1972 and 1992 are out, since too few districts have a lean on their new lines. Scoring
starts in 1962, after four cycles to fit on, which leaves 19 cycles, 10 of them from 1984.

## Drift

Voters in 1960 did not behave like voters in 2004. There are three safeguards.

1. **Every forecast uses recent cycles only.** No test assumes a coefficient that holds for fifty years. What is tested is a rule for
   setting it ("use the last two cycles"), and a rule can hold while the coefficient moves.
2. **Closer cycles count for more.** Cycle `y` has weight `w_y = 0.5 ^ ((2004 - y) / 8)`: 1 for 2004, 0.42 for 1994, 0.18 for 1984,
   0.07 for 1974. 88% of the weight falls from 1984 on. The cost is precision: it is worth about 10 equal cycles. The half-life is a
   judgement, fixed before the run. Results at 10 years and unweighted are shown beside it and decide nothing.
3. **The recent half has to agree by itself**, as below.

## Pass marks, the same for the break contest and T2 to T6

With `d_y` the gain over the baseline in cycle `y`, a test passes if all three hold:

- the weighted mean of `d_y` is at least 1.5 times its standard error;
- `d_y > 0` in at least 7 of the 10 cycles from 1984 to 2004;
- the change does not make 2006 to 2024 worse by more than half a standard error, on the same score, unweighted, Minnesota included.
  These years were seen, so they can only veto.

2026 is reported and decides nothing. A failed idea is closed for 2028 unless new data arrives. A pass is not adoption: the package
of passes still goes through `BACKTEST.md`. By chance alone, one test with no real effect would pass the first two marks about 6% of the
time (simulated), T1 and T7 about 8 to 9%, and at least one of the eight about 40%, which is why the package run stays.

## The break test (the owner's idea)

Voter behaviour may shift in steps and not by drift. All years are pooled, with a possible break every four years and at most two breaks.

- **Dates:** 1962, 1966, and so on to 1998, ten in all, with at least four usable cycles in each period. That allows 31 pairs.
- **What breaks:** the lean slope and the premium, together. The loading has one national margin a cycle and cannot support breaks. The constant is
  held too, since a constant that breaks would absorb 15 to 24% of the leftover error's variance (Neon, simulated) and spoil T0.
- **Choosing breaks:** each cycle is reduced to its own lean slope and premium, so that a cycle counts once. A break is kept if its F statistic
  beats the 95th percentile of the best date found in simulated data with no break, in which the two slopes are as correlated as the
  districts make them. A second is added to the first by the same rule.
- **Map, description only:** the breaks in 1954 to 2004 as a whole. Were the changes sudden or gradual? The premium's jump near 1966 has been seen already.
- **Contest, which decides:** as of each election, breaks are found in earlier cycles only. The lean slope and premium come from the cycles since the last break,
  or from all earlier cycles if there is none, against the four-cycle window. **Both sides take the constant from the last four cycles,** so that only the breaks differ.
  Score: squared error over scored districts, with the pass marks above.

A break can be seen only four cycles after it happens. In simulations the breaks beat the window slightly when nothing moves, and lose when slopes drift
or break twice. So the window is the likely winner of the contest, and the map is the part most likely to teach us something.

## The tests

**T0. Is the leftover error normal for House elections?** Described, no pass mark. The root mean square of `c` from 1984 to 2004 and from 1962 to
1982, with the four-cycle window. From its square is taken the noise that state and district errors leave in a mean, `s_state^2 * sum(share_s^2) + s_dist^2 / N`,
with both SDs estimated within each cycle. It is set beside the same figure for 2006 to 2024. The reading is fixed now:
- 1.5 points or more from 1984 to 2004: it is a standing feature, and the simulation needs a shared House error of about the pooled size.
- Under 1 point: the miss is new since 2006, and a cause specific to those years is worth looking for.
- In between: undecided.

**T1. Loading.** Do near-even seats move more with the nation than the model assumes? The weighted slope of `c` on `M`, each less its mean over the
cycles that set the constant. Decided with the constant pooled over all earlier cycles, which finds a true gap of 0.25 about 75% of the time, against
about 50% with the four-cycle window (simulated). Pass: slope positive with `t >= 1.5`, positive from 1984 to 2004 alone, and positive with the
window. The first draft scored squared error, which would have found the same gap in 5 to 8% of runs (Neon, simulated). A pass makes
`g = 1` a candidate for the package. 2006 to 2024 cannot veto here, since its slope is already known to be positive.

**T2. Premium window.** `p` from the last two cycles, `a` and `b` still from four. Score: squared error.

**T3. Spread window.** The district SD from the last three cycles, not five. Score: log density of `e_i - c`.

**T4. Carried state miss.** Add 0.3 times the state's mean error two years before, for states with two or more scored districts then
and now. The 0.3 comes from 2006 to 2026 and is not refitted. Score: squared error of state means.

**T5. Last result against par.** Add 0.35 times the district's own error two years before, net of its state, for returning incumbents
who also ran as incumbents then, of the party that won then, on lines unchanged between the two elections. The 0.35 is not refitted. Score: squared error over those districts.

**T6. Tail shape.** Normal against a t with 4 degrees of freedom at the same SD. Score: log density of `e_i - c`.

**T7. Unopposed seats, a new idea for the House miss.** The national margin counts seats that one party left empty. If Republicans leave
more seats empty than usual, `M` leans Democratic without contested seats having moved, and `c` should fall. The number is known
before the election and the direction follows from arithmetic. Let `U` be the share of seats with only a Democrat less the share with only a
Republican, against its mean over the cycles that set the constant. Pass: the weighted slope of `c` on `U` is negative with `t <= -1.5` using the four-cycle window,
negative from 1984 to 2004 alone, and negative with the constant pooled. The slope with `M` also in the regression is reported beside it, since parties leave
more seats empty in bad years.

## What these years cannot test

- A House-wide error against a wider national error. That needs polls, so it stays with the 2006 to 2024 harness.
- Whether the leftover error follows the national polling error. The same limit applies.
- District demographics, which start in 2005.
- The Senate premium, which needs its own test on Senate results.

## What the check on simulated results showed

`--check` runs the whole script on simulated results with known answers, and it was run before any real result was read. No rule changed. Two
points matter for reading the run.

- **T0 runs high by design.** The constant is a mean of four cycles, each with its own error, so an error of 2.4 shows as about `2.4 * sqrt(1 + 1/4) = 2.7`. The figure for
  2006 to 2024 is made the same way, so the two can be compared.
- **T1 is weaker than the rule above suggests.** The 75% is for a gap of 0.25 between near-even seats and the loading that the model uses. The model
  estimates that loading from the same seats. If near-even seats have a loading of 1 and the others 0.75, the model's own rises to about 0.9, the
  gap that is left is about 0.1, and T1 passes in about 15% of runs. A failure is therefore weak evidence against a higher loading.
- **T7 is also weak.** In simulated results its slope varies by about 0.26 from run to run, in points of `c` for each percentage point of seats. Only an
  effect of about 0.4 or more would usually pass.
- With effects planted for them, T4 passed in 12 and T5 in 15 of 15 runs. With none, no test passed much above its stated rate.

## Coding choices, fixed before the run

- **Districts.** Jacobson's file to 2004 and `house_history.csv` from 2006, as the harness joins them, with Minnesota included. Fits use every
  two-party race with a known lean; scores use those within 20 points of even.
- **Baseline.** `g` is the slope on `M` in `margin ~ lean + M + inc` over every earlier cycle. `a`, `b` and `p` come from `margin - g M ~ lean + inc` on the last four.
- **Constant pooled (T1, T7).** Each cycle has its own constant, the mean over scored districts of `margin - b_t lean - p_t inc - g M_t` with that cycle's own
  slopes. The pooled version moves `c` by the mean of the last four constants less the mean of all earlier ones.
- **Break test.** Cycle slopes come from `margin ~ lean + inc` in one cycle. The statistic is the average over the two slopes of the usual F for a change in mean, and for a
  second break the F for adding it to the first. Cutoffs: 10,000 draws with no break, each cycle's slopes drawn with the variance and correlation
  that its own districts imply. In the contest, slopes are fitted on the cycles since the last break and the constant is then set on the last four.
- **Map.** Beside the breaks, the fit of a straight line and of a quadratic in the year for each slope, to show whether change looks sudden or gradual.
- **T2.** `p` is fitted on the last two cycles, then `a` and `b` on the last four with that `p` held.
- **T3.** The SD is that of the residuals of `margin ~ lean + M + inc` over the window, in districts within 20 points. The density is normal on both sides.
- **T4.** Errors are net of `c` in both years, and states count by their number of scored districts.
- **T5.** Lines count as unchanged only where Jacobson's flag is zero, which leaves out some districts that did not change.
- **T6.** Both shapes are set at the SD that the cycle itself showed, so that a spread that is too wide does not pass for a shape.
- **Cycles without a score.** T4 and T5 need the election two years before, so 1970, 1974 and 1994 have none. The mark of 7 in 10 becomes 7 in 9.
- **Weighted t.** With normalized weights `w`, the variance is `sum(w (d - mean)^2) / (1 - sum(w^2))` and the squared standard error is that times `sum(w^2)`. For the
  slopes in T1 and T7, the errors' variance is divided by `1 - 2 / n_eff`, and the standard error allows for the weights.
- **Published figures.** Only figures for a cycle or a state are written out, never a district from Jacobson's file.
