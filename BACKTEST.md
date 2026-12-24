# Backtest

This is the out-of-sample test that every change to the House, Senate and governor models has to pass (work plan card
CM-1). Each past cycle is forecast with every parameter fitted on earlier cycles only, then scored against the result.

```powershell
python src/model/backtest_asof.py                  # the baseline: data/processed/backtest_asof*.{json,csv}
python src/model/backtest_asof.py --tag NAME       # a candidate change: backtest_asof_NAME*.{json,csv}
python src/model/backtest_asof.py --compare NAME   # the candidate against the baseline, cycle by cycle
```

The script fetches nothing and touches no file that the forecast or `check_frozen.py` uses. It reads files already in
the repo, plus one that is not: Gary Jacobson's House elections file, which supplies the House districts for 1998 to 2004 and
is used with his permission but is not ours to redistribute (DATA.md, "Linked sources"). Without that file, the
script still runs, says so, and scores the House from 2012 only; its House numbers then differ from the ones below.

## What can be scored, and from when

Two dates matter for each part of the model: the first cycle with data, and the first cycle that can be scored.
A cycle is scored only when the part has three earlier cycles to fit on (`MIN_PRIOR`).

| Part | Data from | Scored | What sets the start |
|---|---|---|---|
| Generic ballot, Senate polls, district polls | 1998 | 2004 to 2024 | 538's poll archive with results starts in 1998 |
| Fundamentals | 1946 (fitted from 1962) | 2004 to 2024 | not binding |
| Senate prior (state lean, incumbency) | 1998 | 2004 to 2024 | the polls; state lean now runs back to 1828 |
| House districts | 1998 | 2004 to 2024 | the polls; district lean now runs back to the 1950s |
| Governors (even years) | 1998 | 2004 to 2024 | the polls |

So both chambers, governors and the national environment are scored on the same 11 cycles.

The House districts come from two sources, joined at 2006:

- *2006 to 2024*: `house_history.csv`, with Cook PVI as the lean, as in the published model.
- *1998 to 2004*: Gary Jacobson's House elections file, which covers 1946 to 2024 and gives the House vote, incumbency
  and district presidential vote, with labelled districts. It arrived on November 20, 2026, after the first version
  of this test, which scored the House from 2012 only.

Three points about how his file is used:

- *The lean is one known before the election.* His presidential vote is the previous election's in a midterm row,
  recalculated for new lines after a redistricting, but that year's own vote in a presidential-year row. So for 2000
  and 2004 the lean is taken from the row two years earlier, and only for districts not redrawn in between. That drops
  the redrawn Texas districts in 2004, leaving 404 of 435 seats in that year's test.
- *It is one election's vote, where Cook PVI averages two.* On 2006 to 2024, where both exist, the two leans correlate
  at 0.994. Putting his lean on every cycle moved pooled log loss by 0.007 in the better direction, nearly all of it in
  2018, and improved 5 of 11 cycles. That is short of the adoption rule below, so the join costs little and the years
  from 2006 on stay on Cook PVI.
- *It agrees with our own history.* On 2006 to 2024, his margins match `house_history.csv` to a median of 0.04
  points; 3 of 3,331 races differ by more than 5 points. Incumbency matches in 97% of districts.
- *Seats with one major party on the ballot are fixed only where his codes say so* (unopposed, or two candidates of
  one party). A race with no vote share and no such code, mostly Louisiana runoffs, is left out of the test.

The file's history before 1998 is not used here, because the polls set the start. Fitting the district model on
earlier decades is DA-2 and CM-4's question, and needs coefficients that are allowed to drift.

The scores, the parameters by cycle and every Senate forecast are committed. District forecasts for 2004 are scored in
the totals but written beside Jacobson's file, outside the repo, because his lean could be worked back out of them.
District forecasts for 2006 on are in the repo as before, although a run with `--house-lean jacobson` keeps all its
district forecasts out of the repo, for the same reason.

The 2024 cycle is in the test. 538's `raw_polls.csv` stops in 2022, so the 2024 late polls are rebuilt from the
archived 538 poll files. On 2018 to 2022, where both exist, the rebuilt race averages differ from `raw_polls` by a mean
absolute difference of 0.7 points for Senate races, 0.3 for House districts and 0.2 for the generic ballot.

The 2026 cycle is in no fit (`HELD_OUT`), and this script does not score it. `backtest_2026.py` does ("2026 in the
harness" below), since the 2026 polls come from VoteHub and the results from the scorecard.

There are two checks on the test itself. First, scrambling every result at or after the target cycle leaves that
cycle's forecasts unchanged to the last digit in 2004, 2006, 2008, 2012, 2018 and 2024, so no fit sees its own or a
later result. The scramble includes Jacobson's presidential vote in presidential-year rows, which is a result of that
year. Second, the district lean on each Wikipedia page is the Cook PVI published before that election. It repeats the
previous cycle's value where Cook had not yet updated, as in 2008, 2016, 2020 and 2024, and changes where it had.

## What is tested

The test keeps the published model's structure, with each estimated number re-estimated as of each cycle:

- **National environment:** The generic-ballot average. In the fundamentals versions, it is blended by precision with
  fundamentals chosen and fitted by the same search as `fundamentals.py` on elections before the target year.
- **Senate:** Prior = state lean at the previous presidential election + environment + incumbency (2 points, as
  published), blended with the poll average by precision. Poll-average error by number of polls, the prior's error,
  the shared Senate miss and the tail weight are all fitted on earlier cycles.
- **House:** Prior = constant + slope x lean + slope x environment + incumbency, blended with district polls. Lean
  is twice the Cook PVI from 2006, and the same quantity from one presidential election before that. The
  hand-picked windows in `house_structure.py` become a rule: national slope from every earlier cycle; constant, lean
  slope and incumbency from the latest four; district error from the latest five. Seats with one major party on the
  ballot are fixed.
- **Governors:** The first governor model (`governor_model.py`), re-estimated as of each cycle. Prior = constant +
  slope x lean + slope x environment + incumbency, blended with the poll average, where lean is the state's
  presidential lean averaged over two elections. A polled race carries the statewide polls' shared miss in proportion
  to its weight on polls, and the environment's error in proportion to the rest. Run on that model's own sample, the
  harness's estimator returns its ten published parameters exactly (`parity_governor` in `backtest_asof.json`). The
  lean measure was chosen there with every cycle in view; it is fixed here, not re-chosen each cycle.
- **Simulation:** The same as `forecast.simulate`, with one national draw shared by both chambers, a region shock, a
  random slope on lean and a race draw, with 20,000 draws per cycle.
- **The three versions:** Polls only, polls and fundamentals, and bias-adjusted. The bias-adjusted version here is
  simpler than the published one: the generic-ballot shift is the decay-weighted mean of earlier misses, without the
  likely-voter discount or the averaged specifications of `bias_decay.py`. The state-lean term uses earlier cycles
  since 2010, so it is zero before 2012.

Run on everything the frozen forecast had, the harness's estimators return the frozen values (`parity` in
`backtest_asof.json`). They are identical for the national and Senate miss, the poll-average error curve, the sponsor
shifts and all five House district numbers, where the parity run uses the 2006 to 2024 districts only, as the frozen
model did. The rest differ for known reasons:

- State lean is now available for every state and for 1998 and 2000, which adds 20 races the frozen fit dropped and
  two cycles. That moves the weight on Senate polls from 0.865 to 0.833, and with it the two prior errors. It also
  moves the lean-slope error from 0.078 to 0.062 and the regional shock from 0.48 points to zero.
- The tail weight is not rounded (3.95 against 3.9).
- The weight on district polls is fitted on every earlier cycle with polls and lean, about 0.65. The frozen model
  fitted it on 2018 and 2022 only and got 0.46.

### Where the test differs from the published model

- **One poll window:** The final 21 days, with equal weights and sponsored polls shifted by a flat as-of amount.
  Before 2018, only late polls exist, so the time decay, population weights and pollster-level sponsor rule cannot be
  tested further back; `backtest.py` still tests those on 2018 and 2022.
- **Senate races are Democrat against Republican only.** Races with an independent in the top two, all-party November
  rounds and a same-day special with the same two candidates are left out, from both the forecast and the seat count.
- **Governors are even years only, two-way races, 21-day polls.** Odd years (New Jersey, Virginia, Kentucky,
  Louisiana, Mississippi) and 2025 have no House vote to stand for the environment. `governor_inputs.py` now builds
  an environment for each as of its election day and tests it on the prior alone (results below). The odd-year
  races themselves stay in `governor_model.py`'s own backtest. That backtest scores 353 races at log loss 0.244,
  against 0.212 on 239 races here. But the two are not comparable, because that backtest leaves one
  cycle out at a time, so each fit sees later cycles. It also includes odd years and uses 538's 60-day averages. Nothing
  from 2026 is in either (GV-4).
- **Appointed senators are not counted as incumbents.** The returns carry no incumbency; the flag is a name match to
  earlier winners.
- **Economic inputs:** These are today's revised figures, not what was published at the time.
- **The seat count covers modelled and fixed seats:** 418 to 432 of the 435 House seats from 2006, and 404 in 2004.
  The rest are all-party or three-way contests, rows the page parser skips (ranked-choice seats), or, in 2004, redrawn
  districts with no lean known beforehand.

### 2026 in the harness

`src/model/backtest_2026.py` puts 2026 in this script's shape (SC-7). Run without a flag, it makes the forecast and
reads no result. With `--score`, it attaches the settled margins and writes `backtest_asof_2026.json` and
`backtest_asof_2026_races.csv`. It was scored once, on December 21, 2026.

- **Fit:** Every parameter is fitted by the same code as the other cycles, so Jacobson's file is required. The House
  districts and the fundamentals run to 2024. Everything fitted to polls runs to 2022, because the harness holds no
  results for its 2024 polls.
- **Polls:** The frozen VoteHub snapshot and supplement, with polls ending in the final 21 days. Fabricated polls
  stay in, as they did in the published forecast. A poll counts as sponsored where VoteHub flags it for a party,
  since earlier cycles use 538's party flag. The governor freeze (GV-4) asked for a listed sponsor as well, which
  would miss polls by a party committee itself, such as the DCCC's. The
  owner agreed this change on December 21, 2026. The generic ballot is the published D+9.0, an
  average of aggregators where earlier cycles take a plain mean of late polls, because the snapshot holds only one
  late poll. The 21 days run to a poll's end date, as in 2024. Through 2022 they run to the middle of its field
  dates, which is about two days earlier.
- **Senate:** The 31 races between a Democrat and a Republican. Idaho, Nebraska and South Dakota had no Democrat, and
  Montana was a three-way race. Elected senators count as incumbents and appointed ones (Florida, Ohio and South
  Carolina) do not. The harness's surname match would have missed Georgia's, who won in a runoff, and would have
  taken South Carolina's appointee for the 2020 winner of the same surname.
- **House:** The 409 districts with one Democrat and one Republican, and 18 fixed seats. Alaska, California's 6th and
  Louisiana's six districts are out.
- **Dropped at scoring:** By the rules used for earlier cycles, this step drops a Senate race with a second candidate
  of either party at 5% or more, a district where other candidates took 15% or more, and a district decided in
  ranked-choice rounds. It dropped one race, Maine's 2nd.

The table below compares it with the published forecast, for the polls and fundamentals version, on the races that were scored.

| | Harness | Published |
|---|---|---|
| National environment | D+9.57 | D+9.62 |
| National SD, House | 2.92 | 2.98 |
| National SD, Senate | 3.16 | 3.29 |
| Senate races with a poll, of 31 | 19 | 23 |
| Mean Senate race SD | 7.74 | 7.55 |
| Districts with a poll, of 408 | 38 | 68 |
| Mean district SD | 7.20 | 7.15 |

The expected margins differ by 1.5 points (RMS) in the Senate and 1.0 in the House. The largest gaps are Colorado, at
6.0 points, and Utah's 1st, at 8.2, where the published forecast used polls older than 21 days.

On competitive races, the 2026 baseline scores are a Brier of 0.163 and a log loss of 0.513 on 131 districts, and
0.108 and 0.347 on 16 Senate races. These are what a change that passes the adoption rule is compared with in step 5.

### Found on the way

No number is changed for any of these, because they are in frozen code or belong to other cards.

1. **`raw_polls.csv` is not a 21-day file.** It runs to 60 days before the election, and about half its polls are
   older than 21 days. The frozen model's calibrations (`calibrate.py`, `prior_weight.py`, `bias_analysis.py`) read
   every row, so "final three weeks" in their docstrings, in FORECAST.md and on the site described a 60-day window.
   The wording was corrected on November 20, 2026, with a correction note in FORECAST.md, while the
   frozen `data/final/FORECAST.md` and `report.py` keep the original. No number changed. The harness filters to 21 days for
   fits and targets alike.
2. **Some results in `raw_polls.csv` are wrong or leave out fusion lines:** New Jersey 2006 is off by 7 points, New
   York 2010 by 7.5. The harness scores against the MIT Election Lab returns, summing a candidate's lines.
3. **Minnesota is missing from the House district fit.** `house_history.csv` counts candidates labelled
   "Democratic", and Minnesota's are DFL, so its eight seats are never `contested`. The harness forecasts and scores
   them but leaves the fit sample as the frozen model had it.
4. **The MIT Senate file has gaps:** Connecticut 2022 is absent, party is blank for six candidates (Wyoming 2020,
   Mississippi and Nevada 2024), and Georgia 2008 labels November "pre" and the runoff "gen". Each is handled in
   `senate_universe()`.

## Baseline

Scores of the current model, run 2026-11-20 with the House from 2004. "Competitive" means a forecast margin within 15
points; that is where the seat counts are decided, and the scores to watch.

| Version | Chamber | Races | Brier | Log loss | Competitive | Brier | Log loss | Margin RMSE | Mean error | In 80% range | In 50% range | Seat count in 80% range | Seat spread | Seat RMSE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Polls only | Senate | 352 | 0.043 | 0.143 | 156 | 0.090 | 0.294 | 8.8 | -0.3 | 79% | 53% | 9 of 11 | 0.27 | 1.9 |
| Polls only | House | 4172 | 0.034 | 0.124 | 897 | 0.134 | 0.422 | 9.5 | -1.8 | 82% | 47% | 9 of 11 | 0.30 | 11.8 |
| Polls and fundamentals | Senate | 352 | 0.043 | 0.145 | 158 | 0.086 | 0.282 | 8.3 | -0.4 | 82% | 54% | 10 of 11 | 0.26 | 1.9 |
| Polls and fundamentals | House | 4172 | 0.034 | 0.123 | 874 | 0.138 | 0.431 | 9.3 | -1.1 | 80% | 45% | 7 of 11 | 0.30 | 12.4 |
| Bias-adjusted | Senate | 352 | 0.043 | 0.144 | 154 | 0.087 | 0.285 | 8.3 | +0.0 | 82% | 56% | 10 of 11 | 0.25 | 1.9 |
| Bias-adjusted | House | 4172 | 0.035 | 0.126 | 860 | 0.141 | 0.446 | 9.6 | +0.9 | 76% | 44% | 7 of 11 | 0.31 | 10.9 |
| Polls only | Governor | 239 | 0.066 | 0.213 | 130 | 0.114 | 0.353 | 7.7 | -2.1 | 82% | 48% | 11 of 11 | 0.24 | 1.4 |
| Polls and fundamentals | Governor | 239 | 0.065 | 0.212 | 133 | 0.110 | 0.342 | 8.1 | -2.1 | 81% | 51% | 11 of 11 | 0.23 | 1.3 |
| Bias-adjusted | Governor | 239 | 0.065 | 0.212 | 129 | 0.113 | 0.349 | 6.8 | -1.4 | 81% | 50% | 11 of 11 | 0.23 | 1.3 |

