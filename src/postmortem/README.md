# Post-mortem analyses

This folder holds analyses of the frozen 2026 forecast against the results, and of the historical data behind it,
for two planned pages: a 2026 post-mortem and a historical data exploration. Each script answers one question, reads
only frozen or committed data (`data/final/`, `data/interim/`, `data/scorecard/`), and writes one JSON to
`data/postmortem/`; some also write a CSV. Nothing here changes the forecast or the scorecard.

Run the scripts from the repo root with the project environment (see "Environment" in the README):

```powershell
python src/postmortem/whatif_environment.py      # ~1 min
python src/postmortem/house_2026_breakdown.py    # seconds
python src/postmortem/history_context.py         # seconds
python src/postmortem/state_error.py             # ~5 min; --no-sim skips the 2026 simulations
python src/postmortem/error_split.py             # ~5 min; --no-sim skips the Brier steps
python src/postmortem/lessons_checks.py          # ~1 min; stops if a stored number fails to reproduce
python src/postmortem/cross_cycle.py             # ~2 min; --check runs its checks on simulated results only
```

The findings below use the final scorecard of December 20, 2026, on which every race is called and every scored count
is settled. They were first written on November 8, 2026, from provisional counts, and all four scripts were rerun once
counting ended. "What changed with the final counts" lists the differences.

`frozen.py` holds the shared loaders: the frozen error structure (t degrees of freedom, region SD, lean-slope SD,
House national loading), each version's national inputs and race files, the scorecard, and `draw_wins()`, which
re-simulates races exactly as `forecast.simulate()` does, optionally with a state shock.

## Scripts

| Script | Page | Question | Output |
|---|---|---|---|
| `whatif_environment.py` | 2026 | How would the forecast have scored had the national environment been known? | `whatif_environment.json`, `.csv` |
| `house_2026_breakdown.py` | 2026 | Where did the House upsets fall: lean, state, seat type? | `house_2026_breakdown.json` |
| `history_context.py` | history | How unusual was 2026? How are Senate and House errors linked? Does approval change incumbents' protection? | `history_context.json` |
| `state_error.py` | both | Do districts in the same state share an error the model left out? What drives it? | `state_error.json` |
| `error_split.py` | 2026 | How does each chamber's error split in Brier and in margin terms? Which pieces of the bias adjustment cost what? Do 2026 House residuals cluster by state? | `error_split.json` |
| `lessons_checks.py` | 2026 | Which figures behind the lessons list hold under fixed definitions? | `lessons_checks.json` |
| `cross_cycle.py` | 2026 | Which 2026 findings recur in the ten earlier cycles, and which are the draw? | `cross_cycle.json` |

### `whatif_environment.py`

The script holds the shared national draw at `E - G` for each target environment `E` (explorer scale: national
House margin), re-draws region, slope and race errors, and rescores. The `forecast` rows reproduce the scorecard's
Brier, which checks the rescoring against the scorer. It also reports the chance each version gave to environments at
least that Democratic, and the coupling each version assumed, in Senate points per point of House environment.

### `house_2026_breakdown.py`

The script sets expected Democratic wins and upsets, that is, the sum of probabilities, against actual ones, by PVI
band, state and seat type, plus the R+2 to R+12 band by seat type and the Senate by seat type. The version is polls +
fundamentals.

### `history_context.py`

1. Midterms 1946-2022 ranked by the president's party's House margin, with approval and the change from the previous
   election; 2026's fundamentals inputs against the training range.
2. Cycle-level Senate polling miss against the generic-ballot miss (1998-2022), with Fisher-z intervals.
3. Senate polling miss toward the president's party against approval (2002-2022); House incumbency premiums for
   president's-party and out-party incumbents by cycle (2006-2024).

### `state_error.py`

The script starts from the residuals of House results (2006-2024) after region x cycle effects (the national
environment and the model's region layer), lean x cycle (the slope layer) and incumbency x cycle. From these it
estimates the state-cycle shared component by REML and by method of moments, with a placebo. Then come four tests and
a 2026 simulation (see the docstring). Mid-decade redraws are detected
from breaks in district PVIs and checked by hand (`MID_DECADE`, with the dropped artifacts listed).

### `error_split.py` (SC-3)

The rules below were written on December 20, 2026, and agreed with the owner before the script first ran. Three
gates had already passed on the frozen tables alone, without reading a 2026 result. First, the per-race pieces of
the bias-adjusted gap add up to the frozen difference in expected margins, to about 1e-14. Second, the constants on
the card match the frozen summaries. Third, `forecast.simulate()` run on the frozen tables reproduces the frozen
probabilities within the seed noise in `data/checks/sim_noise.json`. The card describes and adopts nothing; whether
any piece is kept is CM-7's. The output, `error_split.json`, is labelled as built after the election, and nothing is
written outside `data/postmortem/`.

1. **Chamber split, for all three versions:** The Brier half is the scorecard's existing split (`brier_attribution`
   in `scorecard.json`), copied as it is. The margin half applies the same Shapley rule to the mean squared error of
   the contested races with settled counts. With the layers in a set $S$ known, each race's error is
   $`e_i - \sum_{k \in S} \hat{\ell}_{ik}`$, where $`\hat{\ell}_{ik}`$ is layer $k$'s realized 2026 value for race $i$
   (national miss, region shock, slope times lean) from that version's residuals, as in `scorecard_margins.layers()`.
   Each layer is credited its Shapley share of the fall in mean squared error, and what is left with all three known
   is the race-specific part. No simulation is needed.
2. **The bias-adjusted gap, in pieces:** The pieces go in the card's order and accumulate, from polls and
   fundamentals to the bias-adjusted version. Each step is scored on mean error, RMSE and mean squared error, exactly
   from the frozen tables, and on Brier through `forecast.simulate()` on the frozen tables with that step's change.
   The Brier runs use 5 seeds (2026 to 2030) of 40,000 draws, with every step of a seed on the same draws, and report
   the mean and the range across seeds. The two ends are compared with the reported scores.
   - **House**, with shift $s = -2.55$, weights on polls $w_0 = 0.562$ and $w_1 = 0.747$, district weight on polls
     $w_d$ and $g = 0.783$ district points per national point:
     (1) the shift at the unadjusted weight, $\Delta\mu_d = (1 - w_d)  g  w_0 s$;
     (2) the higher weight, $\Delta\mu_d = (1 - w_d)  g  (w_1 - w_0)(G_{polls} + s - F)$;
     (3) the shift on district polls, $\Delta\mu_d = w_d s$ (70 districts);
     (4) the national SD from 2.98 to 2.26, which moves no expected margin, so its margin share is zero by
     construction.
   - **Senate**, with the lean term $b \cdot \text{lean}_i$ ($b = 0.082$) on the poll averages of the 25 races that
     carry it, and $\bar{L}$ the mean lean of those 25 (corrected below to 26):
     (1) the environment in the prior, $\Delta\mu_i = (1 - w_i) \Delta G$, with $\Delta G = -2.17$;
     (2) the tilt, $\Delta\mu_i = w_i  b (\text{lean}_i - \bar{L})$;
     (3) the level, $\Delta\mu_i = w_i  b  \bar{L}$.

   **Correction, December 20, 2026:** The count of 25 was wrong. The model gave the term to every polled race but
   Montana's three-way race, which makes 26. Michigan, at a PVI of 0, carries it at zero, and a test for a nonzero
   term missed it. The owner chose to report the split centred on the 26 races ($\bar{L} = -7.2$), with the 25-race
   split ($\bar{L} = -7.5$) beside it. The two give the same total and differ only in how it divides between the tilt
   and the level.
3. **State clustering in the House:** The residual is the polls and fundamentals version's error less the House
   national miss, the region shock and the slope times lean, using the layer values above. The statistic is the
   between-state sum of squares within regions, $`T = \sum_s n_s (\bar{r}_s - \bar{r}_{g(s)})^2`$, where $g(s)$ is the
   state's region. The residuals are shuffled within region 20,000 times (seed 20261220), and
   $p = (1 + N) / (1 + 20000)$, where $N$ is the number of shuffles with $T^* \ge T$. A state with at least two races is an outlier if its own two-sided
   permutation p-value for $`|\bar{r}_s - \bar{r}_{g(s)}|`$ is below 0.05. The main run uses the 162 contested races. A
   secondary run uses every House race with a settled margin that was not uncontested, with the same layer values.
   Each outlier is listed beside four measures: its mean weight on polls, its mean poll count, its mean lean, and
   whether Loyola's redistricting site lists a finalized 2025-26 plan for it (from OP-6's watch file, not checked by
   hand). These measures bear on three of the card's four explanations. The fourth, demographic swing, cannot be
   separated before DA-4 adds district demographics.
