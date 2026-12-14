# Early Returns (formerly polling2026): 2026 Midterm Forecast, Data Collection Plan

_Written November 1, 2026. Election Day is Tuesday, November 3, 2026._

> **Status (2026-11-01 evening):** First forecast built. See `FORECAST.md`. Source notes from collection:
> - VoteHub stopped tracking the generic ballot and approval after June 2026. Those inputs come from Wikipedia's aggregator tables instead (DDHQ, FiftyPlusOne, NBC, RCP, Silver Bulletin, and others).
> - BLS flat files return 403 to scripts. State unemployment comes from FRED `<ST>UR` instead, and state income from FRED `<ST>PCPI` / `<ST>OTOT`.
> - MEDSL Dataverse downloads now require a guestbook form (personal details), so it was not used. Past results come from 538 `raw_polls.csv` actuals.
> - Wikipedia's 2026 House page provides 2026 PVI for all 435 districts on the new lines.
> - The live site https://earlyreturns.vikramrai.com is served by the Cloudflare Worker `earlyreturns` and rebuilt on every push to `main`. Both were `polling2026` until SI-9 on November 23, 2026. The headline models are unadjusted and bias-adjusted (see `src/model/bias_decay.py`).
> - Keys in `.env` (`fec_api_key`, `bea_api_key`) are loaded by `src/collect/common.py:env_key`.

## Goal

Forecast 2026 U.S. House and Senate outcomes (seat totals plus per-race win probabilities) with two models:

1. **Polls-only:** race polls, generic ballot, and district partisanship. The House needs a structural baseline because district polls are sparse.
2. **Polls + fundamentals:** model 1 plus national and state economic conditions, presidential approval, incumbency, candidate quality, and money.

Backtest both on the 2018 and 2022 midterms, then score them against the 2026 results.

## Timing (the hard constraint)

The election is about 48 hours away. Pollsters stop releasing and some averages freeze or disappear after Election Day, so the 2026 polling snapshot comes first. Everything historical can wait.

| Phase | When | Work |
|---|---|---|
| **0: Snapshot** | **Now (Nov 1–2)** | Pull and timestamp all 2026 polls, approval, generic ballot, FEC totals, expert ratings, candidate lists |
| 1: Historical | Nov 2–3 | 2018/2022 polls, results, ALFRED economic vintages |
| 2: Fundamentals | Nov 2–3 | National and state economics for 2018, 2022, and 2026; incumbency; district lean on the new maps |
| 3: Model | Nov 2–3 (quick version) / after (full version) | Polls-only model, then polls + fundamentals, with a backtest |
| 4: Score | After Nov 3 | Ingest 2026 results; Brier score, log loss, seat error |

The decision needed from the owner is whether to make (a) a quick pre-election call by November 3, or (b) a properly built model scored against the 2026 results afterward. Phase 0 is the same either way.

## Sources

Each status is as of November 1, 2026. "Verified" means the coding agent fetched the source and checked its contents, "reachable" that it responds but the coding agent did not inspect the contents in detail, and "unverified" that it was not tested.

### Polling