For governors the versions differ only in the environment fed to the prior. "Polls only" is the governor model as
written (its environment is the generic ballot). "Seat count" for governors is the number of races Democrats won.

Margins are Democratic minus Republican, two-party; a positive mean error means Democrats did better than forecast.
Rows for different versions are not like for like: each version has its own competitive set (156 Senate races polls
only, 158 with fundamentals). Version against version on the same races is in the chance section below.
"Seat spread" is how far, on average, the result sat from the middle of the simulated seat distribution: 0.25 when
the ranges are right, toward 0.5 when results keep landing in the tails. It moves smoothly, where a count of cycles
inside a range can flip on one seat.
National environment error (RMSE, 11 cycles): polls only 3.7, polls and fundamentals 2.7, bias-adjusted 2.5.

Polls and fundamentals, by cycle (competitive races; seat forecast with its 80% range, then the result):

| Cycle | Environment: polls, fundamentals, blend, result | Senate log loss | Senate seats | House log loss | House seats |
|---|---|---|---|---|---|
| 2004 | +2.3, -6.8, -1.8, -2.7 | 0.288 | 15 (13 to 18), 15 | 0.417 | 195 (188 to 202), 193 |
| 2006 | +15.8, +7.1, +11.6, +8.3 | 0.272 | 20 (17 to 22), 22 | 0.470 | 213 (200 to 226), 207 |
| 2008 | +10.3, +13.0, +11.9, +11.0 | 0.132 | 18 (16 to 20), 19 | 0.504 | 252 (241 to 263), 244 |
| 2010 | -7.5, +1.6, -2.4, -7.0 | 0.357 | 12 (9 to 14), 13 | 0.469 | 221 (210 to 232), 191 |
| 2012 | +0.3, -5.4, -2.4, +1.1 | 0.330 | 19 (16 to 22), 23 | 0.648 | 181 (171 to 191), 195 |
| 2014 | -2.9, -8.6, -5.3, -5.9 | 0.211 | 13 (11 to 15), 12 | 0.475 | 186 (178 to 194), 182 |
| 2016 | +3.1, -2.2, +0.9, -1.0 | 0.397 | 13 (10 to 15), 11 | 0.357 | 196 (188 to 204), 194 |
| 2018 | +8.0, +9.2, +8.5, +8.8 | 0.240 | 21 (18 to 24), 21 | 0.468 | 209 (198 to 219), 222 |
| 2020 | +8.4, +7.1, +7.9, +3.2 | 0.355 | 16 (13 to 19), 13 | 0.327 | 237 (229 to 246), 221 |
| 2022 | -0.3, -7.7, -3.6, -2.8 | 0.281 | 13 (10 to 16), 15 | 0.407 | 207 (197 to 216), 211 |
| 2024 | -0.1, -1.4, -0.7, -2.7 | 0.234 | 17 (15 to 20), 17 | 0.221 | 211 (203 to 219), 213 |

Seat counts are of the seats in the test, not of all 435 (see above). 2004 has only 36 competitive districts.

What the baseline shows:

- **The House seat range may be too narrow; the evidence is mixed.** With fundamentals the result fell outside the 80%
  range in 4 of 11 cycles (2010, 2012, 2018, 2020) where about 2 are expected; polls only, it was outside in 2 of 11
  (2010, 2020). The seat spread is 0.30 in both. Single districts are covered as often as stated (80%), so any
  shortfall is in what districts share, which is what CM-2 and CM-3 test. Eleven cycles cannot settle it.
- **2010 is the largest seat miss**: 221 Democratic seats forecast, 191 won. The fundamentals are a small part of it:
  polls only, with the environment almost exactly right (-7.5 against -7.0), the forecast was still 216.
- **Fundamentals help the environment** (error 3.7 to 2.7) but not clearly the races. On the same races they move
  log loss by +0.004 for the Senate, +0.002 for the House and -0.005 for governors, each within about one standard
  deviation of cycle luck (see "How much a score moves by chance").
- **The simplified bias adjustment is mixed for the House.** District log loss is worse (0.446 against 0.431) and
  fewer districts fall inside their ranges (76%); the seat count is closer (seat RMSE 10.9 against 12.4). It is not
  the published adjustment, so it is a pointer for CM-7, not a verdict.
- **2012 is the worst House cycle** (log loss 0.648), the first on new lines. More history did not rescue it: fitted
  on seven cycles it scores much as it did on three (0.700).
- **Incumbency has shrunk steadily.** The fitted advantage is 23 points as of 2004 and 6 as of 2024
  (`backtest_asof_params.csv`). The four-cycle window follows it with a lag, which is CM-4's subject.
- **Governors: few competitive races, and Democrats run behind the forecast.** There are 133 competitive races in 11
  cycles, and only 3 to 9 in a presidential year. Democrats did 2.1 points worse than forecast on average. The count
  of Democratic wins fell inside its 80% range in all 11 cycles, which is more often than 80% implies but is no
  evidence of ranges that are too wide on 11 cycles. The 27 unpolled races are forecast badly (margin RMSE 20).
- **Senate races without polls are the Senate's weak point.** Their prior misses popular incumbents by 30 to 50
  points in 2004 and 2006 (margin RMSE 19 and 15 in those cycles, 3 to 6 since 2008).

Against the first version of this baseline (House from 2012, seven cycles): every Senate forecast is identical, and
House log loss in 2014 to 2024 moved by 0.02 or less, because those cycles now have 1998 to 2004 in the national
slope and the district-poll weight.

Forecasts are in `backtest_asof_races.csv` (governors included; all but the 2004 districts, as above), the as-of parameters by cycle in
`backtest_asof_params.csv`, and coverage, parity, all scores and the checksum of Jacobson's file in
`backtest_asof.json`.

## How much a score moves by chance

Two kinds of chance sit under every comparison, and they are very different in size.

- **Simulation noise** is small. Rerunning the baseline with other random draws moves pooled log loss on competitive
  races by at most 0.0015 (House, Senate) and 0.0006 (governors).
- **Which cycles history dealt** is the large one. `--compare` now estimates it by redrawing the 11 cycles with
  replacement and recomputing the pooled gap. Between versions of the baseline itself:

| Comparison | Office | Pooled log-loss gap | SD over redrawn cycles | Cycles better |
|---|---|---|---|---|
| Polls only to polls and fundamentals | Senate | +0.004 | 0.004 | 7 of 11 |
| | House | +0.002 | 0.006 | 8 of 11 |
| | Governor | -0.005 | 0.005 | 7 of 11 |
| Polls and fundamentals to bias-adjusted | Senate | -0.004 | 0.006 | 4 of 11 |
| | House | +0.016 | 0.021 | 4 of 11 |
| | Governor | -0.002 | 0.002 | 5 of 11 |

(A negative gap is an improvement.) Three things follow:

- A gap of 0.005 is about one standard deviation of cycle luck for most of these pairs. It is clear of simulation
  noise and not clear of history. The standard deviation depends on the change (0.002 to 0.021 here), which is why
  `--compare` prints it for each candidate and no single threshold stands in for it.
- The count of cycles can disagree with the pooled gap: fundamentals "improve" 8 of 11 House cycles and make the
  pooled score slightly worse, because the three bad cycles are worse by more.
- The redraw test cannot stand without a size threshold either: a rerun that changes only the random draws came out
  "better in 96% of redraws" for governors, at a gap of 0.0005.

## Adoption rule

*Confirmed 2026-11-20, with the three-cycle burn-in, after the chance table above. A first version asked only for a
gain of 0.005, which is clear of simulation noise but not of cycle luck; rule 1 now asks for both. No candidate change
had been scored when it was set.*

Before running a change:

1. Write down the change, the office it is aimed at (House, Senate or governor), and what it should improve.
2. Run it with `--tag`, then `--compare`. The comparison scores both versions on the same races: the baseline's
   competitive set.

A change is adopted if, in the office it is aimed at, on the polls-and-fundamentals version:

1. **Log loss on competitive races, pooled over all scored cycles, falls by more than 0.005 and by more than its own
   standard deviation over redrawn cycles.** `--compare` prints the gap and that standard deviation for each
   candidate. The floor of 0.005 keeps out effects that are consistent but too small to matter; the standard
   deviation scales the bar to how much this particular change depends on which cycles are in the test. The gap must
   also exceed 0.005 with the first scored cycle left out: 2004 has the thinnest fit, and a change should not pass
   or fail on it alone.
2. **For the House and Senate, it falls in at least two thirds of the cycles** (8 of 11), so one cycle cannot carry
   it. This does not apply to governors: a presidential year has 3 to 9 competitive governor races, and a cycle that
   small is close to a coin flip.
3. **Calibration does not get worse**: the share of competitive races inside the 80% range stays between 75% and 85%
   or moves toward 80%, and the seat spread does not move away from 0.25 by more than 0.02.
4. **No other office gets worse** by more than 0.005 in log loss.

One standard deviation is a modest bar: a change with no real effect clears it about one time in six, before the
other conditions. Two would be the usual standard, and with 11 cycles almost nothing would reach it. That is the
trade made here, and the 2026 step below is the check on it.

The fixed thresholds sit above what chance in the simulation does. Over reruns of the baseline with other random
draws, pooled log loss moved by at most 0.0015, the 80% share by 0.007 and the seat spread by 0.003. The count of
cycles moved much more (a rerun that changes nothing "improves" 4 or 5 of 11), which is why rule 2 never stands
without rule 1.

A change that only alters uncertainty (ranges, correlations) is judged on 1, 3 and the seat spread, since it cannot
move margins. Margin RMSE and Brier are reported for every change and decide nothing by themselves.

Then 2026, once:

5. The adopted change is scored on 2026 with the same scores. The result is recorded whichever way it goes. Nothing
   is retuned after seeing it. A change that passes history and does worse in 2026 is a decision for the plan, not
   an automatic rejection: one cycle is one cycle.

A change to the harness itself (a new score, a wider poll window, new cycles from DA-2) is not a model change: it is
made first, the baseline is rerun and recorded, and candidates are compared with the new baseline.

### Changes from the 2026 brainstorm (SC-5), and errors that races share

*Approved by the owner on December 23, 2026, after a review by a Neon agent and before any of these changes was scored. The simulated figures are from simulated elections built on the
committed forecasts of 2006 to 2024. No real result was used to set this rule.*

**The bar.** The brainstorm read the elections of 2006 to 2026 closely, and most of its ideas were noticed there. For these ideas, rule 1 asks for a gain above 1.5 standard deviations over
redrawn cycles in place of 1. An idea that passed a test fixed beforehand on elections before 2006 (`src/postmortem/HOUSE_HISTORY_TESTS.md`) keeps the bar of 1. Rules 2 to 4 stand.

**Errors that races share.** A shared error changes how races move together, and log loss on single races barely sees it. In simulated elections with a real House-wide error of 2.4 points, log
loss falls by about 0.0007 on average, against the 0.005 that rule 1 asks. For these changes, rule 1 uses the continuous ranked probability score of a seat total:

```math
\text{CRPS}_y = E\,|S - s_y| - \tfrac{1}{2}\, E\,|S - S'|
```

Here $s_y$ is the number of seats won in cycle $y$, and $S$ and $S'$ are two independent draws from the simulated totals. The score is in seats, is never negative, and is lower for a better
forecast. A miss in either direction counts the same. With a range 23 seats wide centred on 216, a result of 241 scores 20.0 and one of 218 scores 2.3. With a range 34 seats
wide, they score 17.8 and 3.2. The gain in a cycle is the current model's score less the new one's, averaged over the 11 cycles without rescaling.

- **What is scored:** A House-wide error is scored on the House total. A state layer is scored on each state's seats, over states with two or more modelled districts, and a region layer on
  each region's. State and region layers are tested with the House-wide error already in the two models compared. Without it, a region layer that does not exist passes a bar of 1 in 38% of
  simulated histories.
- **A layer already established** by a test fixed beforehand goes in unless the backtest shows harm. Eleven seat totals are too few to prove such a layer, since a real House-wide error of 2.4
  points passes a bar of 1 in only 36% of simulated histories. Harm means a mean loss above one standard deviation, log loss up by more than 0.005, or a breach of rule 3. This keeps
  a real error of 2.4 in 93% of simulated histories. It also lets in one that does not exist in 52%, so it applies only where the evidence comes from elsewhere. Two layers qualify: the plain
  House-wide error, and the state layer.
- **Any other layer** needs a mean gain above 1.5 standard deviations, with log loss up by no more than 0.005 and rules 3 and 4 met.
- **A refinement of a layer,** such as a link to the national error or a fade in safe seats, has to beat the plain version by 1.5 standard deviations. If the two cannot be told apart, the
  plain one stays.

The state layer was a judgement by the owner. Its clustering passed tests fixed beforehand (SC-3 and SC-7), but on the years that would score it. It also shows in every scored election from 1962 to 2004, and
a layer that is carved out of the race spread leaves single-race odds almost unchanged.

**Sizes are estimated, not searched.** The size of every layer is fitted as of each cycle on earlier ones. No size is chosen by its score, since the score can favour a range that is too wide.

**Added or carved out.** A House-wide error is added to each race's spread. State and region layers are carved out of it, as the region layer is now, since the spread fitted between districts
already holds them.

**Order.** Changes are taken in the order of the shortlist (`src/postmortem/SC5_SHORTLIST.md`), and each is scored on top of those already in. Changes to the district spread come after the shared
errors, under rule 1 for single races, and must not worsen the House CRPS by more than one standard deviation. At the end, the whole set is compared with the original model and must show no harm.

**Details.** The polls-and-fundamentals version is scored on 2004 to 2024, with 20,000 draws at each of five seeds and the gain averaged over seeds. Every new layer has a random stream of its own, so
that the other draws do not move. The standard deviation is over 4,000 redraws of the cycles, as in `--compare`. Upset counts, their direction and the winners called beside a plain poll average are reported and decide
nothing. 2026 is scored once, after adoption, as in step 5.

## Candidates

Each entry is written before its first run, and every candidate that was run is reported, pass or fail.

### Governor lean (GV-3), written 2026-11-20 before any run

The baseline governor prior uses the state's presidential lean, averaged over the last two elections. Presidential
lean explains little of a governor's margin (slope about 0.4), so the question is whether recent statewide results
do better. Office: governor. Expected to improve: log loss and margin error on competitive races, mostly through
the races with few or no polls, since a polled race puts about 0.85 of its weight on polls.

Definitions, each using only results from before the race:

- *Statewide lean*: the mean of the state's Senate and governor general elections in the six years before the
  cycle, each as its two-party margin minus that year's national House margin. Senate results from MEDSL (1976 on),
  governor results from `governor_history.csv` (1998 on, even years; so the earliest training cycles lean on Senate
  results alone). Past margins include whatever the incumbents of the time were worth; no adjustment.
- *Previous governor margin*: the state's last governor race, two-party margin minus that year's national House
  margin. Where there is none on file (odd-year or pre-1998), the race falls back to the baseline prior.

Three candidates, run with `--gov-lean`:

| Tag | Prior |
|---|---|
| `govlean_statewide` | statewide lean in place of presidential lean |
| `govlean_both` | presidential lean and statewide lean together |
| `govlean_prevgov` | presidential lean and the previous governor margin together |

With three candidates, the chance that at least one clears the one-standard-deviation part of rule 1 by luck is
about 40%. If more than one passes, the one with the larger pooled gain is taken.

