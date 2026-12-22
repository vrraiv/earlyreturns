# Lessons from the 2026 forecast (SC-4)

This note lists what the final 2026 scorecard and the post-mortem analyses say about the House and Senate forecast.
It is an internal development note and the input to the brainstorm (SC-5). It describes and adopts nothing. Which
changes go forward is decided at SC-6, and the lessons reach the other tracks from there.

Each lesson has five parts.

- **Claim:** what the evidence shows, in a sentence or two.
- **Numbers:** the figures behind it. All use the polls and fundamentals version unless stated, and an error is the
  settled margin less the forecast's expected margin, so a positive error is a result more Democratic than forecast.
- **Source:** the committed file and key each figure comes from. `checks` stands for
  `data/postmortem/lessons_checks.json`, `split` for `data/postmortem/error_split.json` and `scorecard` for
  `data/scorecard/scorecard.json`.
- **Rests on:** one of three grades. *Code* is a fact about the code or the pipeline, with no sampling in it.
  *History and 2026* has support in earlier cycles. *2026 alone* has none outside this one cycle.
- **Points to:** the cards the lesson bears on. This is a pointer for SC-6, not a hand-off.

This list was corrected on December 21, 2026, after a second look and an outlier audit. Lessons 3, 4, 8 and 9 changed
the most, and "Corrections" at the end says what each lesson said before.

A lesson marked *suggested by 2026* was found by reading the 2026 results. A change built on it is no longer blind
on 2026, so it has to pass on the cycles before 2026, with 2026 as a check that has already been seen.

The outlier check is `outlier_audit.py`'s: whether the main claim *holds*, is *fragile* or is *unresolved* when single
races and states are left out. The README gives the rule. A claim that holds does not rest on a few races, which is not
the same as saying it would recur in another year.

| | Lesson | Rests on | Outlier check | Suggested by 2026 | Points to |
|---|---|---|---|---|---|
| 1 | The national miss, against the polls and against the historical bias | History and 2026 | One draw, not covered | Yes | CM-7, CM-6 |
| 2 | The bias adjustment, piece by piece | 2026 alone | Holds; the tilt is unresolved | Yes | CM-7 |
| 3 | The House missed by more than its national error explains | History and 2026 | Holds | Yes | CM-4, CM-6 |
| 4 | The chambers moved alike without the independent races | 2026 alone, history for the correlation | Fragile, as a gap near zero should be | Yes | CM-3, CM-8 |
| 5 | Races with an independent | 2026 alone, code for the House rules | Three races, not covered | Yes | CM-9, CM-6, CM-7, OP-2 |
| 6 | One-sided upsets, and incumbents | 2026 alone | Fragile | Yes | CM-4 |
| 7 | Same-state error in the House | History and 2026 | Holds | Yes | CM-2 |
| 8 | Race-level spread by group | 2026 alone, some history | Holds for the Senate and unpolled districts, fragile for polled ones | Yes | CM-6 |
| 9 | District polls helped | 2026 alone | Holds against the prior, fragile against the plain poll average | Yes | CM-6, CM-5 |
| 10 | The fundamentals helped | History and 2026 | The correlation stays between -0.15 and 0.24 without any one cycle | No | CM-6, EC-3 |
| 11 | A second poll source | Code, 2026 alone for the scores | Holds in direction; the size is four races | No | OP-2, DA-10 |
| 12 | Scoring rules | Code | Not applicable | No | OP-4, OP-5 |
| 13 | Two scores, and joint outcomes | Code | Not applicable | No | CM-1 |
| 14 | What held up | 2026 alone | Holds; the lead over lean alone is unresolved | Yes | CM-10, CM-7 |

The list covers the House and the Senate. It has nothing on governors, since the 2026 governor forecast has not been
scored yet (GV-5). The electoral college design is checked against this list at its freeze (EC-9), after SC-6. A
reviewer's reading, which SC-6 can confirm or drop, is that lessons 1, 2, 8, 10, 11 and 13 carry to a presidential
model, and that lessons 3, 5, 6 and 7 concern districts, congressional incumbency or independents and do not.

## Failure or noise: the lessons on earlier cycles (SC-7)