4. **Largest misses:** The 20 contested House races with the largest absolute error under polls and fundamentals,
   with poll count, weight on polls, prior, lean, expected and actual margin, and the residual after the shared
   layers.

### `lessons_checks.py` (SC-4)

The lessons list (`LESSONS.md`, SC-4) quotes only numbers that sit in a committed file. Two reviews of the final
scorecard on December 20, 2026 produced a set of figures from scratch computations, and this script recomputes them
under fixed definitions, so that the list can cite its output, `lessons_checks.json`.

The rules below were written on December 20, 2026, after those figures had been seen. They are therefore not blind.
They fix the definitions, but they cannot make the checks independent of the results, and every threshold marked
"chosen after the results" was picked by a reviewer who had already looked. The owner agreed the rules the same
day, before the script was written. The script describes and adopts nothing.
It reads committed files only, runs no simulation and writes nothing outside `data/postmortem/`. Every figure uses
the polls and fundamentals version unless a rule says otherwise, and a race's error is $e_i = a_i - \mu_i$, the
settled margin less the forecast's expected margin.

There are eight gates. Before any block is written, the script must reproduce these stored numbers from its own
frames, and it stops if one fails:

- the mean error of the contested races in each chamber (`margins.errors` in `scorecard.json`)
- the Senate slope of error on lean and its standard error (`margins.layers.slope.senate`)
- each chamber's share of races inside the 80% interval (`margins.layers.coverage.by_chamber_t_used`)
- the House residual error and forecast SD by poll count (`margins.by_polls.house`)
- the share of Senate pairs ordered correctly, for the forecast and for Cook's ratings (`margins.ordering.contested`)
- the poll audit's two Senate RMSEs, as frozen and with the probable gaps added (`margins.poll_audit_scores.senate`)
- the leave-one-out RMSE of each of the five fundamentals specifications (`all_1962_2022.top` in
  `data/final/fundamentals.json`)
- the House national loading $g = 0.783$ (`chosen.g_nat` in `data/final/house_structure.json`)

The output has ten blocks:

1. **Independent candidates:** The Senate set is the races whose Democratic side is an independent in the frozen
   table (`dside` is `I`: Idaho, Nebraska and South Dakota). The block lists each race's prior, poll average, poll
   count, weight on polls, expected margin, result and error. It then gives three figures with the three races and
   without them. The first is the mean and SD of the contested Senate errors. The second is the Senate slope of
   error on lean, with a third version that drops Idaho alone. The third is the change in squared error and in
   Brier from the lean term's tilt, summed from the per-race table in `error_split.json`. The House set is every
   race in which a candidate with the party code `I` in `candidates_house.csv` finished in the top two of the final
   count. Lines coded `O`, which include New York's and Connecticut's fusion lines, do not count. For each race, the
   block gives the expected margin, whether the seat was fixed, the scored margin and whether the race was in the
   contested set. For Alaska it also lists the polls in the frozen VoteHub snapshot from July 1, 2026, marking the
   ones the forecast matched and the ones that name the independent, and it gives the rank of Alaska's absolute
   error among the House races that were not fixed.
2. **Chamber scale:** With $E$ the error of the national House margin (`G_error`), the block gives $\bar{e}_S / E$
   for the Senate, with and without the three independent races, and $\bar{e}_H / E$ for the House, on the
   contested races and on all races that were not fixed. Beside them go the forecast's assumed values, the Senate
   and House points per point of environment in `whatif_environment.json`.
3. **The House's shared error:** The block splits the mean House error as $\bar{e}_H = g E + c$, on the contested
   races and on all races that were not fixed. For history it takes the district model's mean residual by cycle,
   given the true national vote, from `house_structure.json`: the SD of the ten in-sample values and of the ten
   leave-one-year-out values. It then gives $\sqrt{(g \sigma_G)^2 + \sigma_c^2}$, the shared House SD had that
   residual been drawn, with $\sigma_G$ the national SD the version used. Three descriptive cuts follow. In all
   three, lean is twice the PVI, in points of margin, and positive is Democratic.
   - **Loading by lean:** The frozen regression of margin on lean, national margin and incumbency
     (`house_history.csv`, contested races, 2006 to 2024) is refitted on the districts with a lean of 20 points or
     less in absolute value, that is, a PVI of 10 or less, and on the rest. Standard errors are clustered by year.
     The cut at 20 was chosen after the results. Cuts at 12 and 30 are reported beside it.
   - **2026 by lean:** The mean error less the all-district mean, in bands of lean with edges at -24, -16, -10, -4,
     4 and 16. These are the edges `state_error.py` uses for lean measured toward the wave, and the 2026 wave ran
     toward the Democrats, so the sign is unchanged. Standard errors are clustered by state. The set is the
     districts with both parties on the ballot that were not fixed, less Louisiana's 3rd to 6th and Alaska's seat,
     which blocks 8 and 1 cover.
   - **2026 by incumbency:** The error regressed on indicators for a Republican and a Democratic incumbent, with
     open seats as the base, on that set and on the contested districts with a PVI from R+2 to R+12, the band
     `house_2026_breakdown.py` uses. Standard errors are clustered by state.
4. **Spread by group:** There are four groups: contested Senate races with a Democrat on the Democratic side, the
   three independent races, unpolled contested House districts and polled ones. For each, the block compares the
   residual RMS $\sqrt{\text{mean}(r_i^2)}$ with the assumed race SD $\sqrt{\text{mean}(\sigma_i^2)}$, where
   $r_i = e_i - \bar{e}$ and $\bar{e}$ is the chamber's mean contested error, as on the scorecard. For the first
   group it also uses that group's own mean. It gives each group's share inside the 50%, 80% and 95% intervals by
   the scorecard's formula.
5. **Polled districts:** For the contested House districts with at least one poll, and those with two or more, the
   block gives the RMSE, the mean error and the SD of the error for the forecast, the plain poll average and the
   prior. It adds the correlation between the poll average's error and the prior's, and the number of winners each
   of the three called. The same figures are given for the Senate races with two or more polls, out of all 35 and
   not the contested races alone, with and without the independent races. No weight on polls is fitted to 2026.
6. **Fundamentals against polls:** Each of the five specifications is refitted leaving one election out, over the
   29 elections from 1962 to 2022 in `data/interim/fundamentals_dataset.csv`, and the five errors are averaged with the stored weights and signed toward the
   Democrats. The block gives the correlation of that error with the generic-ballot miss by cycle
   (`House-G-US` in `calibration.json`) over the 13 cycles from 1998 to 2022 and over the 7 midterms. It gives the
   RMSE of the polls, of the fundamentals and of the blend at the frozen weight on polls of 0.562. The 2026 misses
   of the three are copied from `national_inputs.json` and the scorecard.
7. **The national miss against each centre:** For each published version, $z_v = E_v / \sigma_v$, with $E_v$ the
   version's error on the national House margin and $\sigma_v$ the national SD it used. For the raw series, with
   $m_t$ the generic-ballot miss in cycle $t$ and $\bar{m}$ and $s$ the mean and SD of the 14 cycles from 1998 to
   2024 (`bias_confidence.json`), the block gives $t = (m_{2026} - \bar{m}) / (s \sqrt{1 + 1/14})$ and its
   two-sided p-value on 13 degrees of freedom, beside $m_{2026}$ over the zero-centred RMSE the unadjusted versions
   used.
8. **Scoring rules and count sources:** The block lists the House races whose scored margin differs by more than 5
   points from the margin on party vote totals, among races with votes for both parties. It gives the number of
   House margins that have both an official and a Wikipedia figure, the number that agree within 0.5 points and the
   exceptions. Both thresholds were chosen after the results. It also gives the number of certified House counts,
   the number of Senate states with a scripted official source, and Louisiana's row in the clustering run on all
   races in `error_split.json`. The clustering test is not rerun.
9. **Poll audit by race:** The change in each Senate race's squared error when the probable gaps are added, the
   four largest changes and their share of the total, the RMSE over 35 races with Idaho's change left out, and
   Mississippi's change when the blocklisted polls are removed.
10. **Direction and ordering:** The block counts races and Democratic wins against the expected number, by the
    forecast's Democratic probability, in bands with edges at 2%, 10%, 50%, 90% and 98%. The edges at 2% and 98%
    are the contested rule's. Those at 10% and 90% were chosen after the results. For the Senate ordering it
    counts the concordant, discordant and tied pairs for the forecast and for Cook's ratings on the contested
    races.