### Governor interval width (GV-3), written 2026-11-20 before any run

The first governor backtest (leave-one-cycle-out, 60-day polls) suggested count ranges that were too wide. No
candidate is defined in advance. The as-of baseline is read first: race-level coverage of the 50% and 80% ranges,
and where the count of Democratic wins fell in its forecast distribution in the five midterm cycles. A width change
is proposed, and written here before its run, only if those point the same way.

### Governor polls: earlier polls where there are no late ones (GV-3), written 2026-11-20 before its run

Found while building the 2026 poll table: under the 21-day rule 34 of 318 governor races (1998 to 2024) have no
polls, and 17 of those have polls ending 22 to 60 days out. The baseline forecasts such a race from the prior alone.
In 2026, 8 of the 36 races have no poll in the final 21 days.

Candidate `govpolls_fallback60` (`--gov-poll-fallback all`): a governor race with no polls ending in the final 21 days
uses its polls ending 22 to 60 days out, averaged and weighted exactly as late polls are. Late polls, where there
are any, are used alone as now. Office: governor. Expected to improve: margin error and log loss in the races
concerned; the rest should not move. Older polls are treated as being as accurate as late ones, which flatters
them; if the candidate passes, that is the next thing to test, not something to tune here.

### The same, in the forecast only (GV-3), written 2026-11-20 after the run above and before its own

`govpolls_fallback60` was run and its result is in the results section. It also fed the earlier polls into the fit,
which lowered the weight on polls for every race (0.86 to 0.83 by 2024) and moved races it was not aimed at: of
its pooled gain of 0.016, the 7 competitive races it changed directly gave 0.018 and the other 126 lost 0.002.

Candidate `govpolls_fallback60_fcst` (`--gov-poll-fallback forecast`): the fit is the baseline's, on late polls
only; the earlier polls enter only the forecast of a race that has no late ones. Expected: the same gain in those
races, and nothing else moves. This is a second look at one idea, chosen after seeing the first result, and counts
as such.

### Governor interval width, read first (GV-3), 2026-11-20

Read from the baseline before proposing anything, as written above:

- **Races.** On the 133 competitive races the 80% range held 81% of results and the 50% range 51%.
- **Counts.** The number of Democratic wins fell inside its 80% range in all 11 cycles, and in the five midterms
  sat at the 16th, 61st, 27th, 20th and 78th percentile of its forecast distribution. Eleven of eleven happens by
  chance about one time in twelve when the ranges are right, so this is weak evidence of ranges that are too wide.
- **Shared error.** Each cycle's mean error on the margin, set against the spread the model gives it: in the five
  midterms it was 0.6 of that spread on average (too wide, if anything), and in the six presidential years 1.8
  (too narrow), with 2020 alone at 3.6. The two halves disagree, and both rest on five or six cycles.

These do not point the same way, so no change to the overall width is proposed. The first backtest's "too wide"
reading does not survive the as-of test.

One part does stand out. For the 27 races forecast from the prior alone, the 80% range held 52% of results. Their
spread is a robust (median-based) estimate of the prior's error, about 13 points, and their actual error was 20.

Candidate `govwidth_unpolled` (`--gov-unpolled-sd rms`): a race forecast from the prior alone takes the prior's
root-mean-square error over the training races (about 15 points) as its spread, in place of the robust estimate.
Office: governor. It changes uncertainty only, so it is judged on log loss, coverage and the count spread. Expected:
better coverage in those races and a small log-loss gain; nothing else moves.

### Results (GV-3), 2026-11-20

Six candidates were run, all against the governor baseline on its 133 competitive races, polls-and-fundamentals
version. Every baseline forecast was matched in every run, and no Senate or House forecast moved in any of them.
A negative gap is an improvement.

| Candidate | Pooled log-loss gap | Its SD over redrawn cycles | Gap without 2004 | Cycles better | Share in 80% range (0.81) | Count spread (0.228) | Rule |
|---|---|---|---|---|---|---|---|
| `govlean_statewide` | -0.007 | 0.009 | -0.007 | 7 of 11 | 0.79 | 0.210 | fails: gain smaller than its SD |
| `govlean_both` | +0.003 | 0.002 | +0.002 | 4 of 11 | 0.81 | 0.231 | fails: worse |
| `govlean_prevgov` | +0.034 | 0.036 | +0.038 | 6 of 11 | 0.79 | 0.235 | fails: worse |
| `govpolls_fallback60` | -0.016 | 0.011 | -0.023 | 7 of 11 | 0.77 | 0.235 | passes |
| `govpolls_fallback60_fcst` | -0.018 | 0.008 | -0.019 | 6 of 11 | 0.80 | 0.229 | passes |
| `govwidth_unpolled` | +0.001 | 0.001 | +0.001 | 3 of 11 | 0.81 | 0.230 | fails: worse |

The comparison files are `data/processed/backtest_asof_<candidate>_vs_baseline.json`.

One more run was made and is not a candidate: the forecast-only earlier-polls change and the width change together
(gap -0.017, SD 0.008). It was meant as the combined design if both passed alone; the width change did not, so it
shows only that the two together score as the first does.

**Lean: presidential lean stays.** Recent statewide results do not beat it.

- In place of presidential lean, the statewide measure gets a slope of 0.05 to 0.29 against 0.21 to 0.36, and
  the prior's error over all 239 races rises from 15.5 to 15.9 points. Its log-loss gain is within what a redraw
  of cycles produces.
- Beside presidential lean it adds nothing: its slope is between -0.11 and +0.07.
- The previous governor margin makes things worse. It can only be fitted on states with an earlier race on file
  (35 races for 2004, 46 for 2006), and there its slope comes out negative (-0.29) with an environment slope above
  1.3. In 2006 it put three safe Republican seats (Hawaii, Vermont, Nebraska) at 76% to 91% Democratic. By 2016 the
  slope is near zero. More history (DA-2) would settle whether there is anything here; this test cannot.
- As run, "governor results" in both measures are the harness's own races: two-way, even years, 1998 on. None of
  the measures was adjusted for who the incumbents were.

**Earlier polls where there are no late ones: passes, in both versions.** In 17 scored races with no poll in the
final 21 days but some 22 to 60 days out, the margin error falls from 22.0 points to 10.4 (forecast-only) or 10.8
(refit). Seven of them were "competitive" in the baseline only because the prior put them near even, and in both
versions those seven carry the whole gain: Vermont 2006 and 2020, North Dakota 2008, Wyoming 2010, Maryland 2018
and Delaware 2024 improve, Nebraska 2022 gets slightly worse. The baseline had Maryland 2018 (Hogan, re-elected by
12) at 47% Democratic and Vermont 2020 (Scott, by 43) at 48%. Over all 239 races, competitive or not, log loss
falls from 0.212 to 0.200 (forecast-only) or 0.201 (refit).

- The forecast-only version is the cleaner of the two: the other 222 races are unchanged to the last digit, the gain
  is more than twice its standard deviation, and coverage stays at 80%. The version that also refits on the earlier
  polls lowers the weight on polls for every race, takes the 80% range's coverage down to 77%, and makes the other
  126 competitive races slightly worse (+0.002).
- The ranges for these 17 races are too narrow: the 80% range held 53% of results in the baseline, 53% in the
  forecast-only version and 47% in the refit. Earlier polls are given a late poll's accuracy, which they do not
  have. That is the next thing to test, and it was not tuned here.
- Every historical gain is a lopsided race the prior had near even. In 2026 the change applies to Maryland and
  Oregon, and Oregon is not of that kind: its earlier polls are about even where the prior expects a clear
  Democratic win. History says nothing about how well earlier polls do in a case like that.
- Not adopted in the harness's default yet: fixing the design is GV-4's step. The baseline tables above are
  unchanged.

**Interval width: no change.** The overall width is about right on races and not clearly wrong on counts (above).
Widening the prior-only races failed: log loss on competitive races got slightly worse (+0.001) and coverage in
those 27 races moved only from 52% to 56%. Their problem is the prior's centre in races with a popular incumbent,
not its spread, and the earlier-polls change addresses 17 of the 27 directly.

**Chance.** With six candidates, about one would be expected to clear the one-standard-deviation bar by luck.
One idea passed. Its two versions are not two confirmations: both gains come from the same seven races. What
speaks for it is the size of the gain (more than two standard deviations in the forecast-only version) and a
mechanism visible race by race. It still gets its single test on 2026 (rule 5).

### Odd-year environment as of each date (GV-3), 2026-11-20

`python src/model/governor_inputs.py offyear` writes, for each odd year 1999 to 2025, what was known on election
day: the generic-ballot average of the day before, the president's approval, the last House vote, and the
off-cycle estimator fitted on elections before that year (`data/interim/governor_offyear_env.csv`). Each odd-year
race is then forecast from the prior alone, fitted on even years before it (31 races, 2003 to 2025;
`data/processed/governor_offyear_env.json`). Margin error by environment:

| Environment | All 31 | Year after a presidential election (12) | Year before one (19) |
|---|---|---|---|
| Last House vote, carried forward | 18.7 | 15.9 | 20.3 |
| Generic ballot of the day | 18.6 | 12.9 | 21.4 |
| Estimator, midterm-like | 18.3 | 11.6 | 21.4 |
| Estimator, scaled by term year on earlier odd years | 17.7 | 10.7 | 21.0 |

The term-year estimator holds up when every fit is as of the date: in New Jersey and Virginia it has the lowest
error, and the generic ballot of the day does not beat it. For 2025 it gave D+16.5 from data through 2024 (the
generic ballot said D+2.9), and the prior's errors were 1.7 and 3.7 points. In the year before a presidential
election no environment helps; those races turn on the candidates. Twelve races is a small sample, and before
2016 the generic-ballot series is FiveThirtyEight's published historical average, not a rebuild from polls.

Adding the House recent-specials term to this estimator was tested at SP-5 (2026-11-27, SPECIALS.md section 3) and
not adopted.

### 2026 inputs (GV-3), 2026-11-20

`python src/model/governor_inputs.py 2026` reads the final forecast's poll snapshot (Nov 3, before polls closed)
and writes the 2026 races in the harness's shape, with no results: `data/interim/governor_2026_polls.csv` (383
polls naming both nominees) and `data/interim/governor_2026_inputs.csv` (36 races: incumbency, lean, the plain
21-day mean, the 22-to-60-day mean, and the published forecast's weighted average for comparison).

- 28 races have a poll in the final 21 days; 2 more (Maryland, Oregon) have only earlier ones; 6 have none in 60
  days (Arkansas, Hawaii, Idaho, New Mexico, Oklahoma, Wyoming).
- The plain late mean and the weighted average differ by 4.4 points RMS over 28 races, but most of that is Rhode
  Island; without it the gap is about 2. The model was fitted on plain 21-day means, so that is the one to feed
  it. Which average the frozen design names is for GV-4.
- The sponsor columns count VoteHub's party flag, which also marks a pollster's affiliation where no sponsor is
  listed; the backtest's sponsor shift was fitted on FiveThirtyEight's flag. The poll file carries
  `sponsor_listed` so the two can be told apart when the shift is applied.
- Rhode Island is a three-way race in the polls (an independent at 25% to 34%). The model covers two-way races, so
  it needs a decision at GV-4, before any result is read.
- Found on the way: `pollavg.statewide()` matched candidates by surname alone, and Nevada has two Fords on the
  ballot. Its weighted average read R+36; it is D+2.6 once the nominee's full name decides. Fixed there and in
  the new table. No published number used that function.

### Presidential approval in the governor prior, written 2026-11-20 before any run

The prior already carries the national environment, which moves with the president's approval and shifts every
race alike. The idea tested here is that approval also bears unevenly: more on a state whose governor is of the
president's party, and more or less depending on the state's lean. Approval is Gallup's average from July 15 to
October 31 of the election year, known before the election; a = approval minus 50, and s = +1 under a Democratic
president, -1 under a Republican.

- *Party agreement*: s x a x agree, where agree = +1 if the sitting governor is of the president's party (running
  or not) and -1 if not. A positive slope means a popular president helps his party hold its own governorships
  more than he helps it take the other side's.
- *Lean*: a x lean (the presidential lean already in the prior). A positive slope means a popular president helps
  his party more in the states that already lean to it.

Candidate `govprior_approval` (`--gov-lean approval`): both terms added to the baseline prior. Office: governor.
Expected to improve: the prior, and so mostly races with few or no polls. Approval takes one value per cycle, and
the first fits have three to five cycles, so the slopes will be unstable early; the slopes by cycle are reported
with the result. One candidate, not one per term, to keep the count of tries down.

**Result (2026-11-20): fails.** Pooled gap -0.0025 against a standard deviation of 0.0030 (-0.0047 without 2004;
better in 7 of 11 cycles; coverage and count spread unchanged). The gain is under the 0.005 floor and under its
own standard deviation. That makes seven candidates run in GV-3.

- Both slopes keep their sign in every fit, which is more than the lean candidates managed. The lean term is
  about -0.06 per point of approval per 10 points of lean: under a president at 40%, state lean counts for roughly
  0.39 a point where the baseline has 0.33. On all 14 cycles its t-ratio is -2.2 with errors clustered by cycle.
- The party-agreement term is about -0.10 to -0.23 and not distinguishable from zero (t = -1.2).
- The prior's own error does not fall (15.5 to 15.6 points); the model's margin error falls from 9.0 to 8.7, and
  in the 27 races without polls from 20.2 to 19.3.
- Worth another look when DA-2 adds cycles: a term that is steady in sign but too small to clear the bar on 11
  cycles is the kind of thing more history can settle.

### A governor's own approval: not tested, no data on hand (2026-11-20)

Nothing in the repo measures a governor's approval, so this is a question for the data track, not a candidate.
What the backtest can say is how much there is to gain:

- **Polls carry most of it, not all.** In the 125 polled races with an incumbent running, the prior misses by 15.4
  points and the model by 6.2. But the model's miss still follows the prior's: for each point the incumbent beats
  the prior, the result beats the final forecast by 0.21 of a point. About 0.14 of that is the weight the model
  keeps on the prior; the rest is polls understating well-liked incumbents.
- **Without polls there is nothing else.** In the 21 unpolled races with an incumbent the prior misses by 19.7
  points. These are the Hogan and Scott cases: governors far more popular than their state's lean.