Added December 21, 2026. `cross_cycle.py` scored each lesson's main finding on the ten cycles from 2006 to 2024 and
on 2026, all in the as-of harness. A *standing fault* recurs in the earlier cycles and shows in 2026. The README
gives the rules and the results, and the source is `data/postmortem/cross_cycle.json`.

| | Main finding | Label | What it rests on |
|---|---|---|---|
| 1 | The national miss | Not tested | It is the miss itself |
| 2 | The bias adjustment cost Brier | Cannot tell | Worse in 7 of 10 cycles, by little. In 2026, 41% of the gap is the national error and 96% the House's whole miss |
| 3 | The House's leftover error | **Standing fault** | SD of 2.4 points over ten cycles, 3.0 points in 2026 |
| 4 | The chambers off the assumed ratio | Cannot tell | Just short of the bar. In 2026 the gap is the House's leftover error |
| 5 | Races with an independent | Not tested | Three earlier races. The polls overstated the independent in each, by 1.1 to 11.6 points |
| 6 | More upsets than expected | Cannot tell | Two references disagree. In 2026, 71% of the excess is the national error. Earlier cycles had fewer than expected, which appears to follow from lesson 8 |
| 7 | Same-state error | **Standing fault** | Above its expected value in 10 of 10 cycles |
| 8 | Spread too wide, unpolled districts | **Standing fault** | Too wide in 10 of 10 cycles. Since 2016 mainly a fit that lags a falling spread, before that partly the choice of districts it is fitted on |
| 9 | The plain poll average's lead | Cannot tell | District polls did improve on the prior in 10 of 10 cycles |
| 10 | The fundamentals helped | Cannot tell | Better national margin in 7 of 10 cycles, by 0.5 points on average |
| 11, 12, 13 | Poll sources, scoring rules, two scores | Not tested | Facts about the code, the sources or the scores |
| 14 | What held up | Recurs for the Senate ordering | Ahead of lean in 10 of 10 cycles. The gain from fundamentals on Brier cannot be told |

No finding came out as particular to 2026. Two points are new and were not lessons before. First, House districts
have thinner tails than the forecast assumes, in all ten earlier cycles. Second, incumbents did worse than the
harness expected, which may be an incumbency premium that is slow to fall, although a wave effect cannot be ruled
out. "Cannot tell" is a weak statement: a fault of half an SD per cycle would be missed about three times in four.
The three standing faults go to SC-5 as candidates, and nothing is adopted here.

## Limits of this list

Before the lessons, it is necessary to make clear how much one cycle can show. There are three limits.

First, the cycle-level claims rest on one draw. The 189 contested races shared one national miss, four region shocks
and one polling environment, so the national miss, its sign, the gap between the chambers and the seat totals are
each a single observation.

Second, every lesson was found after the results were known, by people and agents who scanned the scorecard for
patterns. Subgroups picked that way look more unusual than they are. The figures here are descriptions, and their
p-values and standard errors do not allow for the search.

Third, a good score can hide a flaw and a poor one can come from a sound design. The Senate's Brier score beat its
expected value partly because the race-level spread was too wide, and a year in which polls miss in the unexpected
direction can occur under any reasonable error model.

The figures from `lessons_checks.py` were first seen in scratch computations on December 20, 2026, and the script's
rules were written afterwards. The README's section on that script says which thresholds were chosen after the
results.

## What went wrong, and how

### 1. The national miss was ordinary for a forecast centred on the polls and extreme for one centred on the historical bias

- **Claim:** The polls understated Democrats by 5.5 points. The versions that took the polls at face value gave that
  miss a normal amount of room. The bias-adjusted version shifted the polls 2.6 points the other way and narrowed
  its spread, and the result fell far in its tail.
- **Numbers:** With $E_v$ a version's error on the national House margin and $\sigma_v$ the national SD it used,
  $z_v = E_v / \sigma_v$ is $5.53 / 3.97 = 1.39$ for polls only, $4.90 / 2.98 = 1.65$ for polls and fundamentals and
  $7.08 / 2.26 = 3.13$ for the bias-adjusted version. The chance each gave an environment of D+14 or better was 7.2%,
  5.4% and 0.8%, and the result was D+14.5. The 14 generic-ballot misses from 1998 to 2024 have a mean of $-3.09$
  and an SD of 2.45. Against them the 2026 miss gives $t = 3.40$ on 13 degrees of freedom, with $p = 0.005$.