Four things the reviews computed are left out of the script on purpose, because each would be a fit to 2026 or a
first look at data another card has rules for. First, no weight on district polls is fitted to the 2026 results.
Second, no accuracy is computed by pollster or by sponsor, which belongs to DA-10. Third, the correlation between a
state's Senate polls and its House districts is not computed. Fourth, the largest misses are not read by district
demographics, which waits on DA-4. The last two go to the brainstorm (SC-5) as ideas. The best-fit environments are
not recomputed without the independent races, since that needs a simulation.

Every run of the script is reported in this README. The scratch figures from the two reviews are set beside the
script's in the results, and a difference between them is reported, not tuned away. A definition above changes only
with the owner's agreement, and the change is recorded with its date.

Two additions were made on December 20, 2026, after the third run, when a review of the draft lessons list found two
gaps. Both are reported as the fourth run. First, block 1 also reports Montana's three-way race, in which an
independent finished second and the Democratic nominee third. The forecast handled that race by its own rule
(`forecast.py:86`): the best candidate who is not a Republican against the Republican, on raw polls, with no prior.
Montana stays inside the 24 races "without an independent", since the frozen table codes its Democratic side as `D`,
and no set defined above changes. Second, block 10's House counts are restricted to the 417 races that were not
fixed. Rule 10 had not named the set, and the third run had counted the 18 fixed seats, which have no forecast to be
right or wrong. The owner accepted both additions on December 21, 2026, after seeing the fourth run.

A third addition was agreed on December 21, 2026: an outlier audit, in `outlier_audit.py`, which `lessons_checks.py`
runs and writes as its `outliers` block. A second look at the merged list had found that three districts drove two of
its lessons. The rule was fixed before the audit first ran as a scratch computation, and the owner agreed to it after
seeing those results. Each finding is written as a statistic whose sign carries the claim, and it goes through four
checks.

1. **Races:** Races are dropped one at a time, each time the one whose removal moves the statistic most toward zero,
   until the sign reverses.
2. **States:** Each state is left out in turn.
3. **Robust version:** Where one exists, the statistic is recomputed with medians, the median absolute deviation, a
   rank correlation or a Theil-Sen slope.
4. **Interval:** States are redrawn with replacement 2,000 times, which gives a 95% interval.

A finding is *fragile* if its sign reverses on dropping at most 5% of its races (rounded up), on leaving out any one
state, or under the robust version. It is *unresolved* if it is not fragile and its interval includes zero. Otherwise
it *holds*. A finding that holds does not depend on a few races. It may still be particular to 2026, since every race
shared one national environment. A claim that two things are equal comes out as fragile by construction, since a
statistic near zero changes sign easily. Findings that need a simulation or the full historical fit are not covered:
the House pieces of the bias adjustment, the seat totals, the best-fit environments and the state shock's size.

### `cross_cycle.py` (SC-7)

*Written December 21, 2026, and agreed with the owner that day after two reviews, before the script was written and
before 2026 was scored in the harness.*

Which of the lessons in `LESSONS.md` describe a fault in the model, and which describe the draw it got in 2026? This
script scores the same findings on the ten cycles from 2006 to 2024 and on 2026, all through the as-of harness, and
gives each one a label. It describes and adopts nothing.

**What had been seen when the rules were written.** These rules are not blind. A scratch pilot on December 21, 2026
had already scored most of these findings on the same ten cycles, against the published 2026 forecast. It found that
the spread in unpolled districts was too wide in all ten cycles, that House errors clustered by state in eight, and
that the House had a leftover error of about 2.4 points. It also found that the narrow spread in polled districts and
the plain poll average's lead did not recur, and that 87% of the bias adjustment's extra squared error was the
House's mean miss. The output marks these findings as confirming the pilot.

**2026 in the harness.** `src/model/backtest_2026.py` makes the forecast that the harness would have made for 2026.
BACKTEST.md, "2026 in the harness", gives its rules and compares it with the published forecast.

There are two kinds of finding, and they need different tests. A *fault* says that results did not behave as the
forecast said they would. A *comparison* says that one forecast scored better than another.

**Faults: the test.** Let $T$ be a finding written as a statistic that is larger when there is more of what the
lesson claims. For each cycle $y$, the polls and fundamentals forecast is simulated 10,000 times with the layers of
`backtest_asof.simulate()`, and $T$ is computed on each simulated set of results. The score is

```math
z_y = \Phi^{-1}(u_y), \qquad u_y = P(T_{sim} < T_{obs}) + \tfrac{1}{2} P(T_{sim} = T_{obs}).
```

In other words, $z_y$ says how unusual the finding was if the forecast was right. At $u = 0.50$, $z = 0$; at
$u = 0.95$, $z = 1.64$; at $u = 0.975$, $z = 1.96$. For pooling, $z_y$ is held to the range from $-3$ to $3$.

**Taking the miss out.** The same 10,000 draws are used three times. With $E$ the error on the national margin,
$\sigma_H$ the national SD, $\sigma_S$ the Senate's shared SD and $g$ the House loading, the three runs are:

- **Free:** the national error is drawn as the model draws it.
- **National error fixed:** the draw is set to the real $E$. The House moves by $g E$ and the Senate by
  $(\sigma_S / \sigma_H) E$.
- **Mean fixed:** each simulated set of results is shifted by a constant so that the chamber's mean contested error
  equals the real one. This also takes out the House's leftover error $c$ (lesson 3).

Findings about races are scored with the mean fixed, and findings about a whole chamber with the national error
fixed. The share of a finding that a run explains is
$`(\bar{T}_{fixed} - \bar{T}_{free}) / (T_{obs} - \bar{T}_{free})`$. An excess of 0.035 that falls to 0.003 is 91%
explained. For 2026, $g E = 3.84$ and $c = 2.60$ on the published forecast, so the two fixed runs can give different
answers. A constant shift does not change a statistic built on deviations from the mean, so for lessons 7 and 8 the
runs agree and the share is zero.

**Pooling the earlier cycles.** The $m$ earlier scores combine as $Z = \sum_y z_y / \sqrt{m}$, where $m$ is ten
unless a cycle has fewer than five races for that statistic. A fault that moves every cycle by $\delta$ SDs moves $Z$
by $\delta \sqrt{m}$: 1.6 at $\delta = 0.5$ and 3.2 at $\delta = 1$. A fault *recurs* if three conditions hold:

- $Z \ge 1.96$;
- $\sum_{j \ne y} z_j / \sqrt{m - 1} \ge 1.64$ for every cycle $y$ left out;
- the ten scores have $t \ge 1.83$, which guards against scores that vary more than the model allows.

It *reverses* if the mirror image holds.

**Labels for faults.** Each finding takes the first that fits, with $z$ standing for 2026's score.

1. **Standing fault:** it recurs, and $z > 0$. If $z \le 0$, the label is "recurs, but not in 2026".
2. **Reverses:** earlier cycles show the opposite.
3. **The national miss again:** 2026's score in the free run is at least 1, the national error explains at least half
   of the excess, and the score with the national error fixed is between $-1.64$ and 1.64. If only the run with the
   mean fixed meets the last two conditions, the label is "the House's leftover error again", which refers back to
   lesson 3.
4. **Particular to 2026:** $z \ge 1.96$, above all ten earlier scores before they are capped, and $Z < 1$.
5. **Within chance:** $z$ is between $-1.64$ and 1.64, and $Z$ between $-1$ and 1.
6. **Cannot tell:** everything else.

The table below shows how often each label comes up on simulated scores, with label 3 left out.

| True state | Standing | Recurs, not in 2026 | Reverses | Particular to 2026 | Within chance | Cannot tell |
|---|---|---|---|---|---|---|
| No fault | 0.6% | 0.6% | 1.2% | 1.9% | 62% | 34% |
| 0.5 SD in every cycle | 17% | 8% | 0% | 2% | 24% | 50% |
| 1 SD in every cycle | 68% | 13% | 0% | 0% | 1% | 18% |
| 2 SD in 2026 alone | 1% | 0% | 1% | 41% | 25% | 32% |
| 3 SD in 2026 alone | 1% | 0% | 1% | 69% | 6% | 22% |

So the test finds large faults and misses small ones. These rates assume independent cycles. The fits overlap, and a
correlation of 0.1 between cycles would raise the false rate for a fault that recurs from 1.2% to about 5%.