| Data | Source | Access | Status | Notes |
|---|---|---|---|---|
| 2026 Senate, governor, generic ballot, Trump approval polls | VoteHub API `https://api.votehub.com/polls` | JSON, no key | **verified** | About 6,050 polls, latest ending 2026-10-30. Fields: pollster, dates, sample size, population (lv/rv/a), sponsors, internal/partisan flags. Includes 547 generic-ballot and about 1,000 Trump approval polls. **Primary 2026 source.** |
| 2026 averages: generic ballot, Trump approval, possibly Senate races | **Silver Bulletin** (Nate Silver's Substack). The closest current analog to 538. | Browser (Chrome) using your own login if posts are paywalled; check whether any CSVs are published | unverified | Primary **benchmark** and averaging reference for the current cycle. Polls-only output should be compared against it. Raw poll lists may sit behind a subscription. |
| 2018, 2020, 2022, 2024 Senate polls (full cycle) | 538 `senate_polls_historical.csv` via the Wayback Machine (2025-02 snapshot) | CSV (`web.archive.org/web/<ts>id_/...`) | **verified** | 2,016 polls for 2018 and 2,089 for 2022. Full 538 schema (pollster rating, methodology, population, partisan, race_id). 538 itself is shut down; `projects.fivethirtyeight.com` now redirects to ABC News. |
| 2018/2022 House district polls, generic ballot, presidential approval | 538 `house_polls_historical.csv`, `generic_ballot_polls_historical.csv`, `president_approval_polls_historical.csv` via Wayback | CSV | Wayback snapshots exist; contents unverified | Same schema as the Senate file |
| Final-21-day polls with actual results, 2018/2022 | 538 GitHub `pollster-ratings/raw_polls.csv` | CSV, raw.githubusercontent | **verified** | Includes `margin_actual`. Useful for estimating polling error by race type and for house effects. |
| Historical generic-ballot topline | 538 GitHub `congress-generic-ballot/generic_topline_historical.csv` | CSV | reachable | |
| 538 pollster ratings | 538 GitHub `pollster-ratings/pollster-ratings-combined.csv` | CSV | reachable | Frozen at 2024; usable as pollster-quality weights |
| 2026 House district polls | VoteHub (check for a House poll type); Wikipedia race pages | API / page scrape | unverified | Expect sparse coverage. Wikipedia has no single 2026 House or Senate polling page; polls are on per-race pages. |
| Cross-check aggregates | RealClearPolling, DDHQ/The Hill, NYT | Browser | RCP returns **403** to scripts | Use only as a benchmark; their terms limit scraping. Use Chrome manually if needed. |

### Results (training targets)

| Data | Source | Access | Status |
|---|---|---|---|
| House returns 1976–2024 by district | MEDSL, Harvard Dataverse `doi:10.7910/DVN/IG0UN2` | Dataverse API | **verified** (`1976-2024-house.tab`) |
| Senate returns 1976–2024 by state | MEDSL, Dataverse `doi:10.7910/DVN/PEJ5QU` | Dataverse API | **verified** (`1976-2024-senate-state.tab`) |
| 2026 results | AP/state SOS pages, Wikipedia; MEDSL later | Scrape after Nov 3 | Phase 4 |

### Economics

| Data | Series | Source | Status |
|---|---|---|---|
| National: unemployment, real GDP growth, real disposable personal income per capita, CPI inflation, consumer sentiment, gas price | `UNRATE`, `A191RL1Q225SBEA`, `A229RX0`, `CPIAUCSL`, `UMCSENT`, `GASREGW` | FRED keyless CSV `fred.stlouisfed.org/graph/fredgraph.csv?id=…` | Endpoint **verified** with `UNRATE` (through 2026-09); the other series IDs are unverified |
| **As-published vintages** for the 2018/2022 backtest | Same series with `vintage_date=` | ALFRED `alfred.stlouisfed.org/graph/alfredgraph.csv` | **verified** |
| State unemployment (monthly) | LAUS `la.data.3.AllStatesS` | BLS flat files (requires a User-Agent with contact email) | reachable (HTTP 200 with UA; 403 without; contents not inspected) |
| State personal income (quarterly) | BEA SQINC | BEA API (key) or FRED state series (e.g. `CAPI`) | unverified |
| State inflation | None exists | Use the 4 Census-region CPIs or metro CPIs | **No state-level CPI.** This is a known gap. |

### Other factors

| Factor | Source | Status |
|---|---|---|
| Presidential approval (Trump 2026; Trump 2018; Biden 2022) | VoteHub (2026), archived 538 approval file (2018/2022), Gallup | VoteHub verified |
| Candidates, incumbency, open seats | FEC API `api.open.fec.gov` (DEMO_KEY works; rate-limited) plus Wikipedia retirement lists | **verified** (685 Senate candidates for 2026) |
| Fundraising (receipts, cash on hand, outside spending) | FEC API `/candidates/totals`, `/schedules/schedule_e` | endpoint verified |
| District partisanship (presidential vote by district) | The Downballot / Daily Kos Elections district data; Dave's Redistricting | unverified |
| Mid-decade redistricting | Wikipedia "2025–2026 United States redistricting" lists passed plans in **TX, CA, MO, NC, UT, OH, VA, FL, TN, LA, AL** | Must confirm each map is in effect for 2026 (litigation, the VA referendum, *Louisiana v. Callais*) |
| Senate map | Wikipedia: 33 regular seats + **Florida special + Ohio special** = 35 races | Verify the final ballot list |
| Candidate quality | Prior elected office (hand-coded from Wikipedia/Ballotpedia) | Manual |
| Special-election swing, 2025–26 | Wikipedia / The Downballot special-election tracker | unverified |
| Expert ratings (Cook, Sabato, Inside Elections) | Sites, via Chrome | **Benchmark only, not a model input** |

### API keys the owner needs to get (the coding agent cannot create accounts)

- **FEC:** DEMO_KEY works for light use; a free key from api.data.gov raises the rate limit.
- **BEA:** free key, only if using the BEA API for state income.
- **FRED:** not needed for CSV downloads, only for the JSON API.

Store keys in a `.env` file. Add `.env` to `.gitignore` and never commit it.

## Data design

- **Race key:** `cycle|state|office|district` (for example, `2026|TX|H|28`, `2026|OH|S|special`). Never join on district number alone; numbers point to different places after redistricting.
- **Raw is immutable:** `data/raw/<source>/<YYYY-MM-DD>/…`, with the retrieval timestamp and URL in a sidecar `manifest.json`.
- **Polls schema, all cycles:** `poll_id, race_key, pollster, sponsor, partisan, internal, start_date, end_date, sample_size, population (lv/rv/a), mode, candidate, party, pct`. 538 and VoteHub map onto this schema.
- **Race-format edge cases:**
  - Independents, for example in the Nebraska Senate race: add a `caucus_with` field so the control math counts them correctly.
  - CA and WA top-two generals: same-party races have no D/R margin.
  - ME and AK ranked-choice voting: model the final-round result.
  - Runoffs (GA in December; check LA): the Election Night result may not be final.
  - Uncontested House seats in MEDSL: flag them, then exclude or impute before fitting district lean.
- **No look-ahead in the backtest:** 2018/2022 fundamentals use ALFRED vintages as of about October 1 of each year, and only polls with `end_date` before that cycle's cutoff.

```
data/raw/        untouched downloads, dated
data/interim/    normalized to the common schema
data/processed/  model-ready race tables
src/collect/     one script per source
src/model/       polls_only.py, fundamentals.py, simulate.py
notebooks/       exploration and backtests
```

## Modelling notes

- **Two midterms cannot fit a fundamentals model.** Fit the national midterm-swing equation (seat or vote change vs. approval, real income growth, and the president's party) on 1946–2022 midterms. Use 2018 and 2022 as holdout tests, not as the training set.
- **House:** district vote = district lean (new lines) + national environment (generic ballot, polls-only; generic ballot blended with fundamentals in model 2) + incumbency + candidate quality, with district polls blended in where they exist.
- **Senate:** weighted poll average per race (recency, sample size, pollster rating, house effects, LV adjustment), shrunk toward a prior (state lean + national environment, plus fundamentals in model 2).
- **Simulation:** correlated errors (national + regional + race) estimated from 2018/2022 poll-vs-result misses (`raw_polls.csv`). About 10,000 draws produce seat distributions and control probabilities.
- **Python:** only 3.14 is installed. Some scientific packages may not ship 3.14 wheels yet, so create a 3.12 or 3.13 venv if installs fail.

## Browser use

Use direct downloads and APIs wherever possible. Use Chrome only for sources with no export: expert ratings, RCP cross-checks, and some Wikipedia tables if the API parse falls short. Keep that use light, given aggregators' terms of service.

## Immediate next steps (Phase 0)

1. `src/collect/votehub.py`: snapshot all VoteHub polls to `data/raw/votehub/2026-11-01/`.
2. `src/collect/fec.py`: 2026 House and Senate candidates and totals.
3. Snapshot the Wikipedia Senate race list, retirements, and redistricting status.
4. Snapshot Silver Bulletin's current averages and expert ratings via Chrome (benchmarks).
5. Pull the archived 538 historical poll files and MEDSL results (stable, but quick).


## Election week

**Morning of November 3 (before 6 pm ET): final forecast.** Run `python src/run_all.py --final`. It refreshes all data,
re-estimates everything, builds the site with a "Final pre-election forecast" banner, copies every model output to
`data/final/` (frozen for scoring), commits, tags `final-forecast-2026`, and pushes. Then confirm the Cloudflare build
started. `run_all.py` refuses to run after 23:00 UTC on November 3, when polls are closing and Wikipedia fills with partial results.

**After results settle: scorecard (not built yet).** Score the frozen `data/final/` forecasts against results:
- Senate: Brier score and log loss per race, face value vs. adjusted; which races each version got wrong.
- House: seat-total error vs. the 95% range; district-level Brier for the competitive seats.
- National: actual House popular vote vs. the generic-ballot average, that is, this year's polling miss vs. the -2.55 /
  -1.56 shifts the adjusted model assumed. Did the adjustment pay off?
- Results source: Wikipedia race tables once settled, with the vandalism guard on, cross-checked against state certifications
  for close races; MEDSL later.
- Publish as a "Scorecard" tab on the site.
- Also score the off-site pocket scenarios in `data/final/pocket/` (not published): `pocket_senate_wide_shift` (the dropped -1.56 Senate-wide shift on top of Bias-adjusted) and `pocket_full_historical_bias` (full -2.93 on all polls). Did dropping the Senate-wide shift help or hurt?

## After the scorecard: post-mortem, model rework, governors, special elections (added November 8, 2026)

As updated on November 17, 2026, the rework has no fixed date; being ready early for a special election is a
nice-to-have. Two dates are fixed: a first presidential primaries model by May 2027, if that track goes ahead, and the
electoral college model and every other model frozen by May 2028. The work is organized into nine tracks in
`planning/`, where `plan.js` holds the story cards and `workplan.html` is the tracker page (see `planning/README.md`).

**1. Finish the scorecard.** Counting and certification run into December (California certifies last). The
post-mortem's 2026 numbers are provisional until then.

**2. Post-mortem analyses** (`src/postmortem/`, outputs in `data/postmortem/`). The questions, methods and findings so
far are in `src/postmortem/README.md`. Two site pages are planned once the scorecard is final: a 2026 post-mortem and a
historical data exploration. Two tasks are deferred until counting ends, so that 2026 is included: extending the House
history to 1998/2002 (popular-president midterms) and 2026, and coding each state's map type by cycle.

**3. Model rework** (candidate changes in `src/postmortem/README.md`). There are four candidate changes. The first is a
state-level shared House error plus a carried-forward state intercept. The second correlates the Senate and House
national errors well below 1, which is better framed as national errors grouped by measurement: statewide polls for
Senate and governors, and the generic ballot and district structure for the House (see item 4). The third is a wave
nonlinearity, in which competitive and modestly-opposed districts swing more and incumbents of the party the wave runs
against are protected less. The fourth is a wider national SD when fundamentals inputs leave their training range.
Each is estimated and backtested on 2006-2024 first, with 2026 added as a held-out check once final, so the work does
not wait for certification. Upgrades follow the README section "Upgrading packages or Python" (a branch, and
`check_frozen.py` against the frozen forecast).

**4. Governors (next cycle).** The plan is below. Design on history now, run the model on the pre-election
November 3 snapshot, and score it against 2026 once certified.

*What the data already says* (computed November 8, 2026, from `data/final/bias_race_level.csv`, 256 governor and 328
Senate races with final-three-week polls, 2002-2022, and `data/final/calibration.json`):

| | Governor | Senate |
|---|---|---|
| Weight on polls vs a lean + environment prior (within cycle) | 0.95 (SE 0.02) | 0.87 (SE 0.05; matches `prior_weight.py`) |
| Result on state lean (within cycle): slope, R² | 0.50, 0.27 | 0.96, 0.57 |
| Residual SD, lean only / polls only | 18.6 / 6.9 | 16.4 / 6.8 |
| National polling miss SD by cycle (all / midterms) | 3.3 / 3.1 | 3.4 / 2.8 |

- Polls carry almost everything in polled races; partisanship is a weak guide, so unpolled races need a wide prior.
- The cycle-level governor polling miss correlates 0.89 with the Senate miss and 0.57 with the generic-ballot miss
  (13 cycles). Within a state and cycle, after national misses, governor and Senate misses correlate 0.34 (159 pairs).
  Errors group by what was measured (statewide polls vs the generic ballot and district structure), not by office.
- 2026 coverage (VoteHub, November 3): 31 of 36 races polled, 25 with 3+ polls since September 1. The unpolled races
  are AR, HI, ID, OK and WY. The snapshot also has 2025 Virginia (53) and New Jersey (39) governor polls: off-cycle races with known results.

*Model*
1. **Races and candidates:** a collector for Wikipedia's 2026 gubernatorial overview (nominees, incumbents, term
   limits, status), on the Senate collector's pattern. Alaska (top-four, ranked choice) and serious independents are
   handled like Montana's Senate race: best non-Republican minus Republican.
2. **Poll average:** generalize `pollavg.senate()` by poll type (VoteHub `poll_type` "governor", state in `subject`).
   Same sponsor shifts, population weights and decay, after checking whether the pollster effects, estimated mostly on
   Senate and generic polls, hold for governor polls.
3. **Prior:** estimated on governor results history from lean (expect a slope near 0.5, not 1), environment,
   incumbency, and possibly the previous governor margin (candidate and brand persistence), and tested against
   lean-only. It matters mainly for the five unpolled races and the thinly polled ones; the poll weight is
   re-estimated for governors (expect about 0.95).
4. **Errors:** two national factors, correlated about 0.5: a statewide-poll factor shared by Senate and governor
   races (correlation about 0.9) and the generic-ballot/House factor. This is the same change as the chamber-coupling
   fix in item 3 (group national errors by measurement, not by chamber). To these are added a state-level component
   shared by a state's governor and Senate races (about 0.34), the House state shock, and fat tails as now.
5. **Outputs:** P(win) per race, Democratic governorships (mean, range), a Governors tab on the site.

*Backtest*
- 2018 and 2022, pseudo-prospective on `backtest.py`'s pattern (538 raw polls include governor races through 2022).
- 2025 Virginia and New Jersey: off-cycle, so it also tests the environment estimate special elections will need.
- 2026: hold it out. Freeze the governor design on history first, run it on the November 3 snapshot, and score once
  after certification. Nobody has looked at 2026 governor results with this model in mind, so this can be a genuine
  out-of-sample test, but only if the design is fixed before the results are scored.

*Data* (`src/collect/governors.py`, November 8, 2026; run `python src/collect/governors.py all`, then `check`)

Collected:
- `data/interim/governor_history.csv`: all 370 governor races 1998-2025 (odd years, specials and recalls included)
  from Wikipedia's yearly overview pages: incumbent, party, whether they ran, every candidate's share. Two-party
  margins match 538's actuals on 255 polled races, with a median difference of 0.04. The 7 over 1 point are New York
  and Connecticut fusion tickets, where Wikipedia's totals are the right ones. There are D-side overrides for AK 2014
  (Walker) and VT 2020 (Zuckerman). Flags mark 14 races as multi-candidate (a third candidate at 15%+) and 3 as
  recalls.
- `data/interim/state_presidential.csv`: state presidential results 1992-2024, all 50 states and DC, with two-party
  lean against the nation (national margins check against the known results).
- `data/interim/governor_2026_races.csv`: the 36 races as Wikipedia stood at the final VoteHub snapshot (revision of
  November 3, 19:59 UTC): nominees, incumbents (17 running), status, PVI. The collector stops if that revision shows
  vote shares, so 2026 stays held out.
- `data/interim/governor_dataset.csv`: the estimation table. Each race is joined to lean from the last presidential
  election before it (and the one before), the national House vote, president's party and approval, the state's
  previous governor margin, and the final-three-week poll average. The averages come from 538 raw polls, which are
  identical to `bias_race_level.csv` where they overlap and add 1998, 2000 and odd years, and from VoteHub for 2025
  VA and NJ. In all, 335 of 370 races were polled.

First look (smoke test, 318 two-way even-year races): margin = -1.6 + 0.34 x lean + 0.66 x national + 15.5 x
incumbent (R² 0.53, residual SD 14.6). Governor incumbency is worth far more than the House's 4.5.
In 2025, polls understated the Democrat by about 6 points in both races (NJ D+5.9 polled, D+14.5 result; VA D+9.5,
D+15.4).

*First model and backtest* (`src/model/governor_model.py`, November 8, 2026; outputs `data/processed/governor_*.json`)
- Prior: lean (average of the last two presidential elections) + environment + incumbency; the previous governor
  margin does not improve leave-one-cycle-out error (14.9 either way). Coefficients: lean 0.37, environment 0.66,
  incumbent 15.1 points.
- Weight on polls 0.84 (SE 0.02) given that prior; implied prior SD 16.1; prior-only robust SD 13.0.
- National factors: statewide-poll miss SD 3.6, generic-ballot miss SD 4.0, correlation 0.68.
- Backtest, 309 races in 14 cycles (1998-2022, 2025), every parameter re-estimated without the test cycle:

  | | Brier | Log loss | Accuracy | Margin MAE |
  |---|---|---|---|---|
  | Two-factor model | 0.0759 | 0.241 | 90.9% | 5.72 |
  | One-factor (frozen Senate structure) | 0.0760 | 0.241 | 90.9% | 5.72 |
  | Polls only | 0.0780 | 0.249 | 88.7% | 5.86 |
  | Prior only | 0.1385 | 0.433 | 81.2% | 11.60 |

  The prior adds a little over polls alone. The two national structures score the same race by race, as expected
  with 95% of races polled, though they differ for unpolled races and in joint outcomes. On count intervals, see the
  off-year backtest below. The first reading, 14 of 14 inside 80%, overstated it, since small cycles cover almost
  automatically. The 30-50% bin went 3 of 19 for Democrats (forecast 42%). There are three caveats:
  leave-one-cycle-out uses later cycles too, the prior specification was chosen on all data, and historical averages
  are 538's simple final-three-week means while 2026 uses the weighted average.
- 2026 poll averages (`pollavg.governor()`): 31 of 36 races, as of the November 3 snapshot; no 2026 forecast has been
  run yet.

*Off-cycle environment* (`src/model/environment.py`, November 8, 2026; `data/processed/environment_offcycle.json`).
For a date with no House election to poll, that is, odd-year governor races and special elections, the estimate is
president's-party House margin = -7.0 + 0.19 x approval + 0.79 x previous House margin - 9.4 x m, fitted on every
election 1946-2022 (leave-one-out error 4.6). Here m is how midterm-like the date is. Approval is Gallup's over the
roughly 15 weeks before.
- Tested on the 35 odd-year governor races with the governor prior fitted on even years only. m = 1 (midterm-like)
  beats the last House vote carried forward: race error 17.2 against 17.8.
- **The year of the term matters.** The year after a presidential election (NJ, VA) swings against the new
  president about twice as hard as a midterm: m = 2.2, and fitting it cuts leave-one-year-out error from 10.2 to 8.0
  (14 races). The implied environment went against the president in all 7 NJ/VA years. In 2025 it was D+20.7
  implied and D+6.3 at m = 1, while the generic ballot then was D+3.5. The year before (KY, LA, MS) behaves almost like a
  presidential year: m = 0.2, with candidate-driven races (error about 20). The split was chosen after seeing the
  pattern, but it is a natural one and held out of sample. Special elections should use the same idea.

*2023 and 2024 polls, first pass* (`python src/collect/governors.py polls`; `data/interim/governor_polls_wiki.csv`).
These are now the fallback and cross-check (see the correction below). From each race's Wikipedia page, the collector
takes polls ending in the final 21 days, two-party between the nominees (538's rule). Checked against 538 on 14
competitive 2022 races: mean difference -0.4, RMS difference 1.4, error against results 2.9 vs 538's 2.8, with Wikipedia
listing about 60% as many polls. KY and MS 2023 are now polled, as are 8 of 11 races in 2024. LA 2023, whose all-party
primary tables did not match, and DE, ND and WV 2024 have no polls in the final three weeks.

*Correction (November 9, 2026), done:* 538's polls archive (`data/raw/538_wayback/`, already in the repo) covers
2016-2024, including the 2023-24 governor races; only `raw_polls.csv` ends in 2022. The 2023-24 averages now come
from the archive through `archive_averages()` in `governors.py`, which takes the final 21 days, two-party between the
nominees, averaged within a poll and then across polls. The Wikipedia averages are kept as a fallback and printed
against them by `check`; the two agree within 0-3 points on all 10 polled races. The archive's "hypothetical" flag is
wrong for Kentucky 2023, where every poll of the actual race is marked hypothetical, so questions qualify by naming
both nominees instead. Coverage is unchanged: under the 21-day rule LA 2023 (last poll September 15 for an October 14
primary), DE, ND and WV 2024 have no final-three-week polls. The earlier note that the archive polled "every 2024
race" counted polls at any date.

*Backtest with off-year races* (all 28 cycles 1998-2025, 353 races). Odd years use the estimator with their term
year's m fitted without the test year. 2024, having no generic-ballot average, uses it as a presidential year.

| | Model | Polls only | Prior only |
|---|---|---|---|
| Brier, generic-ballot cycles (307 races) | 0.0764 | 0.0785 | 0.1385 |
| Brier, off-year cycles (35) | 0.0949 | 0.0993 | 0.2031 |
| Margin error, off-year cycles | 7.41 | 7.94 | 11.55 |
| Brier, 2024 (11) | 0.0442 | 0.0476 | 0.0972 |
| Brier, all 353 races | 0.0772 | 0.0796 | 0.1437 |

(Updated November 9 with 2023-24 polls from 538's archive.)
| Brier, unpolled races (22): two-factor vs one-factor | 0.0806 vs 0.0816 | | |

On count intervals, every cycle's Democratic win count fell inside its 80% interval (28 of 28). But cycles with 2-4
races make that nearly automatic. In the 14 cycles with 10+ races, none landed in the outer 10% of its forecast
distribution, against about 3 expected (about 4% by chance). This is suggestive that the intervals are too wide, not
conclusive.

Still open:
- **Lean measure:** presidential lean explains little. Test a statewide-composite lean (recent Senate and governor
  results, or the previous governor margin, now in the dataset) against it.
- **2026 poll averages:** generalize `pollavg.senate()` to governors (558 VoteHub polls; part of the model work).
- **Scorecard:** collect 2026 governor results only after the governor design is frozen.
- **Off-cycle environment for 2025:** generic-ballot and approval figures as of each date (VoteHub has both).

*The four open questions, answered (November 20, 2026; work plan GV-3; detail and tables in `BACKTEST.md`, "Candidates").*
Each change was written down before its run and judged by the backtest's adoption rule.
- **Lean:** presidential lean stays. A composite of recent Senate and governor results, alone or beside it, and
  the previous governor margin all failed the rule.
- **Poll averages:** `src/model/governor_inputs.py` builds the 2026 table from the November 3 snapshot in the shape the
  backtest uses (plain 21-day mean), with the weighted average beside it. Of the 36 races, 28 have a late poll, 2 only
  earlier ones, 6 none. A race with no late poll now has a tested alternative to the prior alone: its polls from 22
  to 60 days out, which passes the rule (margin error in those races 22.0 to 10.4 points).
- **Correction to the note above ("31 of 36 races"):** `pollavg.governor()` matched by surname and mixed up
  Nevada's two Fords. Fixed.
- **Off-cycle environment:** built as of each odd-year election day and tested with every fit as of the date. The
  term-year estimator holds up; the generic ballot of the day does not beat it.
- **Intervals:** about right race by race as of each cycle; the "too wide" reading does not survive. No change.
- Still to decide at the freeze (GV-4): adopting the earlier-polls change, which poll average the design names,
  and Rhode Island's three-way race.

**5. Special elections.** Infrastructure to forecast one House, Senate or governor race on its own schedule. It needs
three things. The first is the single-race path through the reworked model (environment, lean, incumbency, polls,
error layers) without a national seat simulation. The second is a history of special-election results against lean,
since specials have run well ahead of the national environment for the out-party. The third is an environment
estimate for an off-cycle date (generic ballot, approval, recent specials).

*Data* (`src/collect/specials.py` -> `data/interim/house_specials.csv`, November 8, 2026): 79 House specials
2007-2026 with a Democrat and a Republican, not on a general-election day, from the special-election tables of the
yearly House pages (cached) and the odd-year pages (2007-2025, fetched). Lean is the district's Cook PVI on the lines
in force. Of these, 77 are usable: NY-23 2009 is flagged because the Republican withdrew, and TX-18 2026, a D-vs-D
runoff, is dropped. Margins are all Democrats against all Republicans in the deciding round, as updated on November
9; the numbers below are on the corrected data.

*Environment for a special* (`src/model/special_model.py` -> `data/processed/specials_environment.json`). Prior: the
frozen House district model for an open seat (0.75 + 0.91 x lean + 0.78 x environment). Environment: the
off-cycle estimator from `environment.py`. Race error, all 77:

| Environment | RMSE | MAE | Mean error | Winners right |
|---|---|---|---|---|
| Last House vote carried forward | 14.0 | 11.9 | +0.9 | 88% |
| Midterm-like (m = 1) | 13.6 | 11.2 | +1.3 | 90% |
| m by half of the term (years 1-2: 1.3; years 3-4: -0.2) | 12.8 | 11.0 | +2.2 | 87% |
| ... plus recent specials (prior 12 months, shrunk n/(n+2)) | 12.1 | 10.2 | +0.8 | 88% |

In the table, m is fitted without the special's calendar year, the recent-specials term uses only earlier races, and
k = 2 was chosen among 0, 2, 4 and 8.
- **The term-half pattern replicates the governor result in an independent dataset.** The first half of a term is
  midterm-like or stronger (governors' year 1: m = 2.2; specials' years 1-2: 1.3), and the second half shows no
  midterm effect (governors' year 3: 0.2; specials' years 3-4: -0.2).
- **The special electorate has moved toward Democrats since 2017.** Against m = 1, Democrats beat the environment
  by 12.0 points of environment under Biden and 2.6 under Trump since 2017; before 2017 they fell short (-2.0 under
  Obama, -11.9 under Bush, partly the term-half effect). A fixed post-2016 shift is unstable out of sample; the
  recent-specials term captures it prospectively and is the better tool.
*Single-race forecast path* (`src/model/single_race.py`, November 9, 2026). One race on one date, using only what was
known before it:
- House special: environment (m for the term half fitted on earlier specials, plus recent specials), the frozen
  House district model as an open seat, district polls if supplied (precision-weighted, poll SD 8.1), normal error
  with SD from earlier specials' own forecast errors. No historical special-election polls are collected, so the
  backtest is prior-only.
- Governor (off-cycle): the governor model fitted on earlier races, the term-year environment, polls (`--poll` or
  `--votehub`), national-factor variance by poll weight.
- Data fixes found on the way: specials now use the deciding round (TX-18 2026's D-vs-D runoff dropped) and
  all-Democrats against all-Republicans (CA-1 2026's all-party primary: R+27.7, not R+54).

Prospective backtest, 68 House specials 2008-2026 in date order:

| | Model | Naive (last House vote) |
|---|---|---|
| Margin RMSE / MAE / mean | 11.5 / 9.6 / +0.6 | 13.8 |
| Brier / log loss | 0.081 / 0.257 | 0.083 / 0.278 |
| Winners right | 90% | 90% |
| Coverage of 50 / 80 / 95% intervals | 49% / 82% / 100% | |

Error shape chosen by log score: normal (-3.875) beats t(10) (-3.890) and the forecast's t(3.9) (-3.937), which put
35% of races inside its 50% intervals. Examples, each from data before the race: TN-7 December 2025 R+5.3 (32%), actual
R+8.9; VA governor 2025 D+9.7 (96%; polls D+9.5 at weight 0.92, prior D+11.9), actual D+15.4; NJ D+6.5 (90%),
actual D+14.5. Both governor polls understated the Democrat; the prior was closer.
- Next: test the recent-specials term on off-year governor races (2025's specials ran 7-10 points toward
  Democrats); Senate specials (a history like the House one); special-election polls for the backtest.

**6. Data pages** (added November 9, 2026). Present the historical data on the site: vote shares over time, approval and
incumbency, states and regions, polling accuracy, off-cycle elections, sources and downloads. The catalogue of every
source and its licence, the licensing decisions to make first, and the section-by-section plan are in `DATA.md`.
The pages were built on November 9, 2026 (`python src/site/history.py` -> `site/history/`). Licences were added
(`LICENSE`, `LICENSE-DATA.md`).