- **Source:** `checks` → `national_miss`; `data/postmortem/whatif_environment.json` → `chance_env_at_least`;
  `scorecard` → `margins.national`.
- **Rests on:** History and 2026. Suggested by 2026. The series has 15 points, which cannot separate a break in the
  polls' bias from a slow drift or a single odd year.
- **Points to:** CM-7, in which the shift and the spread are separate decisions, and CM-6.

### 2. The bias adjustment cost Brier in both chambers, and the piece never tested cost the most

- **Claim:** The bias-adjusted version scored worse than polls and fundamentals in both chambers. In the House the
  largest piece of the gap is the shift applied to district polls, which had not been tested. In the Senate it is the
  level of the lean term, which was applied without centring.
- **Numbers:** House Brier on contested races is 0.162 against 0.127, and Senate 0.089 against 0.073. The House gap
  splits, in the card's fixed order, into $+0.0115$ for the shift on the generic ballot, $+0.0064$ for the higher
  weight on polls, $+0.0153$ for the shift on district polls and $+0.0013$ for the narrower national spread. The
  Senate gap splits into $+0.0030$ for the environment in the prior, $+0.0041$ for the lean term's tilt and
  $+0.0083$ for its level, $w_i b \bar{L} = -0.59 w_i$ in every polled race but Montana's. The tilt lowered the mean
  squared error
  by 2.83 over the 27 contested races, but 56.2 of the 76.4 points of squared error it removed came from the three
  races with an independent (lesson 5). Over the other 24 it lowered the mean squared error by 0.84 and raised Brier
  by 0.0056. The adjusted version's worse
  Brier holds in the outlier audit in both chambers. The tilt's effect is unresolved on both scores, and the adjusted
  version's worse squared error in the Senate is borderline.
- **Source:** `scorecard` → `house.scores`, `senate.scores`; `split` → `bias_pieces`; `checks` →
  `independents.lean_tilt`.
- **Rests on:** 2026 alone, for the scores. Suggested by 2026. The pieces are cumulative, so another order would
  credit them differently. These results are SC-3's, written here as its item d asks.
- **Points to:** CM-7. One question for it that is not answered here: whether the historical lean slope of 0.082
  also leans on races with an independent.

### 3. The House missed by more than its national error explains

- **Claim:** The House has a shared error beyond the national draw. Three explanations fit it and the 2026 data do
  not separate them: a loading on the national margin that is higher in districts near even, a cycle-level miss of
  the district model that the simulation never draws, and the wave pattern already found in history.
- **Numbers:** The mean House error splits as $\bar{e}_H = g E + c$, with $g = 0.783$ the assumed loading and
  $E = 4.90$ the error on the national margin. On the contested races, $6.44 = 3.84 + 2.60$. On all races that were
  not fixed, $5.36 = 3.84 + 1.52$. The term $c$ is
  not a response to $E$: with the national margin known exactly, unpolled contested districts would still have missed
  by 2.4 points. In history, $c$ has an SD
  of 1.55 over ten cycles, leaving each year out. Had it been drawn, the shared House SD would have been
  $\sqrt{2.33^2 + 1.55^2} = 2.80$ and the 2026 miss on all districts 1.9 SDs, not 2.3. Refitted on 2006 to 2024, the
  loading is 0.94 (SE 0.09) in districts with a lean of 20 points or less and 0.61 (SE 0.05) beyond that. If that is
  the reason, the error grows with the national margin itself and not with the error on it. The House total
  of 260 seats had a 3.9% chance.
- **Source:** `checks` → `house_shared`, `chamber_scale`; `data/final/house_structure.json` → `mean_resid_by_year`,
  `loyo`; `scorecard` → `house.seats`.
- **Rests on:** History and 2026. The SD of $c$ uses no 2026 data. The cut at 20 was chosen after the results; cuts
  at 12 and 30 give the same direction. Suggested by 2026.