**A second reference.** One fault can pass for another. If the assumed spread is too wide, expected upsets are too
many, which hides an excess. If districts in a state share an error, the House's mean moves by more than the model
allows even when there is no leftover error of its own. In a simulated check, a state shock of 3.3 points made a
leftover error that did not exist look like a recurring fault 27% of the time. Lessons 3, 6 and 9 are therefore
scored a second time, with the race SD in polled and in unpolled districts rescaled to what that cycle showed, and
with a state shock of 3.3 points taken out of the race variance. If the label does not hold there too, it becomes
"cannot tell", and the output names the lesson it depends on.

**Definitions.** All faults use contested races, that is, races that any of the three versions gave strictly between
2% and 98% in the committed file. This set is the same in every simulation. With $a_i$ the result, $\mu_i$ the
expected margin and $\sigma_i$ the race SD, the error is $e_i = a_i - \mu_i$, and $r_i = e_i - \bar{e}$ takes out the
chamber's mean. "Toward the miss" means multiplied by $s$, the sign of the House's real mean error that cycle, held
fixed in the simulations. The finding in bold decides the lesson's label, and the others are reported beside it.

| Lesson | Finding | Statistic $T$ |
|---|---|---|
| 3 | **Size of the House's leftover error** | $c^2$, with $c = \bar{e}_H - g E$ |
| 3 | Leftover error in the direction of the national error | $c$ times the sign of $E$ |
| 4 | **The chambers do not move in the assumed ratio** | $(\rho \bar{e}_H - \bar{e}_S)^2$, with $\rho = \sigma_S / (g \sigma_H)$ |
| 4 | The Senate moves less than assumed | $s (\rho \bar{e}_H - \bar{e}_S)$ |
| 6 | **More House upsets than expected** | Upsets less $\sum_i \min(p_i, 1 - p_i)$, with $p_i$ from the committed file |
| 6 | Upsets run one way | Upsets toward the miss less upsets against it |
| 6 | Incumbents the miss ran against did worse than open seats | Coefficient on those incumbents in a regression of $s e_i$ on the two parties' incumbents and lean |
| 7 | **House errors cluster by state** | $`\sum_s n_s (\bar{r}_s - \bar{r}_{g(s)})^2 / \sum_i (r_i - \bar{r}_{g(i)})^2`$, with $g(\cdot)$ the region, after removing a fitted slope on lean |
| 8 | **Spread too wide, unpolled districts** | $-\ln \text{RMS}(r_i / \sigma_i)$ |
| 8 | Spread too wide, Senate | The same |
| 8 | Spread too narrow, polled districts | $+\ln \text{RMS}(r_i / \sigma_i)$ |
| 8 | House tails too fat | Excess kurtosis of $r_i / \sigma_i$, not bias-corrected |
| 8 | Senate errors rise with lean | Least-squares slope of $e_i$ on lean |
| 9 | **The forecast should have beaten the plain poll average by more** | RMSE of $e_i$ less RMSE of the poll average's error, polled districts |

**Comparisons.** For these, each cycle gives one difference $d_y$, signed so that the claim is positive. The claim
*recurs* if $d_y > 0$ in at least 8 of the 10 cycles and their mean has $t \ge 1.83$. It is *reversed* if the mirror
image holds, and otherwise it cannot be told. With no real difference, 3% would recur; if one or two cycles dominate,
it could be about 11%, so the differences are listed by cycle. The nine comparisons are:

- **Lesson 2:** the bias-adjusted version less polls and fundamentals, on **House Brier**, House squared error, and
  the same two in the Senate. The first draft tested these as faults. That was wrong, because a forecast that is
  right cannot reveal that another one is worse: a wrong shift of 2 points raised Brier in a simulation, and its mean
  $z$ was zero.
- **Lesson 9:** the prior's RMSE less the forecast's, in polled districts.
- **Lesson 10:** $|E|$ for the polls alone less $|E|$ for the blend with fundamentals.
- **Lesson 14:** polls only less polls and fundamentals on Brier, in each chamber, and the forecast's Kendall tau-b
  with the Senate results less lean's.

For lesson 2, the change in squared error splits exactly. With $\delta_i$ the bias-adjusted margin less the other,

```math
\frac{1}{n} \sum_i (e_i - \delta_i)^2 - \frac{1}{n} \sum_i e_i^2
= \overline{\delta^2} - 2 \bar{\delta} \bar{e} - 2 \, \text{Cov}(\delta_i, e_i),
```

which are the size of the shift, the miss and the pattern across races. With a uniform shift of $-2$, the first term
is 4, and the second is 0 at $\bar{e} = 0$ and 24 at $\bar{e} = 6$. The miss term is divided again into $g E$ and
$c$. Each Brier gap is also recomputed with the results moved by $-g E$ and by $-\bar{e}$. If the House Brier claim
does not recur and moving the results by $-g E$ removes at least half of 2026's gap, lesson 2 is "the national miss
again". The Senate's lean term is zero before 2012, so its comparisons are also given for 2012 to 2024.

**The leftover House error.** Lesson 3 gives three explanations for $c$. Over the ten cycles, $c$ is regressed on the
forecast environment $G$ and the national error $E$ together. If the loading is too low, $c$ should follow the
national margin $G + E$, so the two slopes should be equal. If $c$ responds to the error alone, the slope on $G$
should be zero. The same regression is run on unpolled districts, where the loading acts in full. It is not run
against the House's mean miss, because $c$ is part of that miss. With ten cycles and two slopes, the regression may
well not separate the explanations, and 2026 is only set beside its prediction interval.

**Not tested.** Lesson 1 is the national miss itself, so each version's $E / \sigma$ is only listed by cycle. Lesson
5 concerns races that the harness leaves out. The three closest earlier races are Kansas in 2014, Utah in 2022 and
Nebraska in 2024, and the output lists their poll averages and results. Lessons 11, 12 and 13 are facts about the
code, the poll sources or the scores. Each chamber's seat count is placed in its simulated distribution with the
national error fixed, without a label.

**Carrying a label over to the published forecast.** The 2026 statistics are computed again on the published
forecast, simulated the same way from its own tables, on the races that both cover. The output flags any finding
whose 2026 score there has the other sign or differs by more than 1. The flag changes "the national miss again",
"particular to 2026" and "within chance" to "cannot tell", since those rest on 2026. It does not change a label that
rests on the ten earlier cycles.

**Limits.** There are five.

- Five of the ten cycles are midterms. Each finding is also pooled over those five, and a label is marked if the two
  pools have opposite signs.
- The harness is not the published model. Its weight on district polls is about 0.67, against about 0.46 in the
  published fit. Its spread in unpolled districts is fitted on the five latest cycles while that spread was falling,
  so a spread that is too wide may be that lag and not the design.
- The state shock behind lesson 7 was estimated on the same cycles, so recurrence there confirms little.
- Every finding was picked because it stood out in 2026, so 2026's own scores are too high, and "particular to 2026"
  is the label most exposed to that. The earlier cycles' scores do not have this problem.
- With 14 faults and 9 comparisons, chance alone would produce about 0.2 recurring faults and 0.3 recurring
  comparisons.

**Checks before any score is read.** The harness reproduces the committed forecasts exactly, which needs Jacobson's
file. The simulation reproduces each race's committed win probability within 0.02. On simulated results, each
statistic's $u$ is uniform in all three runs. `cross_cycle.py` itself reads committed files only and writes
`data/postmortem/cross_cycle.json`.

## Findings

- **National environment:** Every version scores best in the House at about D+15 and in the Senate at D+11 to D+14.
  One national draw cannot fit both: the model moved Senate races 0.83-1.45 points per point of House environment,
  but in 2026 House districts moved more than Senate races.

  **Correction, December 20, 2026:** In margin terms the two chambers moved almost alike. The Senate's mean
  contested error is 6.06 without the three races that had an independent on the Democratic side, against 6.44 in
  the House. Per point of error on the national House margin, the Senate moved 1.24 against an assumed 1.11, and
  contested House districts 1.31 against an assumed 0.78. The scale that did not fit is therefore the House's. The
  best-fit environments above were not recomputed without the three races. The figures are in "Checks for the
  lessons list (SC-4)" below.
- **Chamber coupling:** The model treated the Senate and House national errors as perfectly correlated. Historically
  the cycle-level correlation is 0.48 (13 cycles; 95% interval -0.10 to 0.81) and 0.13 in midterms (7 cycles). A
  lower correlation changes the joint distribution (explorer, House-and-Senate outcomes), not single-race
  probabilities.