- So approval would matter most where polls are thin or absent, which is also every forecast made early in a cycle
  (2027's races, and 2028 before the autumn).

### Unpolled governor races from the polled ones, written 2026-11-20 before any run

A race with no polls is forecast from the prior alone. The idea: the polled races of the same cycle show how far
polls sit from the prior, and an unpolled state can borrow that gap, either from all polled states alike or mostly
from the states that resemble it.

- For each polled race, gap = poll average minus prior. For an unpolled race, z = the weighted mean gap of that
  cycle's polled races, and the forecast is prior + c x z. The spread of the forecast is unchanged.
- c is fitted as of each cycle on the earlier cycles' polled races, each treated as if it were unpolled: its result
  minus its prior, regressed on the z it would have had from the other polled races of its cycle.
- *Flat* weights every polled race equally. *Demographic* weights a polled state by exp(-d^2 / 2m^2), where d is
  the distance between the two states on seven standardized measures (share with a bachelor's degree, log median
  income, white, Black and Latino shares, urban and rural shares) and m is the median distance between states.

Candidates: `govunpolled_flat` and `govunpolled_demo` (`--gov-unpolled flat|demo`). Office: governor. Expected to
improve: margin error and log loss in the unpolled races. Flat is the control: demographic similarity has to beat
it, not just the baseline.

Two limits known in advance. The demographics are one snapshot (the 2015-2019 American Community Survey, from The
Downballot's state tables), used for every cycle back to 2004; states change slowly, but for the early cycles this
is a look ahead at demographics, though not at any result. And the largest unpolled misses so far were popular
incumbents, which no neighbouring state's polls can see.

### The incumbent's own last margin, written 2026-11-20 before its run

`govlean_prevgov` above used the state's previous governor race whoever was running, and failed. This is the
narrower idea: when the incumbent is running, how they did last time says something about them as a candidate.

- *Incumbent's last margin*: where the incumbent is running and won the state's previous governor race (matched
  by surname), that race's two-party margin minus that year's national House margin. Zero for an open seat. Where
  an incumbent is running and there is no such race on file (first elected before 1998 or in an odd year, or
  never elected: a successor), the race keeps the baseline prior and is left out of this term's fit.

Candidate `govprior_incprev` (`--gov-lean incprev`): the term added to the baseline prior. Office: governor.
Expected to improve: races with an incumbent and few or no polls. Known in advance: results on file start in 1998,
so the 2004 and 2006 fits have few incumbents with a past margin, the weakness that sank `govlean_prevgov`; open
seats are kept in the fit this time, which should steady the other slopes.

**Results (2026-11-20): all three fail.**

| Candidate | Pooled log-loss gap | Its SD | Margin error, 27 unpolled races (20.2) | Rule |
|---|---|---|---|---|
| `govunpolled_flat` | +0.001 | 0.001 | 20.7 | fails: worse |
| `govunpolled_demo` | +0.001 | 0.001 | 20.6 | fails: worse |
| `govprior_incprev` | +0.027 | 0.017 | 22.1 | fails: worse |

- Borrowing from polled races does not help, and the fitted c is negative in every cycle (-0.06 to -0.6): where
  polls sit above the prior in the polled states, the unpolled states did not follow. Demographic weights are no
  better than flat ones. An unpolled governor race is unpolled because it is not close, and what the prior gets
  wrong there is the candidate, which other states' polls do not carry.
- The incumbent's last margin has the same weakness as the previous-governor margin: the slope is -0.45 in the
  fits for 2004 to 2008, when few incumbents have a race on file, and it wrecks 2006 and 2008. From 2010 the slope
  is small and positive (0.08 to 0.22) and the forecasts barely move. It needs governor results from before 1998
  to be tested fairly (DA-2).

### Expert ratings in the governor prior, written 2026-11-20 before any run

The governor model uses no expert ratings. The yearly Wikipedia overview pages, already cached, carry the final
pre-election ratings for 2002 and every even year from 2006 (`python src/model/governor_inputs.py ratings` ->
`data/interim/governor_ratings.csv`).

- *Rating*: the mean of Cook, Sabato and Rothenberg / Inside Elections where each rated the race, on a scale from
  -3 (safe Republican) through 0 (toss-up) to +3 (safe Democratic), with tilt at 0.5, lean at 1 and likely at 2.
  These three are the raters present throughout. The dates are the ones on the page, mostly the final week, a few
  earlier (Cook: August 2016, early October 2010); none is after the election.
- Candidate `govprior_ratings` (`--gov-lean ratings`): the rating added to the baseline prior, everything else
  (weight on polls, spreads) refitted as of each cycle as usual. A cycle is forecast this way once three earlier
  cycles have ratings, so 2010 to 2024; 2004 to 2008 keep the baseline. Office: governor.
- Expected to improve: races with few or no polls, where a rating knows what the prior cannot (a popular
  incumbent). In polled races ratings mostly restate the polls, so little should change there.
- Known in advance: raters see the polls, so this is not independent information; and the pages are today's
  versions of the tables, trusted to show the ratings as they stood before each election.

### More weight on polls, with more uncertainty, written 2026-11-20 before any run

The weight on polls is fitted (0.75 rising to 0.86) and the prior's spread follows from it. The question is whether
forecasts would do better leaning harder on polls while admitting more uncertainty. In the model the two are tied:
a wider prior raises the weight on polls and widens the race's spread together.

| Tag | Change |
|---|---|
| `govw_prior15` | the prior's spread x 1.5 in polled races: weight on polls about 0.93, race spread up about 4% |
| `gov_wide15` | the spread of every polled race x 1.15, weights unchanged |
| `govw_prior15_wide15` | both |

(`--gov-prior-sd-scale`, `--gov-sd-scale`.) Office: governor. The baseline's coverage on competitive races is
already 81% and 51%, so the expectation is that widening alone fails; the open question is the weight.

### Results: ratings, and weight with uncertainty (2026-11-20)

| Candidate | Pooled log-loss gap | Its SD | Gap without 2004 | Cycles better | Share in 80% range (0.81) | Count spread (0.228) | Rule |
|---|---|---|---|---|---|---|---|
| `govprior_ratings` | -0.018 | 0.017 | -0.019 | 6 of 11 | 0.77 | 0.261 | passes, narrowly |
| `govw_prior15` | +0.007 | 0.009 | +0.013 | 3 of 11 | 0.81 | 0.237 | fails: worse |
| `gov_wide15` | +0.005 | 0.003 | +0.006 | 2 of 11 | 0.83 | 0.228 | fails: worse |
| `govw_prior15_wide15` | +0.012 | 0.010 | +0.018 | 3 of 11 | 0.84 | 0.236 | fails: worse |

**More weight on polls, more uncertainty: the data does not support either.** Raising the weight on polls to
about 0.93 makes log loss worse, widening the ranges makes it worse, and doing both is worst. The fitted weight
and the present widths stand.

**Ratings: pass, by a hair, and the gain is in the races without polls.** The gain (0.018) is just over its
standard deviation (0.017). Ratings enter only from 2010, so the test is eight cycles, not eleven. Over those 184
races:

| | Races | Prior's margin error | Model's margin error | Log loss |
|---|---|---|---|---|
| No polls | 20 | 19.2 to 10.4 | 19.2 to 10.4 | 0.350 to 0.066 |
| One or two polls | 53 | 18.9 to 12.1 | 9.0 to 8.0 | 0.083 to 0.060 |
| All polled races | 164 | 14.4 to 9.6 | 6.6 to 6.3 | 0.207 to 0.206 |

- With a rating in it the prior's error falls by a third, the slope on lean drops from about 0.33 to 0.06 and
  incumbency from 15 points to about 2: the raters have already priced both in. The fitted weight on polls falls
  from 0.86 to 0.76.
- In polled races it is a wash on log loss. It fixes Vermont 2020 and Maryland 2018, the same races the
  earlier-polls change fixes, and it moves some polled toss-ups the wrong way (Kansas 2014 from 39% to 65%
  Democratic, Iowa 2018 from 41% to 61%; Republicans won both).
- Ranges get too narrow: the 80% range's coverage on competitive races falls from 81% to 77%, and over all races
  from 77% to 74%. The spread given to an unpolled race drops to about 8.5 points where its error is 10.4. A
  design that adopts ratings needs its widths looked at again.
- Limits: raters see the polls, so a rating is not independent of them; the tables are today's versions of the
  pages; Cook's rating is from August in 2016 and early October in 2010.

**Ratings and earlier polls together** (a confirmation run, since each passed alone, not a new candidate): gap
-0.022, SD 0.018, better in 8 of 11 cycles; log loss over all 239 races 0.212 to 0.185 (ratings alone 0.188,
earlier polls alone 0.200). Coverage on competitive races is 75%, at the edge of the band the rule allows.

**Count.** Fourteen candidates have now been run for governors. About two would be expected to clear the
one-standard-deviation bar by luck. Two ideas passed, and both act on the same weakness: races the polls do not
reach. Ratings passed with almost no margin; what speaks for them is the table above, not the pooled score.

One version not run: ratings used only for races without late polls, which is where the whole gain is. It was not
written down in advance, so it is left as the next candidate, not slipped in here.

### Ratings for unpolled races only, written 2026-11-20 before its run

Candidate `govprior_ratings_unpolled` (`--gov-lean ratings_unpolled`): a race with polls is forecast exactly as in
the baseline (same prior, same weight on polls, same spread). A race with no polls takes the ratings prior
(lean, environment, incumbency and rating, fitted as of the cycle on every earlier rated race), and its spread is
the robust spread of that prior's own errors in those earlier races. As before, this starts in 2010. Office:
governor. Expected: the gain of `govprior_ratings` in the unpolled races, with every polled race unchanged and
coverage on competitive races no lower than the baseline's. It is the fifteenth candidate, and the second look at
ratings.

**Result (2026-11-20): passes clearly.** Pooled gap -0.019 against a standard deviation of 0.008 (-0.021 without
2004; better in 6 of 11 cycles, the other five unchanged). Twenty races change, none of them polled; every polled
race is the baseline's to the last digit. Coverage of the 80% range on competitive races stays at 81%, the count
spread moves from 0.228 to 0.224, and log loss over all 239 races falls from 0.212 to 0.189, the same as ratings
in every race gave (0.188) without that version's cost in polled races.

- In the 20 unpolled races from 2010 the margin error falls from 19.2 to 10.4 points.
- Their ranges are too narrow: the spread given is 6.8 points against that error of 10.4, and the 80% range held
  40% of results (55% in the baseline, with a much wider and worse-centred range). These are nearly all safe
  seats, so it costs little in win probabilities, but the spread for a ratings-only race should be re-estimated
  before this is frozen. Not tuned here.
- With the earlier-polls change as well (a confirmation run): gap -0.022, SD 0.008, better in 8 of 11 cycles,
  coverage 80%, log loss over all races 0.187. The two overlap: earlier polls take 12 of the 20 races, ratings
  the 8 with no poll in 60 days.

That makes fifteen candidates. Three passes, from two ideas, both about races polls do not reach.

## The governor design freeze (GV-4), written 2026-11-23 before any run

Decided 2026-11-20 and 2026-11-23, before any 2026 governor result was collected. No such result is in the repo:
the governor files stop at 2025 and the scorecard holds the Senate and House only.

### What is already decided

- **Polls.** The plain mean of the late (21-day) polls, as the model was fitted. Sponsored polls are shifted by the
  as-of amount; for 2026 a poll counts as sponsored where VoteHub lists a sponsor (`sponsor_listed`), which is
  closest to the FiveThirtyEight flag the shift was fitted on. A pollster's own party leaning does not count.
- **Earlier polls, forecast only** (`govpolls_fallback60_fcst`): a race with no late poll uses its polls ending 22
  to 60 days out; the fit reads late polls only.
- **Ratings for races without polls** (`govprior_ratings_unpolled`): a race with no poll in 60 days takes the
  ratings prior. For 2026 the ratings come from the cached Wikipedia page as it stood on 2026-11-03 at 19:59 UTC
  (revision 1383627330, before polls closed; `governors.py` refuses a revision that shows vote shares). Only the
  Cook, Sabato and Inside Elections columns are read.
- So each race takes one of three paths, in this order: late polls, earlier polls, ratings. In 2026: 28, 2
  (Maryland, Oregon) and 6 (Arkansas, Hawaii, Idaho, New Mexico, Oklahoma, Wyoming).

Two spreads are still open. Each gets one candidate below. Both are suggested by earlier results (the coverage
of 53% and 40% reported above) and are declared as such.

### Candidate 16: spread of a race forecast from earlier polls

`govfb_width`. As of each cycle, k = the root-mean-square error of the 22-to-60-day average against the result,
divided by that of the late average. It is measured on the training races (two-way, even years) that have both,
with the same sponsor shift, and set to 1 if it comes out below 1. A race forecast from earlier polls keeps its
centre and its weight on polls. Its spread becomes 1 / sqrt(1 / (k x sdp)^2 + 1 / sp^2) in place of
1 / sqrt(1 / sdp^2 + 1 / sp^2). Here sdp is the poll average's error for its number of polls, and sp is the
prior's spread. Only the 17 races of that kind can move.

### Candidate 17: spread of a race forecast from ratings

`govratings_rms`. The spread of a ratings-only race is the root-mean-square of the ratings prior's errors in the
earlier rated races, in place of the median-based estimate. Only those 20 races can move.

**How both are judged.** Each changes uncertainty only, so each is judged on rules 1, 3 and 4. The comparison is
with the design as decided above (both adopted changes together, tag `govdesign_adopted`), not with the original
baseline. The two touch different races, so each is adopted or not on its own. With two candidates, the chance
that at least one clears the one-standard-deviation bar by luck is about one in three. That makes 17 candidates
for governors.

### A three-way race

- **Rule.** A 2026 race is three-way when a candidate other than the two major-party nominees averages 15% or more
  in its late polls (in its earlier polls if it has no late ones). This is the 15% line the history uses, but read
  from polls, not results. Read on 2026-11-23: Rhode Island (34% in its one late poll) is the only one. Tennessee
  (12% late) and Maine (5%) are not.
- **Strongest opponent.** The non-Democrat with the higher average in those polls.
- **If that is the Republican,** the race is forecast as usual from its Democrat-Republican polls, with its spread
  times 1.5.
- **If it is an independent,** the prior does not apply. The forecast is the poll average of the Democrat against
  that candidate (two-party between them), with weight 1 on polls. It carries the statewide polls' shared miss,
  and its spread is 1.5 x sqrt(a^2 + b^2 / n).
- **What a Democratic win means.** The Democrat beats that opponent. A race the opponent wins counts against the
  Democrats' total.
- The factor of 1.5 is fixed now and is not tuned to the check below.

**The check on past races.** Nine past three-way races can be scored (2004 on, even years): Maine 2006, Texas
2006, Vermont 2008, Colorado 2010, Maine 2010, Rhode Island 2010, Rhode Island 2014, Alaska 2022 and Idaho 2022.
For years before 2018 the poll files hold only the Democrat against the Republican, so the independent's share
cannot be read.

- Each race is forecast with that cycle's as-of fit, as a Democrat-Republican race with the spread times 1.5,
  and scored against the two-party result between them. These races stay out of every fit.
- Colorado 2010 and Rhode Island 2010, where an independent finished ahead of the Republican, are reported apart:
  the rule would have treated them as Democrat against independent, and the polls for that pairing are missing.
- Reported: log loss and whether each result fell in its 80% range, with and without the factor of 1.5.
- Nine races cannot pass or fail anything. If the ranges look badly off, that goes back to you as a decision.

### Results (GV-4), 2026-11-23

The design as decided (`govdesign_adopted`: `--gov-lean ratings_unpolled --gov-poll-fallback forecast`) reproduces
the earlier confirmation run against the baseline: gap -0.022, SD 0.008, better in 8 of 11 cycles. A rerun of the
baseline after the code changes matched every race forecast exactly. Both candidates were compared with
`--compare NAME --against govdesign_adopted`. Every Senate and House forecast matched in both runs.

| Candidate | Pooled log-loss gap | Its SD | Gap without 2004 | Cycles better | Share in 80% range (0.83) | Count spread (0.224) | Rule |
|---|---|---|---|---|---|---|---|
| `govfb_width` (16) | +0.0004 | 0.0003 | +0.0004 | 0 of 11 | 0.83 | 0.223 | fails: worse |
| `govratings_rms` (17) | -0.0010 | 0.0014 | -0.0010 | 1 of 11 | 0.83 | 0.225 | fails: gain under the floor and its SD |

- **k**, the earlier polls' error relative to the late polls', is steady: 1.34 to 1.45 as of each cycle, on 64 to
  256 races. Polls from 22 to 60 days out miss by about 37% more than late ones.
- **Coverage, reported only.** A diagnostic cannot rescue a fail. Over every race each candidate touches,
  competitive or not, the wider spread lifts the share inside the 80% range: from 53% to 65% in the 17
  earlier-poll races (spread 7.7 to 9.5 points, error 10.4), and from 50% to 62% in the 8 races now forecast from
  ratings alone (6.4 to 8.6 points, error 8.8). Nearly all of these races are lopsided, so a wider range moves a win
  probability very little, and the competitive set the rule scores holds few of them.
- So the spreads stay as they are, and the ranges of these races are known to be too narrow. That costs little in
  win probabilities. It matters for any use of the range itself, and it is written into the frozen design below.

Seventeen candidates have now been run for governors. Three passes, from two ideas.

**The three-way check** (`--threeway-check`, `data/processed/governor_threeway_check.json`), polls and
fundamentals:

| Race | Polls | Forecast | Spread x1 / x1.5 | Result (D-R) | In 80% range, x1 / x1.5 |
|---|---|---|---|---|---|
| Maine 2006 | 5 | +15.9 | 5.6 / 8.4 | +11.6 | yes / yes |
| Texas 2006 | 5 | -19.0 | 5.6 / 8.4 | -13.4 | yes / yes |
| Vermont 2008 | 1 | -10.4 | 8.9 / 13.4 | -42.2 | no / no |
| Maine 2010 | 8 | -15.4 | 4.5 / 6.7 | -33.3 | no / no |
| Rhode Island 2014 | 3 | +6.9 | 6.1 / 9.2 | +5.9 | yes / yes |
| Alaska 2022 | 1 | -31.7 | 8.3 / 12.4 | -35.0 | yes / yes |
| Idaho 2022 | 0 | -32.8 | 7.8 / 11.6 | -49.8 | no / no |
| *Colorado 2010 (independent ahead)* | 13 | +63.0 | 3.9 / 5.9 | +64.3 | yes / yes |
| *Rhode Island 2010 (independent ahead)* | 3 | +1.5 | 6.2 / 9.2 | -18.5 | no / no |

- Of the 7 races checked, 4 fall inside the 80% range with the factor and 4 without. Log loss is 0.034 without the
  factor and 0.069 with it. Every winner was called right, so the wider range only costs certainty.
- All three misses go the same way: the Democrat ran further behind the Republican than the forecast said. In
  those races the independent drew more from the Democrat than the polls showed.
- Neither version is badly off in a way the factor could fix, so the factor of 1.5 stands as fixed.
- The check says nothing about a race against an independent. That case has no polls on file, and it is the
  2026 case (Rhode Island).

### The frozen design

- **Code path.** Polls-and-fundamentals version. The baseline (no flag) is unchanged.
  - The 2026 forecast: `python src/model/backtest_asof.py --gov-design frozen --forecast-2026 final`.
  - The old design's, for comparison: `python src/model/backtest_asof.py --tag baseline --forecast-2026 final`.
  - The design over history: `--gov-design frozen --tag NAME`. Without a tag it would overwrite the baseline files.
- **What it contains.** The design as decided: late polls, then earlier polls (forecast only), then ratings. The
  spreads are left as they are, since candidates 16 and 17 failed, and the three-way rule applies with its factor
  of 1.5.
- **2026 fit.** Every parameter is fitted as of 2026 on even-year races from 1998 to 2024. 20,000 draws with a
  fixed seed (`--forecast-2026 final`).
- **The 2026 environment.** The polls-and-fundamentals blend. Its generic-ballot input is D+9.0, the
  five-aggregator average the published forecast used (`data/final/national_inputs.json`, `G_polls`), known before
  the election.
  - *Changed 2026-11-23, before any 2026 run.* The text above said a plain mean of the snapshot's polls from the
    final 21 days, but the Nov 3 VoteHub snapshot holds only one such poll (Ipsos, D+8.3). A one-poll mean is not
    what the harness's error figure for the generic ballot assumes, and you chose the published average.
- **What it writes.** `data/processed/governor_2026_forecast.{csv,json}` (each race's path, centre, spread, win
  probability, and the count of Democratic wins with its range), plus the parameters. Also the same file from the
  baseline design on the same snapshot, to compare against. Both are written at the freeze, before any result is
  collected.
- **The record.** The commit is tagged `governor-design-2026`.
- **Written at the freeze, 2026-11-23.** The environment is D+9.6: the generic ballot D+9.0 and fundamentals D+10.3,
  with 0.56 of the weight on polls.
  - The design forecasts a mean of 21.7 Democratic governorships of the 36, with an 80% range of 18 to 25.
  - The baseline forecasts 21.1 of 35, with a range of 18 to 24.
  - The two differ only in the nine races the design was built for. Maryland and Oregon are on earlier polls, and
    Arkansas, Hawaii, Idaho, New Mexico, Oklahoma and Wyoming are on ratings. Rhode Island is Foulkes against Block
    (independent): D+23.6 from one poll, with a spread of 13.9.
  - Every race with late polls is identical in the two. Oregon is the one race where the paths disagree on the
    winner's side by much: earlier polls about even, against a prior of D+25.

### The 2026 score (GV-5), fixed now

Run once, on certified results collected after the tag. Rhode Island is scored against the two-party result
between the Democrat and the opponent the rule named. The scores are those of rule 5, on all 36 races and on the
competitive ones (forecast margin within 15 points):

- log loss and Brier;
- margin RMSE and mean error;
- share of results inside the 80% and 50% ranges;
- the count of Democratic wins against its 80% range, and its percentile.

The baseline design is scored on the same races, apart from Rhode Island, which it does not cover. The design is
also reported on those 35. The result is recorded whichever way it goes, and nothing is retuned after it (rule 5).

*Added 2026-11-23, before any result was collected.* The two designs disagree on which races are competitive.
New Mexico, Oklahoma and Wyoming are within 15 points only in the baseline, and Oregon only in the design. The
comparison of the two uses the baseline's competitive set, as `--compare` does. The design's own competitive set
is reported beside it.

*Added 2026-12-03, before any 2026 governor result was collected or looked at.* How the results are collected and
scored. You chose four points that day: the source and the certification check, Alaska's final round, and the
design's count on 36 only. Four others were proposed with them, and you confirmed them on 2026-12-03, before any
result was looked at:

- Georgia and Vermont on the Nov 3 count;
- a win as the sign of the margin, whoever takes office;
- Alaska's fallback round;
- the run-once refusal.

- **Source.** The results come from Wikipedia's "2026 United States gubernatorial elections" page. It is read once,
  at one revision fetched after the last state has certified, and its id is recorded. It is parsed by the code that
  built the training target (`src/collect/governors.py`: `overview_rows`, `parse_candidates`, `outcome`).
- **Margin.** The margin is defined as the training target is. It is two-party: the top Democrat's share minus the
  top Republican's, divided by the two together. Fusion lines count for their candidate. Third candidates are left
  out, not folded into either side.
  - Rhode Island is Foulkes against Block.
  - Georgia and Vermont are scored on the Nov 3 count, whatever happens later. Georgia holds a runoff if no one
    has a majority, and Vermont's legislature picks the governor in that case.
  - A race counts as a Democratic win when this margin is above zero, as in the harness, whoever takes office.
- **Alaska.** Alaska is scored on the final ranked-choice round, Kreiss-Tomkins against the Republican left in it.
  That is what six of the seven polls measured: two-way, against Wilson. The count comes from the "2026 Alaska
  gubernatorial election" page at a recorded revision, and the first round is reported beside it.
  - If Kreiss-Tomkins is eliminated before the final round, the race is scored on the last round in which he and a
    Republican both remain, against the leading Republican in that round.
- **Certified.** A table kept by hand, `data/raw/governors_2026/certification.csv`. Each state's row holds the date
  it certified, a link to its official canvass, and the certified votes of the two candidates scored, typed from that
  canvass. A state counts as certified once its row is complete.
  - Each Wikipedia margin is checked against the certified one. Where they differ by more than 0.5 points, the
    certified count is used, and the run says so.
- **When.** The score runs once, after all 36 rows are complete. The scorer refuses to run if a row is incomplete,
  or if any of the four forecast files differs from the tag `governor-design-2026`.
- **The design on the baseline's 35.** The design's race scores are reported on the 35. Its count of wins is
  reported on all 36 only, from the stored distribution. Nothing is rerun.
- **The count's percentile.** It is defined as the harness's seat percentile: the share of simulations below the
  result, plus half the share equal to it.
- **Not run daily.** The collector is not part of the daily scorecard run, so no uncertified 2026 governor number is
  committed before the score.

*Changed 2026-12-03 after the Neon agent's review, still before any result was looked at.* The certification check
is tightened in four ways:

- **The certified count is also used when the two sources disagree on the winner,** even within 0.5 points.
  Wikipedia rounds shares to 0.1, so a race won by a few hundredths can show as a tie there, and a tie scores as a
  Republican win.
- **Georgia always uses its certified Nov 3 count.** After a runoff, Wikipedia may show the runoff's shares instead.
- **A gap of more than 5 points stops the run.** It is taken for a typing error in the table. The row's note must say
  "gap checked" before the run goes on.
- **The table must be complete.** Vote counts must be positive, and both candidates' names must match the page. The
  scorer also refuses a results file built from an earlier version of the table.

*Built 2026-12-03, before any result was looked at.* The work is done by two scripts:

- `src/collect/governors_2026_results.py` fetches both pages once, checks them against the certification table, and
  writes `data/processed/governor_2026_results.csv`.
- `src/model/governor_2026_score.py` writes `governor_2026_score.json`, with the race-by-race table beside it. Its
  scores come from `backtest_asof.score`, so they are rule 5's.

Each script has a `selftest`, and neither self-test reads a 2026 governor result.

- The collector's self-test reproduces the 2022 and 2024 margins in `governor_history.csv` exactly. It also reads
  the ranked-choice rounds of Alaska's 2022 House race.
- The scorer's self-test runs every step on made-up results.
- `governors_2026_results.py dryrun DIR` runs the whole chain on 2022's results for the same 36 states, writing only
  into DIR.
  - The chain covers a filled-in certification table, the results file and the scorer.
  - It checks that a row more than 0.5 points off falls back to the certified count, and that a wrong opponent name
    stops the run.

In order: fill in the table as states certify, then run `collect`, then the score, once.

### Step A of the 2026 brainstorm: two repairs and five changes to expected margins (SC-6), written 2026-12-23 before any run

*Approved by the owner on December 23, 2026, after a design review by a Neon agent, and before any of these changes was scored. The decisions behind it are in `src/postmortem/SC6_DECISIONS.md`.*

**Repairs to the harness.** These two are made first, and the baseline is rerun and recorded with them. They are options of the script (`--house-design repaired`), and the
committed baseline files stay as they are, since SC-7, the 1954 to 2004 tests and the site's fit charts read them. The repaired baseline has files of its own, and every candidate is compared with it.

- **R1, Minnesota:** `house_history.csv` does not read "DFL" as Democratic. The state's seats are therefore missing from the district fit, and in 41 past elections a Democratic incumbent there was forecast
  as an open seat. The repair counts both. The published 2026 forecast took its incumbents from another file and had them right.
- **R2, the national error in polled districts:** With $w_i$ the weight on polls, $g$ the loading, $H$ the error on the national environment and $D$ the miss that district polls share in a cycle, the shared part of a
  district's error becomes

```math
g H \;\longrightarrow\; (1 - w_i)\, g H + w_i D .
```

  The environment enters a polled district only through its prior, so its error should as well. An unpolled district keeps $gH$ in full. With $g = 0.78$, an SD of 2.9 for $H$ and $w_i = 0.6$, the first term's SD falls from 2.3 to
  0.9 points. The second term is there because district polls can also miss together, and it follows the governor model: the SD of $D$ is the root mean square of the polled districts' mean miss by cycle, less its sampling noise,
  over earlier cycles with five or more polled districts. Its correlation with the generic ballot's miss comes from the same means, with the same noise taken out. It is scaled by the ratio of the SD of $H$ to that of the generic ballot's miss, since the fundamentals' error is
  taken as independent of the polls. With fewer than three such cycles, $D$ takes the generic ballot's SD and no correlation. Since $D$ already holds the House-wide miss that polls do not see, a House-wide error added in step B enters a polled district at
  $(1 - w_i)$.

**What the five changes have in common.** Each is scored on the polls-and-fundamentals version by the rule above ("Changes from the 2026 brainstorm"), with 20,000 draws at five seeds. The House changes are taken in the order A1 to
A4, each on top of those already adopted. A5 concerns the Senate alone and does not wait for them. Three points hold for all five.

- **Only expected margins move.** Every race keeps the spread that the repaired baseline gives it, polled races included, since the spread is step C's. The weight on district polls is refitted after each change, because it depends on the prior.
- **Which cycles count.** Some changes cannot act in every cycle. For the House, rule 2 counts only cycles in which a change moves the expected margin of at least 20 competitive districts by 0.1 points or more, and asks for a gain in two thirds of them,
  rounded up. For the Senate it counts all 11. Rule 1 pools all 11 cycles in both.
- **2026** is scored once, after step C, and not after each change.

**The score for these five changes.** Rule 1 asks for a gain in log loss, which sees only who won. In simulated histories a change with a real effect would seldom pass it, as the table below shows. For changes to expected margins, rule 1 therefore uses
the squared margin error on the same competitive races:

```math
\text{gain}_y = \sum_i \left[ (m_i - \mu_i^{\text{base}})^2 - (m_i - \mu_i^{\text{new}})^2 \right]
```

Here $m_i$ is the result and $\mu_i$ the expected margin. If a race forecast at +4 ends at +9, moving the forecast to +6 gains $25 - 9 = 16$, although the call is the same. The pooled gain has to exceed the change's bar in standard deviations over redrawn cycles, log loss
may not rise by more than 0.005, the same limit that rule 4 sets for other offices, and rule 2 counts cycles by the same score. Rules 3 and 4 stand. The number of winners called is reported beside it.

| Simulated effect | Passes on log loss | Passes on margin error |
|---|---|---|
| A1, prior moves by 2.5 points (SD) | 16% | 51% |
| A1, by 3.5 | 45% | 72% |
| A3, tilts of 1.5 points (SD) | 13% | 22% |
| A3, tilts of 2 | 24% | 34% |
| A4, signal of 1.3 points (SD) | 3% | 25% |
| A4, signal of 2 | 23% | 50% |
| A5, premium 2.4 points higher | 1% | 6% |
| A5, premium 9 points higher | 13% | 15% |
| No effect, any of the four | 0% | 1 to 7% |

*2,000 simulated histories each, built on the committed baseline's forecasts and poll counts, with a House-wide error of 2.4 points. No result was read. A2 was not simulated.*

Even so, a real effect would often fail. A failure is therefore recorded as "not shown", and the change stays out for 2028 unless new data arrives.

**A1. Last result against par.** Bar: 1 standard deviation.

```math
\text{prior}_{i,y} \mathrel{+}= \rho_y \, o_{i,y-2}
```

Here $o_{i,y-2}$ is the district's own error two years before, net of its state's mean error. The coefficient $\rho_y$ is the least-squares slope through zero of $e_{i,t}$ on $o_{i,t-2}$, over
districts within 20 points of even in cycles $t$ from 1998 to $y - 2$. The error $e_{i,t}$ is net of the mean over those districts, so that the national miss does not enter. Both errors are measured against the prior fitted on the four usable cycles before their own, with the real national margin known, as in test T5; Jacobson's file supplies the cycles before 1998. It applies to returning incumbents who also ran as incumbents and won the last time, on unchanged lines. With $\rho = 0.35$, a member who ran 10 points ahead of
par is expected to run 3.5 points ahead, and one who ran 4 behind is expected to run 1.4 behind.

**A2. Weight on district polls.** Bar: 1.5 standard deviations. The published weight averaged 0.41 in 2026 for three reasons.

- **Cycles:** The frozen fit used 2018 and 2022 alone and gave 0.46. The same polls give 0.63 over 2006 to 2022.
- **Window:** It used 60 days of polls. On the final 21 days, 2018 and 2022 give 0.58.
- **Double counting:** The fitted weight comes from poll averages as they are, so the poll error it implies, $\sigma_p = \sigma_d \sqrt{(1 - w)/w}$, already holds their sampling noise. The forecast then adds that noise again:

```math
w_i = \frac{\sigma_d^2}{\sigma_d^2 + \sigma_p^2 + s_i^2 / n_i}, \qquad s_i \ge 4 .
```

The harness never had the first two. The candidate removes the third, $s_i^2 / n_i$, so that every polled district gets the fitted weight. As of 2024, with $\sigma_d = 8.2$ and $\sigma_p = 5.8$, a district with one poll goes from 0.58 to 0.67 and one
with four from 0.64 to 0.67. This is not a weight that rises with the number of polls, which was closed in November 2026. It removes the small rise that is there now. Only polled districts move, so 2004 and 2016, with 15 polled competitive districts each,
will not count under rule 2.

**A3. Lasting regional tilts.** Bar: 1.5. For each earlier cycle $t$ from 1998, the margin, with the terms already adopted taken out, is regressed on lean, incumbency and region:

```math
m_{i,t} = a_t + b_t \, \text{lean}_i + p_t \, \text{inc}_i + \delta_{r(i),t} + u_{i,t}, \qquad \delta_{r,y} = \text{mean over } t < y \text{ of } \delta_{r,t} .
```

The regional terms average zero over districts, and each cycle counts once. What is added to the prior is the part of $\delta_{r,y}$ that lean and incumbency do not already account for in the target cycle, so the model's own slopes stay valid. All four Census regions have one, not only the two whose tilt was seen. A region that ran 3, 1 and 2 points ahead in three cycles gets +2.

**A4. District demographics.** Bar: 1.5. The regions in that regression are replaced by five traits, with one slope each over all earlier cycles together and with lean and incumbency still free in each cycle: the Latino and white shares of citizens, the share with a degree, the share aged 65 and over, and the rural share.
As in A3, only the part of the traits that lean and incumbency do not account for is added. Each trait is standardized within its cycle, so the average over all modelled districts does not move and the 2026 figures, which come from another survey, stay comparable. Where the survey withheld a citizen share, the share of the whole population stands in. The traits
begin in 2006, and three cycles are needed for a fit, so this change can act from 2012 only. One reason for doubt is known: the slope on the Latino share has changed sign from cycle to cycle.
If A3 is adopted first, it takes over part of the traits' effect, so a failure of A4 then says that the traits show nothing beyond region.

**A5. The Senate incumbency premium.** Bar: in unless harm. The constant of 2.0 in the Senate prior becomes $\pi_y$, from

```math
\text{margin}_{i,t} - \text{lean}_{i,t} = \alpha_t + \pi_y \, \text{inc}_{i,t}
```

over every race of the last four cycles, the window that the House model uses for its own premium. The slope on lean stays at 1. The weight on Senate polls is fitted on a prior with no incumbency term, now as in the baseline, and is left alone. For a race with a poll weight of 0.85, a premium of 4.4 in place of 2.0 moves the forecast by 0.4 points; without polls it moves it by 2.4.

The premium was far larger before 2014, at about 13 points for 2006 to 2012, so the early cycles would decide a test that is meant for 2028. The simulated chance of passing is also low at any size. A5 is therefore treated as replacing a number that was assumed
with one that is estimated: it goes in unless the backtest shows harm, which means a mean loss above one standard deviation or log loss up by more than 0.005. The gain from 2014 to 2024 alone is reported and decides nothing.

**A check before the run.** The script is first run on simulated results, to confirm that no forecast reads its own or a later result, that planted effects are recovered and that every race's spread is unchanged.

### Results: step A (SC-6), 2026-12-23

Run once, after the rules and the code were committed. A1 and A2 passed and are adopted. A3 and A4 failed. A5 broke rule 3 by a small amount, and the owner adopted it as an exception, explained below. 2026 has not been scored.

**The repaired baseline.** On the committed baseline's competitive districts, the two repairs lower House log loss by 0.0097. The seat spread moves from 0.296 to 0.334, further from the 0.25 of a calibrated range, likely because polled districts now share less
error. The miss that district polls share is fitted at 1.0 to 1.5 points as of 2004 to 2012, with a correlation with the generic ballot's miss between -0.42 and 0.25, and at 2.1 to 2.9 points from 2014. The shared errors of step B are aimed at this.

| Change | Compared with | Gain in squared margin error (SD) | Bar, in SDs | Cycles better | Log-loss gain | Winners called | Result |
|---|---|---|---|---|---|---|---|
| A1, last result against par | Repaired | +6.61 (3.50) | 1 | 7 of 10, 7 needed | +0.0034 | 708 to 705 of 870 | **Pass** |
| A2, weight on district polls | A1 | +0.63 (0.30) | 1.5 | 6 of 9, 6 needed | +0.0042 | 744 to 749 of 912 | **Pass** |
| A3, regional tilts | A1 and A2 | +1.18 (1.22) | 1.5 | 6 of 11, 8 needed | +0.0010 | 757 to 754 of 921 | Fail |
| A4, demographics | A1 and A2 | +0.17 (1.40) | 1.5 | 3 of 7, 5 needed | -0.0030 | 757 to 752 of 921 | Fail |
| A5, Senate premium | Repaired | +33.1 (21.6) | No harm | Does not apply | +0.0167 | 140 to 139 of 158 | Rule 3 broken, adopted by exception |

The original rule 1 also asks for the gain to hold without the first cycle. The squared-margin form does not include that check, but both passes would meet it.

There are three points to keep in mind about the passes.

- **The gains are mostly old.** From 2014 to 2024 alone, A1 gains 0.93 (SD 0.95) and A2 gains 0.13 (SD 0.24). A2 makes the margin error slightly worse in each of 2020, 2022 and 2024. Without 2004, A1 still gains 1.8 standard deviations; without 2004 to 2008, it gains 0.8.
- **Both have exactly the number of cycles they needed.** A1 counts ten cycles, more than the seven in which it can act on 20 competitive districts directly, since the refitted poll weight also moves polled districts. On those seven it is better in 5, and 5 would be needed.
- **Together they would miss rule 2.** Against the repaired baseline, A1 and A2 are better in 6 of 10 counted cycles, where 7 would be needed, with a gain of 7.27 (SD 3.51). The rules take the changes one at a time, so this comparison decides nothing.

A failure means "not shown". A3 and A4 stay out for 2028 unless new data arrives.

**The exception for A5.** Rule 3 allows the seat spread to move 0.02 further from 0.25, and it moved 0.022, from 0.259 to 0.282 over the five seeds. By the rules as the code applied them, set before the run, A5 therefore fails. The owner adopted it on December 23, 2026, after seeing the result, for two reasons: the
breach is small, and the limit is itself uncertain. The change in the seat spread has a standard deviation of 0.016 over redrawn cycles, and about half of it comes from 2004 and most of the rest from 2008. Without 2004 it is 0.012, inside the limit. The other scores improved: margin error, log loss, and the seat total's CRPS, by 0.04 seats (SD 0.05).
The text of A5 also defined harm without naming rule 3, while the shared rules kept it. The fitted premium falls from 19.5 points as of 2004 to 4.2 as of 2024, against the 2.0 assumed before. From 2014 to 2024 alone the gain is 0.76 (SD 0.75).

**The model after step A.** `--house-design repaired --house-terms par --house-poll-weight fitted --senate-premium window4 --seeds 5`, in `backtest_asof_step_a*`. It is the reference for step B.

| Polls and fundamentals, competitive races | Races | Log loss | Margin RMSE | In 80% range | Seat spread |
|---|---|---|---|---|---|
| House, committed | 874 | 0.431 | 9.30 | 80% | 0.296 |
| House, repaired | 870 | 0.423 | 8.98 | 80% | 0.334 |
| House, after step A | 921 | 0.409 | 8.54 | 81% | 0.332 |
| Senate, committed and repaired | 158 | 0.282 | 8.29 | 82% | 0.258 |
| Senate, after step A | 147 | 0.295 | 6.27 | 82% | 0.281 |

Each row is the first seed's, scored on its own competitive races, so the rows are not like for like. In the Senate, log loss looks worse here because easier races left the set; on the same 158 races it falls by 0.0167. The House count fell inside its 80% range in 7 of 11 cycles on two seeds and in 6 on three, with 2008 at the edge, against 7 on every seed for the repaired baseline.

**Files.** The comparisons are in `backtest_asof_<change>_vs_<reference>.json`. With A1 in the prior, a 2006 forecast holds the district's 2004 error, from which the lean in Jacobson's file could be worked back out. The 2006 district rows are therefore kept beside his file,
with those of 2004, and the race files of the single changes are not committed.

### Step B, first change: a House-wide error (B1, CM-12), written 2026-12-24 before any run

*Approved by the owner on December 24, 2026, before the size was fitted on real results and before anything was scored.*

House districts miss together by about 3 points even when the national margin is known (`src/postmortem/HOUSE_HISTORY_TESTS.md`, T0), and the simulation has no term for it. With the terms of step A, a district's error becomes

```math
e_i = (1 - w_i)\,(g H + C) + w_i D + \varepsilon_i , \qquad C \sim N(0, \sigma_C^2) .
```

Here $H$ is the error on the national environment, $g$ the loading, $D$ the miss that district polls share, $w_i$ the weight on polls and $\varepsilon_i$ everything else. $C$ is one draw for the whole House in each simulated election, from a random stream of its own and independent of
$H$ and $D$. It belongs to the prior, so a polled district carries it at $1 - w_i$, with the same baseline weight that $H$ and $D$ use. With $g = 0.78$, an SD of 2.9 for $H$ and 3.2 for $C$, the error that unpolled districts share goes from 2.3 to 3.9 points, and that of a
district with $w_i = 0.6$ from about 2.0 to 2.4. Expected margins do not move. The Senate and the governors do not carry $C$.
The independence of $C$ and $D$ is a simplification. Step A's rules say that $D$ already holds part of the House-wide miss, so the two are likely correlated, and the range of a heavily polled cycle may still be somewhat narrow.

**Its size.** As of each cycle $y$,

```math
\sigma_{C,y}^2 = \max\Big(0,\ \text{mean over } t \text{ from 1984 to } y - 2 \text{ of } (c_t^2 - \nu_t^2)\Big) .
```

$c_t$ is the mean error in cycle $t$ over districts within 20 points of even, against the prior fitted on the four usable cycles before, with the real national margin known. $\nu_t^2$ is the noise that state and district errors leave in that mean. Both are T0's. For example, misses of 4, -3 and 2 points with a noise
of 0.9 give $\sqrt{(16 + 9 + 4)/3 - 0.81} = 3.0$. There are three choices in this.

- **It includes the error of the constant.** The constant is fitted on four cycles, and the forecast carries that error too.
- **It starts in 1984.** The harness has three cycles before 2004, which is too few for a variance. Jacobson's file supplies the earlier ones, and 1984 is where the more recent of T0's two periods begins.
- **It is measured before the last result against par (A1).** That term is net of the state's mean, so it hardly moves a national mean.

**Added, and what that counts twice.** $C$ is added to each district's spread, as agreed in SC-5. The district spread is fitted on five cycles pooled, and in simulated data it already holds about half of $\sigma_C^2$. At 3.2 points that makes a spread of 8.0 read as 8.3. In the check below, taking it out changes
little, so the spread stays as it is here, and step C fits it net of each cycle's mean.

**The rule.** The plain version is compared with the model after step A (`backtest_asof_step_a*`), over the same five seeds. It goes in unless one of these shows harm:

1. The CRPS of the House total is worse by more than one standard deviation over redrawn cycles.
2. Log loss on competitive districts rises by more than 0.005.
3. Rule 3 is broken: the share inside the 80% range leaves 75% to 85% without moving toward 80%, or the seat spread moves more than 0.02 further from 0.25.

The CRPS by state and by region, the 80% seat range by cycle and the upset counts are reported and decide nothing.

**A check on simulated results.** Simulated elections were drawn from the forecasts after step A, with the size of $C$ estimated anew in each from as many earlier cycles as the real run will have.

| True size of $C$ | Size fitted, on average | Goes in | 80% coverage, before and after |
|---|---|---|---|
| 0 | 0.2 | 72 to 75% | 80.0%, 80.1% |
| 1.5 | 1.4 | 85 to 87% | 79.9%, 80.3% |
| 2.4 | 2.3 | 74 to 80% | 79.9%, 80.9% |
| 3.2 | 3.1 | 83 to 87% | 79.6%, 81.3% |
| 4.3 | 4.2 | 81 to 91% | 79.6%, 82.4% |

*500 histories for each row, at two sizes of the districts' own errors; coverage is for the smaller one.*

If there is no such error, the change usually goes in, but at a size near zero, where it does nothing. The narrow ranges of the early cycles do not make the test easier: with a fixed size of 3.2 and no true error, it lets the change in 43% of the time against this reference and 42% against
one in which polled districts carry the national error in full.

**Two refinements,** run only if the plain version goes in. Each is compared with it alone, and needs a gain in the CRPS of the House total above 1.5 standard deviations, log loss up by no more than 0.005, and rules 3 and 4. If both pass, they are run together, and the pair has to beat the better of the
two by the same bar; if not, that one stays.

- **A link to the national error.** $C$ is correlated with $H$. The correlation is that of $c_t$ with the generic ballot's miss over earlier cycles from 1998, with the noise taken out and scaled to $H$ as for $D$. With fewer than five such cycles, as in 2004 and 2006, it is zero.
- **A fade in safe seats.** District $i$ carries $C \exp(-(\text{lean}_i / L)^2)$. The size and $L$ are fitted together by maximum likelihood, on the mean errors of four groups of districts by lean (within 10 points of even, 10 to 20, 20 to 35 and beyond) over the same cycles, with $L$ between 10 and 200 points. At $L = 40$, a
  district at 10 points carries 94% of $C$ and one at 40 carries 37%.

Eleven seat totals are few, so a real refinement will often fail. A failure means "not shown", and the plain version stays. 2026 is scored once, after step C.

### Results: the plain House-wide error (CM-12), 2026-12-24

Run once, after the rules and the code were committed and reviewed. **It goes in:** none of the three signs of harm appears. The two refinements, run afterwards, do not (below). 2026 has not been scored.

| Sign of harm | Result | Limit | |
|---|---|---|---|
| CRPS of the House total | 7.11 to 6.89 seats, a gain of 0.22 (SD 0.26) | A loss above 1 SD | Pass |
| Log loss, competitive districts | Up by 0.0041 (SD 0.0013) | 0.005 | Pass |
| Inside the 80% range | 81.5% to 83.1% | 75% to 85% | Pass |
| Seat spread | 0.333 to 0.270 | 0.02 further from 0.25 | Pass, and closer |

The size is fitted at 3.0 to 3.8 points, on 9 to 19 cycles.

| Cycle | Seats won | 80% range before | 80% range after | CRPS gain |
|---|---|---|---|---|
| 2004 | 193 | 190 to 201 | 188 to 204 | -0.27 |
| 2006 | 207 | 205 to 223 | 202 to 227 | -0.14 |
| 2008 | 244 | 244 to 262 | 241 to 266 | +0.20 |
| 2010 | 191 | 213 to 229 | 210 to 233 | +1.29 |
| 2012 | 195 | 174 to 190 | 169 to 196 | +1.39 |
| 2014 | 182 | 179 to 194 | 175 to 198 | -0.21 |
| 2016 | 194 | 190 to 206 | 185 to 213 | -0.63 |
| 2018 | 222 | 201 to 221 | 198 to 226 | +0.76 |
| 2020 | 221 | 231 to 249 | 226 to 256 | +1.66 |
| 2022 | 211 | 198 to 216 | 192 to 222 | -0.77 |
| 2024 | 213 | 204 to 219 | 198 to 224 | -0.85 |

*The ranges are the first seed's.*

The seat count now falls inside its 80% range in 9 of 11 cycles, on every seed, against 6 or 7 before. 2010 and 2020 are still outside. The CRPS pays for the four cycles that had been missed with small losses in most of the others, which is what a wider range does.

**The cost is in single races.** Log loss is worse in 10 of 11 cycles, and the rise of 0.0041 is most of what the rule allows. The districts' own spread was already too wide: after step A the model expects 243 upsets over the 11 cycles and 182 occurred, and with $C$ it expects 256. $C$ makes each race less certain on top of a spread that
already holds about half of it. Step C, which refits the district spread, should take this back. If it does not, the comparison of the whole set with the original model at the end of step C will show it.

**The two refinements,** run once each on December 24, 2026, against the plain version. Neither passes, so the plain version stays.

| Refinement | CRPS gain, House total (SD) | In SDs (bar) | Log loss | Seat spread | House count in its 80% range | Result |
|---|---|---|---|---|---|---|
| Link to the national error | -0.10 (0.09) | -1.1 (1.5) | Down by 0.0013 | 0.270 to 0.285 | 8 of 11, from 9 | Fail |
| Fade in safe seats | +0.01 (0.03) | +0.4 (1.5) | Down by 0.0003 | 0.270 to 0.270 | 9 of 11 on four seeds, 8 on one | Fail |

- **The link** has the opposite sign to the one that would widen the range. The correlation is fitted at -0.86 as of 2010, on six cycles, and shrinks to -0.23 as of 2024, on 13. A negative link makes the House range narrower, and it cost the most in 2010 and 2012. The early values are likely noise, and the later ones are not
  far from zero.
- **The fade** hardly exists in these data. The distance $L$ is fitted at its upper bound of 200 points in 10 of the 11 cycles, which is almost the same as no fade. The pattern seen in SC-5 was in the elections from 2006 to 2024, and the fit from 1984 does not show it.

CM-12 ends with $C$ in its plain form. `backtest_asof_b1_plain*` is the reference for the region and state layers.

### The district spread, then the region and state layers (C1 and B2, CM-6; B3, CM-2), written 2026-12-24 before any run

*Approved by the owner on December 24, 2026, after seeing the simulated power below, before any size was fitted on real results and before anything was scored. It changes three rules agreed earlier: the order, the scores and the bar for regions.*

**Why the order changes.** The spread was to come last, since a narrower one alone makes the House range too narrow. The House-wide error is now in the model and widens it. Meanwhile the spread is too wide: the districts' true spread within a cycle, as published in `data/postmortem/house_history_tests.json`, is 0.60 to 0.98 of
the assumed one from 2004 to 2024, and about two thirds of it since 2022. A spread that is too wide puts real group misses down to chance, so it hides the two layers.

**Why the scores change.** All three changes alter how errors spread or move together, and log loss on calls barely sees that. In simulated elections, a three-cycle spread that is right never clears the floor of 0.005 in log loss, and a region layer passes on seats about 10% of the time whatever its true size. The two scores below
read the margins themselves. Log loss stays as a limit on harm.

#### C1. The district spread

```math
\sigma_{d,y} = \text{SD of } u_{i,t} \text{ over the three cycles before } y, \qquad u_{i,t} = m_{i,t} - o_{i,t} - (a_t + b\, \text{lean}_i + p\, \text{inc}_i),
```

over districts with a fitted margin within 15 points, as now. Here $m$ is the result and $o$ the points that last result against par (A1) adds. There are two differences from the present rule. The window is three cycles and not five, and each cycle has its own constant $a_t$, so the House-wide error is no longer counted in the
spread as well. Each race's spread $s_i$ moves in the proportion $\sigma_{d}^{\text{new}} / \sigma_{d}^{\text{old}}$. Expected margins, the weights on polls and the shared errors do not move. From 8.2 to 7.4 points, for example, an unpolled seat forecast at +5 goes from 71% to 73% with 3.9 points of shared error.

The score is the log density of each competitive district's miss, less the cycle's mean miss, under its spread, with the t shape that the simulation uses:

```math
\ell_y = \sum_i \log f\big( (e_i - \bar{e}_y) / s_i \big) - \log s_i .
```

**Rule.** The gain over the model after CM-12 (`backtest_asof_b1_plain*`), pooled over districts, has to exceed one standard deviation over redrawn cycles, since the shorter window passed on 1954 to 2004, and to be positive in 8 of 11 cycles. In simulated elections a three-cycle spread passes 95% of the time, and one a quarter narrower than the truth never does.
The limits on harm below apply. If C1 fails, the five-cycle spread stays and the layers are tested on it.

#### B2 and B3. The region and state layers

Districts in the same region, and in the same state, miss together by more than the House-wide error explains. The harness has a region term, but it is fitted on statewide races and comes out at zero in all 11 cycles. The House gets two layers of its own, in place of that term:

```math
e_i = (1 - w_i)\,(g H + C + R_{r(i)} + S_{j(i)}) + w_i D + \varepsilon_i , \qquad R_r \sim N(0, \sigma_R^2), \quad S_j \sim N(0, \sigma_S^2) .
```

$R$ is one draw for each of the four Census regions and $S$ one for each state, all independent and each layer from a random stream of its own. The other terms are those of CM-12, and a polled district again carries the prior's errors at $1 - w_i$. The Senate and the governors do not carry these layers.

**Carved out, not added.** The district spread already holds both, so each race keeps its total, and the spread needs no second fit after the layers:

```math
\text{Var}(\varepsilon_i) = \max\big(s_i^2 - (1 - w_i)^2 (\sigma_R^2 + \sigma_S^2),\ (0.5\, s_i)^2\big),
```

where $s_i$ is the race's spread after C1. For an unpolled district with $s_i = 8.2$, $\sigma_R = 1.8$ and $\sigma_S = 3$, the district's own part goes from 8.2 to 7.4 points. Expected margins do not move, and single-race odds hardly do.

**Their sizes.** Both are fitted together, as of each cycle, by restricted maximum likelihood, which allows for the cycle means being estimated, on the errors behind the House-wide size: districts within 20 points of even, every usable cycle from 1984 to two years before. Each cycle has its own mean and its own district spread, and $\sigma_R$ and $\sigma_S$ are the same in all of them.
A region's lasting tilt counts as part of its error, since A3 failed and the forecast does not correct for it. If the region layer fails, $\sigma_S$ is fitted again without it.

**The score** reads how groups miss relative to one another. Let $d_k$ be the mean of result less expected margin over group $k$'s districts within 20 points of even in lean, and $q$ the vector of these means with their common part taken out. The score of a cycle is the log density of $q$ under the model,

```math
\ell_y = -\tfrac{1}{2} \left( q^\top V^{-1} q + \log |V| \right),
```

with $V$ the covariance of $q$ that the model's error terms imply. It is higher for a better forecast, and a layer that is not there lowers it. For two regions, $q$ is their gap over $\sqrt{2}$. If the model without the layer gives $q$ an SD of 1.5 and the one with it an SD of 2.3, a gap of 5.7 points ($q = 4$) scores -3.96 without it and -2.35 with it, and
a gap of zero scores -0.41 and -0.83.

The table shows how often the layers would go in, with the three-cycle spread in place and the published true spreads.

| True region error | Region layer, bar of 1, true state error 3 | The same, no state error | State layer of 3 points, true state error 3 |
|---|---|---|---|
| 0 | 16% | 2% | 75% |
| 1.2 | 36% | 5% | 77% |
| 1.8 | 55% | 23% | 77% |
| 2.3 | 70% | 46% | 79% |
| 3.0 | 86% | 73% | 85% |

*Shares of 2,500 simulated histories. The limits on harm were not simulated. Districts were taken by expected margin and not by lean.*

A state layer of 3 points goes in none of the time if there is no state error. A region layer can take credit for state error, which is where most of its 16% of false passes come from. A false pass should do little harm, since the size is fitted and carved out of the spread.

**Rules.** The region layer comes first, against the model after C1, and the state layer is then compared with whatever stands.

- **Region layer:** the score over regions has to gain more than one standard deviation over redrawn cycles. The bar was 1.5 for ideas first seen in the elections that score them. It is lowered because at 1.5 a real error of 1.8 to 2.3 points would pass 27 to 38% of the time.
- **State layer:** established by the owner's judgement in SC-5, so it goes in unless the score over states with two or more scored districts falls by more than one standard deviation.

#### Limits on harm, for all three

Log loss on competitive districts up by no more than 0.005, the CRPS of the House total no worse by more than one standard deviation, and rules 3 and 4. Each comparison uses the same five seeds. The CRPS of region and state seats, the 80% seat range by cycle and the upset counts are reported and decide nothing.

A region layer that fails is "not shown", and the House then has none. Normal tails (C2) follow under rules of their own. 2026 is scored once, after step C.

### Results: the spread, the regions and the states (C1, B2, B3), 2026-12-24

Each was run once, after the rules and the code were committed and reviewed. **None passed when run.** C1's score had a fault, and with the corrected one it passes (next sections). C1 failed here, so by the rules the two layers were tested on the five-cycle spread. 2026 has not been scored.

| Change | Gain in its score (SD) | In SDs | Cycles better | Log loss | CRPS gain, House total (SD) | In 80% range | Result |
|---|---|---|---|---|---|---|---|
| C1, three-cycle spread | +0.008 (0.012) for each district | 0.7, where 1 was needed | 8 of 11, 8 needed | Down by 0.0017 | +0.03 (0.26) | 83.1% to 76.0% | Fail |
| B2, region layer | +0.01 (0.39) for each cycle | 0.0, where 1 was needed | 4 of 11 | Up by 0.0012 | +0.01 (0.04) | 83.1% to 83.6% | Fail |
| B3, state layer | -1.57 (0.62) for each cycle | -2.5, where -1 was allowed | 2 of 11 | Up by 0.0028 | -0.05 (0.04) | 83.1% to 84.5% | Fail |

**C1 is the closest.** The two spreads and the gain by cycle are:

| | 2004 | 2006 | 2008 | 2010 | 2012 | 2014 | 2016 | 2018 | 2020 | 2022 | 2024 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Five cycles | 15.5 | 15.5 | 15.3 | 15.4 | 15.5 | 14.2 | 13.1 | 11.9 | 9.4 | 9.0 | 8.2 |
| Three cycles | 14.0 | 13.7 | 13.8 | 12.6 | 11.6 | 11.0 | 9.2 | 9.1 | 8.7 | 7.6 | 6.1 |
| Gain for each district | +0.01 | +0.02 | -0.02 | -0.03 | -0.08 | +0.07 | +0.01 | +0.06 | +0.02 | +0.01 | +0.03 |

It loses in 2008, 2010 and 2012 and gains in each cycle since. The loss in 2012 is the largest, and it is what makes the gain uncertain. Expected upsets fall from 256 to 205, where 182 occurred, and the House count falls inside its 80% range in 8 cycles and not 9.

**B2** is fitted at 2.7 to 3.4 points, more than the 1.8 to 2.3 expected, since it includes lasting tilts and the larger errors of the 1980s and 1990s. One cycle, 2016, gains 3.4, and seven lose. With the five-cycle spread this test would have found a region error of 1.8 to 2.3 points 41 to 55% of the time in simulation, so the failure says little about
whether such an error exists.

**B3 does harm at the size it was given,** 4.2 to 5.6 points. The published figures suggest why: the RMS of the state error is 5.7 points from 1984 to 2002, 4.0 from 2004 to 2024 and 3.4 since 2014. A fit that starts in 1984 overstates it. The clusters by state are still there, but a layer of this size is worse than none. In simulation, a
true layer of 3 points would have gone in only about 45% of the time on the five-cycle spread.

These two readings were made after the results. A shorter window for the layers would be a new idea, found on the elections that would score it, and it is not tested here.

### C1 scored again with a corrected score, written 2026-12-24 before the new score was read

*The owner asked for this on December 24, 2026, once the fault below was found. Only the score changes. The forecasts, the bar, the count of cycles and the limits on harm are those of C1.*

**The fault.** C1 asks whether the three-cycle spread is closer to the truth than the five-cycle one. Its score used the t shape of the simulation, with $\nu$ of 3.6 to 5.4 degrees of freedom. For misses that are normal with an SD of $\sigma$, that score is not best at a spread of $\sigma$ but at $1.24\,\sigma$ for $\nu = 3.5$ and
$1.18\,\sigma$ for $\nu = 4$, since a curve with a narrow middle has to be stretched to fit them. It therefore favours a spread that is too wide when the tails are thinner than assumed, and mixes the question of the spread with that of the tails. The rules gave C1 a 95% chance of passing if the three-cycle spread is right. That figure
came from a simulation that scored with a normal density, and with the t it is 0% for normal misses.

**The correction.** Both spreads are scored with the normal density, as in that simulation:

```math
\ell_y = \sum_i \left[ -\log s_i - \frac{(e_i - \bar{e}_y)^2}{2 s_i^2} \right] .
```

Its expected value is highest at $s_i = \sigma_i$ whatever the shape of the misses, because it depends on them only through their variance. For a true SD of 6, it gives -2.29 at a spread of 6, -2.36 at 8 and -2.33 at 5.

| Simulated districts | Score as run | Corrected score |
|---|---|---|
| Three-cycle spread, normal | 0% | 98% |
| Three-cycle spread, t with 8 degrees of freedom | 10% | 93% |
| Three-cycle spread, t with 4 | 90% | 80% |
| Three-cycle spread, 1% of districts missing by 3.6 SDs | 0% | 54% |
| Five-cycle spread, normal or t with 4 | 0% | 0% |
| Three-cycle spread, tested a quarter too narrow | 0% | 0% |

*Share of 1,500 simulated histories in which the three-cycle spread gains more than one standard deviation and is better in 8 of 11 cycles.*

**What is known already.** C1's forecasts have been compared on everything but this score. All its limits on harm were met: log loss fell by 0.0017, the CRPS of the House total improved by 0.03 seats, 76.0% of competitive districts fall inside the 80% range, and the seat spread is 0.262. The verdict therefore rests on the new score alone. If it
passes, C1 goes in, and the tails (C2) are tested after it under rules of their own. If it fails, C1 stays out, and no other score is tried.

### Results: C1 with the corrected score, 2026-12-24

Read once, after the correction was committed. **C1 passes and goes in.** The gain is 0.054 for each district (SD 0.018), or 3.0 standard deviations where 1 was needed, and the three-cycle spread is better in 9 of 11 cycles, where 8 were needed.

| 2004 | 2006 | 2008 | 2010 | 2012 | 2014 | 2016 | 2018 | 2020 | 2022 | 2024 |
|---|---|---|---|---|---|---|---|---|---|---|
| +0.01 | +0.04 | 0.00 | +0.01 | -0.05 | +0.13 | +0.10 | +0.13 | +0.04 | +0.06 | +0.11 |

2012 is still worse. The gain is largest from 2014, as it was on the first score. The other figures are those reported above: log loss falls by 0.0017, which takes back about two fifths of what the House-wide error cost, and expected upsets fall from 256 to 205, where 182 occurred.

Two points follow.

- **Coverage is near its floor.** 76.0% of competitive districts fall inside the 80% range, where 75% is the least allowed. The simulation still gives districts a t, whose 80% range is narrow for its SD. That is the question of the tails, C2.
- **The region and state layers were tested on the five-cycle spread,** since C1 had failed when they ran. The rules ask for them on the model after C1. That test follows.

`backtest_asof_c1_spread*` is the reference for the layers.

### Results: the region and state layers on the model after C1, 2026-12-24

The rules ask for the layers on the model after C1. They had run on the five-cycle spread, so they were run once more on the three-cycle one, with nothing else changed. The owner agreed to this before the runs. **The region layer passes and goes in. The state layer fails, narrowly, on a limit on harm.**

| Change | Compared with | Gain in its score (SD) | In SDs | Log loss | CRPS gain, House total (SD) | In 80% range | Result |
|---|---|---|---|---|---|---|---|
| B2, region layer | C1 | +1.00 (0.89) | 1.1, more than 1 needed | Up by 0.0008 | +0.013 (0.039) | 76.0% to 76.7% | **Pass** |
| B3, state layer | C1 and B2 | +0.35 (0.98) | 0.4, no worse than -1 needed | Up by 0.0015 | -0.029 (0.027), or -1.1 SDs | 76.7% to 77.6% | Fail |

- **The region layer rests on one cycle.** 2016 gains 9.5, and the other ten together gain 1.5. Without 2016 the gain is 0.4 standard deviations. The layer is better in 6 of 11 cycles, and it may take credit for errors that belong to states. Its size is 2.7 to 3.4 points.
- **The state layer improves its own score** and lets the seats by state be forecast slightly better, but the CRPS of the House total worsens by 1.07 standard deviations, where 1 is allowed. It loses in most cycles to 2014 and gains 7.7 in 2022 and 4.3 in 2024. Its size is 3.6 to 4.7 points.
- **The order matters.** On C1 without the regions, the state layer would have met every limit, with the House total worse by 0.99 standard deviations. That run is not the test that the rules ask for and decides nothing. The two layers partly stand in for each other, and these results cannot say which of them is the real one.
- **A narrower spread made the difference,** as the simulations suggested: on the five-cycle spread the same two layers scored 0.0 and -2.5 standard deviations.

The House model now has the three-cycle spread, the House-wide error and the region layer. `backtest_asof_b2_on_c1*` is the reference from here.

### The tails of House districts (C2, CM-6), written 2026-12-24 before any run

*Approved by the owner on December 24, 2026, before the shape was fitted on real results and before anything was scored.*

The simulation gives each district's own error a t shape with $\nu$ of 3.6 to 5.4 degrees of freedom. That number is fitted on polls of statewide races and not on House districts, whose tails were thinner in all ten cycles from 2006 to 2024 (SC-7). At a given SD, a fat-tailed curve puts more misses near zero and a few very far out, so its
80% range is narrow: 1.08 SDs either way at $\nu = 4$, against 1.28 for a normal curve. That is likely why 76.7% of competitive districts now fall inside their 80% range, close to the floor of 75%.

**The change.** The shape is fitted on House districts, as of each cycle, on the same residuals $u_i$ from the last three cycles that give the spread in C1:

```math
\nu_y = \arg\max_{\nu \ge 3} \sum_i \log f_\nu\big(u_i / \text{SD}(u)\big),
```

with $f_\nu$ the t density scaled to an SD of 1, and a normal curve as its limit when $\nu$ is large. The spread does not move. Only the district's own error takes the new shape: the national, House-wide, regional and polling errors keep theirs, and so do the Senate and the governors. With a spread of 6.1 points, the own part of the 80% range goes from 6.7
points either way at $\nu = 4.1$ to 7.5 at 10 and 7.9 for a normal curve.

The shortlist had a normal shape for C2. A fitted one takes its place. It becomes normal if the districts are, and it does not break when they are not:

| Simulated districts | Fitted shape passes | Normal shape passes | 80% coverage now, fitted, normal |
|---|---|---|---|
| Normal | 98% | 98% | 74%, 80%, 80% |
| t with 15 degrees of freedom | 86% | 65% | 75%, 80%, 81% |
| t with 8 | 65% | 10% | 76%, 80%, 82% |
| t with 5 | 14% | 0% | 78%, 80%, 83% |
| t with 4, where no change is needed | 4% | 0% | 80%, 80%, 85% |
| Normal, with 1% of districts missing by 3.6 SDs | 90% | 49% | 75%, 80%, 81% |
| Normal, with spreads that differ between districts | 74% | 20% | 76%, 80%, 82% |

*Share of 800 simulated histories in which the shape gains more than one standard deviation and is better in 8 of 11 cycles. The shape was fitted on 650 districts in each, where the real fit has about 390. With 390, the pass rate at 5 and 8 degrees of freedom is 8 to 12% and 61 to 68%.*

**The score** is the log density of each competitive district's miss less the cycle's mean miss, with each model scored under its own shape and the same spread. This is the score that C1 was first given. There it was wrong, because it held a shape that may not be right while the spread was being judged. Here the shape is what is judged, and the log
density of a forecast is highest on average for the true distribution.

*Two limits of this score, added after a review by a Neon agent and before the run.* First, it judges the shape well only if the spread is about right. With normal misses, a pass falls from 98% to 65% of the time when the spread is 10% too wide and to 3% at 20%, so a failure could also mean a spread that is still too wide. The reverse
error is smaller: with a true t of 4 degrees of freedom, C2 passes about 5% of the time or less at any spread within 20%. Second, the score gives the shape to the whole spread, although the regional part of it, 3 to 16% of the variance, is normal in the simulation. That flatters C2 slightly, so a pass close to the bar should be read with care.

**Rules.** The change is compared with the model after the region layer (`backtest_asof_b2_on_c1*`), over the same five seeds.

- The gain, pooled over districts, exceeds one standard deviation over redrawn cycles and is positive in 8 of 11 cycles. The bar is 1 because thinner tails passed on 1954 to 2004 (T6).
- The limits on harm are those of C1: log loss on competitive districts up by no more than 0.005, the CRPS of the House total no worse by more than one standard deviation, and the general rules 3 and 4.

**What has been seen.** SC-7's finding on 2006 to 2024 and the coverage above point toward thinner tails. T6 also reported that fat tails did better in 2026, a year with three misses of 25 to 29 points. If C2 fails, the statewide shape stays. This is the last change to the House in step C. The whole set is then compared with the original model, and 2026 is scored once.

### Results: the tails of House districts (C2), 2026-12-24

Run once, after the rules and the code were committed and reviewed. **C2 fails, and the statewide shape stays.** The gain is 0.000 for each district (SD 0.012) where more than one standard deviation was needed, and the fitted shape is better in 7 of 11 cycles, where 8 were needed. The limits on harm are all met.

| | 2004 | 2006 | 2008 | 2010 | 2012 | 2014 | 2016 | 2018 | 2020 | 2022 | 2024 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Statewide, degrees of freedom | 5.3 | 5.4 | 4.4 | 4.6 | 3.8 | 3.6 | 3.8 | 3.6 | 3.9 | 4.0 | 4.1 |
| Fitted on districts | 7.0 | 7.7 | 10.0 | Normal | Normal | Normal | Normal | Normal | 12.5 | 8.1 | Normal |
| Gain for each district | 0.00 | 0.00 | +0.03 | +0.04 | +0.02 | -0.08 | +0.04 | -0.04 | -0.05 | +0.03 | +0.02 |

- **What the districts showed before each election was thinner tails, often normal ones.** What the forecasts then met was not as thin: 2014, 2018 and 2020 each lose more than any cycle gains. The fit uses what the district model leaves over once the result is known, while a forecast also misses through its polls, its environment and seats that change in ways lean cannot see. That
  is a reading made after the result.
- **Coverage would have improved,** from 76.7% to 81.1% of competitive districts inside the 80% range. Coverage is a limit on harm and not the test, so it does not count for the change. The range stays somewhat narrow, inside the band that rule 3 allows.
- **The House total** would have been slightly worse, with the CRPS up by 0.07 seats (SD 0.12), and expected upsets would have gone from 207 to 222, where 182 occurred.

By the review's warning, a failure could also mean a spread that is still too wide. The coverage points the other way, since a spread that is too wide would hold too many districts and not too few.

This ends the changes to the House. The model keeps the last result against par, the corrected poll weight, the House-wide error, the three-cycle spread and the region layer, in `backtest_asof_b2_on_c1*`.

### The Senate's own shared error, the whole set, and 2026 (B4, CM-3; the end of steps A to C), written 2026-12-24

*Agreed by the owner on December 24, 2026, before the comparisons below were run.*

#### B4: closed without a run

The shortlist had a small error, about 1.5 points, that Senate races share with one another and not with the House. The Senate's whole shared error is already in the model: its SD, $\sigma_S$, is fitted on the mean miss of statewide polls, at 2.3 to 3.3 points. B4 would only say how much of it the House does not share:

```math
\sigma_S\, z \;\longrightarrow\; \sqrt{\sigma_S^2 - 1.5^2}\; z + 1.5\, u ,
```

with $z$ the national draw that both chambers share and $u$ one that is the Senate's alone. At $\sigma_S = 3.2$, the shared part goes from 3.2 to 2.8 points. No race and no seat total changes, only how the two chambers move together. There are two reasons not to test it.

- **Eleven cycles cannot show it.** The score that could see it is the joint density of the two chambers' mean misses. In simulated elections it passes a bar of one standard deviation 17% of the time if the error exists and 10% if it does not. At a bar of 1.5 the figures are 6% and 3%.
- **It would hardly matter.** The House's own errors (C, the regions and the polling miss) have already brought the implied correlation of the chambers' mean misses to 0.42. History gives 0.48 over 13 cycles, with a 95% interval from -0.10 to 0.81. B4 would make it 0.35. With the parameters of 2024, the chance that both chambers land
  above their medians goes from 22.8% to 22.0%.

It is closed as "cannot be tested", not as wrong. CM-8, which draws all offices together for 2028, sets the correlation between chambers and can return to it.

#### The whole set against the original model

SC-5's rule asks for this at the end: the whole set must show no harm. The set is the model of `backtest_asof_b2_on_c1*`. The original is the harness's default design, run again at five seeds so that both sides have the same scores. The limits are:

1. **House:** log loss on competitive districts up by no more than 0.005, the CRPS of the seat total no worse by more than one standard deviation over redrawn cycles, the share inside the 80% range within 75% to 85%, and the seat spread no more than 0.02 further from 0.25.
2. **Senate:** the same limits. One is already known to be broken: the seat spread moved by 0.022 with the fitted premium (A5), which the owner adopted as an exception. That exception stands and is not judged again.
3. **Governors:** no change, since nothing in the set touches them.

The gain in squared margin error, the winners called, the 80% seat ranges and the upset counts are reported beside them. Most parts of this comparison are known from the single steps, so it is a check on their sum and not a new test. If the House shows harm, nothing is adopted until the owner has decided.

#### 2026, once

The original and the final design each make the 2026 forecast through `backtest_2026.py`, with every parameter fitted on earlier cycles, and both are scored on the settled margins. The original's 2026 scores are already published: a log loss of 0.513 on 131 competitive districts and 0.347 on 16 Senate races.

- **Reported:** log loss, Brier score, squared margin error, winners called, coverage and the seat total's CRPS and 80% range, for both chambers, on the original's competitive races.
- **Nothing is retuned after it.** One cycle cannot confirm or reject a set of changes. A worse result in 2026 is a decision for the plan, as the adoption rule says.
- **2026 is not blind.** Several ideas came from it, and three districts that missed by 25 to 29 points are known to weigh on its spread. Two parts were found to do worse or better there beforehand: a House-wide error would have helped, since the House missed by 3 points beyond the national error, and the narrower spread will suffer from those
  three districts.
- **The code** is checked first on the forecast alone, which reads no result: the original design has to give the committed 2026 forecast to the last digit.

### Results: the whole set against the original model, 2026-12-24

**The House shows no harm. The Senate breaks only the limit already accepted with A5.** 2026 has not been scored.

| Competitive races, on the original's set | House, original | House, final | Senate, original | Senate, final |
|---|---|---|---|---|
| Log loss | 0.430 | 0.416 | 0.282 | 0.266 |
| Gain in squared margin error (SD) | | +13.5 (5.0) | | +33.1 (21.6) |
| Winners called | 703 of 874 | 714 of 874 | 140 of 158 | 139 of 158 |
| Inside the 80% range | 80.3% | 76.8% | 81.5% | 83.5% |
| Seat spread | 0.298 | 0.255 | 0.259 | 0.282 |
| CRPS of the seat total | 6.77 | 6.85 | 1.10 | 1.06 |
| Seat count in its 80% range, by its position in the simulated total | 7 of 11 | 8 of 11 | 8 of 11 | 9 of 11 |

- **The House gains on single districts.** Log loss falls by 0.015 (SD 0.009), better in 8 of 11 cycles, and the expected margins gain 2.7 standard deviations, in 9 of 11. From 2014 to 2024 alone the margins gain 1.4 standard deviations, and 411 winners are called, up from 400, of 481.
- **The seat total does not gain.** Its CRPS is worse by 0.07 seats (SD 0.16), which is within chance. The two repairs had cost it 0.4 seats, and the House-wide error and the narrower spread earned most of that back. The range is better placed by the seat spread, but 2010, 2012 and 2020 stay outside it.
- **Upsets** are closer to what the model expects: 207 expected and 182 seen, against 239 and 193 before.
- **2012 and 2020** are the cycles where log loss is clearly worse, by 0.043 and 0.024.

### Results: 2026, once, 2026-12-24

Scored once, after the code had reproduced the committed 2026 forecast of the original design. Nothing is retuned after it.

| Competitive races, on the original's set | House, original | House, final | Senate, original | Senate, final |
|---|---|---|---|---|
| Races | 131 | 131 | 16 | 16 |
| Log loss | 0.512 | 0.494 | 0.347 | 0.351 |
| Brier | 0.162 | 0.152 | 0.107 | 0.108 |
| Margin RMSE | 8.59 | 8.24 | 5.64 | 5.66 |
| Mean error | +6.6 | +6.2 | +4.7 | +4.7 |
| Winners called | 101 | 105 | 14 | 14 |
| Inside the 80% range | 65% | 67% | 81% | 81% |
| Democratic seats, 80% range | 222 to 245 | 218 to 255 | 15 to 22 | 15 to 22 |
| Democratic seats won | 258 | 258 | 22 | 22 |
| CRPS of the seat total | 19.7 | 15.8 | 2.07 | 2.08 |

*Averages over five seeds. The House total covers the 426 seats in the harness, and the Senate total its 31 races.*

- **The House improves on every main score.** Log loss falls by 0.018 and four more winners are called. The seat total's CRPS falls by a fifth, since the range reaches further, but the result is still outside it, by about 3 seats.
- **The Senate hardly moves.** The fitted premium is 2.9 points as of 2026, against the 2.0 assumed, and most of these races have polls.
- **The miss itself remains.** Democrats did 6.2 points better than forecast in competitive districts, against 6.6. In the published forecast, the national error accounted for 3.8 of the 6.4 points by which contested districts were missed (`src/postmortem/LESSONS.md`, lesson 3), and nothing in this set was meant to correct the direction of a miss.
- **This is one election and it was not blind.** The House-wide error was adopted partly because of what 2026 had shown. The gain agrees with the backtest and does not confirm it.