- **Points to:** CM-4, CM-6. The README's deferred item, adding 2026 to the House history, is the test that could
  separate the three.

### 4. The two chambers moved almost alike once the independent races are set aside

- **Claim:** The earlier reading, that one national draw could not fit both chambers because House districts moved
  more, does not hold in margin terms. Most of the gap between the chambers is three Senate races with an
  independent. What did not fit is the House's leftover error (lesson 3), which the forecast had no term for.
- **Numbers:** The mean contested Senate error is 4.59 with the three races and 6.06 without them, against 6.44 in
  the House. The remaining gap of 0.4 points changes sign on dropping two races. The Senate's miss was 0.94 of the
  contested
  House's, where the forecast assumed 1.41. That assumed ratio is 1.06, 1.41 and 1.86
  in the three versions, since adding the fundamentals and the bias adjustment narrowed the House's national spread
  and left the Senate's at 3.29. In history the two chambers' cycle-level misses correlate at 0.48 over 13 cycles,
  with a 95% interval from $-0.10$ to 0.81.
- **Source:** `checks` → `chamber_scale`, `independents.senate_mean_error`;
  `data/postmortem/whatif_environment.json` → `coupling`; `data/postmortem/history_context.json` →
  `chamber_coupling`.
- **Rests on:** 2026 alone for the 2026 reading, and history for the correlation. Suggested by 2026. The best-fit
  environments by Brier, D+15 in the House and D+13 in the Senate, were not recomputed without the three races,
  since that needs a simulation.
- **Points to:** CM-3, CM-8. The case for separate national errors rests on the historical correlation, not on 2026.

### 5. The forecast has no good rule for a race between one major-party candidate and an independent

- **Claim:** In the three Senate races with an independent against a Republican and no Democrat, the polls
  overstated the independent, and the forecast trusted them as it would polls of a Democrat. A fourth race, with a
  Democrat also on the ballot, went through the forecast's rule for three-way races and missed by little. In the
  House, the forecast has no rule for an independent who is the main challenger, and in Alaska it modelled the wrong
  contest.
- **Numbers:** With $\mu_i = w_i \cdot \text{poll}_i + (1 - w_i) \cdot \text{prior}_i$:

  | Race | Prior | Poll average (polls) | $w$ | $\mu$ | Result | Error | Prior's error |
  |---|---|---|---|---|---|---|---|
  | Idaho | $-28.4$ | $-6.2$ (1) | 0.69 | $-13.1$ | $-25.5$ | $-12.3$ | $+2.9$ |
  | South Dakota | $-22.4$ | $-13.2$ (4) | 0.87 | $-14.4$ | $-21.0$ | $-6.6$ | $+1.4$ |
  | Nebraska | $-12.4$ | $-1.8$ (4) | 0.84 | $-3.5$ | $-6.0$ | $-2.6$ | $+6.3$ |

  These are the only contested Senate races with a negative error, against a mean of $+6.06$ in the other 24. None of
  the three had a Democratic nominee, so whether the independent stood in for a party does not separate them. In
  Montana an independent finished second and the Democratic nominee third. The forecast's rule for three-way races
  took the raw poll margin of the best candidate who is not a Republican, at a weight of 1 and with no prior: six
  polls at $-12.4$ against a result of $-10.4$, an error of $+2.0$. Montana's polls understated the independent by
  2.0, where the polls in the three races above overstated theirs by 4.2 to 19.2, and where polls understated the
  Democratic side by 5.6 on average in the other races with two or more polls. The prior
  that the three-way rule sets aside missed Montana by 0.1, so in three of the four races the prior was closer than
  the
  polls. In Alaska's House race the forecast matched the Democratic nominee, who finished third, and averaged three
  August
  polls at $-65.9$. The frozen poll file held five two-candidate polls of the independent against the Republican,
  from $-14.0$ to $-2.0$. The forecast's expected margin was $-23.8$ and the scored margin $-2.7$, the sixth-largest
  error of the 417 House races that were not fixed, in a race left out of the contested set at a probability of
  0.3%. California's 6th, handled by hand as a special case, missed by 4.9. In two seats with no Republican, an
  independent finished second to a Democrat; the forecast had fixed both as Democratic.