- **Extreme environment:** About D+14.5 puts 2026 with 1958, 1974 and 1982, not with 1994 or 2010, which were both about
  R+7, although 2010 had the biggest swing from the previous election. 2026 approval (35.6) and gas prices (+29%) were
  outside the fundamentals training range. The polling calibration starts in 1998, so no comparable polled midterm
  exists.

  **Correction, December 20, 2026:** The range above is the midterms' alone (approval from 38.9 to 67.2), which is
  the set `history_context.py` checks. The forecast fitted the fundamentals on every election from 1962 to 2022
  (`forecast.py:122`), in which approval runs from 29.6 to 67.2, so 35.6 was inside the range the model was trained
  on. Gas prices were outside both sets, at +29.3% against a maximum of +25.5%. A review for SC-4 found the
  difference.
- **Where the House missed:** There were 29 upsets against 22.2 expected, all to Democrats. The excess is in R+2 to
  R+12 seats and mostly Republican incumbents: in that band they lost 26 of 86 against 11.5 expected (open seats 10 of
  32 against 7.2). In North Carolina, 8 of 11 contested seats went to Democrats against 2.1 expected.
- **State-level shared error (history 2006-2024):**
  - There is a state-cycle shock of about 3.3 points (3.0-3.6 by subset), which accounts for 11-17% of district
    residual variance and 21-36% since 2016. The placebo gives 0.7. The model's region shock was 0.48.
  - **The rising share is the district error shrinking, not the state shock growing.** The state SD has no upward
    trend (2006-2014: 1.6-4.9; 2016-2024: 2.1-3.8), while the district-specific SD fell from 11.0 (2006) to 4.5-4.7
    (2022-2024), alongside the incumbency premium (about 20 points in 2006, about 4 in 2022). These SDs come from a
    richer fit over all contested districts, so they are not comparable with the model's district SD of 7.4
    (competitive districts only, 2016-2024, simpler fit). Whether that 7.4 is too wide is a separate question; the
    2026 coverage check (87% of the 162 contested House races inside their 80% intervals) suggests it may be.
  - **Not a new-map effect:** The shock is smaller in the first cycle under a new map (2.6) than later (4.2).
    Mid-decade redraws give 1.4 against 2.4 for other states in the same years (8 cases).
  - **Not a band effect:** The shock is no larger in states with many lean-but-not-safe districts (3.7 against 3.7).
    District residual SD does not rise in that band either.
  - **A wave nonlinearity instead:** In wave years (|national| >= 5: 2006, 2008, 2010, 2014, 2018), near-even
    districts and those leaning modestly against the wave move 1-2 points further toward it than a linear swing;
    districts deep on either side move less. The effect is strongest for incumbents of the party the wave runs
    against (+1.3 to +1.7, about 1 SE each).
  - **Weakly shared across offices:** The House shock correlates with the same state's Senate result residual at
    r = 0.22, and with the governor residual at 0.09. The Senate polls' own miss correlates about as weakly (0.17), so
    statewide polls carry little signal for the state's House districts.
  - **Persistent:** A state's shock correlates 0.37 with its next cycle's (0.39 on the same map, 0.28 across a
    redraw). Carrying 0.4 x last cycle's shock forward cuts the state-shock error by 18% out of sample.
  - **2026:** Adding a 3.3 state shock leaves Brier unchanged and the seat range 1 seat wider with the environment
    as forecast, or 2 seats wider with it fixed at D+15. With the environment fixed at D+15, North Carolina's result
    goes from 1-in-770 to 1-in-40, or 1-in-13 with a 5-point shock. North Carolina stays a tail event.

## Deferred until counting ends

Both items extend the history, which should include 2026, so they waited for the final scorecard. Counting has now
ended, so either can go ahead. After each, rerun all four scripts.

1. **Popular-president midterms and 2026 in the House history:** `data/interim/house_history.csv` covers 2006-2024,
   and every midterm in it had approval 38.9-44.9. Extend it back to 1998 (Clinton, 64) and 2002 (Bush, 67) with the
   collector in `src/model/house_structure.py` (Wikipedia House pages by year), and forward to 2026. That is the only
   way to test whether approval changes how incumbents and chambers respond to the environment.
2. **Map-type coding:** Code who drew each state's congressional map in each cycle (partisan legislature, commission,
   court), and add `map_type` to `state_error.py`. The coding is manual and needs checking by hand. It would test
   whether the state shock or the wave nonlinearity is larger under partisan maps, which the redraw and lean-band
   proxies could not show.

## Error splits and the bias adjustment (SC-3)

These results come from `error_split.py` under the rules set out above. They describe the forecast and adopt
nothing. There were five runs on December 20, 2026, and every one is reported here.

1. A run without the simulations, to test the script. It showed the chamber split, the margin pieces, the
   clustering test and the largest misses.
2. The full run, with the Brier pieces.
3. A one-seed diagnostic outside the repo, to find which Senate races carried the tilt's opposite effects on the
   two scores.
4. A second full run after four changes, each prompted by the first results: the 26-race centring above; a per-race
   Senate table in the output, so that the figures quoted below come from the committed file rather than the
   diagnostic; base rates beside the largest misses; and a check that the error parameters `forecast.py` reads equal
   the frozen ones. Compared with the second run, only the Senate tilt and level changed. Every other number in the
   output came out identical.
5. A third full run after a code review by a Neon agent, which found that the 25-race variant applied its tilt and
   level to Michigan as well. That moved Michigan by +0.58 and then -0.58, which cancel at the end but split the
   total wrongly between the two steps. The run also extends the parameter check to the region map. Only the
   25-race figures changed; the rest agree with the fourth run to within 1e-14, which is floating-point rounding.

- **The two scores weigh the layers differently:** For polls and fundamentals in the House, the national miss of
  6.44 points accounts for 45.7 of the 71.7 points of mean squared margin error, or 64%, but only 0.030 of the
  0.127 Brier score, or 24%. The race-specific part is the reverse, at 41% of the squared error and 83% of Brier. The reason
  is in the scores themselves. A shared miss of $m$ adds roughly $m^2$ to every race's squared error, but it moves a
  race's Brier term $(p_i - y_i)^2$ only where it flips a winner or pushes $p_i$ across a large part of its range.
  Most House races sat far enough from even that a 6-point miss toward the Democrats changed no call. In the
  Senate the national miss takes a similar share of both scores, 50% of squared error and 57% of Brier, since more
  of its contested races were close.
  The other two versions show the same pattern. Region and slope are small in both scores, and negative in Brier,
  which means that knowing them would have made the score slightly worse.
- **The bias-adjusted gap is almost all national:** The race-specific Brier is 0.106 to 0.107 in the House under
  all three versions, and 0.038 to 0.039 in the Senate. What separates the bias-adjusted version from polls and
  fundamentals is the national layer: 0.063 against 0.030 of House Brier, and 0.057 against 0.041 in the Senate.
- **House pieces, in the card's order:** The four pieces add 0.0345 to the Brier score, against a reported gap of
  0.0347. Each figure is the mean across five seeds, and no seed's piece differs from it by more than 0.0001. The
  district change in each piece is $\Delta\mu_d$:
  1. the shift at the unadjusted weight, $(1 - w_d) g w_0 s = -1.12$ points in an unpolled district: +0.0115
     Brier and +13.3 in mean squared error;
  2. the higher weight on polls, $(1 - w_d) g (w_1 - w_0)(G_{polls} + s - F) = -0.58$ in an unpolled district:
     +0.0064 Brier and +7.6;
  3. the shift on district polls, $w_d s$, from $-0.72$ at $w_d = 0.28$ to $-1.13$ at $w_d = 0.44$ in the 70 polled
     districts. Of these, 55 are among the scored contested races, with weights of 0.41 to 0.44, so they moved by
     $-1.04$ to $-1.12$: +0.0153 Brier and +6.0;
  4. the narrower national spread, which moves no expected margin: +0.0013 Brier and no change in squared error.

  In this order, the third piece costs the most Brier although it moves the fewest districts. The pieces are
  cumulative, so each is scored on top of the ones before it, and a different order would credit them differently. The polled districts were the close
  ones, so a 1-point move there shifts probabilities near 50%, where Brier is most sensitive.
