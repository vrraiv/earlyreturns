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
   $e_i - \sum_{k \in S} \hat{\ell}_{ik}$, where $\hat{\ell}_{ik}$ is layer $k$'s realized 2026 value for race $i$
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
   between-state sum of squares within regions, $T = \sum_s n_s (\bar{r}_s - \bar{r}_{g(s)})^2$, where $g(s)$ is the
   state's region. The residuals are shuffled within region 20,000 times (seed 20261220), and
   $p = (1 + N) / (1 + 20000)$, where $N$ is the number of shuffles with $T^* \ge T$. A state with at least two races is an outlier if its own two-sided
   permutation p-value for $|\bar{r}_s - \bar{r}_{g(s)}|$ is below 0.05. The main run uses the 162 contested races. A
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
"chosen after the results" was picked by a reviewer who had already looked. The script describes and adopts nothing.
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

## Findings

- **National environment:** Every version scores best in the House at about D+15 and in the Senate at D+11 to D+14.
  One national draw cannot fit both: the model moved Senate races 0.83-1.45 points per point of House environment,
  but in 2026 House districts moved more than Senate races.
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

Checklist item d, writing these results into the lessons list, belongs with SC-4, which starts that list.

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