- **Source:** `checks` → `independents`, `polled`; `src/model/forecast.py:245` and `:280` for the Senate rule, `:86`
  for the three-way rule, `:315` for the House rule.
- **Rests on:** 2026 alone for the Senate pattern, on three races and one. Code for the House rules. Suggested by
  2026, and raised by the owner. The three races also drive lesson 4, the Senate slope in lesson 8 and the tilt in
  lesson 2.
- **Points to:** CM-9, which sets candidates and special cases for 2028, and CM-6, CM-7 and OP-2. A Senate rule needs
  a test on earlier races with an independent, and whether the Senate history holds enough of them has not been
  checked.

### 6. Every upset went to Democrats, and Republican incumbents did only a little worse than open seats

- **Claim:** The House upsets were one-sided because the whole map moved one way. Republican incumbents in modestly
  Republican seats lost far more often than expected, but in margin terms they did only a little worse than open
  seats in the same band.
- **Numbers:** There were 29 upsets against 22.2 expected. Among the 417 House races with a forecast, all 214
  Democratic favourites won and 29 of the 203 Republican favourites lost. Districts given a Democratic chance of 2%
  to 10% went Democratic 9 times in 71 against
  3.4 expected. In contested seats from R+2 to R+12, Republican incumbents lost 26 of 86 against 11.5 expected, and
  open seats 10 of 32 against 7.2. In margin, those incumbents ran 1.7 points (SE 1.0) worse than the open seats.
  Across all two-party districts, Democratic incumbents ran 2.2 points (SE 0.8) worse against the forecast than open
  seats and Republican incumbents 0.7 (SE 0.9) worse for their party, which suggests the incumbency premium of 4.5
  may have been too large in 2026. North Carolina's contested seats went 8 of 11 to Democrats against 2.1 expected.
- **Source:** `data/postmortem/house_2026_breakdown.json` → `totals`, `band_R2_R12_by_seat`, `by_state`; `checks` →
  `direction`, `house_shared.by_incumbency_2026`.
- **Rests on:** 2026 alone. Suggested by 2026. Lean and incumbency are confounded, since Democratic incumbents sit in
  Democratic seats. In the outlier audit the excess of upsets and both incumbency gaps across all two-party districts
  are fragile, and the gap from R+2 to R+12 is unresolved.
- **Points to:** CM-4.

### 7. Districts in the same state share an error the forecast left out

- **Claim:** After the national, region and slope layers, House errors cluster by state. History shows a shock of
  about the same size, and it persists from one cycle to the next.
- **Numbers:** From 2006 to 2024 the state-cycle shock has an SD of 3.3 points over 475 state-cycles, against a
  region shock of 0.48 in the forecast. A state's shock correlates 0.37 with its next cycle's, and carrying 0.4 of it
  forward cuts the state-shock error by 18% out of sample. In 2026 the between-state sum of squares was beyond all
  20,000 shuffles ($p < 0.0001$), and six states stand out among the contested races: Florida and New York toward
  Republicans, New Jersey, Texas, Indiana and North Carolina toward Democrats. About 1.3 would do so by chance.
  Adding a 3.3 shock leaves Brier unchanged and widens the 80% seat range by one seat.
- **Source:** `data/postmortem/state_error.json` → `estimate`, `test_persist`, `sim_2026`; `split` → `clustering`.
- **Rests on:** History and 2026. Suggested by 2026, since `state_error.py` was written on November 8, 2026, beside
  the
  North Carolina finding. The size and the persistence use no 2026 data. The clustering holds without the nine largest
  residuals and without any one state. In the run on all 417 races,
  Louisiana's place among the 13 outliers is at least partly an artifact of how its races are scored (lesson 12).
- **Points to:** CM-2. The wrong-lean explanation waits on DA-7 and the demographic one on DA-4.

### 8. The race-level spread was too wide in the Senate and in unpolled districts

- **Claim:** Senate races and unpolled House districts were given too much spread. Polled House districts look too
  narrow
  only because of three districts, California's 22nd and Texas's 15th and 28th, which the forecast missed by 25 to 29
  points.