- **Senate pieces, in the card's order:** The three pieces add 0.0154, against a reported gap of 0.0159. The
  difference is Monte Carlo noise in the two ends, which reproduce the reported scores to within 0.0003 each.
  1. The environment in the prior, $(1 - w_i) \Delta G$ with $\Delta G = -2.17$, adds +0.0030 Brier and +7.4 in
     squared error. It is small in polled states because $1 - w_i$ averaged 0.15 there.
  2. The lean term's tilt, $w_i b (\text{lean}_i - \bar{L})$ with $b = 0.082$ and $\bar{L} = -7.2$, adds +0.0041
     Brier but lowers the squared error by 2.8. Its margin gains come from safe seats, where results landed even
     further toward the state's lean than the forecast had. Idaho's squared error fell by 35.2, with 36 points of
     Republican lean, and Illinois's by 27.6, with 12 points of Democratic lean. Neither Brier term moved by more
     than 0.003, since their probabilities sat at about 0.06 and 0.97. Its Brier costs come from red-leaning states
     that Democrats won, each pushed further toward the Republican. South Carolina's probability fell from 0.34 to
     0.30, which cost 0.049 in its Brier term, and Mississippi's from 0.15 to 0.13, which cost 0.038. These figures
     are five-seed means from the per-race table in `error_split.json`.

     **Correction, December 20, 2026:** Idaho is not a safe seat in the sense this paragraph implies. Its Democratic
     side was an independent, whose one poll ran far ahead of the result. Of the 76.4 points of squared error the
     tilt removed over the 27 races, 56.2 came from the three races with an independent: Idaho, South Dakota and
     Nebraska. Over the other 24 the tilt lowers the mean squared error by 0.84 and raises Brier by 0.0056.
  3. The level, $w_i b \bar{L} = -0.59 \times w_i$, adds +0.0083 Brier and +4.1 in squared error. It is a uniform
     move toward the Republicans in a year when Democrats outran their polls.

  Centred on 25 races instead, the tilt adds +0.0041 Brier and lowers the squared error by 2.9, and the level adds
  +0.0082 and +4.1. The two centrings differ in the fourth decimal of Brier.