- **Numbers:** Residual RMS against the assumed race SD, with the chamber's mean error removed:

  | Group | Races | Residual RMS | Assumed SD | Inside 50% | Inside 80% |
  |---|---|---|---|---|---|
  | Senate, no independent | 24 | 3.5 | 7.5 | 67% | 100% |
  | Senate, independent | 3 | 12.4 | 8.3 | 0% | 33% |
  | House, unpolled | 107 | 5.1 | 7.4 | 55% | 90% |
  | House, polled | 55 | 6.2 | 5.7 | 38% | 82% |

  In the polled districts 82% inside the 80% interval is about right, and without the three the residual RMS is 4.1
  against 5.7. The three hold 25% of the House's squared error about its mean, and all of its excess kurtosis: 4.4
  with
  them and 0.0 without. The Senate's race-specific Brier was 0.038 against 0.077 expected had the spread been right.
  The Senate race SD the
  forecast used, 7.37, is the pooled midterm value; the last three midterms alone give 4.68, 5.94 and 6.55. The
  Senate slope of error on lean, 0.155 (SE 0.067), falls to 0.012 (SE 0.051) without the three independent races.
  The region and slope layers have negative Brier shares in both chambers.
- **Source:** `checks` → `spread`, `independents.senate_slope_on_lean`; `scorecard` → `margins.layers.coverage`,
  `margins.brier_attribution`, `margins.by_polls`; `data/final/calibration.json` → `Sen-G`.
- **Rests on:** 2026 alone, with history behind the narrower Senate spread and, in the README, behind the falling
  district SD. Suggested by 2026. A negative Brier share in one cycle does not show that the region and slope layers
  are unneeded, since they shape joint outcomes and not single races.
- **Points to:** CM-6, whose card already asks whether pooling thinly polled and well-polled races fattens the tails,
  and DA-4. The three misses are real counts, and Texas's 9th missed the same way with no polls, so they may share a
  cause the model lacks.

### 9. District polls improved on the prior

- **Claim:** In polled districts the forecast, which blends the polls with the prior, beat the prior alone. The plain
  poll average did better still, but that lead comes from the same three districts as in lesson 8. So does the larger
  miss in polled districts.
- **Numbers:** In the 55 polled contested districts the RMSE is 10.88 for the prior, 9.18 for the forecast and 8.09
  for the plain poll average, and the three called 35, 38 and 38 winners. In the 27 with two or more polls the RMSEs
  are 11.63, 9.38 and 7.39 and the winners called 17, 18 and 22. Without the three districts the RMSEs over 52 are
  8.20, 6.92 and 6.68 and the winners called 33, 36 and 35. The
  prior's errors have an SD of 7.8 in polled districts against 5.1 in unpolled ones, but 5.3 without the three, and on
  the median absolute deviation the two are 5.4 and 5.3 with nothing left out. The poll average's error and the
  prior's correlate at 0.57, where the
  forecast's blend assumes they are independent. The weight on district polls averaged 0.41 with one poll and 0.43
  with two or more. In the 24 Senate
  races with two or more polls, the forecast and the plain poll average are level at 6.31 and 6.38.
- **Source:** `checks` → `polled`; `scorecard` → `margins.by_polls`.
- **Rests on:** 2026 alone, on 55 and 27 districts. Suggested by 2026. No weight on polls was fitted to these
  results, and a difference of four winners in 27 is small.
- **Points to:** CM-6, CM-5, and the benchmark of a plain poll average that the forecast should beat.

### 10. The fundamentals helped and should be kept

- **Claim:** The fundamentals were the closest single input in 2026, and in history their error shows no sign of
  following the polls' error, which is what a blend needs. Only one input was outside the range the model was fitted
  on.
- **Numbers:** The fundamentals put the national margin at D+10.4 and the polls at D+9.0, against D+14.5: misses of
  4.09 and 5.53. Over the 13 cycles from 1998 to 2022 the fundamentals' leave-one-out error and the generic-ballot
  miss correlate at 0.05, with a 95% interval from $-0.52$ to 0.58, and the blend's RMSE is 3.06 against 3.97 for
  the polls and the 2.98 the forecast assumed.
  Approval, at 35.6 once the aggregators' 36.8 is put on Gallup's scale, was inside the fitted range of 29.6 to
  67.2. Gas prices, at +29.3%, were outside a maximum of
  +25.5%, and the specification with gas prices was closer, at D+10.8, than the one without, at D+8.6.
- **Source:** `checks` → `fundamentals`; `data/final/national_inputs.json`; `data/final/fundamentals.json` →
  `all_1962_2022.range_check`, `top`.
- **Rests on:** History and 2026. The correlation uses no 2026 data. In 2026 both inputs missed in the same
  direction, which one cycle allows at a correlation near zero.
- **Points to:** CM-6, whose test of a wider spread when inputs leave their range now has one input to work with and
  not two, and EC-3.

### 11. The first poll source had gaps, and a few of them mattered

- **Claim:** VoteHub lacked many polls that Wikipedia listed, and the forecast used six fabricated ones. The measured
  gain from filling the gaps comes almost wholly from four Senate races, three of them with one poll or none, so the
  lesson is about
  coverage and hygiene, not about a score.
- **Numbers:** Of 520 Senate polls on Wikipedia, 229 were not in the forecast's data: 132 probable gaps, 82 that
  VoteHub appears to exclude by choice and 15 possibly late. In the House the figures are 122 of 205, with 59
  probable gaps. Adding the probable gaps takes the Senate RMSE from 7.26 to 6.51, and Idaho, Louisiana, Rhode Island
  and Kentucky account for 99.4% of the fall in squared error. Louisiana and Kentucky had no polls in VoteHub, Idaho
  had one and Rhode Island five. That share is of the net
  change: some races got worse, and the four are 83% of the gross fall. In the House the RMSE moves from 8.47 to
  8.45. Removing the fabricated polls raises the Senate RMSE
  to 7.34, since they happened to pull Mississippi toward its result.
- **Source:** `scorecard` → `poll_audit`, `margins.poll_audit_scores`; `checks` → `poll_audit`.
- **Rests on:** Code, for the gaps and the fabricated polls. 2026 alone for the scores.
- **Points to:** OP-2, DA-10.

### 12. The scoring rules give artifacts where a race is not one Democrat against one Republican

- **Claim:** The scorer's margin rule distorts four Louisiana House races and frames Alaska's against a candidate the
  forecast did not model. None is in the contested set, so the headline scores are untouched, but one post-mortem
  result is affected.
- **Numbers:** Louisiana's 3rd and 4th are scored at $-44.9$ and $-43.6$, on the top Democrat against the top
  Republican in fields with several of each. On party totals both are $-25.5$, against forecasts of $-28.9$ and
  $-27.1$. The 5th and 6th are scored on the December runoff where Wikipedia holds the first round, a difference of
  17.9 and 13.2 points. Louisiana is among the 13 outlier states in the clustering run on all 417 races. Where a race
  has both an official and a Wikipedia margin, 111 of 115 agree within 0.5 points. A scripted official source was
  found for 8 of the 17 Senate states tried, and 49 of the 435 House counts are flagged as certified.
- **Source:** `checks` → `scoring`; `data/scorecard/margins_house.csv`; `data/scorecard/official_house.csv`.
- **Rests on:** Code.
- **Points to:** OP-4, OP-5.

### 13. Brier and squared margin error tell different stories, and neither sees how races move together

- **Claim:** A shared miss adds to every race's squared error but moves Brier only where it flips a winner. A change
  to the model should answer to both scores, and a change to how races move together needs a third, on seat totals or
  joint outcomes.
- **Numbers:** In the House the national miss accounts for 64% of the mean squared margin error and 24% of Brier, and
  the race-specific part for 41% and 83%. In the Senate the national miss takes 50% and 57%. The Senate's 56 seats
  had a 9.7% chance, just outside the 80% range of 49 to 55, and the House's 260 a 3.9% chance, against a range of
  224 to 252.
- **Source:** `split` → `chamber_split`; `scorecard` → `senate.seats`, `house.seats`.
- **Rests on:** Code, in that it follows from the two scores. The shares are 2026's. This result is SC-3's.
- **Points to:** CM-1, and through it CM-2, CM-3 and CM-6.