- **House residuals cluster by state:** After the national miss, region shocks and slope, the between-state sum of
  squares is 2,009 on the 162 contested races. No shuffle of residuals within region out of 20,000 reached it
  ($p < 0.0001$), and the same holds on all 417 races with a settled margin that were not uncontested. Six states
  stand out among the contested races. Each figure below is the gap between a state's mean residual and its
  region's mean, the state included. Florida's 21 races ran 5.1 points more Republican than their region's mean,
  and New York's 11 ran 4.0 points more Republican. New Jersey's 4 races ran 8.6 points more Democratic, Texas's 23
  ran 3.1, Indiana's 2 ran 6.3 and North Carolina's 11 ran 3.3, the last with $p = 0.04$. Measured against the
  rest of the region alone, the gaps are larger for states that make up much of their region: New York's is 7.6
  (11 of the Northeast's 23 races) and Florida's 6.9. The p-values are the same either way, since one gap is a fixed
  multiple of the other. With 25
  states holding two or more contested races, about 1.3 would fall below 0.05 by chance, so one or two of the six
  may be noise. North Carolina, close to the line, is the likeliest. In the run on all 417 races, 13 states are
  outliers against about 2.2 expected by chance.

  **Correction, December 20, 2026:** Louisiana is one of the 13, and its place is at least partly an artifact of how
  four of its six races are scored. The detail is under "Scoring rules and count sources" in the SC-4 checks below.
- **The four explanations, as far as the data go:** Three of the six states, Florida, Texas and North Carolina, have
  a finalized 2025-26 plan on Loyola's redistricting site, which is consistent with a wrong lean on redrawn lines.
  The redrawn states do not move one way, however: Florida went toward the Republicans, Texas and North Carolina
  toward the Democrats. Of the 20 largest district misses, 15 are in states with such a plan, against half of all
  162 contested races, and 16 had no polls, against two-thirds of all contested races. Were the 20 misses drawn
  at random from the 162 contested races, 15 or more in such states would happen about 1.5% of the time, and 16 or
  more unpolled about 12% of the time. Misses in one state are not independent, so the first figure likely overstates
  how unusual the concentration is. New Jersey and New York, on unchanged maps, moved in opposite directions within
  one region. That looks more like a
  state shock, or like candidates, than like anything in the lean. Too much weight on a stale lean prior does not
  single out the outliers: their mean weight on polls, 0.08 to 0.22, is close to the 0.14 of all contested races,
  so nearly every contested House race rested mostly on its prior. Demographic swing cannot be separated from the
  others until DA-4 adds district demographics.
- **Same-state correlation and the scores:** As the card notes, a state layer would change seat ranges and joint
  outcomes, not per-race Brier. The clustering result bears on CM-2, not on these scores.

Checklist item d, writing these results into the lessons list, was done under SC-4. They are lessons 2, 7 and 13
of [`LESSONS.md`](LESSONS.md).

## Checks for the lessons list (SC-4)

These results come from `lessons_checks.py` under the rules set out above. They describe the forecast and adopt
nothing, and the lessons drawn from them are in [`LESSONS.md`](LESSONS.md). There were four runs on December 20, 2026 and two more on December 21.

1. The first run stopped at the gates and wrote nothing. Five comparisons failed for two reasons, both in how the
   script read its inputs. It took the Senate margins from `scorecard.json`, which holds them to two decimals, and it
   took the poll audit from the copy inside `scorecard.json`, which lists 28 of the 35 races. No block had been
   computed. The script now reads `margins_senate.csv` and `poll_audit.json`.
2. The second run passed all 23 comparisons behind the eight gates and wrote `lessons_checks.json`.
3. The first two runs used the machine's own Python. A third, in the project's environment, wrote an identical file.
4. A fourth run followed the two additions recorded under the rules: Montana's row in block 1, and block 10's House
   counts on the 417 races that were not fixed. Block 10's House counts changed, and nothing else in the output did.
5. A fifth run on December 21, 2026 added the outlier audit. The other blocks did not change.
6. A sixth run the same day added four figures that the corrected list quotes: the poll audit's gross fall and rise and
   the four races' share of the fall, and the interval and leave-one-cycle-out range of the fundamentals'
   correlation. Nothing else changed.

Of the 79 scratch figures from the two reviews, 72 agree with the script at the precision they were quoted to. The
seven that differ are listed in the `scratch` block of the output. Three are rounding in the last digit. The other
four are these:

- The residual RMS of the 24 Senate races without an independent is 3.21 about their own mean. The scratch figure,
  3.28, was their SD with a divisor of 23, which block 1 also reports.
- The standard error on Republican incumbents from R+2 to R+12 is 1.01, not 0.99, since the script's clustered errors
  carry a small-sample correction that the scratch computation did not.
- All 214 Democratic favourites among the House races with a forecast won. The scratch figure was 235, and the set
  behind it could not be reconstructed. With the 17 seats fixed as Democratic the count is 231.
- Beyond 2% and 98%, 276 calls across the two chambers were right. The scratch figure, 294, counted the 18 fixed
  House seats.

The standard errors on the 2026 lean bands are clustered by state, as the rules say, and are larger than the simple
ones a review had quoted.

- **Independent candidates:** The three Senate races with an independent on the Democratic side are the only
  contested Senate races with a negative error. In each, the poll average sat far above the prior and the result fell
  back toward the prior. With $\mu_i = w_i \cdot \text{poll}_i + (1 - w_i) \cdot \text{prior}_i$, Idaho's one poll at
  $-6.2$ carried $w = 0.69$ against a prior of $-28.4$, which gave $\mu = -13.1$; the result was $-25.5$. South
  Dakota's four polls averaged $-13.2$ against a prior of $-22.4$ and a result of $-21.0$. Nebraska's four averaged
  $-1.8$ against $-12.4$ and $-6.0$. The prior's own errors in the three were $+2.9$, $+1.4$ and $+6.3$. The mean
  contested Senate error is 4.59 with the three races and 6.06 without them. The Senate slope of error on lean is
  0.155 (SE 0.067) with them, 0.012 (SE 0.051) without them and 0.084 without Idaho alone. Of the 76.4 points of
  squared error that the lean term's tilt removed, 56.2 came from the three races. Over the other 24 the tilt lowers
  the mean squared error by 0.84 and raises Brier by 0.0056.
- **Independents in the House:** Four races had an independent in the top two. In Alaska the forecast matched the
  Democratic nominee, who finished third, and so averaged the three August polls that listed him, at $-65.9$. The frozen snapshot held nine polls in the window, all of which named the independent, and five were
  two-candidate polls of the independent against the Republican, from $-14.0$ to $-2.0$. The forecast's expected
  margin was $-23.8$ and the scored margin $-2.7$. That error of 21.1 is the sixth largest of the 417 races that were
  not fixed, in a race the contested rule left out at a probability of 0.3%. California's 6th, which the forecast
  handled as a special case, missed by 4.9. Massachusetts's 1st and Pennsylvania's 3rd were fixed as Democratic, and
  Democrats won both.
- **Montana:** The Senate had a fourth race in which an independent was the main challenger. In Montana the
  independent finished second and the Democratic nominee third, and the forecast used its rule for three-way races:
  the raw poll margin of the best candidate who is not a Republican, at a weight of 1 and with no prior. Its six polls
  averaged $-12.4$ and the result, scored against the independent, was $-10.4$, an error of $+2.0$. The other 23
  races with a Democrat on the Democratic side missed by 6.24 on average. Montana's polls understated the
  independent by 2.0. In the races with two or more polls and no independent on the Democratic side, the polls understated the Democratic side by 5.4 on average, or 5.6 without Montana itself, and in the three
  two-candidate races they overstated the independent by 4.2 to 19.2. Montana's prior missed by only 0.1.
- **Chamber scale:** With $E = 4.90$ the error on the national House margin, the Senate races without an independent
  moved $6.06 / 4.90 = 1.24$ points per point of $E$, against an assumed 1.11. Contested House districts moved
  $6.44 / 4.90 = 1.31$ against an assumed 0.78, and all districts that were not fixed moved 1.09. The Senate's mean miss was 0.94 of the contested House's, where the forecast assumed 1.41.

  **Correction, December 21, 2026:** These ratios are not responses to the national error, as this paragraph first
  implied. They divide each chamber's whole miss by $E$, and part of the House's miss, the term $c$ below, would be
  there at $E = 0$. Unpolled contested districts would have missed by 2.4 points with the national margin known
  exactly.
- **The House's shared error:** The mean House error splits as $\bar{e}_H = g E + c$. On the contested races that is
  $6.44 = 0.783 \times 4.90 + 2.60$, and on all races that were not fixed $5.36 = 3.84 + 1.52$. The simulation draws
  only the first term. In history the district model's mean residual by cycle, given the true national vote, has an SD
  of 1.73 in sample and 1.55 leaving each year out, over ten cycles. Had it been drawn, the shared House SD would have
  been $\sqrt{(0.783 \times 2.98)^2 + 1.55^2} = 2.80$, not 2.33, and the miss on all districts 1.9 SDs, not 2.3. The 2026 value of $c$ on all districts, 1.52, is about one SD of that series.

  **Correction, December 21, 2026:** The in-sample 1.73 comes from the version of the district fit that holds the
  national slope at 1, not from the fit the forecast used. The 1.55 is from the free fit and stands.
- **Loading by lean:** Refitted on history, the national loading is 0.94 (SE 0.09) in the 1,906 district-elections
  with a lean of 20 points or less, and 0.61 (SE 0.05) in the 1,846 beyond it. The cut at 20 was chosen after the
  results. At 12 the two are 0.93 and 0.71, and at 30 they are 0.86 and 0.56, so the direction does not depend on the
  cut. With ten clusters, the standard errors are rough.
- **2026 by lean and by incumbency:** On the 411 two-party districts, near-even districts ran 1.7 points (SE 1.7)
  more Democratic than the mean error of 5.41, and districts leaning 4 to 16 points Democratic ran 2.1 (SE 1.1) less.
  No band differs from the mean by two standard errors. Democratic incumbents ran 2.2 points (SE 0.8) worse against
  the forecast than open seats did, and Republican incumbents 0.7 (SE 0.9) worse for their party. In the contested
  districts from R+2 to R+12, Republican incumbents ran 1.7 (SE 1.0) worse than open seats.
- **Spread by group:** The residual RMS is 3.5 against an assumed race SD of 7.5 in the 24 Senate races without an
  independent, all of which fell inside their 80% intervals. It is 12.4 against 8.3 in the three independent races.
  In the House it is 5.1 against 7.4 in the 107 unpolled contested districts, with 90% inside 80%, and 6.2 against 5.7
  in the 55 polled ones, with 82% inside 80% but only 38% inside 50%.
- **Polled districts:** In the 55 polled contested districts the RMSE is 10.88 for the prior, 9.18 for the forecast
  and 8.09 for the plain poll average. The three called 35, 38 and 38 winners. In the 27 with two or more polls the
  RMSEs are 11.63, 9.38 and 7.39, and the winners called 17, 18 and 22. The poll average's error and the prior's
  correlate at 0.57. The prior's errors have an SD of 7.8 in the polled districts, against a residual RMS of 5.1 in
  the unpolled ones, where the prior is the forecast. The polled districts missed by more because they are the
  districts in which the prior is weakest, not because the polls misled. In the 24 Senate races with two or more polls the forecast and the plain poll average are level, at 6.31
  and 6.38.

  **Correction, December 21, 2026:** The last reading above rests on three districts, California's 22nd and Texas's
  15th and 28th. Without them the prior's error SD in polled districts is 5.3, the RMSEs are 8.20, 6.92 and 6.68, and
  the residual RMS is 4.1 against an assumed 5.7. On the median absolute deviation, polled and unpolled districts are
  level at 5.4 and 5.3 with nothing left out.
- **Fundamentals against polls:** Over the 13 cycles from 1998 to 2022, the fundamentals' leave-one-out error and the
  generic-ballot miss correlate at 0.05, and at $-0.10$ over the 7 midterms. The RMSEs are 3.97 for the polls, 4.35
  for the fundamentals and 3.06 for the blend at the frozen weight, against the 2.98 the forecast assumed for the
  blend. In 2026 the fundamentals missed by 4.09 and the polls by 5.53, in the same direction. One cycle in which both
  miss the same way does not contradict a correlation near zero.
- **The national miss:** $z_v = E_v / \sigma_v$ is $5.53 / 3.97 = 1.39$ for polls only, $4.90 / 2.98 = 1.65$ for
  polls and fundamentals and $7.08 / 2.26 = 3.13$ for the bias-adjusted version. Against the 14 misses from 1998 to
  2024, which have a mean of $-3.09$ and an SD of 2.45, the 2026 miss gives $t = (5.53 + 3.09) / 2.54 = 3.40$, with
  $p = 0.005$ on 13 degrees of freedom. The miss was unremarkable for a forecast centred on the polls and far in the
  tail of one centred on the historical bias.
- **Scoring rules and count sources:** Louisiana's 3rd and 4th are scored at $-44.9$ and $-43.6$, on the top
  Democrat against the top Republican in fields with several of each. On party totals both are $-25.5$, close to the
  forecasts of $-28.9$ and $-27.1$. The 5th and 6th are scored on the December runoff where Wikipedia holds the first
  round. Louisiana is one of the 13 outlier states in the clustering run on all races, at $-6.6$ with $p = 0.009$, so
  at least that one is partly an artifact of the rule. Of the 115 House margins with both an official and a Wikipedia
  figure, 111 agree within 0.5 points. The others are the two Louisiana runoffs, Alabama's 5th, where the two totals
  differ by exactly 10,000 votes, and New York's 5th. A scripted official source was found for 8 of the 17 Senate
  states tried. In `margins_house.csv`, 49 House counts carry a certified flag; the scorecard's tally of sources
  lists 48 as official and certified.
- **Poll audit by race:** Adding the probable gaps lowers the summed squared error over the 35 Senate races by 358.
  Idaho accounts for 139 of that, Louisiana for 85, Rhode Island for 70 and Kentucky for 61, together 99.4%. Louisiana
  and Kentucky had no polls in VoteHub and Idaho had one. With Idaho's change left out, the RMSE is 6.81, not 6.51.
  Removing the blocklisted polls raises the RMSE from 7.26 to 7.34, since the fabricated polls happened to pull
  Mississippi toward its result.
- **Direction and ordering:** Every miss went one way. Among the 417 House races with a forecast, all 214
  Democratic favourites won, and 29 of the 203 Republican favourites lost. Districts given a Democratic chance of 2%
  to 10% went Democratic 9 times in 71, against 3.4 expected. Beyond 2% and 98%, all 276 calls across the two
  chambers were right. In the Senate ordering,
  the forecast got 328 of 351 pairs right and 23 wrong. Cook's ratings got 291 right and 8 wrong, with 52 tied, and
  the scorecard's measure counts a tie as half. The 93.4% against 90.3% is therefore an effect of the ties. On tau-b,
  which adjusts for them, Cook is at 0.874, the forecast at 0.869 and lean alone at 0.761.

- **Outlier audit:** Of 34 findings, 19 hold, 10 are fragile and 5 are unresolved. The scratch run that came first had 38
  findings; four that no lesson uses were left out here, and the verdicts agree on all but one. The bias-adjusted
  version's worse squared error in the Senate moved from unresolved to holding, with the lower end of its interval at
  $+0.3$ in place of $-0.3$, so it is borderline. The two chambers' misses, the House's leftover error, the
  bias-adjusted version's worse Brier and the state clustering all hold. The clustering's $p$ stays below 0.001 without
  the nine largest residuals and is 0.016 without Florida, its highest value on leaving out one state. The findings on
  polled districts, upsets and incumbents mostly do not hold. Three districts, California's 22nd and Texas's 15th and
  28th, carry 25% of the House's squared error about its mean and all of its excess kurtosis.

## The findings on earlier cycles (SC-7)

`cross_cycle.py` was run on December 21, 2026, under the rules above. Which 2026 findings are faults in the model?
Three lessons have a deciding finding that recurs in earlier cycles, none is particular to 2026, and the rest cannot
be told. The figures below are from `cross_cycle.json`, on the harness forecast, with 152 contested districts and 24
Senate races in 2026.

| Lesson | Deciding finding | Earlier cycles | 2026 | Label |
|---|---|---|---|---|
| 2 | Bias-adjusted version worse, House Brier | Worse in 7 of 10, $t = 0.5$ | +0.030 | Cannot tell |
| 3 | The House's leftover error | $Z = 3.8$ | $z = 3.5$ | **Standing fault** |
| 4 | Chambers off the assumed ratio | $Z = 2.3$, $t = 1.7$ | $z = 2.0$ | Cannot tell |
| 6 | More House upsets than expected | $Z = -3.7$ | $z = -2.6$ | Cannot tell, depends on lesson 8 |
| 7 | House errors cluster by state | $Z = 6.5$ | $z = 2.8$ | **Standing fault** |
| 8 | Spread too wide, unpolled districts | $Z = 8.3$ | $z = 3.3$ | **Standing fault** |
| 9 | Plain poll average ahead of the forecast | $Z = 1.3$ | $z = 2.2$ | Cannot tell |

Four of the secondary findings also have a clear answer. Incumbents the miss ran against did worse than open seats,
which is labelled a standing fault ($Z = 2.9$). The narrow spread in polled districts *reverses*: in earlier cycles
that spread was too wide ($Z = -2.8$). So do the fat House tails ($Z = -6.6$). And the leftover error runs in the
direction of the national error ($Z = 3.7$).

**The national miss.** The idea behind this card was that several findings may be the national miss again. For lesson
2, that holds only if the miss includes the House's leftover error. In 2026 the bias-adjusted version's extra squared
error in the House was 24.1 points: 2.6 from the size of the shift, 11.7 from the national error, 9.6 from the
leftover error and 0.3 from the pattern across races. Taking the national error out removes 41% of the Brier gap,
which is under the bar of half, and taking out the House's whole mean miss removes 96%.

Lesson 6 is closer to the national miss. There were 10.7 more upsets than expected, and the national error alone
would add 7.6, or 71%. Against the second reference, this finding does earn "the national miss again". Against the
first it reverses, since a spread that is too wide expects too many upsets in the earlier cycles. The two disagree,
so the label is "cannot tell".

Lesson 4 was scored with the national error fixed. The run with the mean fixed says nothing about it, because its
statistic is built from the two chamber means. Read literally, the rule for label 3 would have called it "the House's
leftover error again" for that reason alone, so that share is left empty. The reading itself appears right for 2026:
once the national error is taken out, the Senate's mean miss is 0.1 points and the House's is 3.0.

**The leftover error.** Its SD is 2.4 points over the ten cycles, and it was 3.0 in 2026. With the environment and
the national error in one regression, the slope on the error is 0.66 (95% interval 0.05 to 1.27) and the slope on the
forecast environment 0.15 ($-0.08$ to 0.39). The two do not differ conclusively ($p = 0.08$), and the first depends
on single cycles. Its interval includes zero when any one of seven of the ten cycles is left out, and without 2010
the slope is 0.42. The line would have put 2026 at 5.0. So the three explanations in lesson 3 remain open.

**Seats.** The leftover error matters for the seat ranges. With the national error fixed at the real one, the House
count still fell outside its 80% range in 5 of 11 cycles (2010, 2018, 2020, 2024 and 2026), where about 2 are
expected. The Senate count did so in 2 of 11.

**What worked.** The forecast beat the prior alone in polled districts in 10 of 10 cycles, and it ordered the Senate
races better than lean did in 10 of 10. The fundamentals improved the national margin in 7 of 10 and the Brier score
in 5 (House) and 6 (Senate), which cannot be told from no gain.

**Where two of the faults may come from.** After the scores were read, we added a block to the script that is not in
the agreed rules and decides no label (`after_the_fact`). It was extended after a review of these results.

- **Spread:** There appear to be two causes. The assumed SD is fitted on districts forecast within 15 points, but the
  contested set reaches into safer seats, where errors are smaller. On districts within 15 points, the real SD was
  0.87 of the assumed one from 2006 to 2014 and 0.69 from 2016 to 2026. In the later cycles the main cause appears to
  be the five-cycle window, since a fit on the last cycle alone gives 0.73. Another 6% comes from errors shared by a
  whole cycle, which the fit counts as spread between districts. The published forecast used the same fit.
- **Incumbents:** From 2006 to 2024 they did worse than open seats whether the miss ran against them (1.7 points on
  average) or for them (2.4 points). That pattern suggests a premium that lagged, since the assumed one fell from 23
  points in 2006 to 4.5 in 2026. But the averages hide large swings, and in 2024 and 2026 incumbents did worse only
  where the miss ran against them. A wave effect cannot be ruled out. The label is also a near thing: $t$ is 1.98
  against a bar of 1.83, and falls as low
  as 1.56 when one cycle is left out.

**The tails.** The forecast gives House districts the t distribution fitted on statewide races. Its excess kurtosis
averages 4.4 in the simulations for 2026, an average pulled up by a few extreme draws. In the earlier cycles the real
figure ran from $-0.4$ to 1.3. In 2026 it was 5.8, which is lesson 8's three districts. This finding was not in the
lessons list.

**What to keep in mind.** There are four points.

- The checks in the rules passed for every deciding finding. Two secondary findings have a small tilt, because the
  direction of the miss is read from the same results: "the Senate moves less than assumed" scores 0.18 too high per
  cycle, and "upsets run one way" scores too high unless the whole miss is taken out. Neither decides a label.
- On the published forecast, the leftover error scores 2.1 in 2026 where the harness gives 3.5, a gap that the rules
  flag. Its label rests on the earlier cycles and stands. The flag also marks two secondary findings, the leftover
  error's direction and the Senate slope. Two others have midterms that disagree in sign with all ten cycles: the
  Senate's spread and the direction of upsets.
- Maine's 2nd was dropped, since it was decided in ranked-choice rounds.
- Lessons 3, 7 and 8 confirm what the pilot had already shown on the same cycles, and lesson 7's shock was first
  estimated on them.

## What changed with the final counts

The rerun on December 20, 2026 moved the 2026 numbers and none of the history. The House findings now rest on 162
settled contested races rather than 23, and the Senate on 35 rather than 18. The results that rest on history alone
read only data from before 2026, so the chamber correlation, the state shock and its tests and the wave nonlinearity
did not change.

- **Best environment:** the Senate's best fit rose by one point in every version, to D+11 to D+14. The House stayed at
  D+15.
- **Realized environment:** the House vote margin is D+14.5 on 434 of 435 districts, up from D+12.8 on 153. It still
  sits with 1958, 1974 and 1982, and 2010's swing is still the largest.
- **House upsets:** 29 against 22.2 expected, up from 25 against 20.4. The four new upsets went to Democrats, as all
  the earlier ones did, and the pattern by band and seat type is unchanged.
- **North Carolina:** 8 of 11 contested seats to Democrats against 2.1 expected, where 7 seats had been counted
  before. The chance under a fixed D+15 environment with no state shock is 1 in 770, against 1 in 700 before.
- **Coverage:** 87% of contested House races fell inside their 80% intervals, down from 91% of 23. The intervals
  still look too wide, though by less.
- **Seat range:** a 3.3 state shock widens the 80% seat range by 1 seat with the environment as forecast, the same
  as before. The earlier "2 seats" was the figure with the environment fixed at D+15.

## Candidate model changes these point to

1. A state-level shared House error (SD about 3.3), plus a state intercept carried from the previous cycle.
2. Separate Senate and House national errors with a correlation well below 1.
3. A nonlinear response to the environment: competitive and modestly-opposed districts move more in waves, and
   incumbents of the party the wave runs against are protected less.
4. A wider national SD when fundamentals inputs fall outside their training range.