## What held up

### 14. Given the environment, the forecast's structure was sound

- **Claim:** The seat miss was mostly the environment, although lessons 3, 7 and 8 name parts that did not fit.
  Several parts of the design did what they were built to do and
  should not be rebuilt without a reason.
- **Numbers:**
  - **Control:** both chambers were called, at 78% for the Senate and 97% for the House.
  - **Seats given the environment:** with the environment fixed at D+15, the forecast gives 258 House seats, in an
    80% range of 249 to 268, against 260. It gives 55.8 Senate seats against 56. The result was D+14.5, where
    interpolating between D+14 and D+15 gives about 256 House seats.
  - **Version:** polls and fundamentals scored best of the three in both chambers, narrowly: 0.0726 against 0.0740 in
    the Senate and 0.127 against 0.132 in the House.
  - **Senate upsets:** 3 against 3.9 expected, all three to Democrats.
  - **Safe calls:** all 276 forecast races given a chance below 2% or above 98% went as called.
  - **Ordering:** on tau-b the forecast is at 0.869, level with Cook's ratings at 0.874 and well ahead of lean
    alone at 0.761. The scorecard's lead in pairs ordered correctly, 93.4% against 90.3%, comes from Cook's 52 tied
    pairs,
    which count as half. Cook had 8 pairs wrong and the forecast 23.
  - **The real-time test:** it kept a Senate-wide shift out of the published forecast. The pocket scenario that
    applies one scored 0.115 against 0.089 for the bias-adjusted version, and gave Senate control 56%.
- **Source:** `scorecard` → `senate.seats`, `house.seats`, `senate.scores`, `house.scores`, `margins.ordering`;
  `data/postmortem/whatif_environment.csv`; `checks` → `direction`.
- **Rests on:** 2026 alone. Two calls of control from one environment say little. The pocket scenario also narrows
  the Senate's shared spread, so it is a bundle and not one change.
- **Points to:** CM-10, as the list of what to leave alone, and CM-7.

## Ideas sent to the brainstorm, not lessons

Three things the reviews raised are not lessons, because each would be a fit to 2026 or a first look at data another
card has rules for. They go to SC-5 as ideas.

1. **A state's Senate polls and its House districts:** A scratch computation found that where a state's Senate polls
   ran ahead of its prior, its House districts beat their forecasts. History says the link between the two offices is
   weak, at a correlation of 0.22 in `state_error.json`, and both priors share the state's lean. It
   would have to be tested on 1998 to 2024 first.
2. **District demographics:** The largest House misses toward Democrats look concentrated in heavily Hispanic
   districts, while Florida moved the other way. The repo has no demographics for the 2026 lines, so this waits on
   DA-4.
3. **More weight on districts with several polls:** Lesson 9 could be read as a case for it. A weight that rises with
   the number of polls was tested and closed twice for state polls in the electoral college model, in November 2026,
   and no weight was fitted here.

Accuracy by pollster or by sponsor was left alone, since DA-10 asks for its method to be written before the results
are read. A review did compute district-poll misses by sponsor group before that was noticed, and DA-10 should record
it.

## Corrections, December 21, 2026

The first version of this list was merged on December 20, 2026. A second look found the errors below, and an outlier
audit followed. Each lesson above carries the corrected text.

- Lesson 2 said the lean term's level applied in every polled race. Montana did not carry it.
- Lessons 3 and 4 divided each chamber's whole miss by the national error, 1.31 for the House and 1.24 for the
  Senate, and read the result as a response to that error. Part of the House's miss does not depend on it.
- Lesson 5 gave 5.4 for the polls' miss in the other Senate races, which included Montana, and did not say that
  Montana's prior was closer than its polls.
- Lesson 7 was marked as not suggested by 2026.
- Lesson 8 said the spread was too narrow in polled districts, and lesson 9 said those districts missed by
  more
  only because the prior is weakest there. Both rested on three districts.
- Lesson 10 called the two errors unrelated, which 13 cycles cannot show.
- Lesson 11 called Rhode Island thinly polled.
- Lesson 14 gave the seats at D+15 only.
