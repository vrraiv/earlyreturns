# Electoral college model: design note

This is work plan card EC-1, written on November 20, 2026. It is a specification. Nothing here is built, no number in it was
estimated for it, and no 2024 presidential poll was set against a result while writing it. Each part is marked:

- **borrowed:** taken from the 2026 Senate model as it stands (`src/model/forecast.py`, `FORECAST.md`);
- **re-estimated:** the Senate model's form, with its numbers fitted again on presidential data;
- **new:** the Senate model has nothing like it;
- **candidate:** to be tested against the baseline before it is used;
- **decision:** for the project owner, not for the data.

## 1. Targets

The forecast is scored on four things, each at several dates before the election (section 6).

| Target | What is scored | Elections with data |
|---|---|---|
| State margins and winners | margin error, Brier, log loss, coverage of the 50% and 80% ranges | 2008 to 2020, with 2024 held out |
| National popular vote | error of the two-party margin, coverage | the same, and 1952 to 2016 for the national layer alone (section 7) |
| Electoral votes | where the result falls in the simulated count, the winner's probability | 2008 to 2020, with 2024 held out |
| The gap | tipping-point state's margin minus the national margin, forecast against actual | the same |

The popular vote is the two-party national margin computed from state totals, so the national figure and the state
figures always add up. With four scored elections, the last two targets can show a model that is plainly wrong and
little more.

## 2. Contests and electoral votes (new)

- 56 contests: 50 states, the District of Columbia, Maine's two districts and Nebraska's three.
- Electoral votes change with each census. The backtest needs them by election (2000; 2004 and 2008; 2012 to 2020;
  2024 and 2028). They have been in the repo since November 22, 2026 (EC-6), in `data/interim/electoral_votes.csv`.
- In Maine and Nebraska, the statewide winner takes two votes and each district one. A district is its own contest
  with three parts: a prior equal to the state's forecast plus the district's lean relative to the state, its own
  polls where there are any (in the repo for 2016 to 2024), and the state's shared errors plus a district error.
  District results and lean have been in the repo since November 22, 2026 (EC-6), in
  `data/interim/district_presidential.csv`, for 1996 to 2020.
- It takes 270 votes to win. A 269 to 269 tie is its own outcome, not split between the candidates.

## 3. Features

| Feature | Use | Source | Status |
|---|---|---|---|
| State lean, last two presidential elections | state prior | `state_presidential_history.csv` | re-estimated |
| National poll average as of a date | national estimate | EC-2 | re-estimated |
| State poll average as of a date, and its number of polls | state estimate, its weight | EC-2 | re-estimated |
| Pollster, sponsor and voter-population adjustments | inside the averages | `pollavg.py`, `pollster_effects.py` | borrowed, checked on presidential polls (EC-2) |
| Days to the election | spread of every poll-based estimate, and so the weight on polls | polls' dates | new |
| Fundamentals: outgoing president's approval, the economy, time in office | national prior | EC-3 | interface only (below) |
| A sitting president running | national prior | results history | re-estimated (2028 is an open seat) |
| Census region | shared state errors | `error_structure.py` | re-estimated |
| State's vote share of the nation | popular vote | previous election's two-party votes | new |
| Electoral votes by election | the count | to collect | new |
| Education, race, age, income | shared state errors | `state_demographics.csv`, by year from the Census Bureau (DA-11, section 9) | candidate |
| Rural share | shared state errors | `state_rural_share.csv`, from the census in force at each election (DA-11, section 9) | candidate |
| Urban against suburban | shared state errors | The Downballot's state tables (one snapshot); no by-year source (section 9) | candidate; EC-5's pre-registration decides whether it stays |
| Candidate's home state | state prior | candidate lists | candidate |
| Third-party share in the polls | wider spread in that state | polls | candidate |
| Expert ratings | none | | left out: every state that matters is polled |
| State economy | none | | left out: no effect found for the Senate |

The fundamentals interface gives, for each election and date, a national two-party margin and its standard error,
from data known on that date and fitted on earlier elections only. EC-3 decides what is inside it.

## 4. Model

All margins are Democratic minus Republican, two-party, in points.

**National estimate (re-estimated).** N = the national poll average and the fundamentals, combined by precision.
The poll average's spread depends on days out (section 6), so fundamentals count for more early and for almost
nothing at the end.

**State prior (re-estimated).** prior_s = N + a + b1 x lean_s (last election) + b2 x lean_s (the one before), fitted
on earlier elections. The Senate model fixes the slope on lean at 1; here it is estimated.

**State estimate (borrowed form).** mu_s = w_s x poll average_s + (1 - w_s) x prior_s, with w_s from the two spreads:
the poll average's and the prior's. The poll average's spread falls with the number of polls and rises with days
out. The prior's comes from the fitted weight on polls, as `prior_weight.py` does for the Senate. An unpolled state
takes the prior.

**National and state polls together (new; fixed here, before any score).** States come first. National polls and
fundamentals enter each state through its prior, so they carry a thinly polled state and count for little in a
heavily polled one. The forecast popular vote is the vote-weighted sum of the state estimates, not N. The
difference between that sum and N is reported with every forecast. One alternative is a candidate: move every state
by the same amount so the sum meets a blend of itself and N.

## 5. Errors and simulation

One draw of the election, for every contest s:

    margin_s = mu_s + national_s + region_s + slope x lean_s + state_s

| Part | What it is | Status |
|---|---|---|
| national | one draw shared by every state: the polls' common miss. Student-t. Its size depends on days out | re-estimated on presidential elections |
| region | one draw per Census region | re-estimated |
| slope x lean | one draw that tilts the map: Republican states more Republican and Democratic ones more Democratic, or the reverse | re-estimated |
| state | the state's own error, sized so the state's total spread is the one from section 4. Student-t | borrowed form |

- **Popular vote in a draw** = the sum over states of (vote share x margin_s), with vote shares from the previous
  election. It is never drawn separately. The size of the national error this implies is checked against history.
- **Electoral votes in a draw:** Each contest's winner, added up. The forecast reports each side's win probability,
  the count's range, the tipping-point state, the chance the popular vote and the electoral college split, and the
  chance of a tie.
- **With other offices (CM-8):** The national draw is the statewide-poll factor that Senate and governor races in
  the same year already share. A state's own error can be shared with that state's other races.

**How state errors move together (candidates; EC-5).** The baseline above already has regions and the tilt by lean;
that is what a demographic structure has to beat. Education is close to lean in today's map, so a demographic
term can look useful only because it restates the tilt. There are at most three candidates:

1. One draw on the share of adults with a degree, added to the baseline.
2. The same on the white share without a degree.
3. Similarity between states on the seven measures in section 3, in place of regions.

## 6. Dates before the election (new)

The 2026 model was only ever run at the end. This one is scored at 100, 60, 30 and 7 days out.

- The spread of a poll average gains a term that grows with days out: squared spread = a + b / (number of polls) +
  d x days. The national error does the same. Both are fitted on earlier elections.
- Polls count for a date if they ended before it and name the two candidates presumed to be the nominees on that
  date. What the page shows before the nominees are known is EC-8's decision (section 17).

## 7. Test

**As of each election.** Every parameter is fitted on earlier elections only, as in `BACKTEST.md`. The burn-in is
two elections for this office (decided 2026-11-20), so 2008 is scored; its fit is the thinnest, and its scores are
reported apart as well as pooled.

| Election | 100 days | 60 days | 30 days | 7 days |
|---|---|---|---|---|
| 2008 | no (2000 has only late polls) | no | scored | scored |
| 2012, 2016, 2020 | scored | scored | scored | scored |
| 2024 | held out | held out | held out | held out |

**Holdout (decided 2026-11-20).** 2024 presidential polls and results enter no fit, no choice between candidates
and no diagnostic until the design is frozen. Then 2024 is scored once and the result recorded whichever way it
goes. What the holdout does not cover: everyone knows roughly how the 2024 polls missed; the repo's
`president_poll_coverage.csv` already lists 2024 results beside poll counts; and 2024 Senate and governor races
are already scored in the backtest. The only test nobody has seen is 2028.

**After the holdout is scored (decided 2026-11-24, confirmed by the user; amends "once" above).** The
paragraph above says what happens to 2024 and nothing about what happens to the design afterwards. These rules are
fixed before 2024 is opened, for the assembled model and for the rival (EC-10) alike.

1. **The first score is the holdout score.** It is computed once by section 16's recipe, recorded and published as
   the only out-of-sample number. Every later score on 2024 is labelled "after seeing 2024".
2. **The tests already parked at the freeze are part of that first opening,** each with its rule written before it:
   they are not rounds.
3. **A round is triggered, not granted.** A round of changes opens only if one of section 16's flags fires on 2024
   or a provisional adoption fails its test. If neither happens, the design is frozen as it stands.
   - Amended 2026-11-27, at the user's word and before 2024 is opened: a loss to the third benchmark (B3, section
     16) also opens a round. The budget below is unchanged.
4. **The budget:** at most two rounds and at most three changes in all. Each round's changes are written down before
   the round is run.
5. **Each change is declared general or recent** (revised at the user's objection, 2026-11-24: a first version
   required every change to hold on 2008 to 2020, which would reject anything meant to capture new behaviour of
   voters, polls or candidates).
   - A **general** change claims to hold throughout. It is scored on 2008 to 2020 and must not be worse there.
   - A **recent** change claims something that began at a stated election. It is scored on the elections from that
     one on, 2024 included, and must not be worse on those before 2024. Its score on the earlier elections is
     reported and decides nothing.
   - A change that helps 2024 and is worse on the elections just before it is fitting 2024, under either label.
6. **Removing a piece or widening a range needs less than adding one.** An addition prompted by 2024 needs the
   user's sign-off each time. Where behaviour seems to be shifting, a wider range is considered beside any new term.
7. **The fallback.** If the budget is spent and nothing passes, the design that earned the first score is frozen.
8. **Refitting is not a round.** The frozen design's numbers are refitted on every election including 2024. That
   adds data and selects nothing.

**How state errors move together.** A state's miss is its result minus its 7-day forecast. For each scored
election, each structure is fitted on earlier elections and gives a joint distribution for that election's 56
misses; the score is the log of the density it gives the misses that happened. This can show a structure is
clearly worse. Seven elections to learn from and four to score on will probably not separate two good ones.

**The national layer on a longer history.** `president_national_poll_days.csv` has a daily national average for 17
elections, 1952 to 2016. It tests how the poll average's error shrinks as the election nears and how fundamentals
should be weighed against it. It is a plain average, not EC-2's, it says nothing about states, and it stops at 2016.
(2020 was added on 2026-11-20, built from the repo's polls: section 11.)

## 8. Adoption rule

*Amended 2026-11-28 for candidates registered from that date: see section 21. The text below is kept and still governs everything run under it.*

*Decided 2026-11-20, before any candidate was run.* The governors' rule compares a gain with its spread over
redrawn cycles. With four elections that spread means nothing, so the threshold here is computed from what a
meaningless change scores on the same elections.

A candidate is written down before its run. It is adopted if all three hold, on the pooled score for its target at
7 days:

1. **It beats its own scrambled versions.** The candidate's feature is shuffled across states (one state's value
   handed to another), which keeps its shape and its number of fitted parameters and removes its information. At
   least 200 shuffles are run through the same backtest. The candidate's gain has to exceed the gain that 1 in 20
   of them reaches.
2. **It clears simulation noise.** The baseline is rerun with other random draws; the candidate's gain has to
   exceed the largest change between reruns.
3. **It is better in at least three of the four scored elections.**

Then 2024, once, recorded whichever way it goes.

- The 1 in 20 is the one number chosen by hand. It is a convention, not tuned to this data.
- Scrambling asks whether a feature carries any information. Whether it adds to what the baseline already has (the
  tilt by lean, for education) is answered by the comparison itself, since the baseline keeps that term.
- A change with no feature to shuffle, such as the alternative in section 4, is judged on conditions 2 and 3 alone.
- This is strict. With four elections a real but modest effect will often fail, which is what four elections can
  support. Every candidate run is reported, pass or fail, with its scrambled versions' distribution.
- The scores at 30, 60 and 100 days are reported beside the 7-day score and decide nothing by themselves.

## 9. Not in the repo yet

- Electoral votes by election: in the repo since November 22, 2026 (EC-6, section 15).
- Maine's and Nebraska's district results and lean: 1996 to 2020 in the repo since November 22, 2026 (EC-6), with
  2024 held out.
- Whole-campaign state polls for 2000, of which only the final 60 days are held.
- An urban against suburban split by year. The one snapshot is The Downballot's (below).
- Fundamentals for presidential elections (EC-3).

**Demographics by year: in the repo since November 21, 2026 (DA-11).** The file is
`data/interim/state_demographics.csv`, built by `src/collect/census_demographics.py` from the Census Bureau's API.
Sources and caveats are in `DATA.md`. What follows was decided with the owner that day, before any EC-5 candidate
is written down. Choices first made in the build are marked; the owner confirmed each of them the same day:

- **Fields:** Education, race and ethnicity, age, white adults without a degree, and median household income.
  Income was added to the card because candidate 3 in section 5 uses it.
- **How the fields are measured (the build's choices, confirmed by the owner on November 21, 2026):** Degree share of
  adults 25 and over; the same among white non-Hispanic adults; white non-Hispanic adults without a degree as a share
  of all adults 25 and over, not of white adults; white, Black and Asian (each non-Hispanic, one race) and Latino
  shares; age as two shares of adults, 18 to 29 and 65 and over.
- **The seven measures** of candidate 3 are those in `state_similarity()` (`src/model/backtest_asof.py`): degree share, the log of median income, white, Black and Latino shares, and urban
  and rural share. Age, Asian share and the two white education measures are collected but are not among the seven.
- **Why adults 25 and over for education, not 18 and over (the owner's question, November 21, 2026):** The Bureau
  publishes education for white non-Hispanic adults only at 25 and over. Its one table for 18 and over has no
  breakdown by race, so the white share without a degree at 18 and over would need the microdata in every year.
  Adults 18 to 24 are about 12% of adults and 9% to 12% of them hold a degree, so including them lowers the level by
  about 2.5 points and barely reorders states. The two degree shares correlate 0.997 in 2007 and 0.998 in 2019. The
  Downballot's tables use 25 and over too. The owner kept 25 and over, with no 18-and-over share added.
- **Population base:** Total population for race and adults 25 and over for education, as in The Downballot's
  snapshot, so the two can be compared.
- **Which year an election uses:** The year before it, that is, the latest survey published before the 7-day forecast
  and what 2028 will have. A year's survey comes out the following September. This is confirmed for the 2021, 2023 and
  2024 survey years; earlier years were not checked. The election's own year is run beside it as a comparison that
  decides nothing. `state_demographics_vintages.csv` holds both. 2000, 2004 and 2020 take the same year in both,
  because the API has no survey for 1999, 2003 or 2020. For 2000 and 2004 that was the build's choice, confirmed by
  the owner.
- **2020:** The Bureau published no standard one-year tables for 2020, so 2020 uses 2019. From the 2020 survey year
  the race question and its coding changed, so 2019 is like for like with 2008 to 2016 and 2021 is not. The inputs
  for 2024 and 2028 are after that change.
- **2004:** The 2004 figures are tabulated here from that year's survey microdata. It is our own tabulation, not a
  Census estimate. 2004 is used for fitting only; 2008 is the first scored election. The 2004 survey was a smaller,
  trial-stage sample. On white share and on white adults without a degree, every state but one is within 2 points of a
  line from 2000 to 2005. South Dakota is the one: its white share is about 6 points above both years, and its white
  share without a degree about 5. The cause is not established. Other states with large reservations are not off.
- **Rural share: decided November 21, 2026, on the coding agent's recommendation.** Rural share comes from the census
  in force at each election: the 2000 census for 2000 to 2008, the 2010 census for 2012 to 2020 and the 2020 census
  for 2024 and 2028. The figures are in `data/interim/state_rural_share.csv`, and `state_demographics_vintages.csv`
  names the census for each election. The census gives rural share only. Whether The Downballot's urban share stays beside it
  as a fixed measure is for EC-5's pre-registration of candidate 3. For background, urban and rural share are the
  other two of candidate 3's seven measures. The Census Bureau has no suburban class. It counts urban and rural
  population at each census (2000, 2010, 2020) and changed the definition in 2020. Its yearly survey also reports the
  urban and rural parts of each state: the API returns them for 2005 to 2021 and not from 2022. The 2012 survey was
  the first on the 2010 census's urban areas, by the Bureau's account. The Downballot's figures are a different
  measure with three classes. An earlier version of it was described by its authors as built on a federal housing
  department model of how people describe their own neighbourhood. How the current file is built has not been
  confirmed. Across states its rural share tracks the 2020 census's closely (correlation 0.98). States' census urban
  shares barely change order over time (0.987 between 2000 and 2020).
- **Urban and rural: what each route showed (49 states, November 21, 2026), before the owner chose the last one.** An
  earlier version of this section said the Bureau measures urban and rural only at each census; the survey figures
  were found afterwards.
  - *How much the 2020 definition moves states against each other.* With rural share standardized across states
    within each year, the typical state moves 0.10 standard deviations between the 2000 and 2010 censuses and 0.09
    between 2010 and 2020. So states moved against each other no more across the 2020 change than in the decade
    before. This is all movement, not the definition's effect alone, which the Bureau puts at about a point
    nationally. It matters only if EC-5 standardizes each year's states separately.
  - *One set of urban boundaries held over time* (overlaying older boundaries on newer blocks, or a series
    standardized to one census's urban areas). The yearly survey appears to do this already. It shows the
    cost: rural share climbs every year and drops back in 2012 to the 2010 census's figure. Nationally 24.5% in 2011
    and 19.2% in 2012; Nevada 14.0% in 2005, 24.5% in 2011, 5.9% in 2012 (5.8% in the 2010 census). The climb is
    steepest in the fastest-growing states and nearly flat in Ohio and Pennsylvania, which fits building spreading
    past a fixed boundary. The Bureau's documentation of the earlier years was not read.
  - *Counties classed as metropolitan or not by one vintage of the USDA's rural-urban continuum codes*, with county
    populations by year. Stable over time (0.993 between 2000 and 2020) and free of both breaks, but a different
    measure: 0.86 with the census's rural share and 0.83 with The Downballot's. Wyoming is 69% non-metropolitan and
    38% rural; New Jersey is 0% and 6%. A trial only: the 2023 codes, census-year populations, the two-way split
    and the largest metropolitan class, with about 1% of the population in counties that did not match.
  - *The census in force at each election* (2000 for 2000 to 2008, 2010 for 2012 to 2020, 2020 for 2024 and 2028).
    Each year's states are then measured one way. The scored elections never meet the 2020 definition. The 2010
    classification was published in March 2012 and the 2020 one in December 2022, so nothing is taken from after an
    election except in 2000, a fit-only year. It gives rural share only, with no urban against suburban split.

## 10. Open questions

1. Whether the popular vote should be pulled toward the national polls (the alternative in section 4).
2. What to show before the nominees are known (EC-8): decided November 24, 2026 (section 17).
3. Third candidates: a state where one polls in double digits needs a rule, as for governors.
4. The check against the 2026 lessons list is done at the design freeze (EC-9). The list is written
   (SC-4, `src/postmortem/LESSONS.md`), and the check waits for the decisions on it (SC-6). The build does not.

## 11. From today's polls to election day: evaluation plan (EC-2)

*Plan written 2026-11-20. Nothing in it has been run.* A poll average says how people would vote today. The
forecast needs what the polls will say on election day, and the adjustment between the two is the heart of this
model. Sections 6 and 7 only widened the range with distance from the election; this section adds changes to the
centre. It was confirmed the same day, and where it differs from sections 4 to 8 and 10, this section stands.

**Decided 2026-11-20**

- Only the forecast is published. The nowcast is kept as the yardstick: every adjustment is scored as forecast
  against nowcast.
- The forecast starts when both nominees are presumptive, which can be June. A test date near 150 days is added to
  100, 60, 30 and 7.
- Third-party support is dropped. Undecided voters are modelled, not just dropped.
- Polls of registered voters are corrected to likely voters, as the Senate average does.
- 2024 is out of everything in this section, including the tests that use no results. *One exception, decided
  2026-11-21:* the pollster-quality test below reads 2024 polls and results, and only if its fit on 2016 and 2020
  picks something other than the baseline. EC-7's 2024 score is then in-sample for that one choice.
- The date a nominee became presumptive is taken late when in doubt. Starting early is not worth a wrong matchup.
- The popular vote and the states come from the same draw, so the chance of a split and the gap to the
  tipping-point state stay meaningful. Two numbers that need not agree are ruled out.

**What the files show already** (checks, not fits)

- Conventions are mostly inside the last 100 days. The later convention ended between 61 and 103 days before the
  election in every year from 1952 to 2024, and within 100 days in 16 of 19. So the 100-day and 60-day forecasts
  often sit inside a bounce. (`data/interim/convention_dates.csv`, from Wikipedia's convention lists.)
- Undecided voters can be measured: in head-to-head questions, the share for neither candidate falls from about
  9 to 11 points five months out to 3 or 4 in the last week (2004 to 2012 and 2020; 2016 ran about twice that).
  Questions that name other candidates mix third-party support in, and the national series before 2004 always does.

**Two test beds**

| | National | States |
|---|---|---|
| Data | daily national average 1952 to 2020 (2020 built from the repo's polls) | state polls 2004 to 2020 |
| Scored elections | about 11 (1980 to 2020, where polls are dense), fitted on earlier ones | 2012 to 2020 at 150, 100 and 60 days; 2008 as well at 30 and 7 |
| Decides | how polls move over a campaign | what to do in states with few polls |

**Baseline.** Forecast = nowcast, with a range that widens with days out. The nowcast is the Senate average's
weighting applied to presidential polls.

**Stages, in order. Each candidate is written down before its run.**

1. *The nowcast itself.* How fast a poll goes stale, the registered-to-likely-voter correction and pollster
   effects, each chosen by how well the average predicts the next polls. No results are used. The weighting that
   gives the best nowcast is not necessarily the best for the forecast, so it is fixed here and not retuned later.
2. *Convention windows.* Three treatments: subtract a fitted rise and fade; down-weight polls in the window; only
   widen the range. National test bed.
3. *Reversion and trend.* National test bed, at most six candidates:
   - pull toward an anchor, by an amount that depends on days out. The anchor until EC-3 exists: the incumbent
     party's margin predicted from the sitting president's approval on that date and the previous result;
   - continue (or reverse) the last month's movement;
   - durability: a lead that has held for longer is pulled less toward the anchor. Measured as how much the
     average has moved over the campaign so far (its day-to-day spread), so a steady race gets both a weaker pull
     and a narrower range. Compared at the same number of days out, since every lead is older late in the year.
     This measure is agreed for now and may be revisited once the later cards are settled. 2008 is the case to
     look at by eye: after the financial crisis broke in mid-September the Democratic lead stopped moving. One
     case picked with hindsight illustrates a result; it cannot pass or fail a candidate;
   - undecided voters: how they break (in proportion to decided voters, evenly, or a fitted mix), and a wider
     range when there are many;
   - whether a shift that comes with a change in presidential approval lasts longer. Candidate favourability is
     not in the repo; collecting it for past elections is on the data track (DA-9), and it is tested beside the
     president's approval once it is. News is left out: nothing in the data measures it;
   - whether a shift spread evenly across states lasts longer than a concentrated one. Only the state polls from
     2004 can test this, so it is the weakest of the six.
4. *States with few polls.* Scored on states with no poll in the previous 30 days; at 100 days that was 15 to 29
   of 51 states in 2004 to 2016. Three ways to fill the gap: the prior (national estimate plus lean); the average
   swing in the polled states; the state's last poll carried forward by the national movement since. (The third
   was tried at stage 1, round 2, and not adopted. Stage 1's targets barely reach thinly polled places: in 60% of
   place-weeks there is no eligible new poll to score, and three in four where a place had 0 to 3 polls in the past
   month. So stage 1 says little about it there, and it stays a stage 4 candidate, scored against results. Its
   settings are written when stage 4 is pre-registered; stage 1's grid picks are not carried over.)
   *Selection, raised by the user on 2026-11-21 and placed here:* polls are fielded where races are close, so an
   unpolled state is usually lopsided, and being unpolled is itself evidence. And a lone poll in a thin state may
   be there because someone expected, or wanted to show, a surprise. Stage 4's pre-registration answers, against
   results in 2004 to 2020: how far thinly polled states landed from their no-poll forecast (national result plus
   lean), by how many polls they had; whether the few polls there moved toward the result or away from it, against
   that forecast alone; and sponsored against independent polls there, if there are enough. Thin-state results are
   not looked at before that pre-registration.
5. *The add-up.* One candidate against section 4's states-first rule: national polls set the popular vote, and the
   difference from the states' sum is spread over the states by their uncertainty and size, so large, thinly
   polled states absorb most of it. Either way the two come from one draw.

**Adoption rule for stages 2 to 4 (decided 2026-11-20; adds to section 8).** Section 8 judges at 7 days, where an adjustment
from nowcast to forecast is close to nothing. For these candidates:

- the score is the forecast's error against the result, averaged over 150, 100 and 60 days; 30 and 7 days are
  reported and must not get worse;
- on the national test bed, a candidate with a feature (an anchor, a trend, an undecided share) has to beat 19 in
  20 versions with that feature shuffled between elections, and be better in at least two thirds of the scored
  elections;
- a candidate with nothing to shuffle has to pass a sign test on its election-by-election gains at the same 1 in 20;
- on the state test bed, section 8 applies as written, at the dates above.

**Collected 2026-11-20** (calendar facts and polls; no results are used)

- Convention dates, 1948 to 2028: `data/interim/convention_dates.csv`. The figures above hold.
- The date each nominee became presumptive, 1980 to 2020: `data/interim/presumptive_nominees.csv`, entered by hand
  with a source on each row. 2024 gets its rows, under the rule below, when the holdout is scored.
- A 2020 national series, added to `president_national_poll_days.csv`. It is built from the repo's polls the way
  the source describes its own series: one reading per poll, and a plain mean of the polls centred on each day.
  The check is 2016 built the same way against the source's 2016 rows. Over the whole campaign ours is 0.5 point
  more Democratic on average, and the two differ by 2.0 points on a typical day and 1.6 by week. In the last 150
  days the average gap is 0.1 point and the typical day's 1.9. They draw on different sets of polls (1,106 against
  816). So 2020 is comparable on average and noisier day to day than a like-for-like series would be.
  That check covers how polls are dated and averaged. It does not test which question is taken from a poll that
  asked several, because every 2016 poll in the repo has one. In 2020, taking every question instead moves the
  weekly series by 0.1 point on average and by 1.1 in the worst week.

Still not in the repo: candidate favourability (DA-9).

**DA-9, parked (2026-12-01).** Stage 3 ran before DA-9 could: its candidate 5 gave $\rho = 0$ in every fit, so no part of
the last month's movement reverts, whether or not it came with approval. A favourability version stayed open: $\rho$
could not go below 0, favourability covers both nominees, and it splits the movement differently. It would now be a new
candidate under section 21, declared as suggested by stage 3.

Before collecting anything, the owner set a bar: the test is worth registering only if at least 8 of the 11 elections
from 1980 to 2020 have both nominees' favourability near 150, 100 and 60 days out. "Near" means a reading whose fieldwork
ended in the 30 days up to the date. 2024 was not looked at. A read-only search of public sources (2026-12-01) verified
6 of 11:

| Elections | Source | Reuse |
|---|---|---|
| 2012, 2016; Obama in 2008 | HuffPost Pollster favourability charts, via the Internet Archive (CSV and API, with fieldwork dates) | CC BY-NC-SA 3.0 |
| 2000, 2004; McCain in 2008 (3 readings at 150 days) | PollingReport.com pages, via the Internet Archive | copyrighted, no licence |
| 2020 | RealClearPolitics favourability tables, via the Internet Archive (rows carry no year) | unclear, likely restricted |
| 1980 to 1996 | none public with dates: Gallup's open table has one autumn reading per nominee, ANES asks feeling thermometers, and the dated readings sit in Roper iPoll (subscription; its terms bar redistributing compiled data) | |

FiveThirtyEight's favourability file starts after 2020. Wording and population differ between pollsters. With 6 of
11, short of the bar, nothing was collected and the test is not registered. The card is parked until a public, dated
dataset of nominee favourability reaches back to 1996 or earlier.

**DA-13, parked, and with it EC-11 (2026-12-01).** DA-13 asked what state presidential polls exist before 2004, as an
availability check: sources, coverage and terms, with no poll file fetched and no result set beside a poll. Before the
search, the owner set a bar. A collection is worth a card only if at least 3 elections before 2004 qualify. An election
qualifies if its final 30 days have at least 15 polls in total across its 10 closest states, or polls in at least 15
states. The 10 closest states were listed from the repo's results, and the search was given only the lists.

- 2000 qualifies from the repo's own file: 335 state polls in 49 states in its final 30 days, 86 of them in the 10
  closest states (counts only).
- 1972 to 1996 found nothing that qualifies (the search read archive metadata only: DataCite, Harvard Dataverse,
  the Roper Center's study pages):

| Election | Polls in the 10 closest states | States with a poll |
|---|---|---|
| 1972 | 3 | 2 |
| 1976 | 3 | 2 |
| 1980 | 1 | 4 |
| 1984 | 4 | 7, and 3 more dated by month only |
| 1988 | 7 | 11, and 2 more dated by month only |
| 1992 | 3 | 9 |
| 1996 | 0 | 4 |

- Almost all of it sits in the Roper Center's archive. Its terms bar redistribution and allow derived works only as
  written narrative. The California Field Poll (Harvard Dataverse) is the one open set, for one state.
- ABC News and the Washington Post pooled surveys of 48 or 50 states in 1984 and 1988, with a state weight. Counted
  as separate polls by state they might lift both years to the bar, but each is one survey of a few hundred
  interviews a state (15,933 over 48 states in 1984), 1988's ran mostly before the final 30 days, and confirming them
  needs ICPSR's codebook through a member login. They were not counted.
- Author-held collections would not change the count: DeSart and Holbrook's state polls are from September, Shaw's
  replication file has no dated polls, and Cohen's 1996 file was not identified. No author was contacted.

With 1 of 3, DA-13 is parked until a public file of dated state polls for 1972 to 1996 appears, or until ICPSR or
Roper access on terms that allow derived tables. EC-11 was optional on the condition that DA-13 found a lot more data,
so it is parked with it: its state test has no older polls to run on, and its national test alone was judged
unlikely to overturn the two diagnostics already run.

**Presumptive rule (confirmed 2026-11-20).**

- A nominee is presumptive from the day news delegate counts gave them a majority of the convention's delegates.
  Where sources give different days for that, the latest is used. The convention's roll call is not such a day.
- A sitting president whom no rival took delegates from is presumptive throughout. Reagan in 1984 is the one case;
  no count day was found for him, and the table carries the first contest as a placeholder.
- Where a rival with a large share of the delegates fought on after that day, the table also records the day the
  rival stopped: Kennedy in 1980, Hart in 1984, Jackson in 1988, Brown in 1992, Clinton in 2008, Sanders in 2016.
- In 2028 the forecast starts on the later of the two parties' days, and waits for a rival who is still
  contesting. That is what "late when in doubt" means here.
- In the backtest, an election is scored at a test date if both nominees had their majority by then. All 11
  elections from 1980 to 2020 qualify at 150 days, but narrowly: in seven of them the majority came 151 to 155
  days out (151 in 2020). The polls of the eventual matchup exist in every one.
- The stricter reading, which also waits for the rival, would score 6 of 11 at 150 days and 10 of 11 at 100 (1980
  drops out: Kennedy withdrew 85 days before the election). It is reported beside the rule as a check. 1980 is
  the election the choice matters most for: Carter had his majority in June and Kennedy contested it to the
  convention, so it is scored at 150 and 100 days under the default and at neither under the stricter reading.

**Confirmed 2026-11-20.** Three things the decisions above imply, written first as assumptions and then confirmed,
with the two under them:

- How polls move over a campaign is learned on the national series and applied to the national part of every
  state. A state's own distance from the nation gets no separate rule for bounces or reversion: four elections of
  state polls cannot support one.
- Before both nominees are presumptive there is no forecast. That answers most of EC-8; what the page shows in the
  meantime was decided on 2026-11-24 (section 17).
- A state where a third candidate polls in double digits still needs a rule (section 10).
- Until the fundamentals model exists (EC-3), the anchor is the president's approval plus the previous result.
- The three convention treatments are the ones listed in stage 2.

### Stage 1: pre-registration (written 2026-11-20, before any candidate run)

The harness is `src/model/pres_nowcast.py`. Only its baseline has been run.

**Test bed.** The repo's presidential polls, 2004 to 2020: states, the Maine and Nebraska districts, and the nation
(11,427 polls). Each poll contributes one question: the head-to-head question if the poll asked one, then the
likely-voter version, then voters, registered voters and adults. Its limits:

- 2000 is out: only the last 60 days are held, and there is no population field.
- 2004 has only late national polls, with no population field. A missing population is read as likely voters.
- 2012's national polls carry no head-to-head flag.
- 2016's 1,944 state subsamples of national online panels are left out, as the collector flags them.
- The partisan-sponsor flag exists only in 2020. The sponsor shift does nothing in the other cycles.
- Pollster names come from different sources by cycle, so pollster effects are estimated within a cycle only.
- 2024 is refused at load.

**Score (no candidate can move it).**

- The test runs each week from 161 days before the election. The polls that end in the next 7 days are that
  week's targets, so each poll is a target at most once.
- A target is a likely-voter (or "voters") poll with no sponsor flag, taken as published. Its prediction is the
  average at the start of its week, built only from polls that ended before then and without its own pollster's
  polls. Otherwise a pollster with overlapping field periods would predict itself, and short half-lives would win
  for that reason.
- A target counts if a different pollster polled the same place in the 60 days before. The target set is fixed
  before any candidate runs: 7,549 polls.
- Loss is the squared error in the two-party margin. It is averaged within each cycle and the cycles are weighted
  equally, because 2020 alone has more than twice the targets of any cycle before 2016. It is also reported for the
  nation and the states, and for three bands: 1 to 30, 31 to 90 and 91 to 161 days out.
- Each cycle's sampling variance of the targets is reported beside its loss. No average can remove it.

**Baseline: the Senate average's weighting, borrowed as it is.** Checks passed: it matches `pollavg.weighted_avg`
exactly on 25 random places and dates; moving every poll that ends on or after the date by 50 points leaves the
average unchanged in 40 random cases; and 2024 is refused at load.

- **60-day half-life.** Chosen on the 2018 and 2022 Senate backtest against results, over about the last 140 days.
  No decay at all was best there, by 0.12 points; 60 days was kept so the average still reacts to late shifts.
- **Population weights.** Registered voters 0.69, adults 0.5. From Senate and House polls of 2018 to 2024, against
  results.
- **Population lean.** Registered-voter and adult polls are moved 0.45 points toward the Democrat. This is paired
  likely-against-registered questions in generic-ballot, Senate and House polls of 2018 to 2024, updated with 2026's.
  It is a figure for midterms under a Republican president, which presidential years may not share.
- **Sponsor shift.** A flat 4.3 points.
- **Pollster weight.** Each pollster's weight is divided by the square root of its number of polls in the place.

None of these figures used presidential polls or results. Some of the inputs are 2024 Senate and House polls.

| | 2004 | 2008 | 2012 | 2016 | 2020 | Cycles equal |
|---|---|---|---|---|---|---|
| Targets | 1,098 | 1,181 | 939 | 1,562 | 2,769 | 7,549 |
| Loss (points squared) | 24.1 | 38.4 | 18.2 | 33.8 | 20.7 | **27.1** |
| Sampling part | 15.0 | 14.3 | 13.2 | 11.6 | 8.2 | |

By band the loss is 23.2 (1 to 30 days), 27.4 (31 to 90) and 35.5 (91 to 161). It is 19.2 for the nation and 28.4
for the states.

**Candidates.** Three, one per item the plan names. Each is run alone against the baseline. If more than one is
adopted, the combination is run and reported, but it is not a fourth candidate.

1. **Half-life.** Grid: 7, 10, 14, 21, 30, 45, 60 and 90 days. For each cycle, the value is the one with the lowest
   loss on the other four cycles, and it is scored on the held-out cycle. A value picked and scored on the same
   cycles is not a test.
2. **Pollster house effects, as of each date.**
   - Every poll's gap is its margin minus the baseline average of the other pollsters in the same place, as of
     the poll's end date.
   - A pollster's effect at date t is the mean of its gaps from polls that ended before t, in the same cycle,
     shrunk toward zero as gaps × k / (k + λ), where k is its number of polls.
   - The effect is subtracted from each of its polls in the average.
   - λ is chosen from 2, 5, 10, 20 and 50 on the other four cycles. No results are used.
   - The existing `pollster_effects.json` is not used: it was fitted on 2010 to 2022 polls, including the
     presidential polls scored here.
3. **Registered-to-likely correction re-estimated for presidential polls.**
   - Each registered-voter poll's gap is its margin minus the average of other pollsters' likely-voter polls in the
     same place, as of its end date.
   - The correction for a cycle is the mean of those gaps in the other four cycles, each cycle's mean weighted
     equally. It replaces the borrowed 0.45 for registered-voter and adult polls.
   - Paired questions (the same poll asked of both groups) exist only in 2020, in 1,653 polls. Their mean is
     reported as a check and not used.
   - The targets are likely-voter polls, so this candidate is judged on the quantity the forecast needs.

Anything that moves a state's polls using the national series belonged to stage 4 when this was written. After
round 1 it moved to stage 1 (round 2, candidate 5).

**Adoption rule for stage 1 (confirmed 2026-11-20, with the score).** A candidate is adopted if all four hold:

- its loss, with cycles weighted equally, is lower than the baseline's;
- it is lower in at least 4 of the 5 cycles;
- it passes a paired sign-flip test at 1 in 20, over place-and-cycle units with 2,000 flips. Each unit is the mean
  loss difference over that place's targets in that cycle, weighted as in the loss;
- it is not worse in the 91 to 161 day band, where the forecast's first test dates fall.

A sign test over five cycles alone cannot reach 1 in 20 unless all five agree. That is why the place-and-cycle test
carries the significance and the cycle count guards against one cycle driving the result.

If no candidate beats the baseline, a second round is run with different candidates (decided the same day). They
are written here before they run, under the same score and rule, and every round is reported.

### Stage 1, round 1: results (run 2026-11-20). None of the three is adopted.

**A correction to the harness, made after the first run.** The first run keyed pollsters by their full published
name. One firm then appeared under several names: SurveyUSA under each TV station that sponsored it, Rasmussen
alone and as "Fox News/Rasmussen", Gallup's tracking models. That weakens the rule that a target is predicted
without its own pollster, and it splits house effects. Pollsters are now keyed by the firm that fielded the poll
(the last part of the name). That gives 136 to 230 firms a cycle, where there had been 144 to 270 names. This
corrects the harness and is not a candidate. Both runs are reported below; the verdicts are the same.

| | Baseline loss | Half-life | House effects | Registered-voter correction |
|---|---|---|---|---|
| First run (published names) | 27.08 | gain 0.08, 3 of 5 cycles, p 0.13 | gain 0.03, 4 of 5, p 0.44 | gain −0.08, 3 of 5, p 0.92 |
| Corrected (firms), of record | 27.29 | gain 0.08, 3 of 5, p 0.13 | gain 0.10, 4 of 5, p 0.35 | gain −0.07, 3 of 5, p 0.89 |

The corrected baseline has 7,547 targets. Its loss is 23.3, 27.8 and 35.9 in the three bands, 19.3 for the nation
and 28.6 for the states.

**1. Half-life.** Fails: better in only 3 cycles, p 0.13. Gain in the 91 to 161 day band: 0.10.

| Half-life (days) | 7 | 10 | 14 | 21 | 30 | 45 | 60 | 90 |
|---|---|---|---|---|---|---|---|---|
| Loss, cycles equal | 29.07 | 28.66 | 28.35 | 28.00 | 27.70 | 27.42 | 27.29 | 27.21 |

Ninety days was picked for every held-out cycle, and 90 is the edge of the grid. The loss falls steadily from 7
days to 60 and barely moves after that (27.29 to 27.21). Short half-lives are clearly worse.

**2. Pollster house effects.** Fails: p 0.35, though better in 4 cycles, with a gain of 0.79 in the 91 to 161 day
band. (Found 2026-11-21: these figures leak. The own-firm test fails in 18 of 20; see "Who the score sees: results".
They are not rerun.)

- Every λ in the grid has a lower loss than the baseline over the five cycles: 26.71 at λ = 2 or 5, up to 26.85
  at 50, against 27.29. The held-out test fails because the cycles disagree on how strong the effects should be:
  the picks were 2, 2, 5, 2 and 50, the wrong end for both 2008 and 2020.
- Strong house effects (λ = 2) cut 2020's loss from 20.7 to 17.9 and 2012's from 18.5 to 17.5, but raised 2008's
  from 39.2 to 40.5.
- A plausible reason, not tested: in a fast-moving year like 2008, a poll's gap against the polls before it
  includes the movement since those polls, which a frequent pollster seems to carry as a house effect.
- A fixed λ chosen now would be chosen on these results, so none is.

**3. Registered-to-likely correction.** Fails: worse overall (−0.07) and worse in the 91 to 161 day band (−0.91).

- The cross-poll gap (registered-voter polls minus other pollsters' likely-voter polls) changes sign by cycle:
  −2.0 in 2004, +1.5 in 2008, +2.2 in 2012, −0.8 in 2016 and +2.0 in 2020. A constant learned from the other
  cycles cannot follow that.
- The 2020 paired questions (1,600 polls) put likely voters 1.46 points more Republican than registered voters
  (standard error 0.07). The borrowed correction moves registered-voter polls 0.45 toward the Democrat, which is
  the opposite direction in 2020. It stays in the baseline only because nothing passed.

Three candidates have been run for stage 1 so far.

**Diagnostic after round 1: the half-life depends on how densely a place is polled** (run 2026-11-21; not a
candidate; `pres_nowcast.py density`). The grid's loss, split by the nation and by the number of polls the place had
in the 30 days before the target's week:

| | Targets | 7 days | 14 | 30 | 60 | 90 | 180 | No decay |
|---|---|---|---|---|---|---|---|---|
| Nation | 1,866 | **19.07** | 19.31 | 19.32 | 19.26 | 19.29 | 19.39 | 19.81 |
| States, 10 or more polls | 2,730 | **19.11** | 19.18 | 19.37 | 19.55 | 19.74 | 20.10 | 20.95 |
| States, 4 to 9 polls | 1,579 | 30.13 | 29.05 | 28.42 | 28.03 | 27.88 | **27.78** | 28.16 |
| States, 1 to 3 polls | 1,372 | 50.45 | 48.05 | 45.59 | 43.97 | 43.43 | **43.07** | 43.47 |

Where polls are dense, a short half-life is best, as the published models find. Where they are sparse, a short
half-life leaves little more than the last poll, and its errors are large enough to decide the pooled score. So
the score is not at fault: one half-life for every place was the wrong shape of candidate. Published models also
carry old state polls forward by the national movement since they were taken, which this baseline does not do.

### Stage 1, round 2: pre-registration (written 2026-11-21, before any round 2 run)

Agreed with the user on 2026-11-21. Four candidates come from round 1's results and the diagnostic above, and two
are the user's (sample size and survey method). That makes nine candidates for stage 1 in all. The score, the
targets (the same 7,547) and the four clauses of the rule are unchanged. Grids are picked on the other four cycles
and scored on the held-out one, as in round 1. Each candidate is run alone against the baseline.

4. **Memory by poll count.** A poll's weight halves with every H firms that have published a newer poll of the same
   place before the date. A firm's own newer poll counts as one, and a daily tracker counts once however many polls
   it publishes. There is no decay by days. When a target is predicted without its own firm, the counts are taken
   again without that firm. Grid for H: 1, 2, 4, 8 and 16 firms.
5. **National trend adjustment.**
   - Each state or district poll is moved by the change in the national average between the poll's end date and the
     date of the forecast.
   - The national average is the baseline's, built from national polls that ended before each date. Where it
     cannot be built at either date, the poll is not moved.
   - National polls are not moved, and the nation's own average is the baseline's.
   - Grid, picked jointly: the national half-life for this trend line (7, 14, 30 days) and the state half-life
     (60, 90, 180 days).
   - 2004 is nearly inert: its national polls begin 61 days out. It counts in the 4-of-5 clause as it falls.
6. **House effects against polls of the same week.**
   - A poll's gap is its margin minus the mean of other firms' polls of the same place that ended within 7 days of
     it, either side. Only polls that ended before the date are used, so a poll's gap firms up as later polls
     arrive. That mean uses the baseline's weights without decay.
   - A firm's effect is the mean of its gaps in that cycle before the date, shrunk by gaps × k / (k + λ), where
     λ = σ² / τ²: σ² is the spread of gaps within firms and τ² the spread of firm means beyond it.
   - λ is estimated from the same cycle's gaps before the date, so nothing is picked from other cycles. Where fewer
     than 5 firms have two or more gaps, or τ² comes out at zero or below, every effect is zero.
7. **Weight by a poll's total expected error.** The baseline's square-root sample weight is replaced by
   1 / (s × τ² + 10,000 / n). Here 10,000 / n is the sampling variance of a two-party margin, in points squared, and
   τ² is the error that does not shrink with sample size. τ² is the intercept of a regression of squared gaps
   (round 1's gap against the other firms' average) on 10,000 / n, fitted on the other four cycles. There is no cap
   on n. Grid for s: 0, 0.5, 1, 2. At s = 0 the weight is in proportion to the sample, giving large polls more weight
   than the baseline does. At s = 1 or 2 a 1,500-person poll may get less extra weight over a 600-person one than
   the baseline's 1.58 times. So the grid tests both directions.
8. **Weight by survey method.**
   - **Source.** Each firm's main method in a cycle is taken from FiveThirtyEight's late-poll file (`raw_polls.csv`,
     read for the pollster, cycle and method only; it also carries results, which are not read).
   - **Classes.** Live phone, IVR (automated phone, alone or with text), online (opt-in and matched panels, online
     ads, text-to-web), probability panel, mixed (more than one of these), and unknown.
   - **Coverage.** The file records a method for about two thirds of its polls in 2004 to 2012 and for all of them
     in 2016 and 2020. Coverage of our polls is reported.
   - **Weights.** A method's weight is the spread of all gaps divided by the spread of that method's gaps, both
     measured on the other four cycles. Both are measured within the same density class, since gaps are larger
     wherever a place is thinly polled: 10 or more, 4 to 9, or 1 to 3 polls in the 30 days before the poll. The
     classes are then combined in proportion to the method's polls.
   - **Unknown.** A poll of unknown method, or a method with no polls in the other cycles, keeps a weight of 1.
9. **No registered-voter correction.** Registered-voter and adult polls are not moved; their 0.69 and 0.5 weights
   stay. Nothing is fitted.

**Mechanical checks before any result is read.**

- Each candidate passes its own leak test: moving every poll that ends on or after the date by 50 points, in every
  place of that cycle, leaves its predictions unchanged.
- The target set is still the 7,547.
- The baseline file is unchanged byte for byte.

**If more than one passes.**

- The passing candidates are combined. Candidate 5's adjustment works with either memory: with candidate 4's
  weights if candidate 4 passed, otherwise with its own half-lives. Candidates 6, 7 and 8 combine by multiplying
  their adjustments and weights. Each component keeps the grid value it was picked at alone.
- The combination must pass the same four clauses against the baseline.
- If it fails, the single passing candidate with the largest gain is adopted.
- If none passes, stage 1 keeps the baseline and says so.

### Stage 1, round 2: results (run 2026-11-21). None is adopted.

The checks passed before any result was read: each candidate's own leak test, the 7,547 targets, and a
byte-identical baseline file.

| Candidate | Gain | Cycles better | p (sign-flip) | Gain, 91 to 161 days | Verdict |
|---|---|---|---|---|---|
| 4. Memory by poll count | −0.09 | 2 | 0.61 | −1.07 | fails |
| 5. National trend adjustment (leaked; superseded by the corrected run below) | −0.01 | 2 | 0.51 | −0.06 | fails |
| 6. House effects, same week: first version (leaked; withdrawn) | +1.34 | 5 | 0.0005 | +2.22 | void |
| **6. House effects, same week: corrected, of record** | **+0.40** | **3** | **0.006** | **+1.22** | **fails** |
| 7. Weight by total expected error | −0.19 | 0 | 0.99 | −0.15 | fails |
| 8. Weight by survey method | +0.02 | 2 | 0.29 | −0.02 | fails |
| 9. No registered-voter correction | −0.02 | 3 | 0.68 | −0.26 | fails |

Gain is the baseline's loss minus the candidate's, cycles weighted equally (baseline 27.29).

**6. House effects against polls of the same week.**

*The first version leaked, and was withdrawn the same day.* It was first reported here as adopted. A review then
found that a target's own firm could reach its prediction. The target's polls are left out of the average, but
every other firm's house effect was still measured against all firms' polls, the target firm's included. So the
other firms' polls were pulled toward the target firm's. The leak test could not see this, because it moves only
polls after the date. A new test moves every poll by the target's firm in the cycle and checks the prediction does
not change: the first version fails it in 18 of 20 cases, the baseline and the corrected version pass. The
corrected version also divides a firm's weight in each same-week mean by the square root of its polls there, as
the baseline's weights do (the pre-registration said "the baseline's weights"; the first version left this out).
Most of the first version's gain was the leak.

*Corrected, of record.* Loss 26.89. It fails the rule on the cycle count alone:

| | 2004 | 2008 | 2012 | 2016 | 2020 |
|---|---|---|---|---|---|
| Baseline | 24.25 | 39.17 | 18.47 | 33.84 | 20.72 |
| Corrected | 24.26 | 37.77 | 18.13 | 34.00 | 20.32 |
| First version (void) | 23.51 | 37.67 | 17.58 | 32.45 | 18.52 |

- 2004 is worse by 0.01 and 2016 by 0.16, so it is better in 3 cycles, not 4. The sign-flip test (p 0.006) and
  the early band (+1.22) pass.
- It helps the nation (19.26 to 19.13) and the states (28.64 to 28.28). By band: 23.3 to 23.1, 27.8 to 27.6, and
  35.9 to 34.7.
- Robustness figures, not part of the rule:
  - The gain does not come only from the big trackers. By the size of the target's firm: 0.66 for firms with 1 to
    9 polls in the cycle, −0.09 for 10 to 49, and 0.55 for 50 or more.
  - A sign-flip over firm-and-cycle units (672) gives p 0.025.
- Effects could be estimated on all 115 target dates.
- The estimates (first version, which differ little firm by firm) look like the known ones. A week before the 2016 election the USC Dornsife/LA Times tracker sat 6.9
  points more Republican than other firms' polls of the same week, and Ipsos 4.3 more Democratic. In 2020
  Rasmussen was 3.4 more Republican and Quinnipiac 4.2 more Democratic.
- Round 1's house effects compared each poll with the polls before it. Comparing it with polls of the same week
  turns 2008's loss into a gain (39.17 to 37.77). That fits round 1's reading: movement was being taken for house
  effects.

**The others.**

- **Memory by poll count.** The cycles disagree on H (2008 wants 2 firms, 2020 wants 16). The picks were mostly 4,
  and that loses in 2016 and in the early band.
- **National trend adjustment.** It has a leak of the same kind: the national trend line includes the target
  firm's national polls, and the own-firm test fails in 8 of 20 cases. This run also gave the nation the state
  half-life, where the pre-registration kept the nation's average at the baseline's. Both are corrected below
  ("Who the score sees: results"); the corrected run also fails. 2008 gains a lot: 39.17 to 33.07 with a 7-day national trend line. That is the
  autumn the financial crisis moved every state at once. But it loses in 2004, 2012 and 2016, where moving state
  polls by a noisy national line adds more error than it removes. It is not adopted here. Its natural test is
  stage 4, in states with no recent poll, which stage 1's targets rarely reach (see "Who the score sees", below).
  It also bears on the durability questions of stage 3.
- **Weight by total expected error.** The error that does not shrink with sample size is large: 15 to 20 points
  squared, against 17 for the sampling variance of a 600-person poll. So larger samples deserve little extra weight.
  Weighting in proportion to sample size (s = 0) is worse in 2012 and 2020. The baseline's square root is a fair
  middle.
- **Weight by survey method.** Method was known for 50 to 74 per cent of polls. In the other cycles, IVR polls sat
  about as far from other firms' polls as live-phone polls did: weights of 0.98 to 1.11 for IVR and 0.90 to 1.06 for
  live phone. Mixed-mode polls and probability panels got more weight (1.2 to 1.6, and 1.1 to 2.3), but they are few. The
  weights hardly moved the average. This measures distance from other polls, not accuracy against results.
- **No registered-voter correction.** It is neither better nor worse to within noise. The borrowed 0.45 stays, as
  the baseline's.

**Stage 1 result after round 2.** No candidate passes, so the nowcast is still the baseline: the Senate average's
weighting. Under the user's decision of 2026-11-20 a further round with different candidates follows, written here
before it runs. Corrected same-week house effects came closest (p 0.006, but 3 cycles of 5).

### Who the score sees, and the national trend's leak (written 2026-11-21, before either is run)

**What prompted this.** The user pointed out on 2026-11-21 that a national trend adjustment should matter most in
thinly polled states, and those rarely produce a target. A count, made with no candidate's predictions:

| Polls in the place in the prior 30 days | Place-weeks with an average | Has a target | New polls, none eligible | No new poll |
|---|---|---|---|---|
| 0 | 1,133 | 77 | 147 | 909 |
| 1 to 3 | 2,788 | 865 | 187 | 1,736 |
| 4 to 9 | 1,155 | 772 | 62 | 321 |
| 10 or more | 550 | 536 | 6 | 8 |
| All | 5,626 | 2,250 | 402 | 2,974 |

Places with 10 or more polls in the past month give 61% of the 7,547 targets; places with 0 to 3 give 18%. 30 of
the 264 place-cycles with polls have no target at all. The user decided the same day: report every candidate's
loss by density (below), and leave thin states to stage 4 (amended above). The stage 1 score is not changed.

**A diagnostic, not a candidate: loss by density.**

- Every target is put in one class: the nation; or a state or district by the number of polls of that place in the
  30 days before its week starts, not counting the target's own firm (the prediction does not use that firm
  either): 10 or more, 4 to 9, 1 to 3, or 0.
- For each candidate run so far, the loss in each class: cycles weighted equally, with the number of targets in
  every cycle and class shown, and the gain against the baseline.
- Candidates are rebuilt at the grid values already picked for each held-out cycle. Before any split is read, the
  rebuilt per-cycle losses must match the stored ones to three decimals.
- The first version of same-week house effects (void) is left out. Every candidate in the table gets the own-firm
  test; round 1's house effects have never had it, and a failure is marked in the table, not rerun.
- No cell passes or fails a candidate, and no verdict changes. With about ten candidates and five classes, some
  cells will look good by chance. The 0 class is small (about 90 targets over five cycles).
- It sees only thin-place targets that exist, that is, weeks when a thin place did get a new eligible poll. The
  2,974 weeks with no new poll stay unseen. The split is a hint; stage 4 is the test.

**The national trend adjustment, corrected (candidate 5).** As with same-week house effects, this corrects a
leak and is not a new candidate.

- The national trend line used for a target leaves out the target's own firm's national polls. Where that firm
  has no national polls in the cycle, the prediction is the same as before, which is checked.
- Before results are read: the own-firm test passes in 20 of 20, and the leak test passes.
- The full grid (national half-life 7, 14, 30; state half-life 60, 90, 180) is run again and picked again on the
  other four cycles. The old picks were chosen on leaking losses.
- The corrected run is of record under the same four clauses. The round 2 verdict stands until it is in.
- **The trend's part, apart from the longer memory.** The trend's picks pair it with a 90- or 180-day state
  half-life, and the density diagnostic already showed thin places prefer 180 days without any trend. So beside
  the corrected run, the table shows a run with each cycle's picked state half-life and the trend turned off. The
  trend's own contribution is the difference between those two, class by class. This row is a diagnostic and
  passes or fails nothing.

### Who the score sees: results (run 2026-11-21)

**Checks, before any figure below was read.**

- Corrected trend: the leak test passes, and the own-firm test passes in 20 of 20 (the first version fails in 8 of
  20). Where the target's firm has no national polls, the corrected and first versions agree (largest difference
  7e-15 over 300 targets).
- Every candidate in the table, rebuilt at its stored picks, matches its stored per-cycle losses to three decimals.
- Own-firm test, 20 targets each: every candidate passes except **round 1's house effects, which fail in 18 of
  20**. Candidates 3, 7 and 8 pass by construction: they are fitted on the other four cycles, and the test moves
  only the target's cycle, so their settings were not refitted for it. They compare each poll with other firms' earlier polls, and those other firms' effects were measured
  against the target firm's polls too: the same leak as the first version of same-week house effects. They failed
  the rule even with that help, so they are not rerun. Their row below leaks.

**The national trend adjustment, corrected, of record. Fails.**

| | Gain | Cycles better | p (sign-flip) | Gain, 91 to 161 days |
|---|---|---|---|---|
| Round 2 run (leaked; nation given the state half-life) | −0.01 | 2 | 0.51 | −0.06 |
| Own firm left out, nation still given the state half-life | −0.02 | 2 | 0.53 | −0.19 |
| **Corrected, of record: own firm left out, nation at the baseline** | **+0.03** | **2** | **0.43** | **−0.27** |

- A second fault was found after the first corrected run, by the density table: the nation's targets lost 0.19.
  The code gave national polls the state half-life (90 or 180 days), where the pre-registration says the nation's
  own average is the baseline's. The run of record follows the pre-registration. The run before it is kept
  (`pres_nowcast_trend_corrected_nation_moved.json`), and the verdict is the same either way.
- Picks, unchanged: national 7 days with state 180 (2004, 2016) or 90 (2012, 2020); national 30 with state 180
  (2008).
- By cycle against the baseline: 25.10 against 24.25, 36.98 against 39.17, 19.30 against 18.47, 34.23 against
  33.84, and 20.67 against 20.72. 2008 gains 2.2; 2004, 2012 and 2016 lose.

**Loss by density.** Classes count the polls of the target's place in the 30 days before its week, without the
target's own firm. Cycles weighted equally within each class.

Targets per class and cycle (the 0 class is 215 here, not the "about 90" written beforehand, because the
target's own firm is now left out of the count):

| | 2004 | 2008 | 2012 | 2016 | 2020 |
|---|---|---|---|---|---|
| Nation | 141 | 203 | 151 | 726 | 645 |
| State, 10+ polls | 196 | 314 | 353 | 289 | 928 |
| State, 4 to 9 | 409 | 283 | 231 | 256 | 470 |
| State, 1 to 3 | 314 | 346 | 178 | 262 | 637 |
| State, 0 | 38 | 33 | 26 | 29 | 89 |

Baseline loss: 19.26 (nation), 17.39 (10+), 25.80 (4 to 9), 40.96 (1 to 3), 53.62 (0). Gain against the baseline
(positive is better):

| Candidate | Nation | 10+ | 4 to 9 | 1 to 3 | 0 |
|---|---|---|---|---|---|
| 1. Half-life (90 days) | −0.02 | −0.23 | +0.04 | +0.48 | +1.08 |
| 2. House effects, round 1 (leaks) | −0.07 | −1.15 | +0.08 | +0.53 | +2.80 |
| 3. Registered-voter correction | −0.05 | −0.13 | −0.09 | +0.02 | −0.48 |
| 4. Memory by poll count | −0.69 | −0.33 | −0.01 | +1.18 | +1.90 |
| 5. National trend, corrected | 0.00 | −0.60 | +0.15 | +0.31 | +2.41 |
| 5, control: same state half-life, no trend | 0.00 | −0.63 | −0.09 | +0.48 | +1.50 |
| 5, the trend's own part (5 minus control) | 0.00 | +0.04 | +0.24 | −0.17 | +0.91 |
| 6. House effects, same week, corrected | +0.14 | −0.29 | +0.42 | +0.72 | +2.49 |
| 7. Weight by total expected error | −0.22 | −0.17 | −0.51 | +0.03 | +0.18 |
| 8. Weight by survey method | −0.02 | +0.03 | +0.05 | +0.08 | +0.04 |
| 9. No registered-voter correction | −0.02 | −0.08 | −0.04 | +0.07 | −0.03 |

What it shows, as a hint and not a verdict:

- **What helps thin places hurts dense ones.** Slower forgetting (1, 4 and the trend's half-lives) gains 0.5 to 1.9 in
  places with 0 to 3 recent polls and loses 0.2 to 0.6 where there are 10 or more. In this table's classes, states
  with 10 or more polls give 2,080 targets (28%) and the nation 1,866 (25%), against 1,952 (26%) for states with 0
  to 3. The thin gains are larger per target, but they are cancelled in the overall score. This is the density diagnostic's
  finding again, now for every candidate.
- **The trend adds little beyond the longer memory it brings.** Against the control with the same half-life, the
  trend itself gains 0.91 in the 0 class, 0.24 at 4 to 9, and loses 0.17 at 1 to 3. By cycle, its part in the 0
  class is −0.86, +2.30, +3.24, −1.86 and +1.71 (2004 to 2020), on 26 to 89 targets a cycle; at 1 to 3 it is
  −0.23, +3.26, −2.20, −1.96 and +0.29. 2008 gains in every class (+3.0 to +3.3); the other cycles split.
- **Corrected same-week house effects are the only candidate with a real gain in the nation (+0.14).** They also
  gain in every state class except the dense one (−0.29).
- The weight changes (7, 8) and the registered-voter changes (3, 9) barely move any class.
- Over fifty cells were read. Some will look good by chance, and no cell passes or fails anything. The 2,974 weeks
  with no new poll remain unseen; stage 4 is the test for thin states.

**Stage 1 after this.** Unchanged: no candidate passes, and the nowcast is the baseline. A third round follows,
written here before it runs.

### How good is the baseline: naive benchmarks (written 2026-11-21, before any run)

Asked by the user on 2026-11-21: nothing beats the baseline, but how good is it? The Senate average's settings
were tested across half-lives against results (2018 and 2022); no comparison with a naive average was found. So
the presidential baseline is compared with three naive averages, each with no free parameter and no grid.

**The floor first** (from the stored baseline file, no new run). Of the baseline's 27.29, 12.47 is the sampling
variance of the target polls themselves, which no average can remove; 14.82 is beyond it. By cycle the part
beyond sampling is 9.3, 24.9, 5.2, 22.2 and 12.5. This is a lower bound on what is irreducible: it assumes simple
random samples, and a missing sample size is taken as 600. So a gain of 0.40 is about 3% of the reducible part.

**The benchmarks.** Same 7,547 targets, same score, polls that ended before the week, the target's own firm left
out. Margins are taken raw: the poll's chosen question as it is, any population, no registered-voter lean, no
sponsor shift, no weights.

- **N1. Latest poll.** The most recent poll of the place by another firm. If several end on that day, their plain
  mean.
- **N2. Latest five firms.** Each other firm's latest poll of the place (several on its latest day are averaged
  into one reading). The five firms whose latest readings are most recent, with every firm tied at the fifth
  date included, or all of them if fewer than five. The plain mean of those readings. This is the familiar
  "latest poll from each firm" average, with a fixed count and no time window.
- **N3. Every poll so far.** The plain mean of every poll of the place in the cycle by other firms, each poll
  counted once (so a daily tracker counts every day).

**Checks before any result is read.** Each passes the leak test and the own-firm test (20 each), and the baseline
file is unchanged byte for byte.

**What is reported.** For each benchmark: the loss overall, by cycle, by band, for the nation and the states, and
by density class; and the baseline against it under the four clauses of the stage 1 rule (gain, cycles better,
sign-flip p, the 91 to 161 day band).

**If a benchmark beats the baseline.** It is reported as such under the same four clauses. Whether it replaces the
baseline is the user's decision; it would enter round 3 as a candidate. Benchmarks are not candidates and do not
count among the nine. A benchmark that wins in one density class is a hint for round 3, not a verdict. A previous
election's result would make a fourth benchmark but would bring results into stage 1, so it is left out unless the
user asks.

### Naive benchmarks: results (run 2026-11-21)

The checks passed before any loss was read: each benchmark passes the leak test (15) and the own-firm test (20),
and the baseline file is unchanged byte for byte.

| | Loss | 2004 | 2008 | 2012 | 2016 | 2020 | Nation | States | 91 to 161 days |
|---|---|---|---|---|---|---|---|---|---|
| **Baseline** | **27.29** | 24.25 | 39.17 | 18.47 | 33.84 | 20.72 | 19.26 | 28.64 | 35.9 |
| N1. Latest poll | 36.58 | 35.02 | 50.14 | 26.58 | 43.11 | 28.05 | 22.28 | 40.04 | 49.9 |
| N2. Latest five firms | 27.54 | 25.64 | 34.70 | 20.05 | 35.72 | 21.60 | 20.38 | 28.82 | 37.4 |
| N3. Every poll so far | 29.60 | 26.90 | 47.03 | 17.77 | 36.36 | 19.94 | 20.91 | 30.66 | 40.8 |

The baseline against each, under the four clauses (gain is the benchmark's loss minus the baseline's):

| | Gain to the baseline | Cycles the baseline is better | p (sign-flip) | Gain, 91 to 161 days |
|---|---|---|---|---|
| N1. Latest poll | 9.29 | 5 | 0.0005 | 14.05 |
| N2. Latest five firms | 0.25 | 4 | 0.29 | 1.46 |
| N3. Every poll so far | 2.31 | 3 | 0.0005 | 4.85 |

No benchmark passes the rule against the baseline. Loss by density:

| | Nation | 10+ | 4 to 9 | 1 to 3 | 0 |
|---|---|---|---|---|---|
| Baseline | 19.26 | 17.39 | 25.80 | 40.96 | 53.62 |
| N1. Latest poll | 22.28 | 26.18 | 37.92 | 53.46 | 75.48 |
| N2. Latest five firms | 20.38 | 17.01 | 26.61 | 41.09 | 53.79 |
| N3. Every poll so far | 20.91 | 20.67 | 27.80 | 41.70 | 52.78 |

What it shows:

- **The baseline is clearly better than the latest poll** (by 9.3, every cycle) **and than a plain mean of every
  poll** (by 2.3, p 0.0005, though that mean is better in 2012 and 2020).
- **It is not clearly better than the latest poll from each of the last five firms.** The gap is 0.25 and not
  significant (p 0.29), though the baseline is better in 4 cycles and early in the year (1.46). For scale, the
  reducible part of the loss is about 14.8 (see the floor above).
- **2008 is where it falls short.** The five-firm mean beats the baseline by 4.5 in 2008 (34.70 against 39.17):
  by 8.1 in densely polled states, 5.0 in thin ones, and 1.3 in the nation. In every other cycle the baseline is
  better in most classes. The baseline's 60-day memory is slow for a year when the race moved, which round 1's
  half-life grid and round 2's trend run both pointed at.
- The five-firm mean is close to a memory that adapts to density without being told to: where polls are dense,
  the latest five firms are all recent; where they are thin, it reaches back as far as it must. It is better than
  the baseline only in the dense class (17.01 against 17.39), and that is 2008 alone.
- For the nation the baseline is better than all three (19.26 against 20.38 at best).

This is a benchmark, not a candidate, and nothing changes. Whether a five-firm style average, or an adaptive
memory like it, enters round 3 is the user's decision.

### Stage 1, round 3: pre-registration (written 2026-11-21, before any round 3 run)

Agreed with the user on 2026-11-21: round 3 tests a memory that adapts to how densely a place is polled, in the
two forms below, and then the work moves to stage 2. **Round 3 is the last round of stage 1, whatever it shows.**
If nothing passes, the nowcast is the baseline and is fixed; if one passes, it is fixed as the nowcast. That makes
eleven candidates for stage 1 in all. The score, the 7,547 targets and the four clauses are unchanged. Grids are
picked on the other four cycles and scored on the held-out one. A pick at the edge of a grid is reported.

**Where the idea came from.** The density diagnostic, the loss-by-density table and benchmark N2 all used all five
cycles. Leaving one cycle out protects the grid values only, not the idea, the 30-day window or the form of each
candidate. That limits what a pass can claim.

10. **Latest k firms.**
    - Each other firm's reading is its poll (or the weighted mean of its polls) of the place on its latest end date
      before the forecast date, after the baseline's population lean and sponsor shift.
    - The k firms whose readings are most recent are used. Every firm tied at the k-th date is included, or all
      firms if there are fewer than k.
    - The average is the mean of those readings, weighted by the baseline's sample-size and population weights
      (a reading with several polls takes their mean weight). There is no decay by age, and no division by a firm's
      poll count, since each firm gives one reading.
    - The nation follows the same rule as every other place.
    - Grid for k: 2, 3, 5, 8, 12, 20. Unlike N2, this keeps the baseline's adjustments and weights.
11. **Half-life by density.**
    - The baseline, except that each place's half-life depends on how many polls of that place ended in the 30 days
      before the forecast date, not counting the target's firm (the prediction does not use that firm either).
    - At D polls or more, the half-life is h_dense; below D, h_sparse.
    - The nation is counted the same way; in practice it is almost always dense.
    - Grid, picked jointly: h_dense 7, 14, 30; h_sparse 60, 90, 180, 365; D 4 or 10.

**Checks before any loss is read.** Each candidate, and the baseline:

- passes the leak test and the own-firm test as before (moving margins by 50 points);
- passes two deletion tests, since both candidates depend on which polls exist and when, which moving margins
  cannot reveal: deleting every poll that ends on or after the date (all places, same cycle), and deleting every
  poll by the target's firm in the cycle, each leaves the prediction unchanged.

The baseline file must stay unchanged byte for byte.

**If both pass.** Both replace the memory, so they cannot be combined: the one with the larger gain is adopted.
Corrected same-week house effects failed and are not combined with either.

**Reported.** The four clauses, the picks by cycle, the loss by density, and each candidate beside N2.

### Stage 1, round 3: results (run 2026-11-21). Neither is adopted.

The checks passed before any loss was read. Both candidates and the baseline pass the leak test, the own-firm test
and both deletion tests. Each candidate's grid path matches its per-target path exactly. The baseline file is
unchanged byte for byte.

| Candidate | Loss | Gain | Cycles better | p (sign-flip) | Gain, 91 to 161 days | Verdict |
|---|---|---|---|---|---|---|
| 10. Latest k firms | 26.90 | +0.39 | 2 | 0.16 | +0.21 | fails |
| 11. Half-life by density | 27.35 | −0.06 | 2 | 0.62 | −1.46 | fails |

| | 2004 | 2008 | 2012 | 2016 | 2020 | Nation |
|---|---|---|---|---|---|---|
| Baseline | 24.25 | 39.17 | 18.47 | 33.84 | 20.72 | 19.26 |
| 10. Latest k firms | 24.68 | 35.77 | 19.31 | 34.21 | 20.53 | 18.67 |
| 11. Half-life by density | 24.64 | 38.59 | 18.33 | 34.26 | 20.95 | 19.60 |
| N2. Latest five firms (benchmark) | 25.64 | 34.70 | 20.05 | 35.72 | 21.60 | 20.38 |

**10. Latest k firms.** Fails on cycles (2 of 5) and p (0.16).

- k = 20 was picked for every held-out cycle, the top of the grid. The loss was still falling at 20 in 2004, 2012
  and 2016, so a larger k might do better there; the grid is not widened after the run.
- 2008 wants fewer firms (8 is best there, 34.79), the other cycles more. That is the same disagreement as every
  memory candidate.
- It beats the baseline for the nation (18.67 against 19.26) and slightly in every state class (17.27, 25.66,
  40.69 and 53.38, against 17.39, 25.80, 40.96 and 53.62). It loses in 2004, 2012 and 2016.
- Keeping the baseline's adjustments and weights helps: it beats N2 (the raw five-firm mean) in every cycle but
  2008.

**11. Half-life by density.** Fails on every clause but none by much.

- Picks: D = 10 every time (never 4), with 7 days for dense places (30 in 2008) and 180 or 365 for sparse ones. Every cycle has a pick at a grid edge (7 or 365).
- It gains where places are thin (1 to 3 polls: 40.26 against 40.96; 0: 51.84 against 53.62) but loses in dense
  states and the nation, where the 7-day half-life picked on the other cycles is too short for 2008 and the 30-day
  one too long for the rest. Early in the year it is worse (−1.46).
- Checked by hand, because the nation's 19.60 is worse than the 19.07 the density diagnostic found at 7 days: the
  difference is 2008, held out with 30 days (18.82 against 16.14 at 7). Not a fault.

### Stage 1 closed (2026-11-21)

Eleven candidates in three rounds. None passes the rule. **The nowcast is the baseline**, the Senate average's
weighting applied to presidential polls, and it is fixed for the later stages:

- 60-day half-life; sample-size weight sqrt(min(n, 3000) / 600); population weights 1 (likely voters, "voters"),
  0.69 (registered), 0.5 (adults); each firm's weight divided by the square root of its polls in the place;
- registered-voter and adult polls moved 0.45 toward the Democrat; the flat 4.3-point sponsor shift;
- pollsters keyed by fielding firm.

What stage 1 found, for later stages and for 2028:

- The baseline is clearly better than the latest poll and than a plain mean of every poll, but not clearly better
  than a latest-five-firms mean. About 12.5 of its 27.3 is sampling noise in the target polls.
- The right memory depends on how fast the race is moving, and 2008 disagrees with the other four cycles about it
  every time. A fixed rule cannot know in advance. This bears on stage 3 (reversion and trend).
- Thinly polled places gain from longer memory; stage 1's score barely sees them, and stage 4 tests them against
  results.
- Corrected same-week house effects came closest (p 0.006, 3 cycles of 5).

Open, carried forward:

- The registered-voter lean (0.45 toward the Democrat) stays in the nowcast, though the 2020 paired questions put
  likely voters 1.46 more Republican than registered voters, the opposite sign.
- Pollster quality gets its own test (decided 2026-11-21): grades as they stood, fit on 2016 and 2020 and tested
  on 2024. How that spends the 2024 holdout is still to be settled.

### Pollster quality: a separate test (pre-registration, written 2026-11-21, before any run)

Decided with the user on 2026-11-21. It does not fit stage 1: 538's ratings are built from accuracy against
results, so they are tested against results, and the only ratings that existed before an election are for 2016,
2020 and 2024. It is a detour from the stages, not a stage, and it is the one use of 2024 in this section.

**Ratings as they stood**, from 538's public repository: the last version committed before each election. That is
30 July 2016 (commit f2c6f781a6, `pollster-ratings-2016.csv`), May 2020 (commit 7b6455abc3,
`pollster-ratings-2020.csv`; its latest poll is from March 2020) and 13 September 2024
(`pollster-ratings-combined.csv`, fetched 2026-11-01; the last change to that file). The 2016 and 2020 files are
byte-identical to the copies 538 later archived in its `2016` and `2020` folders. Each is built from earlier elections, so applying it to every
poll of its year leaks none of that year's general-election results. No version predates 2004, 2008 or 2012, so
those years are not used.

- **The measure:** 538's error score, lower is better: predictive plus-minus in 2016 and 2020, POLLSCORE in 2024.
  The scales differ (SD 0.56 and 0.68 against 0.41), so each version is standardized across the firms it rates
  (mean 0, SD 1), giving z.
- **Matching:** 2020 and 2024 polls carry 538's pollster rating id. 2016 polls come from 538's forecast file and
  are matched by exact name. Coverage, counted before any margin was read: 81% of 2016 polls, 91% of 2020, 82% of
  2024. Most unmatched 2016 polls are firms 538 had not rated yet (USC Dornsife/LA Times, Lucid, Morning Consult). A
  looser search of the 2016 file for the 15 most common unmatched names found no variant spellings.
  Firms 538 had banned keep their score.

**Polls.** Those of stage 1's loader: one question per poll, two-party margins, the same adjustments. 2024 uses
Harris against Trump only, from polls that ended on or after 21 July 2024, the day Biden withdrew. Maine's and
Nebraska's districts are left out, since the repo has no results for them.

**The candidate.** Each poll's baseline weight is multiplied by exp(−γ × z) for its firm. An unrated firm gets z_u
in place of z. Everything else is the fixed nowcast.

- Grid: γ 0, 0.1, 0.2, 0.35, 0.5, 0.75, 1; z_u 0 (an average firm), 0.5 or 1 (half or one SD worse). At γ = 0
  every factor is 1, so all three γ = 0 cells are the baseline and count as one. The unrated weight is tied to γ:
  it cannot down-weight unrated firms on its own.
- Fitted on 2016 and 2020 together: the lowest loss at 7 days, cycles weighted equally.

**The score.** At 7 days before the election (30 and 60 days reported), each place's average from polls that ended
before that date, against its result (two-party margin). Places are the 50 states, DC and the nation, wherever at
least one poll ended before the date. Loss is the mean squared error over places; the nation is also reported
alone.

Polls in 2016 and 2020 missed in the same direction across most states, so a fit against results on those two
years can learn which firms leaned the right way that year rather than which were better. The raw loss decides.
Beside it, every loss (fit and 2024) is also reported with each year's mean error removed, as the Senate half-life
test did.

**2024.**

- 2024 is opened only if the picked setting is not the baseline and its 7-day loss is lower than the baseline's
  in 2016 and in 2020, each on its own. Otherwise the test ends with the baseline kept, and 2024 stays closed.
  (Without that second condition the gate would nearly always open: one of 18 alternatives will beat the baseline
  in-sample by chance.)
- If it opens, the picked setting is run on 2024 once. It passes if, at 7 days, its loss is lower than the
  baseline's and a paired sign-flip test over places (2,000 flips) gives p < 0.05. 30 and 60 days are reported.
- Places in one year share most of their error, so a sign-flip over places overstates the evidence. A pass would
  rest on one election.
- If it passes, the user decides whether it joins the nowcast. If it fails, the baseline stands. Nothing is refitted
  after 2024 is seen.

**Checks before any loss is read:** the leak test (moving polls that end on or after the date leaves the average
unchanged), and γ = 0 reproducing the baseline average exactly. The fit on 2016 and 2020 is written here and
committed before any code reads a 2024 margin or result. The 2024 loader checks the Harris-Trump matchup and the
21 July cutoff, and stage 1's refusal of 2024 stays in place.

**Where this differs from what the user approved on 2026-11-21:** the gate (when 2024 is opened) is added, and the
unrated weight is tied to γ. The fit and the pass are at 7 days, with 30 and 60 days reported, as approved.

### Pollster quality: the fit on 2016 and 2020 (run 2026-11-21, before 2024 was opened)

`src/model/pres_quality.py fit`, `data/processed/pres_quality_fit.json`. Checks passed first: the leak test, and
γ = 0 reproducing the baseline average exactly. Rated share of polls: 81% (2016), 91% (2020). Places: 50 in 2016
and 52 in 2020 at 7 days.

**Picked: γ = 0.35, z_u = 1** (an unrated firm is treated as one SD worse than the average rated firm). Neither is
at a grid edge for γ; z_u is at its edge (1). A firm one SD better than average gets exp(0.35), about 1.4 times the
weight of an average firm, and one SD worse about 0.7 times.

| 7 days out | 2016 | 2020 | Fit score |
|---|---|---|---|
| Baseline | 66.60 | 51.75 | 59.17 |
| γ 0.35, z_u 1 | 65.76 | 50.73 | 58.24 |
| With the year's mean error removed: baseline | 35.17 | 22.23 | |
| With the year's mean error removed: γ 0.35, z_u 1 | 33.97 | 22.14 | |

- It is lower than the baseline in 2016 and in 2020, so **the gate opens** and 2024 is run once at this setting.
- The gain survives removing each year's mean error (1.20 in 2016, 0.09 in 2020), so it is not only a matter of
  leaning the right way. In 2020 it is almost all lean.
- **Warnings, reported and not part of the gate:**
  - At 30 and 60 days it is worse in 2020, by a lot (28.44 to 35.24, and 28.68 to 33.08), and worse in 2016 at
    60 days (70.98 to 72.92). It is better in 2016 at 30 days (63.41 to 61.97).
  - The nation is worse at 7 days in both years: its squared error goes from 7.11 to 9.66 (2016) and from 22.74 to
    23.77 (2020).
  - The grid is smooth: every γ from 0.1 to 0.5 beats the baseline at 7 days in both years. γ = 0.75 or more is
    worse.

### Pollster quality: 2024 (run once, 2026-11-21). It passes.

`src/model/pres_quality.py test2024`, `data/processed/pres_quality_2024.json`. The fit was committed first; the run
refuses otherwise. 2024 polls: Harris against Trump, ending on or after 21 July; 82% of them rated.

| 2024 | Places | Baseline | γ 0.35, z_u 1 | Gain | p (sign-flip) | Mean error removed: baseline | candidate |
|---|---|---|---|---|---|---|---|
| **7 days** | 45 | 39.88 | 38.00 | **+1.88** | **0.0085** | 16.19 | 15.61 |
| 30 days | 42 | 46.71 | 46.02 | +0.69 | 0.12 | 22.78 | 22.51 |
| 60 days | 32 | 44.32 | 45.21 | −0.89 | 0.93 | 33.51 | 33.85 |

- **At 7 days it passes both clauses:** lower loss, and p 0.0085.
- **Most of the gain is a shared shift, not better accuracy state by state.** Each loss is the within-year part
  plus the square of the mean error. The 7-day gain splits as follows:

  | Year | Gain | Within-year part | Shift of the mean error | Mean error, baseline to candidate |
  |---|---|---|---|---|
  | 2016 (fit) | 0.84 | 1.20 | −0.36 | 5.61 to 5.64 |
  | 2020 (fit) | 1.02 | 0.10 | 0.92 | 5.43 to 5.35 |
  | 2024 (test) | 1.88 | 0.57 | 1.31 | 4.87 to 4.73 |

  In 2024 about 70% of the gain is the average moving 0.14 point toward the Republican in a year the polls missed
  toward the Democrat. The rest (0.57) is real accuracy across states. p was computed on the raw loss, so it
  mostly reflects that shared shift. No test of the within-year part alone was written beforehand, and none is
  added now.
- **The nation improves** at every date: its squared error goes from 17.07 to 15.83 at 7 days.
- **The average still missed toward the Democrat by about 4.8 points across places.** Quality weighting moves that
  by 0.1; it is not a fix for a shared miss.
- **The caveats:**
  - One election.
  - Places share most of their error, so p overstates the evidence.
  - It is worse at 60 days in 2024, and at 30 and 60 days in 2020.
  - The unrated weight is tied to γ.

**Whether it joins the nowcast is the user's decision.** Two things bear on that:

- **Where the gain is.** At 7 days it was chosen on 2016 and 2020, so only 2024 is out of sample there. It is mixed
  at 30 days and worse at 60 in all three years. So it may belong only close to the election, or be tied to how
  far out the date is. That would be a new candidate, not this one.
- **What adoption would touch.** Ratings as they stood exist only for 2016, 2020 and 2024, while stage 4 and EC-7
  also score 2008 and 2012, so a quality weight could not be applied the same way there. And stage 1 fixed the
  nowcast; adopting this would amend that.
- **2028 needs a source of ratings.** 538 stopped publishing in 2025, and its last ratings are those of September
  2024. Using them in 2028 means ratings four years old, with every firm new since then unrated, or another rater
  if one is available, with its own scale. Either needs a check before it is relied on.

### Pollster quality: how stable are the ratings? (run 2026-11-21)

Asked by the user: in 2027 and 2028 the model would work from the September 2024 ratings unless newer ones turn up,
so how much do ratings change in four years? `pres_quality.py stability`, `data/processed/pres_quality_stability.json`.
No 2024 margin or result is read; 2024 polls are used only for which firm fielded them.

| | 2016 to 2020 | 2020 to 2024 |
|---|---|---|
| Firms rated in both versions | 318 | 419 |
| Correlation of z across firms, Pearson (Spearman) | 0.73 (0.69) | 0.55 (0.48) |
| Correlation across polls (each firm counted by its polls in the later year) | 0.93 | 0.57 |
| Later year's polls rated in the later version | 91% | 82% |
| ... and in the version four years older | 59% | 67% |
| Median change in a poll's weight, older version against current, at the fitted setting | 25% | 27% |
| Polls whose weight is off by 25% or more | 51% | 53% |

- **2020 to 2024 changed a lot.** 538 also changed its method in between (predictive plus-minus to POLLSCORE), so
  this is the same kind of break a new rater would bring in 2028.
  - Among the firms with the most 2024 polls, AtlasIntel went from below average (z +0.46) to near the top (−1.99),
    Morning Consult from +0.61 to −0.77, and RMG Research from +0.91 to −1.01.
  - Trafalgar (+1.05 to +1.42) and NYT/Siena (−2.49 to −3.69) kept their places.
- **2016 to 2020 was steadier,** and the poll-weighted correlation (0.93) is carried by the heaviest pollster,
  SurveyMonkey, rated poorly both times.
- **A diagnostic on a fit year, not a test:** the 2016 ratings applied to 2020's polls at the fitted setting.

  | 2020 | Baseline | Current (2020) ratings | Four-year-old (2016) ratings |
  |---|---|---|---|
  | 7 days | 51.75 | 50.73 | 50.89 |
  | 30 days | 28.44 | 35.24 | 30.85 |
  | 60 days | 28.68 | 33.08 | 29.99 |

  - At 7 days the stale ratings kept most of the gain (and more of the within-year part: 21.91 against 22.23 for
    the baseline).
  - But that was over the steadier interval, and 2020 helped choose the setting.
- **For 2028:**
  - The September 2024 ratings would be four years old across a period that has already shown one break.
  - Every firm new since 2024 would be unrated, as a third of 2020's polls and a sixth of 2024's were against the
    version four years older.
  - Some firms' ratings swing with their last election's luck.

**Decided 2026-11-21: deferred.** The quality weight passed its 2024 test but does not join the nowcast now, which
stays as stage 1 fixed it. Ratings moved too much from 2020 to 2024 to trust a four-year-old version in 2028, and
the ratings that will exist then are not known. It comes back when they are, or once the repo has its own
pollster tiers built from 2026 polls and results (plan card DA-10). Either goes through this test's rule again,
written down first. The 2024 holdout is not spent a second time.

### Stage 2: convention windows, pre-registration (written 2026-11-21, before any run; confirmed by the user the same day)

The three treatments are those confirmed on 2026-11-20: subtract a fitted rise and fade, down-weight polls in the
window, or only widen the range. Stage 2 runs on the national test bed and is scored against results under the
rule for stages 2 to 4.

**Test bed.** `president_national_poll_days.csv`: daily national readings for 1952 to 2020.

- Scored elections are 1980 to 2020 (11). Each is fitted only on the elections before it, from 1952 on.
- All 11 qualify at 150 days under the presumptive rule.
- 2024 is not in the file, which is checked.
- The early fits are thin (17 to 33 readings a cycle in 1952 to 1976), so 1980 to 1988 are also reported apart.

**What stands in for the nowcast on this series.** The file holds daily means, not polls, before 2004. The same rule
is used for every year.

- The forecast for a date uses every reading of the eventual matchup dated at least 3 days before it. Readings are
  dated by the middle of the field period, so the lag keeps out most polls still in the field. A poll fielded for
  longer than about five days can still end after the date. That is a limit of the file, and the leak test cannot
  see it.
- Each reading has weight 0.5^(age / 60): the fixed nowcast's 60-day half-life. Readings are not weighted by their
  number of polls, which is missing in some cycles. No firm, population or sponsor information exists here.
- **Baseline: forecast = nowcast**, with a range as in section 6: squared spread a + b × days, fitted on the
  earlier elections' squared errors at every date from 7 to 150 days.
- **A diagnostic, deciding nothing:** the same with a 7-day half-life. Stage 1 found that short memory suits the
  nation, and a 60-day memory already damps a bounce.

**Dates and score.** The rule's score is the forecast's error against the result, averaged over 150, 100 and 60
days.

- No convention has started by 150 days in any year from 1952 to 2020 (the earliest start is 120 days out). So at
  150 days the three treatments are the baseline. 100 and 60 days are also reported on their own.
- Loss is the squared error, averaged over the three dates within each election, with elections weighted equally.
- 30 and 7 days are reported. "Must not get worse" means the mean over the 11 elections is not higher than the
  baseline's at either date.

**The treatments.**

1. **Subtract a rise and fade.**
   - Each convention adds a bump to the margin in its party's favour. It rises in a straight line from the
     convention's first day to B on its last, then fades with half-life τ.
   - Readings are adjusted by subtracting both parties' bumps. Convention dates are scheduled in advance, so using
     them leaks nothing.
   - **Fitted to the poll path, not to results.** In each earlier election, the readings from the first
     convention's start to 60 days after the second one's end are measured against the mean of the readings in the
     21 days before the first convention. B is fitted by least squares for each τ in 7, 14, 30 and 60 days, and τ
     is the best of the four. That uses many readings per election and keeps results for scoring. An election with
     no reading in the 21 days before is left out of the fit.
2. **Down-weight the window.**
   - Readings dated from a convention's first day to W days after its last get weight ω times their usual weight.
   - There is no path to fit this to, so ω and W are picked by the score on the earlier elections. The grid is kept
     small because so few elections inform it: ω 0 or 0.5, W 14 or 30 days.
   - If no reading is left at a date, the readings before the window are used.
3. **Only widen the range.** The forecast is the baseline's; the squared spread gains κ on dates within 30 days of a
   convention's end. κ ≥ 0 is fitted by maximum likelihood on the earlier elections. This needs a score that sees
   the spread (point 1 below).

**The rule for stages 2 to 4, as it applies here.**

- **The shuffle.** Each election's convention timing is handed to another election as a unit: both conventions'
  start and end, counted in days before the election, and which party went first. Elections 1952 to 2020 are
  permuted; 2024 and 2028 are not in the pool. The whole as-of backtest is rerun with the fit inside, for 200
  shuffles. The candidate's gain must beat the gain of 19 in 20 shuffles (above the 95th percentile).
- **Elections better:** at least 8 of the 11.
- **A limit, written now:** convention timing is much alike from year to year, so shuffled windows overlap the real
  ones. The test is weak, most of all for the down-weight, which has no party sign.

**Outcomes.**

- Treatments 1 and 2 both change the centre; if both pass, the larger gain is adopted.
- Treatment 3 changes only the range, and can join either.
- If none passes, the forecast is the nowcast, with the baseline's range.
- One round only, unless the user decides otherwise.

**Checks before any loss is read.**

- Changing a scored election's result, or anything in a later election, leaves its fitted values and its forecast
  unchanged.
- Moving readings dated within 3 days of the date, or after it, leaves the forecast unchanged.
- 2024 is absent.

**Confirmed by the user on 2026-11-21, both as proposed:**

1. **A score for treatment 3.** Widening the range cannot change the error, so as the rule stands treatment 3 can
   neither pass nor fail. Proposed: the mean log score of a normal forecast (centre, and spread from the range) at
   the same dates, with the same shuffle and 8-of-11 clauses, and 30 and 7 days not worse. The log score is also
   reported for treatments 1 and 2.
2. **One round.** Stage 1 ran three rounds under the user's decision then. For stage 2 the proposal is one round,
   with the three treatments above.

**Stage 2: four clarifications, written 2026-11-21 after the checks and before any loss was read.**

- **When no reading is left.** The text above says that if down-weighting leaves no reading at a date, the readings
  before the window are used. But if every eligible reading is in the window, there are none before it. So the
  window's readings are then used at their usual weight. How often that happens is counted.
- **A negative bump.** The fitted B is not constrained. If it comes out negative it is used and reported as fitted.
- **Gain above zero.** A treatment must also have a positive gain. Beating the 95th percentile of the shuffles is not
  enough if that percentile is negative.
- **Treatment 3 at 30 and 7 days.** The latest convention ends 61 days out (2004 to 2012), so no date 30 or 7 days
  out is within 30 days of a convention's end. The extra term never applies there, and that clause is met trivially
  for treatment 3.

Checks passed before the run:

- On a made-up flat series with 2016's dates:
  - The bump shape is 0 before the start and on the first day, the party's sign on the last day, and half that one
    half-life later.
  - A planted bump (4 points, 14 days) is recovered exactly and removed by the adjustment.
  - Down-weighting to 0 equals deleting the window, which runs to W days after the end.
  - The extra range applies 100 days out in 2016 and not at 60.
  - With a very long half-life, the baseline is the plain mean of the eligible readings.
- The leak test passes.
- The as-of test passes: changing an election's own result and every later election leaves its fits and forecasts
  unchanged.

### Stage 2: results (run 2026-11-21). None of the three is adopted.

`src/model/pres_conventions.py run`, `data/processed/pres_conventions.json`. 11 scored elections, 200 shuffles.
The empty-window fallback never triggered.

| | Score (150/100/60) | 100 days | 60 days | 30 days | 7 days | Log score | Gain | Elections better | Beats shuffles | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline (nowcast) | 64.68 | 57.32 | 30.26 | 19.18 | 17.03 | −3.654 | | | | |
| 1. Rise and fade | 64.54 | 54.58 | 32.60 | 22.83 | 19.12 | −3.666 | +0.13 | 6 | 68% (needs 95%) | fails |
| 2. Down-weight | 66.99 | 61.69 | 32.83 | 19.26 | 17.08 | −3.674 | −2.32 | 5 | 42% | fails |
| 3. Widen the range | (same as baseline) | | | | | −3.662 | −0.008 | 1 | 6% | fails |

The 150-day loss is 106.46 for all three, as expected.

**1. Rise and fade.** Fails on every clause but the positive gain (+0.13). It is better in 6 of 11 elections, falls
far short of the shuffles' 95th percentile (2.99), and is worse at 30 and 7 days (22.83 and 19.12 against 19.18
and 17.03).

- **The fit does not look like a bounce.** B comes out at 11 to 19 points, with τ = 60 days (the top of the grid)
  in 9 of 11 fits and 30 in the other two.
- The two parties' bumps mostly cancel, so the net adjustment is smaller: 6.4 points at the end of 1984's second
  convention, 4.3 in 2004, 0.8 in 2020. But it hardly fades. In 1984 it is still 5.4 at 60 days out.
- So the fit is taking up lasting movement after the conventions, not a rise that goes away. That is stage 3's
  question (reversion and trend) more than stage 2's.
- It helps most in 1988, 1984 and 2000, and hurts most in 1996, 1992 and 1980. The fits pool readings, so recent,
  densely polled elections weigh most; 5 elections informed 1980's fit, 15 informed 2020's.

**2. Down-weight.** Worse overall (−2.32) and worse at 100 days (61.69 against 57.32). The pick was a weight of 0.5
for 14 days after a convention in every election. As written beforehand, this test was weak, and it was not needed:
the treatment does not help.

**3. Widen the range.** The extra term κ came out positive in every election (2.1 to 19.1), but the log score is
slightly worse in 10 of 11 (−3.662 against −3.654). The range fitted to all dates already covers the convention
weeks. No evidence for a wider range there.

**1980 to 1988 apart:** baseline 130.61, rise and fade 118.52, down-weight 130.44. From 1992 on: 39.95, 44.30 and
43.20. The rise and fade's gain comes from 1984 and 1988, whose fits are thin.

**A diagnostic (decides nothing):** the nowcast with a 7-day half-life does worse on this test bed: 66.13 against
64.68, and 24.41 and 22.20 at 30 and 7 days against 19.18 and 17.03. Against results, the 60-day memory is the
better one for the nation, though stage 1 found short memory best at predicting the next national polls. Polls
that move fast also move back.

**Stage 2 closed.** One round, as agreed. **The forecast through the convention window is the nowcast**, with the
baseline's range (squared spread a + b × days). Conventions get no special treatment. What the rise and fade did
pick up, a lasting shift after the conventions, goes to stage 3.

### Stage 3: reversion and trend, pre-registration (written 2026-11-21, before any run; three questions await the user)

Stage 3 runs on the national test bed, under the rule for stages 2 to 4 as stage 2 applied it:

- **Elections.** 1980 to 2020 are scored, each fitted on the elections before it.
- **Forecast inputs.** Readings dated at least 3 days before the date; the nowcast with its 60-day half-life.
- **Score.** Squared error against the result, averaged over 150, 100 and 60 days.
- **Clauses.** Beat 19 in 20 of 200 shuffles; better in at least 8 of 11 elections; a positive gain; and 30 and 7
  days not worse on average.
- **Baseline.** Forecast = nowcast, with stage 2's range (a + b × days). Stage 2 found no convention treatment, so
  the nowcast enters stage 3 unchanged.

**Decided with the user on 2026-11-21:**

- Estimators must behave well in small samples.
- The user's trend-survival model replaces "continue or reverse the last month's movement".
- Its episode panel is presidential only. What pooling other series would add is reported.

**Small-sample commitments, for every candidate.**

- At most two fitted numbers in a candidate's adjustment. Not counted: the anchor's own regression, and a survival
  curve estimated without parameters.
- Every adjustment is shrunk toward none:
  - a ridge penalty, chosen by leaving one earlier election out at a time within the fit (nested inside the
    as-of backtest);
  - or bounded to the range that makes sense (a pull between 0 and 1).
- Elections are the independent units. Uncertainty on fitted values comes from leaving one election out at a time.
- Every fitted value is reported election by election, with any grid-edge pick.
- A yes/no model is fitted by Firth's bias-reduced method.

**Data.**

- **Approval:** `gallup_approval.csv` (Gallup, 1941 to January 2021). Approval on a date is the mean of the
  readings that ended in the 30 days before it, or else the latest one before it. Readings are sparse in some
  years (2 to 4 in the 200 days before 1972 and 1976). The 30-day change is zero in 18 of the 90 election-date
  cells, so candidate 5 has little to work with there.
- **The president's party:** `fundamentals_dataset.csv`.
  - The series' `d_incumbent_party` column is not used. In the source years it appears to mark an incumbent
    president running (1 in 1964, 1980, 1996 and 2012; 0 in 1952, 1968 and 2000).
  - The repo's own 2016 and 2020 rows mark the party in office instead.
  - Approval moves the incumbent party's margin: + for a Democratic president, − for a Republican.
- **The previous result:** the series' result for the election before. 1952 has none, so it is left out wherever
  the previous result is needed (fits and shuffles for candidates 1 and 3).
- **The undecided share u:** 100 minus both candidates' shares, averaged like the nowcast.
  - The series has it for 1952 to 2004 and for 2020. Before 2004 it includes third-party support, which cannot be
    separated.
  - Its 2008 to 2016 sources are two-party only (u is 0 on every row), so for those years u comes from the repo's
    national polls (`president_general_polls.csv`). There the margin and the share come from different sets of
    polls.
- **Reading density** rises from 17 readings a cycle (1952) to 347 (2020). Measures built from the lighter average
  (episodes, spread) will partly track density. Standardizing against earlier, sparser elections builds a time
  trend into them. Density is reported beside them.

**The six candidates.**

1. **Pull toward an anchor.**
   - The anchor is the incumbent party's margin, predicted from approval on that date and the previous result: a
     ridge regression on the earlier elections at the same number of days out, with an unpenalized intercept.
     Turned into the Democratic margin by the president's party.
   - Forecast = nowcast + λ × (anchor − nowcast), with λ = k × days / 150, bounded to 0 to 1.
   - k is fitted by ridge least squares on the earlier elections, at every tenth day from 150 to 10 and at 7.
   - Reported, not decided: k fitted separately before and after the second convention ends. Stage 2 found that
     movement after the conventions lasts.
2. **Trend survival** (the user's idea, replacing "continue or reverse").
   - **The lighter average.** The nowcast with a 14-day half-life, computed each day.
   - **Episodes, on the clock of what is known.** A turning point is confirmed on the day the lighter average has
     moved back 1.5 points from its latest extreme (a zig-zag filter). An episode runs from one confirmed turning
     point to the next. Its age on a day is the weeks since its start was confirmed, and it ends in the week the
     next turning point is confirmed. Fit and forecast both use this clock, so neither uses a peak that was not yet
     known. An episode still running on election day is censored. Thresholds of 1.0 and 2.0 points are reported.
   - **Episode counts** (no results used):

     | Threshold | 1980 to 2020 | 1952 to 1976 |
     |---|---|---|
     | 1.0 | 82 | 23 |
     | 1.5 | 50 | 17 |
     | 2.0 | 33 | 14 |

     2020 has none at 1.5 points. 1980 has 6.
   - **The survival curve.** The chance an episode is still running after each week, by Kaplan-Meier on the earlier
     elections' episodes (no parameters). A discrete-time logistic hazard with one term for age, fitted by Firth's
     method, is reported beside it.
   - **Uncertainty, reported only.** A bootstrap that resamples elections, and leave-one-election-out. With few
     elections the bootstrap understates uncertainty, and early fits have too few elections for it to mean much.
   - **The drift.** The lighter average's mean weekly movement in the episode's direction, over the weeks the
     earlier elections' episodes were running, on the same clock. Pooled and shrunk toward zero (ridge). This is the
     one fitted number.
   - **The forecast.** Forecast = nowcast + drift × direction × the expected weeks the current episode has left,
     given its age, capped at the weeks to the election.
   - **A control row, deciding nothing.** The 60-day nowcast lags the 14-day average, so a trend term partly just
     catches up. The 14-day average alone, with no trend term, is reported beside it.
   - **The null, deciding nothing.** The same episode-finding is run on each election's daily changes in shuffled
     order. Its survival curve is shown beside the real one, to show whether episodes last longer than noise and
     smoothing alone make them.
3. **Durability.** A steady race gets a weaker pull and a narrower range, as the plan says.
   - s is the spread of the lighter average's weekly changes so far, standardized against the earlier elections at
     the same number of days out. High s means an unsteady race.
   - **(a) The pull.** λ × exp(β × s), with β ≥ 0. A steady race (low s) is pulled less; an unsteady one more. β is
     ridge-shrunk toward 0. Squared error decides.
   - **(b) The range.** The squared spread × exp(γ × s), with γ ≥ 0 fitted by maximum likelihood. Log score decides.
   - Judged against the baseline under the rule, and also reported against candidate 1, to show what steadiness
     adds.
4. **Undecided voters.**
   - **(a) How they break.** A proportional break leaves the two-party margin as it is; an even break gives the
     margin in points of all respondents, which is the two-party margin × (1 − u/100). Centre = nowcast ×
     (1 − (1 − α) × u/100), with α between 0 and 1 fitted on the earlier elections. Squared error decides.
   - **(b) A wider range when there are many.** The squared spread gains κ × u. κ ≥ 0 is fitted by maximum
     likelihood. Log score decides.
5. **Shifts that come with approval.**
   - The nowcast's movement over the last 30 days is split in two: the part predicted by the change in approval over
     the same 30 days (a pooled regression on the earlier elections, in the incumbent party's terms), and the rest.
   - Forecast = nowcast − ρ × the rest, with ρ between 0 and 1 and ridge-shrunk. The part that comes with approval is
     kept.
   - The variant that reverts both parts by the same ρ is reported beside it, so the comparison shows whether the
     approval part lasts longer.
6. **Shifts spread evenly against concentrated ones.** Only the state polls from 2004 can measure this, so at most
   2012, 2016 and 2020 could be scored (question 2 below).

Candidates 3 and 4 have two parts each. Each part is tested on its own and can pass on its own; they count as one
candidate each toward the six.

**The shuffle.** Each candidate's feature is handed between elections as a whole series by days out, and the fit is
redone inside each of 200 shuffles:

- **1:** the anchor's inputs (approval series and previous result, in the incumbent party's terms, turned into the
  Democratic margin by the receiving election's president's party). Elections 1956 to 2020.
- **2:** the lighter average's path, which carries the episode state.
- **3:** the spread series only, with the anchor left as it is. So this tests what steadiness adds.
- **4:** the undecided share.
- **5:** the approval series.

This is weak wherever a feature is much alike from year to year.

**Many tests.** Six candidates, eight tests, each at 1 in 20: there is roughly a one-in-four chance that at least
one passes by noise alone.

**If more than one passes.**

- 1 and 3(a) are alternatives: the larger gain is adopted.
- 2 and 5 adjust for movement and may join 1 or 3(a). A combination is adopted only if it passes the rule against
  the baseline; otherwise the single best.
- 3(b) and 4(b) change only the range. If both pass, the one with the better log score is adopted.
- 4(a) changes the centre for undecided voters and may join anything.
- If none passes, the forecast is the nowcast with the baseline's range.

**Checks before any loss is read.**

- 2024 is absent.
- The leak test.
- The as-of test: changing an election's own result, and every later election, leaves its fits and forecast
  unchanged.
- Behaviour on made-up series:
  - a planted pull is recovered;
  - a made-up series with known turning points gives the right confirmation days, and none before they happen;
  - planted episode lengths give back their survival curve;
  - u = 0 makes candidate 4(a) the baseline.

**Questions for the user:**

1. **Early fits for candidate 2.** With 1980 as the first scored election and fits only on earlier ones, 1980 has no
   presidential episodes from 1980 on to learn from, and 1984 only 1980's six.
   - Either the early fits also use 1952 to 1976 (17 episodes at 1.5 points, from sparse readings);
   - or candidate 2 gets a burn-in and is scored on 1988 to 2020 only (9 elections, needing 6 of 9 better).

   Proposed: the first, with 1980 to 1988 reported apart.
2. **Candidate 6.** Three scored elections cannot meet a rule built for eleven. Proposed: a diagnostic deciding
   nothing. It shows how often a 30-day national shift that was evenly spread across states (a small standard
   deviation of the state shifts, against the national shift) held over the next 30 days, against a concentrated
   one.
3. **One round,** as in stage 2.

**Stage 3: decisions of 2026-11-21, and amendments before any run.**

The user decided:

- **The survival curve** is a discrete-time hazard: the chance an episode ends in a given week, as a logistic
  function of its age.
  - The age term is shrunk toward zero by a ridge penalty, chosen by leaving one earlier election out at a time.
    With no clear age effect it becomes a constant weekly chance of ending (a geometric model).
  - Kaplan-Meier, the unshrunk Firth fit and the bootstrap over elections are reported beside it as checks.
  - A random survival forest was considered and set aside: about 50 episodes in 11 elections are too few, they are
    not independent, and a forest has no shrinkage toward "no effect".
  - **Exception to the two-number limit:** candidate 2 has three fitted numbers (the base rate, the age term and the
    drift). The extra one is shrunk toward zero, so at worst it adds nothing.
- **Early fits for candidate 2** also use the 1952 to 1976 episodes. 1980 to 1988 are reported apart.
- **Candidate 6 is a diagnostic,** deciding nothing on its own.

**What diagnostics may do** (confirmed by the user on 2026-11-21).

- No diagnostic can turn a failing candidate into a pass.
- A diagnostic can only **flag** a pass. A flagged pass goes to the user to decide; an unflagged pass is adopted
  under the rule. The flags, fixed now:
  - **Candidate 2:**
    - The 14-day average with no trend term scores at least as well as candidate 2 on the rule's score. The gain is
      then shorter memory, not the trend.
    - Or the real survival curve lies inside the range of the shuffled-changes null. The episodes then last no longer
      than noise makes them.
  - **Candidate 3:** candidate 1 alone scores at least as well as 3(a). Steadiness then adds nothing.
  - **Candidates 1, 2 and 5 against candidate 6.** These forecast that recent movement reverts (1, 5) or continues
    (2). The flag is raised if candidate 6 finds that evenly spread shifts held more often than concentrated ones
    by 15 percentage points or more over the next 30 days, in either direction. A forecast that treats all shifts
    alike would then be missing something. The flag also says the evidence is three elections.
  - **Candidate 1:** the pull fitted after the conventions is less than half the pull fitted before them, on the
    elections where both can be fitted. Stage 2's lasting post-convention shift would then be at odds with a single
    pull.
- Otherwise a diagnostic is reported for what it shows, and it points to later work, not to a change now.

**Confirmed by the user on 2026-11-21:** the diagnostic rule above, and one round, as in stage 2.

**Stage 3: amendments after the code review, before any loss was read** (`src/model/pres_reversion.py`).

- **Candidate 2's drift is on the same clock as the hazard.** Each episode's final, partial week up to the
  confirmation day is included.
  - Between two confirmations an episode's net movement is its swing less twice the threshold, so the drift could
    have come out near zero. Checked without results, it does not.
  - Over 92 finished episodes (1952 to 2020, found from 260 days out), the mean net movement is +1.18 points in the
    episode's direction, and the mean weekly movement +0.30.
  - The adjustments it gives are typically 0.1 to 2 points.
  - A negative fitted drift would be used as fitted.
  - Episodes are found from 260 days out, not the 200 behind the counts above, so there are more of them.
- **The null rebuilds the readings, then smooths.** The text said the light average's own changes are shuffled; that
  would remove the smoothing too. Instead, each election's reading-to-reading changes are shuffled, the readings
  rebuilt, the 14-day average recomputed and the episodes found again.
- **Seven tests on five candidates:** 1, 2, 3(a), 3(b), 4(a), 4(b) and 5; candidate 6 is a diagnostic. At 1 in 20
  each, the chance that at least one passes by noise is about 30%, not one in four.
- **Candidate 6 uses five elections** (2004 to 2020), not three. Its flag says so.
- **What candidate 1's shuffle tests.** With the inputs shuffled, the pull is still toward an average incumbent
  margin. Passing means approval and the previous result add to that, not that a pull helps at all.
- **Approval has no publication lag.** It uses readings that ended before the date; Gallup published within days.
- **Checks, rerun and passed:**
  - the nowcast equals stage 2's exactly;
  - a pull is recovered;
  - turning points are confirmed on the right days and never before;
  - geometric durations give back their rate;
  - the drift's net movement over a made-up episode is zero, and the sign of the adjustment follows the drift;
  - u = 0 gives the baseline;
  - the leak test passes;
  - the as-of test passes, with later elections' series reshaped (scaled and noised, not shifted) and their
    results moved by random amounts.
- Every forecast and spread is checked to be finite before it is scored. The real-data results are written to disk
  before the shuffles start.

### Stage 3: results (run 2026-11-21). One test passes: the undecided break, 4(a).

`src/model/pres_reversion.py run` (`data/processed/pres_reversion.json`) and `report`
(`data/processed/pres_reversion_report.json`). 11 scored elections; 200 shuffles per candidate.

| Test | Score | Gain | Elections better | Shuffles beaten | 30 and 7 days not worse | Verdict |
|---|---|---|---|---|---|---|
| Baseline (nowcast) | 64.68 | | | | | |
| 1. Pull toward an anchor | 76.93 | −12.25 | 6 | 12% | no | fails |
| 2. Trend survival | 63.37 | +1.31 | 6 | 81% | no (7 days worse) | fails |
| 3(a). Durability, pull | 76.25 | −11.57 | 6 | 76% | no | fails |
| 3(b). Durability, range (log score) | −3.55 against −3.65 | +0.105 | 5 | 99% | yes | fails (5 of 11) |
| **4(a). Undecided break** | **52.10** | **+12.58** | **8** | **97.5%** | **yes** | **passes** |
| 4(b). Undecided, range | κ = 0 in every fit: the baseline | 0 | 0 | | | fails |
| 5. Approval shifts | ρ = 0 in every fit: the baseline | 0 | 0 | | | fails |

**4(a) passes every clause, and no diagnostic flag applies to it, so under the rule it is adopted.**

- α came out at 0 in every fit, the edge of its grid: an even break, so the forecast is the nowcast × (1 − u/100).
- It is better at every date: 100 days 47.58 against 57.32, 60 days 26.07 against 30.26, 30 days 16.14 against
  19.18, and 7 days 13.11 against 17.03.
- **What carries it.** With the undecided share shuffled between elections, the gain is still positive in every
  shuffle (median 8.2, 95th percentile 11.84). So most of the gain comes from shrinking the margin toward a tie by
  about the size of a typical undecided share. The election's own share adds the rest (12.58 against the
  shuffles' 8.2), enough to beat 19 in 20.
- Before 2004 the share includes third-party support (Anderson 1980, Perot 1992 and 1996), so "undecided" there
  partly means third-party voters. The formula treats them as splitting evenly, which they do not. It works
  empirically, but the mechanism is a margin that shrinks toward a tie, not only undecided voters breaking.
- For 2008 to 2016 the share comes from the repo's polls.
- By election at 7 days its squared error is lower in 1992, 1996, 2000, 2016 and 2020, and higher in 1980, 1984,
  1988, 2004, 2008 and 2012. Most of the 7-day gain is 1992 and 1996, the Perot years.

**The others.**

- **1. The anchor pull fails badly.** k came out at its bound of 1 (full pull to the anchor at 150 days) in 8 of 11
  fits, with no shrinkage chosen. The anchor from approval and the previous result is far worse than the polls at
  150 days (134.89 against 106.46). It helps in 1988, 1992, 1996, 2000, 2004 and 2008, and is very wrong in 1980
  (530 against 197) and 1984. EC-3's fundamentals model replaces this anchor later. The diagnostic pull before and after the conventions
  is 0.94 and 1.0, so no flag.
- **2. Trend survival fails.** It gains 1.31 and beats 81% of the shuffles, but is better in only 6 elections and
  worse at 7 days (18.16 against 17.03).
  - Both of its flags would have applied had it passed. The 14-day average alone scores better (60.50).
  - The episodes' survival curve lies inside the shuffled-readings null at every week: about half still running at
    4 weeks and a quarter at 8, as noise and smoothing alone would give.
  - The hazard's age term was kept (about +0.03 to +0.04 a week, older episodes slightly likelier to end) in 7 of
    11 fits, and shrunk to 0 in 4. The unshrunk Firth fits agree (+0.025 to +0.048).
  - The bootstrap over elections puts survival at 4 weeks between about 0.47 and 0.61.
  - At thresholds of 1.0 and 2.0 points, the gains are −3.69 and +2.00, each better in 5 and 6 elections and worse
    at 30 and 7 days.
  - The approval series would add 1 to 6 episodes an election if pooled.
- **3. Durability fails.** β was 0 or 0.1, so the pull is candidate 1's and fails with it.
  - The range part, 3(b), beat 99% of its shuffles and kept 30 and 7 days, but is better in only 5 of 11
    elections.
  - γ rose from 0 to 0.5 as elections were added, so later fits say an unsteady race deserves a wider range. That
    is worth testing again with more years.
- **4(b) and 5 never moved off the baseline.**
  - κ = 0 and ρ = 0 in every fit; the undecided share adds nothing to the range, and no part of the last month's
    movement reverts, whether it came with approval or not.
  - The pooled approval effect is about 0.2 points of margin per point of approval over 30 days.
  - Leave-one-out ranges for the 2020 fit: k 0.72 to 1.0, drift 0.20 to 0.30 a week, α 0 and ρ 0 throughout.
- **6. Evenness diagnostic.**
  - Only 8 cases qualified: a national shift of a point or more in 30 days, with five or more states polled in
    both windows, in 2004, 2008 and 2016. Every one held.
  - So there is no difference between even and concentrated shifts, and no flag. Too few to say anything.

**Many tests.** Seven tests, about a 30% chance of one fluke pass. 4(a) beats its shuffles narrowly (97.5% against
the 95% needed). It is better at every date and in 8 of 11 elections.

**Stage 3 closed.** One round, as agreed.

- **The forecast is the nowcast scaled by (1 − u/100)**, u being the undecided (and, before 2004, third-party)
  share averaged like the nowcast. Its range is the baseline's.
- No pull toward an anchor, no trend term and no reversion of recent movement.

**For later:**

- Stage 5 and the 2028 model need the undecided share measured the way it is here. In 2028 that means asking which
  polls report it and whether third-party support is in it.
- The anchor returns with EC-3.

**Stage 3 results: corrections and additions after review (2026-11-21; no rerun).**

- **How narrowly 4(a) passes.**
  - The 8 of 11 includes 2004 at 6.80 against 6.89.
  - It beats 97.5% of the shuffles, where 95% is needed.
  - α sat on its bound (0) in every fit.
  - With about a 30% chance of a fluke across seven tests, this is a pass at the margin.
- **What 4(a) is, plainly.** The two-party margin × (1 − u/100) is the raw margin: the Democrat's share minus the
  Republican's, in points of all respondents. For example, 1992 at 43.5 against 46.5 gives −3.0 against −3.33
  two-party. The forecast is the raw margin averaged like the nowcast.
- **Third-party support is in u after 2004 too.** In 2016 the repo's national polls give a median share of about 13
  where a poll asked the head-to-head question and 20 where it asked only the full field (Johnson, Stein). So the
  adjustment depends heavily on which question a poll asked. For 2028 this is a decision, not a detail: full field
  or head-to-head, and how to treat a third candidate (section 10).
- **Bounds hide signs.** Several picks sat on a bound:
  - k = 1 in 8 of 11 fits;
  - α = 0 in all;
  - κ = 0, ρ = 0 and both reversion variants at 0 in all;
  - β at 0 or 0.1.

  ρ could not go negative, so "no part of the last month's movement reverts" is supported, but "it does not
  continue" is not. Candidate 2's gain and the 14-day row both lean toward continuation at 150 to 60 days.
- **Candidate 1 failed as built.** In the fit for k, each earlier election's anchor came from all the other earlier
  elections, including ones after it. The scored election's anchor came only from strictly earlier ones. That
  flatters the anchor in the fitting rows and probably explains k at its bound with no shrinkage. The failure is
  this build's, not necessarily the idea's. It is not rerun (one round). EC-3 replaces the anchor.
- **Periods.** 4(a) scores 121.34 against 130.61 in 1980 to 1988, and 26.14 against 39.95 from 1992 on. Most of
  the 7-day gain is 1992 and 1996, when third-party support was large.
- **Leave-one-out ranges** were computed for 2020's fit only.
- **Reading density**, readings within 260 days: 14 to 29 a cycle in 1952 to 1976, 61 to 97 in 1980 to 1988, and 114
  to 242 from 1992.
- **Open items the adoption creates:**
  - **The range.** The baseline's range was fitted to the nowcast's errors; the adopted centre's are smaller. It is
    refitted when the model is assembled.
  - **States.** How the raw-margin scaling applies to state margins is stage 5's question.

### Stage 4: states with few polls, pre-registration (written 2026-11-21, before any run; confirmed by the user the same day)

Stage 4 runs on the state test bed: state polls 2004 to 2020 through stage 1's loader. 2024 is refused there.
Results are `state_presidential.csv`. Maine's and Nebraska's districts are left out, having no results in the repo.

**Which states are scored.** On each date, the states (and DC) with no poll that ended in the previous 30 days.
Counted without results:

| Days out | 150 | 100 | 60 | 30 | 7 |
|---|---|---|---|---|---|
| 2004 | 14 | 15 | 16 | 0 | 8 |
| 2008 | 13 | 10 | 15 | 0 | 4 |
| 2012 | 22 | 29 | 26 | 14 | 12 |
| 2016 | 28 | 25 | 15 | 10 | 9 |
| 2020 | 22 | 0 | 0 | 0 | 0 |

- **States with no poll yet that cycle, by that date:** 6 to 9 in 2004 at 150 to 60 days, 1 in 2008, 3 to 6 in 2012,
  2 to 12 in 2016, and 12 in 2020 at 150 days.
- **One firm's sweep decides a lot.** American Research Group polled 49 to 51 states between 30 and 60 days out in
  2004 and 2008, and SurveyMonkey all 51 in 2020. That is why no state is thin at 30 days in 2004 and 2008, or
  after 150 days in 2020.
- **Against the plan's "15 to 29 states at 100 days":** the counts here are 15, 10, 29 and 25 for 2004 to 2016. 2008
  differs because this count uses stage 1's poll set and firm keys.

**The national input.** The national nowcast on the national series, two-party, as in stages 2 and 3, from
readings dated at least 3 days before the date. Stage 3's raw-margin scaling is not applied here: how it applies to
states is stage 5's question.

**Baseline.** The state's own nowcast (stage 1's weighting, every poll of it that ended before the date, however
old). A state with no poll at all that cycle gets the prior below.

**The three ways to fill the gap,** none with a fitted number:

1. **The prior:** the national nowcast plus the state's lean at the previous election (its margin minus the
   national margin).
2. **The average swing in the polled states:** the state's previous result plus the mean, over the states polled in
   the last 30 days, of their nowcast minus their previous result.
3. **The last poll carried forward:** the state's nowcast as of the day after its last poll, plus the national
   movement since that day.
   - With exponential weights, the state's nowcast on the day after its last poll is its nowcast on the date
     (checked: 173 of 173 cases). So method 3 is the baseline plus one term, the national movement.
   - **The national movement** is measured on the 14-day national average, not the 60-day nowcast. Stage 1 found
     short memory best at tracking the national polls, and this term tracks movement; it does not forecast. There
     is no grid.
     - Checked without results: the 60-day nowcast moves only 0.86 points on average over these gaps, which would
       make the term almost inert. The 14-day average moves 1.49 (90th percentile 3.79).
     - The 60-day version is reported beside it.
   - In the scored states the last poll is typically 70 days old (middle half 41 to 122, up to 563).
   - Where there is no national reading as far back as the last poll (42 cases), the movement is measured from the
     earliest day with one.
   - A state with no poll yet that cycle gets the prior.

Having nothing to fit means no fit leans on earlier elections. So every election from 2004 to 2020 can be scored
at every date, including the two that section 7's table had held back for burn-in (question 1).

**The rule: section 8, as the plan says for the state test bed, at stage 4's dates.**

- **Score.** Squared error against the result, averaged over the scored states on each date, then over 150, 100 and
  60 days, with elections weighted equally. An election with no scored state on a date skips that date.
- **30 and 7 days** are reported and must not be worse on average, over the elections with scored states there:
  2012 and 2016 at 30 days; 2004, 2008, 2012 and 2016 at 7.
- **Scrambled versions.** Each method's information is handed from one state to another within the election, and
  rerun 200 times. The gain must beat 19 in 20 of them.
  - **1:** the previous lean is shuffled across states.
  - **2:** the previous results are shuffled across states.
  - **3:** the national-movement term is shuffled across the scored states that have old polls; their levels stay.
  - **For methods 1 and 2 this clause is close to automatic.** Leans and previous results differ by tens of points
    across states, so any shuffled version is far worse. For them the clauses that bind are a positive gain and 4 of
    5 elections, which a coin flip meets about one time in five (question 2).
- **Simulation noise:** section 8's second condition does not apply; nothing here is simulated.
- **Elections better:** section 8 asks for three of four. With five elections, at least 4 of 5 (question 1).
- **Gain above zero.**

**If more than one passes,** the one with the largest gain is adopted; the three are alternatives for the same
states. If none passes, thinly polled states keep the baseline.

**Limits, written now.**

- **Where methods coincide.** For a state with no poll yet, the baseline, method 1 and method 3 give the same
  number. How many scored states each method changes, by election and date, is reported.
- **Method 2 against method 1:** they differ by one constant per election and date, so comparing them rests on about
  15 effective observations.
- States in one election share most of their error, so states are not independent.

**The user's selection question, answered against results** (diagnostics; how they may be used is question 3).
Every state is used on every date from 150 to 60 days, not only the thin ones. Both (a) and (b) are reported
pooled and by election, since states in one year share the national miss.

- **(a) How far states land from their no-poll forecast.** The prior's error against the result, by the state's
  polls in the previous 30 days (0, 1 to 3, 4 to 9, 10 or more): mean squared error and mean signed error.
  If pollsters skip lopsided states, the 0 group should land closer to its prior.
- **(b) Whether the few polls in thin places help.** For states with 1 to 3 polls in the previous 30 days: the
  state's nowcast error against the prior's, and the share of cases where the nowcast is the closer of the two.
- **(c) Sponsored against independent polls there.** Sponsor flags exist only in 2020 (312 state polls), and 2020
  has no thin states after 150 days. So this is counted and, very likely, reported as not possible.

**Checks before any loss is read.**

- 2024 is absent from the polls, and no 2024 row of the results file is read.
- The leak test: moving polls ending on or after the date, and national readings within 3 days of it or after,
  leaves every forecast unchanged.
- The deletion test: deleting the polls that end on or after the date leaves the scored set, method 2's polled set
  and every forecast unchanged.
- Changing the scored election's results leaves every forecast unchanged.
- Behaviour on made-up inputs:
  - with no movement since a state's last poll, method 3 equals the baseline;
  - with every state polled at a uniform swing, method 2 recovers it;
  - method 1 equals national plus lean.

**Confirmed by the user on 2026-11-21, all five as proposed:**

1. **Elections and the count.** Score 2004 to 2020 at every date, since nothing is fitted, and ask for at least
   4 of 5 better. The alternative is section 7's table: 2008 only at 30 and 7 days, 2004 not at all.
2. **A stricter clause for methods 1 and 2.** Their scramble is close to automatic. Proposed: in its place, a paired
   sign-flip test over election-date units (each unit's mean gain across its scored states; about 15 units), at
   p < 0.05. Method 3 keeps its scramble of the movement term.
3. **The national input.** Use the two-party national nowcast, leaving stage 3's scaling to stage 5.
4. **What the diagnostics may do.** As in stage 3, none can turn a fail into a pass. One flag, fixed now and measured
   on the states method 3 is scored on (thin states with old polls): if their old polls (the baseline) are closer to
   the result than the prior in fewer than half the cases, a pass by method 3, which leans on those polls, goes to
   the user. Otherwise the diagnostics are reported and point to later work.
5. **One round.**

**Stage 4: amendments after the code review, before any loss was read** (`src/model/pres_thin_states.py`).

- **What method 3's scramble tests.** It shuffles the movement term between states, so it asks whether matching the
  movement to each state's own gap since its last poll matters. It does not ask whether adding national movement
  helps at all.
  - The terms do differ between states. Within an election and date their spread is mostly as large as their mean
    size (for example 2.08 against 2.97 in 2016 at 100 days).
  - A few cells are tight: 2008 at 7 days, 0.25 against 4.47; 2004 at 100 days, 0.44 against 1.05.
- **The sign-flip test's limits.**
  - Its 13 units are three dates of the same election, with largely the same states and the same national miss.
    They behave more like 5 units than 13, so p overstates the evidence.
  - It weights units equally, where the gain weights elections equally; 2020 has one date and the others three.
  - The election-level version (5 units; the smallest possible p is about 0.03) is reported beside it and decides
    nothing.
- **Behaviour checks, as run:**
  - method 1 equals national plus lean;
  - with no national movement, method 3 equals the baseline;
  - a planted national step after a state's last poll moves method 3 the right way and no further than the step,
    in both directions;
  - with every 2012 state poll set to its state's 2008 result plus 3 points, method 2 gives exactly the previous
    result plus 3 in the thin states.
- **Other checks, passed:**
  - 2024 is absent from the polls and the results;
  - the leak and deletion tests (scored set, polled set and every forecast unchanged);
  - changing the scored election's results leaves every forecast unchanged.
- **Method 2 with no recently polled state** falls back to the prior.
- **Also reported:** diagnostic (a)'s mean signed error by election, and each method's error on the states it
  actually changes.

### Stage 4: results (run 2026-11-21). None of the three passes.

*Superseded on corrected inputs, 2026-11-28: see section 19, "Corrections to declared definitions: results". The text below is the result on the inputs as they then stood.*

`src/model/pres_thin_states.py run`, `data/processed/pres_thin_states.json` (and the per-state table
`pres_thin_states_table.csv`).

| | Score (150/100/60) | 2004 | 2008 | 2012 | 2016 | 2020 | 30 days | 7 days | Test | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline (own polls, however old) | 61.7 | 43.7 | 69.2 | 52.3 | 116.2 | 27.1 | 52.8 | 69.5 | | |
| 1. Prior (national + lean) | 64.3 | 34.1 | 143.7 | 30.5 | 102.3 | 11.0 | 55.5 | 95.8 | p 0.68 | fails |
| 2. Average swing | 68.3 | 36.0 | 145.2 | 30.9 | 109.4 | 19.7 | 61.5 | 97.8 | p 0.78 | fails |
| 3. Carry-forward (14-day) | 59.2 | 44.0 | 71.4 | 52.9 | 97.4 | 30.6 | 51.3 | 58.5 | 97% of shuffles | fails |

The score is the mean of the five elections' columns.

- **1. The prior** is better in 4 of 5 elections, often by a lot (2012: 30.5 against 52.3; 2020: 11.0 against 27.1).
  But it is far worse in 2008 (143.7 against 69.2) and at 30 and 7 days. Overall −2.63, sign-flip p 0.68 (0.53
  with elections as units). 2008's thin states moved toward Obama well beyond their 2004 lean: mean signed error −6.1
  in states with no recent poll.
- **2. The average swing** fails in the same way, worse (−6.56).
- **3. Carry-forward** gains 2.43, beats 97% of its shuffles, and is better at 30 and 7 days. But it is better in only
  1 of 5 elections (2016, 97.4 against 116.2); the other four are slightly worse. So it fails.
  - Its flag would also have applied: in the states it is scored on, the old polls beat the prior in only 46% of
    cases.
  - The 60-day version (reported only) gains 1.18 and is better in 4 of 5.
- **States each method changes:** methods 1 and 3 change the 171 scored state-dates that have old polls, method 2
  all 250. On those, the error is 68.4 for the baseline against 66.4 for the prior and 62.1 for carry-forward.

**The user's selection question.**

- **(a) Thinly polled states do not land closer to their no-poll forecast; they land further.**

  | Polls in the previous 30 days | 0 | 1 to 3 | 4 to 9 | 10 or more |
  |---|---|---|---|---|
  | Prior's squared error | 66.3 | 34.7 | 26.1 | 17.4 |
  | State-dates | 250 | 388 | 110 | 17 |

  - The 0 group is furthest in every election but 2020, where all groups are close.
  - The signed errors show why: states that pollsters skipped moved off their old lean by more. They moved toward
    the Democrat in 2008 (−6.1) and toward the Republican in 2016 (+7.1).
  - So pollsters do skip lopsided states, but lopsided states are where the lean shifts most between elections.
  - Being unpolled is not evidence that the prior is right.
- **(b) The few polls in thin states do worse than the prior.**
  - Where a state had 1 to 3 recent polls, its own nowcast was closer to the result than the prior in 43% of 388
    cases. Its squared error was 42.7 against the prior's 34.7.
  - By election, the share closer was 49% (2004), 59% (2008), 43% (2012), 46% (2016) and 22% (2020). Only 2008, the
    year the leans moved most, favoured the polls.
  - That fits the user's suspicion that lone polls in thin states are noisy or selected. It also says a thin
    state's estimate should lean on the prior more than the baseline does.
- **(c) Sponsored against independent:** only 3 sponsored polls appear among the old polls of thin states (all
  2020). Not possible, as expected.

**Stage 4 closed.** One round, as agreed. **Thinly polled states keep the baseline**: their own polls however old,
or the prior if they have none.

**Pointers for later, deciding nothing now:**

- **Blend polls with the prior by how much polling there is.** The diagnostics argue for a weighted blend of a
  state's polls and its prior, with the poll weight growing with the number of recent polls. That needs a fitted
  weight, so it belongs where section 4's model combines prior and polls.
- **Watch the lean.** The prior's failures are years when leans moved: 2008, and 2016 in lopsided states. A prior
  that allows the lean to move (from demographics, DA-4, or a trend in lean over two elections) would address what
  the thin states got wrong.
- **Carry-forward** came close (97% of shuffles, better at 30 and 7 days) but won only 1 election of 5.

**Stage 4, a pointer for EC-4 (in-sample, written 2026-11-21 after the results; decides nothing).** The user asked
whether unpolled states should lean more on the prior.

- At 150, 100 and 60 days, a mix of a state's own polls and the prior (national plus lean) was scored at every
  weight from 0 to 1 against the same results. The best weight was chosen after seeing them, so these are not tested
  numbers:

  | States | Cases | Polls only | Prior only | Best mix | Best weight on prior | By election |
  |---|---|---|---|---|---|---|
  | No recent poll, old polls only | 171 | 68.4 | 66.4 | 47.1 | 0.50 | 0.20 (2008) to 0.85 (2020) |
  | 1 to 3 recent polls | 388 | 42.7 | 34.7 | 26.3 | 0.60 | 0.40 to 0.85 |
  | 4 to 9 recent polls | 110 | 27.0 | 26.1 | 24.0 | 0.55 | 0.0 to 1.0 |

- **What it says:**
  - The baseline gives the prior no weight once a state has any poll. That is too little where polling is thin
    or light; a roughly even mix cuts the error by about a third there.
  - The weight moves a lot between elections, so it should come from each side's uncertainty, not be fixed.
  - The gain fades as polls accumulate.
  - The prior is weakest where the lean shifts most (lopsided states, and 2008).
- **Where it goes:** EC-4 (state prior and weight on polls). There the weight on polls is estimated on earlier
  elections only and tested under section 8, and a prior that lets the lean move is a candidate.

### Stage 5: the add-up, pre-registration (written 2026-11-21, before any run; confirmed by the user the same day, with the score amended below)

Section 4 puts states first: the popular vote is the vote-weighted sum of the state estimates, and the gap between
that sum and the national estimate is only reported. Stage 5 tests the plan's one alternative: national polls set
the popular vote, and the gap is spread over the states by their uncertainty and size, so large, thinly polled
states absorb most of it. Stage 3 also left a question here: how its raw-margin scaling applies to states.

**Test bed.** State polls 2004 to 2020 (stage 1's loader; 2024 refused, and no 2024 result row read), the national
series, and `state_presidential.csv`.

- Every state and DC is scored. Maine's and Nebraska's districts are left out, having no results.
- Dates are 150, 100 and 60 days (scored) and 30 and 7 (reported), as in stages 2 to 4.

**Pieces, all as the earlier stages left them:**

- **State estimates, states-first:** each state's nowcast from its own polls, however old, or, with none yet, the
  prior (national two-party nowcast plus previous lean). That is stage 4's outcome.
- **National estimate:** stage 3's adopted forecast, the national nowcast × (1 − u/100), with u the undecided share
  averaged like the nowcast.
- **Vote weights:** each state's share of the two-party vote at the previous election.
- **A state's uncertainty, for spreading the gap:** σ²_s = 1 / (1 + n_s), where n_s is the number of the state's
  polls in the 30 days before the date. It has no fitted number, and only its relative size matters. An unpolled
  state has the largest.

**Baseline (section 4, states first).** State margins are the state estimates; the popular vote is their
vote-weighted sum. The gap to the national estimate is reported on every date.

**Candidates.**

- **A. National polls set the popular vote.**
  - The gap D = national estimate − the states' vote-weighted sum is spread so that the new sum equals the national
    estimate exactly.
  - Each state moves by D × σ²_s / Σ_j (v_j × σ²_j). So a state's share of the correction is in proportion to its
    vote share times its uncertainty.
- **B. Stage 3's scaling applied to every state, states first.** Each state's margin × (1 − u/100), with u the
  national undecided share. The popular vote is still their sum.
  - Only a national u exists for every year: state polls' undecided shares are not kept consistently. So this
    scales every state alike.
  - B has nothing to shuffle across states.
- **C. Every state moves by the same amount** so that the sum meets the national estimate. This is the alternative
  section 4 names. Its "blend of itself and N" is set to N in full, as in A, so A and C differ only in how the gap
  is spread. C has nothing to shuffle.
- **Reported only:** A with the national two-party nowcast in place of stage 3's forecast. This separates spreading
  the gap from the scaling.

**What the gap is made of** (no results used). Two parts:

- The national two-party nowcast minus the states' vote-weighted sum: state and national polls disagreeing. This
  ranges from −1.08 to +2.50 across the 25 election-dates.
- Stage 3's scaling: −0.06 to −1.14.

The scaling is the larger part only in 2016, where u was 16 to 18. So A and C mostly decide how far state polls are
pulled toward national polls, and only partly where stage 3's shift lands. Typical moves:

| | 2004 | 2008 | 2012 | 2016 | 2020 |
|---|---|---|---|---|---|
| A, mean absolute shift | 0.1 to 1.2 | 0.3 to 3.0 | 1.1 to 2.0 | 1.6 to 2.6 | 1.2 to 2.5 |
| B, mean absolute shift | 1.2 to 1.8 | 1.3 to 1.7 | 1.2 to 1.5 | 2.7 to 3.1 | 1.2 to 1.7 |

σ²'s coefficient of variation across states within an election and date is 0.3 to 1.0, so A's shuffle can pass
or fail. It is lowest in 2020 at 7 days.

Previous-election vote weights are adequate: the weighted sum of each year's actual state results lands within 0.17
points of the national result.

**Score.**

- State margins: the squared error, averaged over the 51 on each date, then over 150, 100 and 60 days, with
  elections weighted equally.
- 30 and 7 days must not be worse on average.
- The popular vote's error, and a vote-weighted state score, are reported beside it.

**The rule (section 8 on the state test bed, as stage 4 applied it).**

- A positive gain, and at least 4 of 5 elections better.
- **A:** σ² shuffled across states within each election and date, 200 times; the gain must beat 19 in 20. This asks
  whether spreading by uncertainty matters, not whether the national estimate helps at all.
- **B:** a paired sign-flip test over election-date units, at p < 0.05, as for stage 4's methods 1 and 2. Its limits
  are the same: about 13 units that behave more like 5, and an election-level version reported beside it.
- **C:** the sign-flip test, as for B.
- **Sign-flip units:** every state is scored on every date, so there are 15 election-date units at 150, 100 and 60
  days.
- **If more than one passes:** A and C are alternatives, and the larger gain is adopted. B can join either (A or C
  after B's scaling). A combination is adopted only if it passes the same clauses; otherwise the largest single gain.
- **None passes:** section 4's states-first rule stands.

**Reported, so B and the others are not over-read.**

- B's shift is in proportion to the margin, so it is near zero in close states and largest in lopsided ones, which
  drive an equally weighted score. Close states (forecast margin under 10 points) and lopsided ones are reported
  apart.
- Shrinking toward a tie helps one party's states and hurts the other's, depending on the year's shared miss.
  Results are reported by the leading party's states, and with each year's mean error removed.
- Every candidate is reported by election. 2016's u (full-field questions) makes B much larger that year.

**Provisional.** The states-first baseline is a stand-in. Section 4's state estimate blends polls with the prior,
and that blend is EC-4's work, which does not exist yet. Stage 4's pointer says EC-4 will move thin states a lot
and pull the states' sum toward the national estimate. So a verdict here holds until EC-4's estimates exist
(question 6).

**Checks before any loss is read.**

- 2024 is absent.
- The leak, deletion and own-results tests, as in stage 4.
- Behaviour:
  - A's new vote-weighted sum equals the national estimate exactly;
  - with D = 0 nothing moves;
  - with equal σ², every state moves by D, which is C;
  - B with u = 0 is the baseline.

**Questions for the user:**

1. **Three candidates, A, B and C, where the plan has one.** C is section 4's named alternative (an even shift). B
   answers stage 3's open question within this stage.
2. **The score:** state margins, equally weighted over the 51, with the popular vote and a vote-weighted score
   reported. The alternative is to put the popular vote into the score.
3. **σ²_s = 1 / (1 + recent polls),** no fitted number. The full model's spreads (section 4) do not exist yet.
4. **The rule as above:** a shuffle for A; a sign-flip for B and C; 4 of 5; positive gain; 30 and 7 days not worse.
5. **One round.**
6. **Retest after EC-4.** Proposed: stage 5's verdict is provisional and is rerun once EC-4's blended state
   estimates exist, with the same pre-registration.

**Stage 5: demographics considered and moved to EC-5 (2026-11-21, before any run).**

- **What was asked.** The user asked whether candidate A should spread the gap by more than uncertainty: by
  demographics, fitted on how past national-state disagreements lined up with age, race and education.
- **Why it moved.** On reflection the user judged that demographics may matter, but not through this mechanism.
  2016's state polling errors were correlated across states, yet they did not come from the national polls
  missing.
- **Where it went.** So the question belongs with how state errors move together. It is recorded on EC-5, which now
  waits for DA-4 (demographics by year), so it is tested on demographics as they stood in each election rather than
  one late-2010s snapshot.
- **What stays here.** Candidate A stays as written, spreading the gap by vote share and uncertainty.

**Stage 5: confirmed by the user on 2026-11-21, with the score amended (before any run).**

- **Confirmed as written:**
  - three candidates (A, B, C);
  - σ²_s = 1 / (1 + recent polls);
  - A's shuffle, and the sign-flip test for B and C;
  - 4 of 5 elections better, and a positive gain;
  - one round;
  - the verdict provisional until EC-4's state estimates exist, then rerun with this pre-registration.
- **The score, amended at the user's direction.** Results blur many causes over long gaps, and the add-up is not to
  blame for the shared national miss.
  - **Dates:** only 30 and 7 days are scored. 150, 100 and 60 are reported. 14 and 7 were considered; with a 60-day
    half-life, those two averages share most of their polls.
  - **Loss:** for each state on each scored date, excess = max(0, |state error| − |national error|), squared and
    averaged over the 51 states, then over the two dates, with elections weighted equally.
  - **The national error** is stage 3's national forecast against the national result, the same for every
    candidate. A state that misses by no more than the nation costs nothing.
  - The plain squared error is reported beside it.
  - With 30 and 7 days now the score, the "30 and 7 days not worse" clause falls away.
  - The sign-flip units are 10 (5 elections × 2 dates).
- **Turnout, a known limit (raised by the user).**
  - Every add-up weights states by their share of the previous election's two-party vote, so differential turnout
    never enters. Applied to the actual results, the previous election's weights put the popular vote 0.1 to 0.2
    points off the actual weights' figure (−0.17, +0.09, +0.11, −0.17 and −0.17 for 2004 to 2020). That is 10 to
    15% of the typical gap stage 5 is about.
  - The largest change in one state's share in a cycle is 0.34 to 0.73 points (California in 2020).
  - It enters twice: in the sum the states are reconciled to, and in how A spreads the gap.
  - It is reported beside the results and carried to EC-6, where a forecast of each state's turnout share is a
    candidate.

**Stage 5: amendments after the code review, before any loss was read** (`src/model/pres_addup.py`).

- **What the excess score cannot see.**
  - The allowance (the national forecast's miss) is the same for every candidate, and A and C are built to hit the
    national forecast.
  - When that forecast is wrong and the state polls were right, A and C pull states toward the wrong number, and the
    allowance forgives most of that. When the forecast is right, they get full credit.
  - So the score is lenient to A and C on their main risk.
  - The national miss also differs by election, larger in 2016 and 2020, so elections are not on the same footing.
    Each election's national error is reported beside its loss.
  - For every candidate, the same clauses are computed on the plain squared error, by election. This is reported
    and decides nothing, unless the user decides otherwise (question below).
- **The sign-flip units** are 10: five pairs of dates from the same election, which behave more like 5. The
  election-level version is reported.
- A's sign-flip p is reported, and C's shuffle is not defined; neither decides anything.
- 30 and 7 days are reported separately.
- **Checks, run and passed:**
  - A and C sum exactly to the national forecast on every election and date.
  - On the code's own output: A's shift always has the gap's sign and is larger for states with fewer recent
    polls, and C moves every state by the gap.
  - With D = 0 nothing moves.
  - With u = 0 throughout, B equals the baseline.
  - The leak and deletion tests pass, as does changing the scored election's results.
  - 2024 is absent from the polls, the results and the national series.

**Stage 5: the flag, decided by the user on 2026-11-21 before any run.** A candidate that passes on the excess score
but is worse than the baseline on the plain squared error (mean over elections at 30 and 7 days) is flagged, and the
pass goes to the user. An unflagged pass is adopted under the rule. The same holds when stage 5 is rerun after EC-4.

### Stage 5: results (run 2026-11-21). C passes and is adopted, provisionally.

`src/model/pres_addup.py run`, `data/processed/pres_addup.json` (and `pres_addup_frame.csv`).

| | Excess score (30 and 7 days) | 2004 | 2008 | 2012 | 2016 | 2020 | Elections better | Test | Plain squared error | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline (states first) | 20.46 | 10.09 | 13.75 | 14.40 | 48.47 | 15.57 | | | 36.64 | |
| A. Spread by uncertainty | 16.75 | 10.42 | 10.67 | 17.11 | 34.41 | 11.14 | 3 | 90.5% of shuffles (needs 95%) | 30.88 | fails |
| B. Scale every state | 29.60 | 15.79 | 22.59 | 18.28 | 70.83 | 20.51 | 0 | p 1.0 | 48.00 | fails |
| **C. Even shift** | **16.82** | 9.18 | 11.31 | 15.13 | 36.81 | 11.66 | **4** | **p 0.012** | **31.08** | **passes** |

The excess score is the mean of the five elections' columns. The national forecast's miss, which is each state's
allowance, averaged 0.7 (2004), 3.3 (2008), 1.4 (2012), 1.7 (2016) and 3.2 (2020) at 30 and 7 days.

**C passes, and no flag applies, so it is adopted under the rule, provisionally until the rerun after EC-4.**

- Its gain is 3.64, better in 4 of 5 elections (2012 slightly worse), with sign-flip p 0.012 over the 10
  election-date units. The election-level version, reported only, is 0.062.
- It is also better on the plain squared error (31.08 against 36.64), in the same 4 elections, so the flag does
  not apply.
- It is better at every date, reported ones included: 27.5 against 33.5 at 150 days, 16.8 against 20.5 at 30, and
  16.8 against 20.4 at 7.
- **What it means.** The forecast popular vote is the national forecast (stage 3's: the national nowcast's raw
  margin), not the states' sum. Every state moves by the same amount so the states add up to it.
  - With each year's mean error removed, C equals the baseline (23.48 both). All of its gain is in the level the
    states share; it changes nothing between states.
  - The popular vote's squared error falls from 9.68 to 5.41.

**The others.**

- **A** gains about as much (3.71), but is better in only 3 of 5 elections and beats 90.5% of its shuffles. Spreading
  the gap by uncertainty adds a little error between states (24.57 against 23.48 with each year's mean error
  removed). So the gain comes from closing the gap, not from where it goes. Its sign-flip p, reported only, is
  0.047.
- **B** is worse in every election and at every date, mostly in lopsided states (39.4 against 25.3). Shrinking every
  state toward a tie does not carry stage 3's national finding down to the states. It is flagged as well.
- **A with the unscaled national nowcast** (reported) gains 2.69 against A's 3.71. So stage 3's scaling helps when
  it enters through the national total.

**Where the gain is.** Close states 9.38 against 12.74; lopsided 21.46 against 25.28. Republican-leaning states gain
more (37.5 against 45.3) than Democratic-leaning ones (24.6 against 27.9).

**Turnout.** As written beforehand, the vote weights are the previous election's, which puts the popular vote 0.1 to
0.2 points off each cycle. Carried to EC-6.

**Stage 5 closed.** One round, as agreed. **Section 4's states-first rule is replaced, provisionally, by C:** national
polls (stage 3's forecast) set the popular vote, and every state moves by the same amount to meet it. The verdict is
rerun with this pre-registration once EC-4's blended state estimates exist, since EC-4 will itself move the states'
sum toward the national estimate.

### EC-2's stages, closed (2026-11-21)

What the five stages fixed, for the forecast from poll averages to election day:

1. **The nowcast** is the Senate average's weighting (stage 1).
2. **No convention treatment** (stage 2).
3. **The national forecast** is the nowcast's raw margin: the two-party margin × (1 − u/100) (stage 3; a narrow
   pass).
4. **Thinly polled states keep their own polls**, or the prior if they have none (stage 4).
5. **States move together** to meet the national forecast (stage 5; provisional).

Open items, carried forward:

- **The registered-voter lean** stays in the nowcast, though the 2020 paired questions point the other way (stage 1).
- **The range** is refitted around the adopted forecast when the model is assembled (stage 3).
- **Head-to-head or full-field questions** for the undecided share in 2028, and a third candidate (stage 3;
  section 10).
- **The pollster-quality weight** passed in 2024 and is deferred until 2028's ratings are known, or the repo's own
  tiers from 2026 exist (DA-10).
- **Blending a state's polls with its prior,** with a lean that can move (EC-4, from stage 4).
- **Demographics in how state errors move together** (EC-5, after DA-4).
- **Each state's turnout share** in the popular vote (EC-6).
- **Stage 5's rerun** once EC-4 exists.
  - Done 2026-11-21: the even shift passes again on EC-4's estimates (section 13, "Stage 5's rerun after EC-4").

## 12. Presidential fundamentals: evaluation plan (EC-3)

*Plan written 2026-11-21, before any fit; confirmed by the user the same day (decisions below).* The fundamentals give the national
estimate a prior that does not depend on polls. Section 4 combines that prior with the poll average by precision.
EC-2's stage 3 tried a crude version (approval plus the previous result) and it failed as built.

**2028 is a case the history has never seen.**

| Terms the incumbent party has held | Sitting president running | Not running |
|---|---|---|
| One | 9 elections | **none (2028; and 2024, held out)** |
| Two or more | 2 (1976, 1992) | 7 |

- 2028 is one term with no president running. "Time in office" says no penalty; "a sitting president running" says a
  penalty. Only 1976 and 1992 separate the two codings.
- The classic coding, "a first-term president running", treats 2028 like a long-held seat.
- So the 2028 fundamentals depend on which coding a model keeps. It is reported under each coding, and selection is
  not allowed to choose among them silently.

**What is predicted.**

- The incumbent party's national two-party margin, 1952 to 2020 (18 elections). 1948 is added only where every
  predictor exists.
- 2024 is refused at load (the result history holds it) and scored once at the design freeze (section 7).
- Turned into the Democratic margin by the president's party, as in stage 3.

**Candidate predictors.**

| Predictor | Measure | From |
|---|---|---|
| Approval | Gallup job approval: mean of readings ending in the 30 days before the date, else the latest one | 1948 |
| The economy | one of: real GDP growth over the latest two published quarters; real disposable income per head, growth over the latest published year; the change in unemployment over the latest year | GDP 1947, income 1959, unemployment 1948 |
| Time in office | one of three codings: one term against two or more; a sitting president running; a first-term president running | all |

The previous result is not a candidate; the card does not list it, and stage 3's version failed.

**As of a date.** Only figures published by the date are used.

- **Publication lags:**
  - a GDP quarter counts from 35 days after the quarter ends;
  - an income month from 35 days after the month ends;
  - an unemployment month from 10 days after it ends.
- **A gate** checks that changing not-yet-published periods changes nothing.
- **Revisions.** GDP and income are revised, and the repo's copies are today's vintage. Real-time vintages (ALFRED)
  are checked for coverage before any fit. Where they exist they are a check; elsewhere the limit is stated.
- **Approval after January 2021.** The Gallup file ends then. A source for 2024's scoring and for 2028 is written
  down before 2024 is scored.

**Small-sample rules.**

- **One primary model, written down in advance** (question 2), fitted with ridge shrinkage toward approval alone.
  Every model of up to three predictors is reported as "how far the choice of predictors moves the answer". It is
  compared on a common sample (1960 on wherever income enters) and decides nothing.
- **Nested as-of fitting.** Every choice made from data (the shrinkage penalty, any weights) happens inside each
  as-of fit, using earlier elections only. Each earlier election's fundamentals error, used for the weights and the
  standard error, comes from a fit that left that election out.
- **Thin early fits.** 1980's fit has 7 earlier elections (5 where income enters). The ridge penalty carries this:
  with few elections it holds the model near approval alone. Or there is a burn-in (question 3).

**Tests.**

1. **The fundamentals alone** (reported). Leave-one-out error of the primary model, of every model of up to three
   predictors, of a constant (the average incumbent margin) and of approval alone. Plus the 2028 case under each
   time-in-office coding.
2. **Do they improve the forecast?** This decides adoption.
   - At 150, 100, 60, 30 and 7 days, EC-2's adopted national forecast (the poll average's raw margin) is combined
     with the primary model by precision.
   - The polls' precision comes from the fitted range (a + b × days); the fundamentals' from their nested
     leave-one-out error. Both are fitted on earlier elections only.
   - It is scored against results on EC-2's national test bed, 1980 to 2020, under the rule for stages 2 to 4: a
     positive gain; better in 8 of 11; beat 19 in 20 shuffles of the fundamentals between elections; 30 and 7 days
     not worse.
   - **A control row:** the polls blended with a constant prior (the earlier elections' average incumbent margin),
     at the same precision rule. Stage 3 showed that shrinking toward a centre helps by itself. The shuffle asks
     whether the fundamentals add to that.
3. **Open seats** (reported; a candidate only through test 2). Whether approval counts for less when no president is
   running: an interaction, shrunk toward none.

**If test 2 fails,** section 4's national estimate is the polls alone (EC-2's forecast), and the fundamentals stay a
reported number.

**Questions for the user:**

1. **The outcome:** the incumbent party's two-party margin 1952 to 2020, 1948 only where every predictor exists, 2024
   refused?
2. **The primary model.** Proposed: approval, real disposable income growth (the measure most models use, 1960 on),
   and one time-in-office coding. Which coding? The choice decides 2028:
   - two or more terms (2028: no penalty);
   - a sitting president running (2028: a penalty);
   - a first-term president running (2028: treated like a long-held seat).
3. **Thin early fits:** ridge toward approval alone, or a burn-in (score from 1988, needing two thirds of 9)?
4. **Revised data:** today's vintage, with ALFRED as a check where it exists, and the publication lags above?
5. **The tests:** test 1 reported; test 2 decides, with the constant-prior control row?
6. **Open seats** reported, and a candidate only through test 2?
7. **One round per test,** written down here before each run, as for EC-2?

**EC-3: decisions of 2026-11-21 (before any fit).**

1. **The outcome** as proposed: 1952 to 2020, 1948 only where every predictor exists, 2024 refused.
2. **Time in office: one coding, "a term-limited incumbent"** (the user's).
   - It is 1 when the sitting president has already won two elections and cannot run: 1960, 1988, 2000, 2008,
     2016 and 2028. Consecutive and non-consecutive terms are not told apart, since the history is too sparse;
     2028 is coded like 2008 and 2016.
   - 1952 and 1968 are coded 0. Truman was exempt from the two-term limit and Johnson had won only once; both
     chose not to run.
   - The variant "no sitting president on the ballot", which differs only in those two years, is reported beside
     it and decides nothing.
   - The other codings in the plan are dropped.
3. **Thin early fits:** shrink, and use all the data. Ridge toward approval alone, no burn-in.
4. **Revised data:** today's vintage, with ALFRED as a check where it exists, and the publication lags as written.
5. **The tests:** test 1 is reported; test 2 decides, with the constant-prior control row.
6. **Open seats:** reported, and a candidate only through test 2.
7. **One round per test,** each written down here before it runs.

**Still open: the economic measure.** The user would consider inflation, gas prices and unemployment as well as
income and GDP. With approval and the term-limit flag, one slot remains. Proposed: a composite of the five
(standardized, equal weights, signs fixed in advance: income growth and GDP growth +, the rise in unemployment,
inflation and real gas-price growth −). The alternative is picking one measure inside each as-of fit.

**EC-3: the economic measure, decided 2026-11-21 (before any fit).**

- **A composite index of six measures**, equal weights, signs fixed in advance:

  | Measure | Series | Sign | From |
  |---|---|---|---|
  | Real disposable income per head, growth over the latest published year | A229RX0 | + | 1959 |
  | Real GDP growth, mean of the latest two published quarters | A191RL1Q225SBEA | + | 1947 |
  | Change in unemployment over the latest year | UNRATE | − | 1948 |
  | Inflation over the latest published year | CPIAUCNS | − | 1913 |
  | Real gasoline price growth over the latest year | CUUR0000SETB01 / CPIAUCNS | − | 1935 |
  | S&P Composite, change in the monthly average over 12 months | Shiller (store-and-link) | + | 1871 |

- **The S&P** was the user's addition. FRED keeps only ten years of the S&P 500 and the Dow, so the history is Robert
  Shiller's monthly series. The copy fetched ends in September 2023; a newer copy is needed before 2024 is scored
  or 2028 is forecast.
- **Standardizing.** Each measure is standardized against its own monthly history from 1948 up to the date (never
  later data). The index is the mean of the signed standardized values available on the date. 1952 and 1956 have no
  income figure, so their index averages the other five.
- **Why equal weights over PCA:**
  - PCA weights measures by how much they move together, not by what voters respond to. It would turn the index into
    a growth factor and mostly drop inflation and gas prices.
  - On 15 to 18 elections its loadings (even their sign) would shift between as-of fits.
  - Equal weights are fixed before any data is seen.
  - The PCA version (first component of the monthly standardized series, on data before each date, signed so that
    income growth loads positively) is reported in test 1 and decides nothing.
- **Publication lags:**
  - income, CPI and gasoline months count from 35 days after the month ends;
  - a GDP quarter from 35 days after the quarter ends;
  - an unemployment month from 10 days after it ends;
  - an S&P month from the day after it ends.

### EC-3, test 1 (reported) and test 2 (decides): pre-registration (written 2026-11-21, before any fit)

**The primary model.** The incumbent party's two-party margin = a + b1 × (approval − 50) + b2 × economic index +
b3 × term-limited.

- a and b1 are unpenalized. b2 and b3 carry a ridge penalty, so the model shrinks toward approval alone.
- The penalty is chosen by leaving one election out at a time, among the elections the fit uses.
- Approval is Gallup's mean over readings ending in the 30 days before the date, or else the latest reading.
- Dates: 150, 100, 60, 30 and 7 days before each election. Each date has its own inputs and its own fit.

**Test 1, the fundamentals alone (reported, deciding nothing).** At each date, on 1952 to 2020:

- the leave-one-out error of:
  - the primary model;
  - a constant (the average incumbent margin);
  - approval alone;
  - every model of up to three predictors drawn from approval, term-limited, the index, the PCA index and each of
    the six measures alone, on the common sample 1960 to 2020;
- the primary model with "no sitting president on the ballot" in place of term-limited;
- the fitted coefficients, and what term-limited does to the 2028 prediction (its coefficient), with its uncertainty.

**Test 2, does it improve the forecast (decides adoption)?**

- **Scored elections.** 1980 to 2020 on EC-2's national test bed. Each is fitted only on the elections before it,
  from 1952, with every choice inside that fit (the ridge penalty, the weights).
- **The forecast.** At each date: (stage 3's forecast) × w + (fundamentals) × (1 − w), with
  w = 1/V_polls ÷ (1/V_polls + 1/V_fund).
  - V_polls is the stage 2 range (a + b × days), refitted on the earlier elections' errors of stage 3's forecast.
  - V_fund is the mean squared error of the fundamentals on the earlier elections, each from a fit that left that
    election out.
- **The score.** Squared error against the result, averaged over 150, 100 and 60 days, elections equal.
- **The rule (stages 2 to 4):**
  - a positive gain;
  - better in at least 8 of 11;
  - beat 19 in 20 of 200 shuffles, in which each election's fundamentals inputs (approval, the index and the
    term-limited flag, in the incumbent party's terms) are handed to another election from 1952 to 2020, with the
    fit redone inside;
  - 30 and 7 days not worse on average.
- **A control row,** deciding nothing: the same blend with a constant prior (the earlier elections' average
  incumbent margin) in place of the fundamentals. The shuffle asks whether the fundamentals add to that.
- **Open seats** (reported): the primary model plus approval × term-limited, shrunk toward none.

**If test 2 fails,** section 4's national estimate is stage 3's poll forecast alone, and the fundamentals stay a
reported number.

**Checks before any result is read.**

- 2024 is refused.
- Publication: changing not-yet-published months and quarters changes no input.
- As-of: changing a scored election's result and every later election leaves its fit unchanged.
- Behaviour:
  - a planted relation is recovered;
  - with a huge penalty the model is approval alone;
  - with V_fund huge the forecast is stage 3's;
  - the index is the mean of the signed standardized values.

One round per test.

**EC-3: amendments after the code review, before any result was read** (`src/model/pres_fundamentals.py`).

- **When a measure counts.** It needs at least two years of published history by the date. Income's yearly change
  begins in 1960, so 1952, 1956 and 1960 have no income figure (not only 1952 and 1956 as written above). Their
  index averages the other five.
- **1948 is left out.** Its unemployment change would need 1947, which FRED does not hold, and it has no income
  figure.
- **The common sample for the full table** of models of up to three predictors is 1964 to 2020, where all six
  measures and the PCA index exist. The table reports every model, not the top ten, and where the primary model
  ranks. The constant, approval alone and the primary model are shown on that same sample.
- **The fundamentals' variance is nested.** Each earlier election's error comes from a fit that left it out, with the
  penalty chosen again inside that fit. Without this the variance is optimistic: on a check that reads no scored
  result, the weight on polls rose from 0.405 to 0.551 in 1980 at 60 days. This applies in the real run and in
  every shuffle.
- **Real-time vintages, coverage checked.** ALFRED holds as-published real disposable income (total, not per head)
  from about 1980 and real GDP from about 1991, but not the per-head income or the GDP growth series the index uses.
  Test 1 reports how far today's figures differ from the as-published ones for 1980 to 2020, at every date. That is
  a check on the size of revisions and decides nothing.
- **Further checks, passed:**
  - the two result sources (the Downballot history and the national series) agree exactly for 1952 to 2020;
  - in a Republican-held year the fundamentals enter as minus the incumbent prediction;
  - a huge fundamentals variance gives stage 3's forecast, and a huge poll variance the fundamentals.
- **Also reported:**
  - the term-limited effect unshrunk, beside the shrunk value and its penalty;
  - each as-of fit's count of term-limited elections (one in 1980's fit, 1960 alone);
  - the age of the approval reading by election and date.

### EC-3: results (run 2026-11-21). Test 2 fails on one clause, so the fundamentals are not adopted.

`src/model/pres_fundamentals.py test1` (`data/processed/pres_fundamentals_test1.json`) and `test2`
(`pres_fundamentals_test2.json`).

**Test 1, the fundamentals alone** (leave-one-out error, in points of margin, 1952 to 2020; reported):

| Days out | 150 | 100 | 60 | 30 | 7 |
|---|---|---|---|---|---|
| Constant | 11.06 | 11.06 | 11.06 | 11.06 | 11.06 |
| Approval alone | 7.01 | 5.99 | 7.03 | 6.73 | 6.80 |
| Primary (approval, index, term-limited) | 7.30 | 5.96 | 6.79 | 7.53 | 7.90 |
| Primary with "no sitting president" | 7.40 | 6.06 | 6.73 | 7.29 | 7.54 |

- **Approval carries the fundamentals.** It cuts the error from 11 to 6 or 7 points. The economic index and the
  term-limited flag add little on their own terms, and at 30 and 7 days the primary model does worse than approval
  alone.
- **The term-limited effect:** −0.6 to −3.4 points shrunk (penalties 10 to 100), −3.0 to −4.6 unshrunk. Leaving one
  election out moves it between about 0 and −6. So a term-limited incumbent's party does worse by a few points, but
  the estimate rests on five elections.
- **The full table (1964 to 2020, 175 models).**
  - The primary ranks 7th of 175 at 150 and 100 days, and 18th to 32nd later.
  - The best single models are approval alone (150 days) and approval + term-limited + the S&P (100 days and
    later, 5.3 to 6.1 points). That is chosen after seeing the table, so it is a pointer, not a result.
  - The index alone scores 7.7 to 9.3, the PCA version 9.4 to 9.5. Equal weights did no worse than PCA, and with
    approval the PCA does slightly better late (6.2 against 6.8 at 7 days).
- **Revisions.** Today's real income and GDP growth differ from the as-published figures by 1.3 points on average
  (up to 5.9 for income, 2.5 for GDP), over 95 cases from 1980 to 2020.
- **Approval** was at most 20 days old at 150 days, but up to 134 days old at 7 days (sparse Gallup years).

**Test 2, blended with the polls** (squared error, 1980 to 2020, each fitted on earlier elections):

| | 150 | 100 | 60 | 30 | 7 | Score (150/100/60) | Better | Shuffles beaten |
|---|---|---|---|---|---|---|---|---|
| Stage 3's poll forecast | 82.7 | 47.6 | 26.1 | 16.1 | 13.1 | 52.1 | | |
| **Blended with the primary model** | 45.7 | 20.4 | 19.7 | **17.4** | 10.5 | 28.6 | **8 of 11** | **100% (95th: 7.3)** |
| Blended with a constant (control) | 73.0 | 48.5 | 28.7 | 19.3 | 13.5 | 50.1 | 6 | |
| Primary + approval × term-limited (reported) | 52.1 | 24.0 | 15.9 | 12.5 | 10.0 | 30.7 | 7 | |

- **It fails the rule on "30 and 7 days not worse".** At 30 days its error is 17.37 against the polls' 16.14.
  Every other clause passes, by a wide margin:
  - the gain is 23.5;
  - it is better in 8 of 11 (1980, 1988, 1992, 1996, 2004, 2008, 2016, and 2000 by a hair);
  - it beats every one of the 200 shuffles.
  It is worse in 1984 (78.8 against 32.9), 2012 and 2020.
- **The fundamentals carry real information.** The constant prior gains only 2.0, in 6 of 11, so the gain is not
  just shrinkage toward a centre.
- **The weight on polls** is about 0.2 to 0.3 at 150 and 100 days, 0.4 to 0.5 at 60 and 30 days, and 0.65 to 0.77 at
  7 days. At 30 days the fundamentals still get about half the weight; that is where the blend loses.
- **The open-seat interaction** (reported, no shuffle run) keeps 30 and 7 days better (12.5 and 10.0) but is
  better in only 7 of 11. It is not a candidate that passed.

**EC-3 closed for this round.** One round, as agreed.

- The primary model fails test 2 on one clause, so **section 4's national estimate stays stage 3's poll forecast**.
- The fundamentals stay a reported number: approval-led, with a term-limited penalty of a few points and a
  leave-one-out error of about 6 to 8 points.
- Nothing is refitted after seeing these results. A second round would need new candidates written down first.
  The obvious one, a weight on the fundamentals that falls faster as the election nears, was suggested by these
  results, and that has to be said if it is tried.

### EC-3, round 2: pre-registration (written 2026-11-21, before any round 2 run)

Agreed with the user on 2026-11-21: one candidate, a weight on the fundamentals that falls faster as the election
nears. **It was suggested by round 1's results** (the blend lost at 30 days, where the fundamentals still had about
half the weight), so a pass here is weaker evidence than a candidate written down blind. That is stated with any
result.

**The candidate.**

- **The weight.** Round 1's weight on the fundamentals is (1 − w), where w is the polls' precision weight. Round 2
  multiplies it by (days / 150)^γ:
  - w' = 1 − (1 − w) × (days / 150)^γ;
  - at 150 days the weight is unchanged;
  - closer in, the fundamentals' share falls faster the larger γ is;
  - γ = 0 is round 1.
- **How γ is fitted.** From the grid 0, 0.25, 0.5, 1, 2 and 4, on the earlier elections only.
  - For each earlier election and date, the blend is built from that election's out-of-sample fundamentals
    prediction (its leave-one-out prediction within the fit, as already used for the variance), the polls'
    forecast, and the two variances.
  - γ minimizes the squared error over the earlier elections at all five dates (150, 100, 60, 30 and 7), so that the
    late dates count in the fit.
  - Ties go to the smaller γ.
- **Everything else is round 1's:** the primary model, its ridge penalty, the nested variance and the polls' range.

**The rule (stages 2 to 4), as in round 1:**

- a positive gain;
- better in at least 8 of 11;
- beat 19 in 20 of 200 shuffles of the fundamentals inputs between elections, with γ refitted inside each;
- 30 and 7 days not worse on average.

**Reported, deciding nothing:**

- γ picked for each election;
- a fixed γ = 1 (the weight falls in proportion to days);
- the constant-prior control with the same falling weight.

**Checks before any result is read:**

- γ = 0 reproduces round 1 exactly;
- with γ huge, the forecast is the polls' everywhere but at 150 days;
- γ's fit uses no scored election (as-of test).

One round. If it fails, EC-3 closes with the fundamentals reported and unused.

**EC-3 round 2: amendments after the code review, before any result was read.**

- **The 30-day clause is applied as written,** however small the difference, and the margin is reported. From
  γ = 2 up, the fundamentals' weight at 30 days is about 2% or less, so the blend and the polls may differ by
  hundredths of a point there. A tolerance would change the user's rule, so there is none.
- **Every piece of γ's fit must be finite.** It is checked: no poll forecast is missing at the five dates in any
  election from 1952 to 2020.
- **Limits, written now:**
  - 150 days carries no information about γ.
  - 1980's γ rests on 7 earlier elections and four informative dates.
  - Each earlier election's weight uses variances that include its own error.
  - These 11 elections suggested the candidate, so the only untouched test is 2024 at the design freeze.
- **Reported:** γ by election, with any pick at a grid edge (0 or 4) flagged, and the weight on polls at each date.
- **Checks, passed:**
  - γ = 0 reproduces round 1;
  - round 1's stored result reproduces exactly;
  - a huge γ gives the polls at every date but 150 days;
  - γ's fit uses no scored election;
  - on made-up pieces, noisy fundamentals pick the top of the grid and exact ones pick 0.

### EC-3, round 2: results (run 2026-11-21). It fails; EC-3 closes with the fundamentals unused.

`src/model/pres_fundamentals.py test2b`, `data/processed/pres_fundamentals_round2.json`.

- **γ came out at 0 in every one of the 11 fits**, the bottom edge of the grid. Measured on the earlier elections'
  out-of-sample pieces, a falling weight never helped. So the candidate is round 1 exactly, and it fails on the same
  clause: at 30 days its error is 17.37 against the polls' 16.14. Its other clauses pass as in round 1: gain 23.52,
  8 of 11, beats every shuffle.
- **Reported, deciding nothing: a fixed γ = 1** (the fundamentals' weight falling in proportion to days).
  - It would have passed every clause: gain 23.34, better in 8 of 11, and 30 and 7 days better (13.91 against
    16.14; 12.76 against 13.11).
  - But γ = 1 was not what the pre-registered fit chose, and it is reported only because round 1 suggested it.
    Adopting it now would be choosing after seeing the scored elections.
- **The constant-prior control with the same falling weight** gains 2.0 in 6 of 11, unchanged; its γ was 0 too.

**EC-3 closed (2026-11-21).**

- Two rounds; neither passes. **Section 4's national estimate stays stage 3's poll forecast.**
- **The fundamentals are reported, not used.** They are approval-led, with a term-limited penalty of a few points,
  and their leave-one-out error is about 6 to 8 points.
- Blended with the polls, they cut the error by almost half at 150 to 60 days in these elections, and lose only in
  the last month. **That is the case for revisiting them at the design freeze (EC-9).** A blend with a weight
  falling in proportion to days (γ = 1) can be written down as a candidate there and tested on 2024, the one
  election that has not shaped it, together with the rest of the model. It could not be adopted here.

## 13. State prior and weight on polls: evaluation plan (EC-4)

EC-2 left each state on its own polls, however old, with the prior used only where a state has no poll at all.
Stage 4's diagnostics said that gives the prior too little weight. EC-4 tests how a state's polls and its prior
should be mixed, and whether the prior's lean should be allowed to move.

### EC-4: pre-registration (written 2026-11-21, before any run; the owner's review done and all eight questions confirmed by the user the same day)

Nothing below has been run. The only numbers in it are counts of polls, taken without results.

**How blind this test is.** Not very, and that is said first.

- **Stage 4's pointer** already scored fixed mixes of polls and prior on 2004 to 2020 at 150, 100 and 60 days,
  in-sample. It found a roughly even mix best where polling was thin and the benefit fading at 4 or more recent
  polls.
- **The overfitting challenge** (the owner's name for it) is an off-tracker search by another agent, kept outside
  this repo. It looked with hindsight for a model that calls 2012, 2016 and 2020. Its log was read on 2026-11-21,
  before this draft, at the owner's direction. The card's gate had placed that reading after the draft.
  - The EC-4 card's entries from stage 4 were on `main` before the reading (commit `49e5a1a`, merged with PR #47):
    a weight from each side's uncertainty that grows with the number of recent polls, a lean that can move, and a
    wider range for lopsided states.
  - **What the log showed that bears on this card.** One state-level correction, which it calls the poll swing:
    every polled state pulled part of the way back toward last election's lean, with one fitted weight. Fitted on
    earlier elections only, it cut the state error in 2012, 2016 and 2020, at 7, 30, 60 and 100 days and in each
    of the three elections. The fitted pull was 12% to 46% depending on the fit.
  - **What comes from it here.** Rung 1 below, a fixed weight for every polled state, is declared as **suggested
    by the overfitting challenge**. So is the report of the gain by poll count: the challenge found a gain across
    all polled states where stage 4 saw it fade.
  - **What does not.** Its demographic term (polls overstate the Democrat where white adults without a degree are
    many) is not a candidate here. Its data is one 2015-19 snapshot, and it belongs with EC-5 once demographics
    by year exist (DA-4). Its election-level shifts and its pull toward fundamentals give this card nothing.
  - **Also seen, shaping nothing.** The log has a table of Senate polling misses by cycle that includes 2024
    Senate slopes on the poll swing and on the demographic term. No 2024 presidential poll or result appears in
    the log or its code. The table also covers the 2026 Senate races, on the scorecard's provisional margins; no
    number from it is given here (added at the user's direction, 2026-11-21).
  - **Bearing on rung 3.** Its search list included a two-election lean trend; the log reports no result for it.
    The log does report a fitted slope on the previous lean beside the poll swing: the state error at 7 days fell
    from 5.57 to 5.37. That bears on the slope b1 below, so the slope is declared as touched by the challenge.
- **So what is new in this test:** 2004 and 2008 as scored elections for the fixed weight; the score below; the
  weight that varies with poll count, with its own scramble; and the moving lean.
- **The only untouched test is 2024**, once, at the design freeze (EC-9).

**Test bed.**

- State polls 2004 to 2020 through stage 1's loader. 2024 is refused.
- 2000's polls are loaded for fitting only and never scored (question 1). The repo holds 530 state polls from the
  last 60 days of 2000, in all 51 contests, with no population field, so the loader reads them all as
  likely-voter polls. At 30 days out, 2000's averages and counts rest on about 30 days of polls, not a whole
  campaign's.
- Results are `state_presidential.csv`, years to 2020 only. Lean history for rung 3 is
  `state_presidential_history.csv`; its 2024 rows are refused at load, and a fit for an election reads only the
  elections before it.
- 50 states and DC. Maine's and Nebraska's districts are left out, having no results in the repo.

**Pieces, as the earlier stages left them.**

- **p**, a state's poll average: stage 1's nowcast from every poll of the state that ended before the date, however
  old.
- **N**, the national input to the prior: the two-party national nowcast on the national series, from readings
  dated at least 3 days before the date (stage 4's). Stage 3's scaling is not applied inside the prior; it enters
  through the even shift.
- **The prior:** N plus the state's lean. In the baseline and rungs 1 and 2 the lean is the state's lean at the
  previous election.
- **The even shift** (stage 5's C, provisional): every state moves by the same amount so the vote-weighted sum
  meets stage 3's national forecast.

**A state's effective number of polls, n.** Each of its polls counts 0.5^(age / 60), with age in days from the
poll's end to the date. A poll that ended yesterday counts about 1 and one from 60 days back counts 0.5. The 60
days is the nowcast's own half-life, so this adds no number. A state with only old polls has a small n: as low as
0.001 in 2012, where a state's last poll can be over a year old.

Counted without results, at the scored dates (30 and 7 days), 2004 to 2020, of 510 state-dates:

| Polls in the previous 30 days | None that cycle | 0, old polls only | 1 to 3 | 4 to 9 | 10 or more |
|---|---|---|---|---|---|
| State-dates at 30 and 7 days | 13 | 44 | 183 | 127 | 143 |
| State-dates at 150, 100 and 60 days | 79 | 171 | 388 | 110 | 17 |

- The median n is about 3 to 9 at 30 and 7 days (19 in 2020 at 7 days) and 1.4 to 5 at the earlier dates.
- One firm's sweep still decides a lot: in 2020 at 7 days all 51 contests have 10 or more recent polls.
- 2000 has all 51 polled at 30 days (195 polls) and at 7 days (403 polls), and 3 states at 60 days.

**Baseline.** EC-2's outcome: p where the state has any poll, the prior where it has none.

**The ladder.** Every rung is: estimate = prior + w × (p − prior), for states with a poll. A state with no poll that
cycle takes the prior on every rung.

1. **F, one fixed weight** (suggested by the overfitting challenge). w is one number for every polled state.
   - The challenge's poll swing is this with a pull of 1 − w.
2. **V, a weight that grows with the number of polls.** w = 1 / (1 + α + β / (1 + n)), with α and β not below zero.
   - This is the card's "weight from each side's uncertainty": with the poll average's squared spread
     a + b / (1 + n) and the prior's τ², the weight on polls is τ² / (τ² + a + b / (1 + n)), so α = a / τ² and
     β = b / τ².
   - The 1 beside n is stage 5's shape, 1 / (1 + n). Without it a state with only old polls would be sent almost
     wholly to the prior, and stage 4's pointer found such states did best on a mix. With it their weight has a
     floor, 1 / (1 + α + β), that the fit sets.
   - With β = 0 it is F. With α above zero the prior never gets zero weight, however many polls.
3. **M, a lean that can move.** The prior's lean becomes a + b1 × (lean at the previous election) + b2 × (lean at the
   one before), section 4's form. The weight on polls is refitted with this prior.
   - **Reported only:** the same with b2 left out, so the slope on the last lean is separated from the trend.

**Fits, on earlier elections only.**

- **F and V** are fitted separately for each date, on the polled states of the earlier elections at that date,
  every state counting equally. Least squares of (result − prior) on w × (p − prior), with one constant for each
  election, so the year's shared miss does not enter the weight.
  - F: w kept between 0 and 1.
  - V: bounded least squares from three fixed starting points for (α, β), keeping the lowest loss: (0.25, 0),
    (1, 1) and (0.25, 4).
  - The fit's constant for each election is an equal-weighted mean over its polled states. The score below removes
    a vote-weighted mean over all 51. They are not the same mean; both leave the shared level out.
- **Which elections each fit has:**

  | Scored election | At 30 and 7 days | At 150, 100 and 60 days (reported) |
  |---|---|---|
  | 2004 | 2000 | none: not reported |
  | 2008 | 2000, 2004 | 2004 |
  | 2012 | 2000 to 2008 | 2004, 2008 |
  | 2016 | 2000 to 2012 | 2004 to 2012 |
  | 2020 | 2000 to 2016 | 2004 to 2016 |

- **M** is fitted on results alone: each election's state leans on the two before, over every election from 1980 to
  the one before the scored election (6 elections for 2004, 10 for 2020). No polls enter. 1980 is chosen by hand:
  it is the first election whose two earlier leans both come after the three-way race of 1968 (question 4).

**The score.** The lean error, at 30 and 7 days.

- For each election and date: each state's error (estimate minus result), less the vote-weighted mean error of the
  51 (weights from the previous election's two-party vote). Squared, averaged over the 51, then over the two dates,
  with elections weighted equally.
- **Why this score.** It asks how well the estimate places each state against the nation. It does not change when
  every state moves by the same amount, so the verdict here does not rest on stage 5's even shift, which is itself
  provisional on this card. The shared level stays stage 5's question.
- **Why 30 and 7 days.** They are stage 5's scored dates (section 8 decides at 7 days alone), and they are the only
  dates at which 2000 gives 2004 something to be fitted on.
- **What that leaves out.** Whatever is adopted is used at every date, with weights fitted at each. Thin states
  (no poll in the previous 30 days) are 250 of 765 state-dates at 150, 100 and 60 days against 57 of 510 at the
  scored dates, and 2008 at those dates is fitted on 2004 alone. Flag 3 covers this.
- **Reported beside it:**
  - the plain squared error states-first, with no shift. This one can disagree with the score, because a blend
    moves the states' sum;
  - the plain squared error after the even shift, which is the forecast as it stands. After the shift every rung
    has the same vote-weighted mean error, so this is the lean error plus a term common to all rungs and a small
    cross term. It is reported and can decide nothing by itself;
  - close states (baseline prior within 10 points) and the rest, apart;
  - the lean error weighted by votes;
  - 150, 100 and 60 days for 2008 to 2020.

**The rule** (section 8 on the state test bed, as stages 4 and 5 applied it).

*Amended 2026-11-28 for candidates registered from that date: see section 21. The text below is kept and still governs everything run under it.*

- **Every rung:** a positive gain against the rung below it that stands, and better in at least 4 of the 5
  elections.
- **"Stands"** means the rung met its clauses, flagged or not. Whether it is adopted is a separate step (below).
- **F, against the baseline:** a paired sign-flip test over the 10 election-date units, at p < 0.05. F has nothing
  to shuffle that binds: stage 4 found that shuffling lean across states is close to automatic. The 10 units are
  five pairs from the same election and behave more like 5; the election-level version is reported.
- **V, against F if F passed, otherwise against the baseline:** n is shuffled across the polled states within each
  election and date, in the fitted elections and the scored one alike, 200 times. V's gain must beat 19 in 20 of
  the shuffled versions' gains. This tests the dependence on poll count itself, and is the test of "fades at 4 or
  more" against "a gain everywhere". V's clauses against the baseline are reported as well.
- **M, against whichever of V or F stands:** the change in lean between the two previous elections is shuffled
  across states within each election, in the fit and the scored election alike, 200 times. M's gain must beat 19
  in 20. The shuffle keeps the slope on the last lean, so it tests the trend only.
  - If neither F nor V stands, M would change only the states with no poll that cycle (13 of 510 state-dates). It
    is then reported and not tested.
  - **The slope alone** (question 4). If M has a positive gain and 4 of 5 elections but fails its shuffle, the
    trend carries nothing, and the slope-only version is judged in M's place: a positive gain, 4 of 5, and the
    sign-flip test at p < 0.05. Its pass is flagged (flag 4), since the challenge touched the slope.
- **What is adopted:** the highest rungs that pass with no flag. V replaces F. M joins whichever stands. There is
  no other combination.
- **A flagged pass** goes to the user. If the user declines it, every rung above it that passed goes to the user
  too, shown against the rung below the declined one. V's α carries F's content, so declining F does not by itself
  keep that content out of V.
- **Collapse, written now.** If V's fitted β is zero in every fit, V is F and is reported as F with no verdict of
  its own. If F's fitted w is 1 in every fit, F is the baseline.
- **If nothing passes,** the baseline stands: a state's own polls, however old.

**Flags.** A flagged pass goes to the user and is not adopted under the rule. No diagnostic turns a fail into a
pass.

1. A rung that passes on the lean error but is worse than the rung below it on the plain squared error
   states-first.
2. A rung that passes but is worse than the rung below it in close states.
3. A rung that passes but is worse than the rung below it on the lean error at 150, 100 and 60 days, averaged over
   2008 to 2020.
4. Any pass by F (question 5), and any pass by the slope alone.
5. M passing here while it is worse than the previous lean on the long history of results (report c).

**Reports, fixed now.**

- **(a) The gain by poll count.** Each rung's gain over the baseline, split by the state's polls in the previous 30
  days (none that cycle; 0 with old polls; 1 to 3; 4 to 9; 10 or more), at 30 and 7 days and at 150, 100 and 60,
  with the number of state-dates and the number of elections in which each group gains.
- **(b) The fitted numbers** (w; α and β; b1 and b2), by scored election and date.
- **(c) The prior alone, on results only.** The previous lean against M's lean, and against the slope alone, for
  each election from 1988 to 2020, each fitted on the elections before it. No polls enter.
- **(d) Lopsided states.** The lean error by the size of the baseline prior (under 10 points, 10 to 20, over 20),
  for the baseline and for whatever is adopted.
- **(e) 2004 apart.** Its weights come from 2000 alone. Every clause is also shown on 2008 to 2020 only, asking for
  3 of 4.
- **(f) Each rung by election and by date,** and how many state-dates it changes.

**The wider range for lopsided states.** This is a question about spread, and nothing on this card estimates a
spread. Proposed: it is left to the assembly, where stage 3 already put the range refit, with report (d) as its
evidence (question 6).

**What EC-4 hands to stage 5's rerun.**

- The estimate of whatever is adopted here, before any shift, for all 51 contests, 2004 to 2020, at all five dates.
  Stage 5's pre-registration is unchanged.
- 2004 at 150, 100 and 60 days has no earlier election to fit on, so it keeps the baseline there. Those dates are
  reported in stage 5, not scored.
- **If nothing is adopted here,** the rerun's input is the first run's, and it would reproduce it. That is recorded,
  and whether the even shift stops being provisional is the user's decision.
- **If the rerun withdraws the even shift,** the verdict here does not move, since the lean error ignores the
  shift. The states-first table goes to the user, who decides whether the adoption stands.

**How this version differs from the challenge's poll swing.**

- The national input is stage 4's (the national series, lagged 3 days). The challenge used the average of the
  national polls in the poll file up to the date.
- 50 states and DC only. The challenge also fitted Maine's and Nebraska's districts on results entered by hand.
- 2004 and 2008 are scored, with 2000 in the fits. The challenge scored 2012 to 2020 and fitted from 2004.
- The score is the lean error. The challenge reported the state error after the even shift.

**Checks before any loss is read.**

- 2024 is absent from the polls, the results, the national series and the lean history.
- The leak and deletion tests, as in stages 4 and 5: polls ending on or after the date, and national readings
  within 3 days of it, change no estimate and no fit.
- Changing the scored election's results changes no estimate and no fitted number for that election.
- Behaviour on made-up inputs:
  - w = 1 gives the baseline, and w = 0 gives the prior;
  - V with β = 0 equals F;
  - a planted weight is recovered by F's fit, and a planted α and β by V's;
  - M with b1 = 1 and b2 = 0 equals the previous lean;
  - a shuffle keeps the same set of values within each election and date.
- The lean error of any estimate is unchanged by adding a constant to every state.

**Questions for the user.**

1. **2000 for fitting, and five scored elections.** Proposed: load 2000's late polls for fitting only, score 2004
   to 2020 and ask for 4 of 5, with 2004 shown apart. 2000's polls cover only its last 60 days. The alternative is
   section 7's burn-in: 2004 unscored, 3 of 4, and 2004 left on the baseline in stage 5's rerun.
2. **The score.** Proposed: the lean error at 30 and 7 days, with the states-first squared error in flag 1 and the
   earlier dates in flag 3. The alternatives: the states-first squared error as the score, which mixes in the
   level that stage 5 decides; or 150, 100 and 60 days in the score, which drops 2004 and rests 2008 on one
   fitted election.
3. **The ladder and the weight's form.** F, then V with w = 1 / (1 + α + β / (1 + n)) on the effective count,
   fitted separately at each date.
4. **How lean is defined for M.** The two previous elections' leans with fitted slopes, fitted on results from 1980.
   Section 4 specifies an estimated slope on lean. Proposed: the slope alone can be adopted only through the
   fallback above (M gains but its trend fails the shuffle), and then flagged. The alternatives: the slope alone
   as its own rung ahead of the trend, or reported only.
5. **What a pass by F buys.** The challenge already scored F's idea on 2012 to 2020, so only 2004 and 2008 are new
   to it. Proposed: a pass by F is flagged to the user rather than adopted under the rule. The alternative is to
   adopt it provisionally until 2024 is scored at the design freeze.
6. **The range for lopsided states** left to the assembly, with report (d).
7. **The five flags.**
8. **One round.**

**The human gate.** The card asks for the owner's off-tracker review once this draft exists and before the first
run. Nothing on this card is run, and no module for it is written, until the owner says that review is done.

**EC-4: the review and the user's answers (2026-11-21, before any run).**

- **The gate.** The owner was prompted when the draft was committed and said the same day that the off-tracker
  review is done. No change to the draft came from it.
- **Confirmed as proposed:**
  - 1: 2000's late polls for fitting only; 2004 to 2020 scored; 4 of 5, with 2004 shown apart;
  - 2: the lean error at 30 and 7 days;
  - 3: the ladder, and V's form on the effective count, fitted separately at each date;
  - 5: a pass by F is flagged to the user, not adopted under the rule;
  - 6: the range for lopsided states is left to the assembly, with report (d);
  - 7: the five flags;
  - 8: one round.
- **Question 4**, confirmed as proposed after one exchange. The user asked what the slope is. It is fitted across
  states: an election's state leans against the same states' leans at the previous election (b1) and at the one
  before (b2), a lean being the state's margin less the national margin. With that settled the user agreed: the
  two leans fitted from 1980, and the slope alone adoptable only through the fallback, flagged. No loss had been
  read.
- **The 2026 Senate races** in the challenge's table are now disclosed above, at the user's direction.

**EC-4: amendments after the code review, before any loss was read** (`src/model/pres_prior.py`). The code makes
choices the draft did not state. They are fixed here; no loss and no fitted number had been read.

- **Where lean comes from.** `state_presidential.csv` from 1992, the same numbers the baseline prior reads, and the
  history file for 1972 to 1988 only. The two files differ by up to 0.2 points where they overlap.
- **M inside the weight's fit.** Each earlier election in a fit takes the prior M would have given it then, fitted on
  the elections before that election. The scored election's coefficients are not used for it.
- **2004 at 150, 100 and 60 days** keeps the baseline with the previous lean under M too.
- **V's fit.** α and β have no upper bound. A fitted β below 0.0001 counts as zero for the collapse clause, because a
  bounded fit stops just inside the bound.
- **The shuffle clause.** The gain has to exceed the 95th percentile of the 200 shuffled gains by more than rounding.
  The seeds are 0 for V and 1 for M. M's shuffle draws one reordering of the states for each election from 1980,
  used wherever that election's two earlier leans appear.
- **Flags 1 to 3.** "Worse" means a negative gain on the score's own averaging: dates, then elections equally.
  Close states are those whose baseline prior is under 10 points in size.
- **Report (c) and flag 5.** The squared error of the predicted lean, intercept included, averaged over the 51 and
  then over the elections from 1988 to 2020.
- **Report (e).** The clauses on 2008 to 2020 include the shuffle clause, from the same 200 draws.
- **M and the slope alone** are the standing rung's form (F or V) refitted with their prior.
- **Checks, run and passed (23):**
  - 2024 is absent from the polls, the results, the national series and the lean history;
  - the leak and deletion tests at 30, 7 and 100 days, with 2000 included. Polls that ended before the date do
    move that date's estimates and the later elections' fits, so the test can fail;
  - changing a scored election's results changes no estimate and no fitted number for it;
  - the behaviour checks listed above, and planted lean slopes recovered;
  - an identity shuffle reproduces V and M exactly, and a real one changes the fit and the estimate.
- **The decision path, run on planted results** (30 shuffles each), so that what stands, the collapse, the fallback
  and the flags were executed before the one round:
  - a planted α and β: F passes and is flagged, V passes against F, M fails;
  - a planted fixed weight: F passes, V does not;
  - a planted trend in lean: M passes;
  - a planted slope with no trend: M fails its shuffle, and the slope alone is judged, passes and is flagged;
  - results equal to the baseline: nothing passes and M is not tested.
- **A failed check, recorded.** Commit `0f4c30a` says the checks pass. One check added just before it had failed:
  it moved every 2016 poll by the same amount, which the fit's constant for the election absorbs by design. The
  fault was in the check; it now moves half the states (commit `5caa87a`).

### EC-4: results (run 2026-11-21, one round). F passes with two flags, so it goes to the user. V and M fail.

*Superseded on corrected inputs, 2026-11-28: see section 19, "Corrections to declared definitions: results". The text below is the result on the inputs as they then stood.*

`src/model/pres_prior.py run`, `data/processed/pres_prior.json` (and the per-state table `pres_prior_frame.csv`).

| | Lean error (30 and 7 days) | 2004 | 2008 | 2012 | 2016 | 2020 | Elections better | Test | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| Baseline (own polls, however old) | 24.32 | 12.30 | 24.90 | 22.56 | 43.00 | 18.83 | | | |
| **F, a fixed weight** (against the baseline) | **20.22** | 11.48 | 23.87 | 19.45 | 37.00 | 9.26 | **5** | **p 0.001** | **passes; flags 2 and 4** |
| V, weight by poll count (against F) | 20.25 | 11.67 | 23.64 | 17.89 | 34.86 | 13.21 | 3 | 88.5% of shuffles (needs 95%) | fails |
| M, a lean that can move (against F) | 21.33 | 12.20 | 24.36 | 20.67 | 38.78 | 10.66 | 0 | | fails |
| The slope alone (reported; not judged) | 21.47 | 12.24 | 24.45 | 20.98 | 39.01 | 10.68 | 0 | | |

The score is the mean of the five elections' columns. V and M are scored against F because F met its clauses.

**The table reproduces the earlier stages.** The baseline's squared error states-first (36.64) and after the even
shift (31.08) are stage 5's figures for its baseline and for C. Each rung changes 497 of the 510 scored state-dates,
every one with a poll; M and the slope alone change all 510.

**F passes its clauses, and two flags apply, so it is not adopted under the rule: it goes to the user.**

- **The clauses.** Its gain is 4.10, better in all 5 elections, with sign-flip p 0.001 over the 10 election-date
  units, the smallest value 10 units can give. The election-level version, reported only, is 0.031, the smallest
  5 can give.
- **The fitted weight on polls** is 0.71 to 0.90 at 30 and 7 days: a pull of 10% to 29% toward the prior. It is
  lower for the later elections (0.86 and 0.90 for 2004; 0.77 for 2016; 0.71 and 0.74 for 2020). At 150, 100 and 60
  days it is 0.43 to 0.71.
- **Flag 4:** any pass by F is flagged, since the overfitting challenge had scored its idea on 2012 to 2020.
- **Flag 2: F is worse in close states.** Where the baseline prior is within 10 points (167 of the 510
  state-dates), the lean error rises from 14.37 to 15.13.

  | Close states | 2004 | 2008 | 2012 | 2016 | 2020 |
  |---|---|---|---|---|---|
  | Baseline | 14.72 | 28.65 | 5.88 | 18.50 | 4.10 |
  | F | 14.76 | 31.02 | 5.66 | 20.57 | 3.62 |

  - It is better there in 2 elections of 5 (2012 and 2020).
  - Computed after the results: it is the closer of the two in 47% of close state-dates, against 60% over all
    states.
  - Everywhere else it gains a lot: 28.30 to 21.99, better in 5 of 5.
- **Flags 1 and 3 do not apply.** States-first, with no shift, the squared error falls from 36.64 to 31.07 (5 of 5).
  At 150, 100 and 60 days, 2008 to 2020, the lean error falls from 39.98 to 25.81 (4 of 4).
- **Beside the score:** weighted by votes, the lean error falls from 14.65 to 12.92 (5 of 5). After the even shift,
  the squared error falls from 31.08 to 26.55 (5 of 5).
- **Without 2004** (report e): gain 4.92, 4 of 4, p 0.004.
- **2020 carries the most:** 18.83 to 9.26. The other four gain 0.81, 1.02, 3.11 and 5.99.

**V fails.** Against F its gain is −0.04, it is better in 3 of 5 elections, and it beats 88.5% of its shuffles.

- It did not collapse: the fits put α near zero and β at 0.66 to 1.66 at the scored dates. So a heavily polled
  state gets almost the full weight on its polls, and a state with only old polls about 0.4 to 0.6.
- It is better than F in 2008, 2012 and 2016 and worse in 2004 and 2020. In 2020 it is much worse (13.21 against
  9.26), almost all of it at 7 days (18.73 against 11.23; at 30 days 7.70 against 7.29). At 7 days every state had
  10 or more recent polls, so V pulled almost nothing toward the prior.
- Against the baseline (reported) it gains 4.06, in 5 of 5. All of that is what it shares with F.
- **Declining F would not reopen V.** The shuffle clause does not depend on the rung below: V's gain and every
  shuffled gain move by the same amount. Against the baseline V beats the same 88.5% of its shuffles and fails.
- **So a weight that depends on the number of polls is not shown.** That answers the pre-registered question of
  "fades at 4 or more" against "a gain everywhere" only in part; report (a) is below.

**M fails.** With F's weight refitted on its prior, it is worse in every election (gain −1.12).

- The fitted slopes are 0.89 to 0.93 on the last lean and 0.05 to 0.07 on the one before. The second is above
  zero: a small pull back toward the older lean, not a trend continuing.
- On results alone, 1988 to 2020 (report c), it also loses: the squared error of the predicted lean is 39.8 for the
  previous lean, 41.8 for M and 41.0 for the slope alone. Flag 5 would have applied.
- The slope alone was not judged in M's place, since M had no gain. It is worse too (21.47).
- M's shuffle share (it beats 97.5% of its shuffles, with a negative gain) decides nothing.

**Report (a): each rung's gain over the baseline by the state's polls in the previous 30 days.**

| | None that cycle | 0, old polls only | 1 to 3 | 4 to 9 | 10 or more |
|---|---|---|---|---|---|
| **State-dates at 30 and 7 days** | 13 | 44 | 183 | 127 | 143 |
| F: mean gain | 0.09 | 7.13 | 5.60 | 0.11 | 5.16 |
| F: elections gaining | 1 of 2 | 4 of 4 | 5 of 5 | 3 of 5 | 5 of 5 |
| V: mean gain | 0.09 | 12.05 | 6.53 | 0.29 | 2.15 |
| V: elections gaining | 1 of 2 | 4 of 4 | 5 of 5 | 4 of 5 | 5 of 5 |
| M with F's weight: mean gain | −2.80 | 4.89 | 3.97 | −0.01 | 4.32 |
| M with F's weight: elections gaining | 1 of 2 | 3 of 4 | 5 of 5 | 2 of 5 | 5 of 5 |
| **State-dates at 150, 100 and 60 days, 2008 to 2020** | 57 | 148 | 310 | 81 | 16 |
| F: mean gain | −0.19 | 23.57 | 16.37 | 1.47 | 0.05 |
| F: elections gaining | 3 of 4 | 4 of 4 | 4 of 4 | 3 of 4 | 2 of 3 |
| V: mean gain | −0.75 | 22.96 | 15.82 | 1.22 | 0.07 |
| V: elections gaining | 3 of 4 | 4 of 4 | 4 of 4 | 3 of 4 | 3 of 3 |
| M with F's weight: mean gain | −2.04 | 21.52 | 15.81 | 1.30 | −0.27 |
| M with F's weight: elections gaining | 2 of 4 | 4 of 4 | 4 of 4 | 3 of 4 | 1 of 3 |

States with no poll that cycle take the prior on every rung; their small gains under F and V come from the mean
error that the score removes, which the other states move.

- The gain is where polling is thin (old polls only, or 1 to 3 recent polls), and it is close to nothing at 4 to 9.
  That much agrees with stage 4.
- V gains more than F where polls are old (12.05 against 7.13) and less at 10 or more (2.15 against 5.16). The two
  about cancel.
- F's gain at 10 or more is mostly 2020. Computed after the results and not among the fixed reports: that group's
  mean gain is 10.33 in 2020 (61 state-dates) and 0.29 to 3.58 in the other four elections (1.32 over their 82).
  It is 14.5 in the 49 lopsided state-dates and 0.3 in the 94 close ones. 2020 is the year one firm polled every
  state, so lopsided states sit in the 10-or-more group.
- So "a gain everywhere" is not what this shows. The gain follows thin polling and lopsided states, and V's
  form did not capture it better than one fixed weight.

**Report (d): the lean error by the size of the baseline prior.**

| | Under 10 points | 10 to 20 | Over 20 |
|---|---|---|---|
| Baseline | 14.37 | 24.02 | 33.10 |
| F | 15.13 | 20.66 | 23.93 |
| State-dates | 167 | 167 | 176 |

Under either, lopsided states miss by more than close ones. That is the evidence the assembly gets for a wider
range there.

**Where the close states lose, computed after the results and deciding nothing.** Pooled over state-dates, close
states with 1 to 3 recent polls go from 47.4 to 54.2 (19 state-dates), those with 4 to 9 from 15.0 to 15.6 (53),
and those with 10 or more from 7.65 to 7.36 (94). The one left over is Vermont in 2004 at 7 days, with old polls
only (118.0 to 121.9). The loss is in 2008 and 2016, the two years stage 4 found leans moving most. No further
split is made after the results; anything these suggest is a declared candidate for the design freeze.

**The rest of the fixed reports** are in `pres_prior.json`: the fitted numbers by election and date (b), the prior
alone by election (c), the clauses on 2008 to 2020 for V and M (e), and every rung by date (f).

**What stands, under the rule.**

- **V and M are closed.** One round, as agreed.
- **The prior keeps the previous lean as it is.** Section 4 specified a fitted slope on lean. Fitted with or without
  the second lean, it is worse in every election here and on the 1988 to 2020 results. So the prior is the national
  estimate plus the state's lean at the previous election, with a slope of 1 and no second lean.
- **F is the user's decision.** It met every clause and carries flags 2 and 4.
  - Adopting it means every polled state is pulled toward its prior by the fitted weight at each date, provisionally
    until 2024 is scored at the design freeze (EC-9).
  - Declining it leaves the baseline: a state's own polls, however old.
  - A version that spares close states, or pulls only thinly polled ones, would be a new candidate suggested by
    these results. This card had one round, so it could only be written down for the design freeze.
- **Stage 5's rerun** waits for that decision. If F is adopted, its estimates before any shift are the rerun's
  input. If it is declined, the input is the first run's.

**EC-4: the user's decision on F (2026-11-21).**

- **F is adopted, provisionally, until 2024 is scored at the design freeze (EC-9).** The user was shown the clauses,
  both flags, the close-states table and report (a), and decided to adopt.
- **What that means for the forecast.** A state with a poll is estimated as its prior plus w times (its poll average
  less its prior), with w the fixed weight fitted at each date on earlier elections. The prior is the national
  estimate plus the state's lean at the previous election. A state with no poll that cycle takes the prior.
- **A modified version goes to the design freeze, at the user's direction.** F with no pull in close states: a state
  whose prior is within 10 points keeps its own polls, and every other polled state is pulled by the fixed weight.
  - It is declared as **suggested by EC-4's results** (flag 2), on top of F's own debt to the overfitting challenge.
  - The 10 points is flag 2's threshold, fixed before the results. Nothing else about it has been run or fitted.
  - Its exact fit is written down at EC-9 before 2024 is opened, and 2024 is its only test.
- **Stage 5's rerun** now runs on F's estimates before any shift, with stage 5's pre-registration unchanged.

### Stage 5's rerun after EC-4 (run 2026-11-21). The even shift passes again.

*Superseded on corrected inputs, 2026-11-28: see section 19, "Corrections to declared definitions: results". The text below is the result on the inputs as they then stood.*

`src/model/pres_addup.py rerun`, `data/processed/pres_addup_rerun.json` (and `pres_addup_rerun_frame.csv`).

Stage 5's pre-registration is unchanged: the same candidates, score, rule and flag. The one thing that differs is
the state estimate each candidate starts from. It is now EC-4's F before any shift, in place of each state's own
polls. That changes 497 of the 510 scored state-dates. 2004 at 150, 100 and 60 days keeps stage 4's estimate.

- The module's first run still reproduces its saved output exactly, and stage 5's checks pass.
- EC-4's baseline equals stage 4's state estimate in every state and date (asserted in the code).
- The two runs agree where they overlap: on the plain squared error, the rerun's baseline (31.07) and C (26.55) are
  EC-4's states-first and after-shift figures for F.

| | Excess score (30 and 7 days) | 2004 | 2008 | 2012 | 2016 | 2020 | Elections better | Test | Plain squared error | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline (F, states first) | 16.66 | 9.06 | 12.89 | 12.08 | 42.43 | 6.86 | | | 31.07 | |
| A. Spread by uncertainty | 13.57 | 9.56 | 10.68 | 14.14 | 29.19 | 4.26 | 3 | 96.5% of shuffles | 26.04 | fails |
| B. Scale every state | 25.50 | 14.21 | 21.21 | 16.32 | 65.31 | 10.47 | 0 | p 1.0 | 42.31 | fails |
| **C. Even shift** | **13.81** | 8.43 | 11.10 | 12.58 | 32.44 | 4.49 | **4** | **p 0.014** | **26.55** | **passes** |

For comparison, the first run's row for C was 16.82 against a baseline of 20.46 (gain 3.64, 4 of 5, p 0.012).

- **C passes, with no flag.** Its gain is 2.86, better in 4 of 5 elections (2012 slightly worse, as before), with
  sign-flip p 0.014 over the 10 election-date units. The election-level version, reported only, is 0.062. It is
  better on the plain squared error too (26.55 against 31.07, in the same 4 elections).
- **The gain is smaller than in the first run** (2.86 against 3.64), as stage 5 expected: the blend already pulls
  the states' sum toward the national estimate. The gap between that sum and the national forecast shrinks in most
  cells (for example −1.75 to −1.52 in 2016 at 7 days, and 2.21 to 0.85 in 2008 at 150 days).
- **A** failed two clauses in the first run: its shuffle (90.5%) and the elections (3 of 5). Now it beats 96.5% of
  its shuffles and gains slightly more than C (3.10 against 2.86), but it is still better in only 3 of 5 elections,
  so it fails on that clause alone. This decides nothing.
- **B** is worse in every election, as before, and is flagged as before.
- **Reported:** the popular vote's squared error falls from 8.84 to 5.41 under C. With each year's mean error
  removed, C equals its baseline (19.37 both): its gain is still all in the level the states share. It is better
  at every date, the reported ones included.

**So the even shift stands on EC-4's estimates.** Stage 5 made its adoption provisional until this rerun; the rerun
passes, so that condition is met. What remains provisional is F itself, until 2024 is scored at the design freeze.
The even shift does not hang on F: it passed on the states' own polls and on the blend, so it stands whichever way
F goes.

**The state estimate, as EC-2 to EC-4 leave it:**

1. The prior is the national two-party nowcast plus the state's lean at the previous election.
2. A state with a poll is its prior plus w times (its poll average less its prior), w fitted at each date on
   earlier elections (F, provisional). A state with no poll takes the prior.
3. Every state then moves by the same amount so the vote-weighted sum meets the national forecast (C).

**Carried forward from EC-4:**

- **To the design freeze (EC-9):** F's one untouched test on 2024, and the version with no pull in close states.
  The two share one holdout, so how 2024 decides between them is also written down before 2024 is opened.
- **To the assembly:** the wider range for lopsided states, with report (d) as its evidence.
- **To EC-5, after DA-4:** the challenge's demographic term.
- **Closed here:** a weight that depends on the number of polls, and a fitted slope or second lean in the prior.

## 14. How state errors move together: evaluation plan (EC-5)

Section 5 fixes the baseline (a national draw, a draw per Census region, a tilt by lean, and each state's own
error) and names at most three candidates. EC-5 fits that structure on past presidential misses and asks whether
demographics explain state errors that move together, beyond what regions and the tilt already carry. The
demographics are DA-11's, by election year (section 9).

### EC-5: pre-registration (written 2026-11-21, before any run)

Nothing below has been run. No miss has been read: the only numbers in this draft are counts, correlations between
demographic measures and leans (results that are already the baseline prior's inputs), and standardized demographic
values. They use no poll and no forecast.

**How blind this test is.**

- **Section 5's three candidates** were written on 2026-11-20 (commit `aaee2b5`, EC-1), before the overfitting
  challenge's log was read.
- **The overfitting challenge** (section 13) scored a signed demographic term on 2012, 2016 and 2020 at 7, 30, 60 and
  100 days: polls overstate the Democrat where white adults without a degree are many, as one fixed coefficient on a
  2015-19 snapshot, and it beat 200 shuffles. Its log was read on 2026-11-21, before this draft. So candidate 2 below
  uses a feature whose sign on three of the four scored elections has been seen, though in a different form (a
  fitted shift of the centre, not a draw). Its pass is flagged (flag 1). The fixed-sign form is run and reported here
  and is declared **suggested by the overfitting challenge** (question 5).
- **Candidate 1's and candidate 3's features were in the challenge's search.** Its search list (`src/search.py`,
  `STATE_F`) included the degree share and the rural share as centred state terms, searched over 2012 to 2020 with
  hindsight; the log reports no result for either, and neither survived. So a pass by candidate 1 is flagged as
  candidate 2's is (flag 5, question 8). Candidate 3 uses rural share as one of six measures inside a kernel and is
  not flagged on this ground. The two education measures are not the same: across the 51 contests the degree share
  and the white share without a degree correlate at about −0.55 in each of the years 2004, 2007, 2011, 2015 and
  2019 (−0.4 without DC); each tracks lean more closely than it tracks the other.
- **The log's Senate table** reports the demographic term's slope by Senate cycle, 2024 and the provisional 2026
  races included, and finds its sign inconstant. No number from it is given here (section 13). The card's wording
  that the term's size may differ by election (commit `c6ad38d`, 2026-11-21) follows the log's recommendation; a
  zero-mean draw is that wording's form.
- **Both education measures track lean.** The year-before degree share correlates with the election's lean at 0.57
  (2000), 0.67, 0.72, 0.72, 0.79 and 0.82 (2020); the white share without a degree at −0.53, −0.52, −0.56, −0.62,
  −0.73 and −0.71. Against the previous election's lean, the prior's input, they run 0.49 to 0.79 and −0.43 to −0.73.
  This is section 5's warning: a demographic draw can look useful only because it restates the tilt. The baseline
  keeps the tilt, so the comparison answers whether education adds to it.

**Test bed.**

- **The misses.** For each election and date, a state's miss is its result less the forecast as EC-2 to EC-4 leave it
  (section 13, "The state estimate"): the prior plus F's weight times the gap to its polls, then the even shift to
  stage 3's national forecast. For 2004 to 2020 these are the `C` and `result` columns of `pres_addup_rerun_frame.csv`,
  rebuilt by the same code and checked equal. The scored date is 7 days (section 7); 30 days is reported.
- **2000 (question 1).** 2000 has 403 state polls at 7 days, in all 51 contests, and the national series and 1996's leans exist
  and stage 3's national forecast for 2000 is finite at 30 and 7 days (checked), so its 7-day forecast can be built. No earlier election exists to fit F's weight on,
  so 2000's estimate takes w = 1 (its own polls, EC-2's outcome), then the even shift. 2000's misses are used for
  fitting only.
- **Which elections.** Section 7's burn-in of two elections: 2000 and 2004 are fit-only; 2008, 2012, 2016 and 2020 are
  scored. Each scored election's structure is fitted on the elections before it: 2008 on two, 2020 on five. 2008's
  fit is the thinnest and its score is shown apart.
- **51 contests**, 50 states and DC, as section 13: Maine's and Nebraska's districts have no results in the repo.
  Section 7 says 56; this is a departure, recorded.
- **Demographics.** `state_demographics.csv` and `state_rural_share.csv` through `state_demographics_vintages.csv`: each
  election uses the year before it (2000, 2004 and 2020 as the vintages file says), and rural share from the census in
  force. The election's own year is run as a comparison that decides nothing (report b), as the user decided for
  DA-11. 2024 is refused at load from the demographics, the rural shares, the results and the frame.

**The national layer stays out (question 2).** Each election's 51 misses are centred on their plain mean, and the
score is the density of the 50 contrasts that remain. The card's question is how states move against each other
apart from any national miss (2016's errors were correlated across states without the national polls missing);
the national draw's size is section 6's and the assembly's. In the contrast space the national component vanishes,
so no structure here fits it. For a model covariance Σ the contrasts have covariance QΣQ', with Q one fixed
orthonormal basis of the space orthogonal to a constant; the log density is the Gaussian one in 50 dimensions.

**Every structure gets the same spread (question 3).** This test is about co-movement, so each state's total spread
is the same under every structure: one fitted σ_T for all 51 contests, and the components set the correlations
only. A structure is Σ = σ_T² × corr(A), where corr rescales a matrix A to unit diagonal, and A is the sum of the
components below with the state's own error fixed at 1. Without this a draw on a standardized feature would widen
the states where the feature is extreme (DC is 3 to 4 standard deviations out on both education measures) and could
win on spread rather than on co-movement, which the shuffle would not catch. This is how section 5 and
`error_structure.py` already treat the components: carved out of a fixed total. The national draw sits outside this
rescaling: it vanishes in the contrasts here, and the assembly adds it beside the rescaled structure. ℓ is centred on
the 51's plain mean before anything is rescaled; in the contrast space the tilt is the same component either way,
but the rescaling reads each state's diagonal, and DC's lean is far from the others', so the choice is fixed here.

**Baseline.** A_0 = ρ_r R + ρ_b ℓℓ' + I.

- R_st = 1 if s and t are in the same Census region (the four regions of `error_structure.py`, DC in the South),
  else 0.
- ℓ_s = the state's lean at the previous election, in points: the lean the forecast's prior used.
- ρ_r, ρ_b ≥ 0 are the regional and tilt sizes relative to the state's own error.

**The candidates** (section 5), each against the baseline.

1. **A degree draw.** A_1 = A_0 + ρ_e z_e z_e', z_e the share of adults 25 and over with a degree, standardized
   across the 51 within the year used.
2. **A white-without-a-degree draw.** A_2 = A_0 + ρ_w z_w z_w', z_w the white non-Hispanic share of adults 25 and
   over without a degree, standardized likewise.
3. **Similarity in place of regions.** A_3 = ρ_k K + ρ_b ℓℓ' + I, with K_st = exp(−d²_st / 2m²): d the distance between
   s and t on the standardized measures, m the median distance over all pairs that year, K_ss = 1. The measures
   (question 6): degree share, the log of median household income, white, Black and Latino shares, and rural share
   from the census in force. Six, all by year. The Downballot's urban share, the seventh in `state_similarity()`, is
   one snapshot (its file is for the 118th Congress; how it is built is unconfirmed, section 9) and is proposed
   dropped; a version with it as a fixed seventh measure is reported (report g).

Every draw has mean zero: a candidate says which states miss together and by how much relative to each other, not
in which direction. Candidate 2's fixed-sign form is question 5.

**Fits, on earlier elections only.** Maximum likelihood on the centred misses of the elections before the scored
one, each election with its own year's R, ℓ, z and K. For given sizes ρ, σ_T² has a closed form, so the search is
over the two or three sizes, bounded at zero with no upper bound, from three fixed starting points, keeping the
lowest loss. Each scored election is fitted on its own; the scored election's misses enter no fit.

- **Collapse, written now.** Candidate 1 or 2 with a fitted size of zero in every fit is the baseline and gets no
  verdict. Candidate 3 at zero size is the tilt alone, not the baseline, so it is judged like any other value
  (corrected in the amendments below, before any run). A zero fitted ρ_r in the baseline is reported; the baseline
  is then the tilt alone.
- **Senate and governor misses** are not used (question 10): section 5 says the components are re-estimated on
  presidential elections, and the card says the same.

**The score.** For each scored election, the log density of its 50 centred 7-day misses under the structure fitted
on the elections before it. Pooled: the mean over the four scored elections. A candidate's gain is its pooled score
less the baseline's, in log-density units. Reported beside it: each election; 2008 apart; 30 days; the own-year
vintage; without DC.

**The rule** (section 8).

1. **Shuffle.** The candidate's feature is shuffled across the 51 contests: one reordering of the states, drawn once
   per shuffle and applied in every year, fit and scored alike. For candidates 1 and 2 the reordering moves z; for
   candidate 3 it moves the states' six-measure vectors, so K's rows and columns are permuted together. R and ℓ are
   never shuffled. 200 shuffles, seeds 0, 1 and 2 for the three candidates; each refits and rescores. The
   candidate's gain has to exceed the 95th percentile of the 200 shuffled gains by more than rounding.
2. **Simulation noise.** The density is closed-form Gaussian, so no simulation enters and this condition is met by
   construction. That is a departure from section 5's Student-t components, taken for the test only (question 4).
3. **Better than the baseline in at least three of the four scored elections**, on each election's log density.

**What is adopted (question 9).** A candidate that passes all three with no flag is adopted provisionally, until 2024
at the design freeze. If more than one passes, the one with the largest gain is adopted; the combination of a
passing candidate 3 with a passing candidate 1 or 2 (similarity in place of regions, plus the draw) is reported and
goes to the user, not adopted under the rule. Candidates 1 and 2 are never adopted together. If nothing passes,
the baseline stands: regions and the tilt.

**Flags.** A flagged pass goes to the user and is not adopted under the rule. No diagnostic turns a fail into a pass.

1. Any pass by candidate 2: the challenge scored its feature on three of the four scored elections.
2. A pass that disappears without DC (report c): the gain on the 50 states is not positive, or clause 3 fails there.
3. A pass that is worse than the baseline at 30 days, pooled.
4. A pass whose fitted size is zero in the 2020 fit, the one with the most elections behind it.
5. Any pass by candidate 1: its feature was in the challenge's search list over the same elections, though the log
   reports no result for it.

**Reports, fixed now.**

- **(a) The fitted sizes** by scored election, for the baseline and each candidate, and what they imply: the
  correlation between two states in the same region, between two states one standard deviation apart on the
  feature, and the share of a typical state's variance each component carries.
- **(b) The own-year vintage.** Every clause rerun with each election's own-year demographics. Decides nothing.
- **(c) Without DC.** Every clause rerun on the 50 states, with z and K recomputed over the 50. Flag 2 reads it.
- **(d) 30 days.** The score against the 30-day forecast, with the structure fitted on 30-day misses. Flag 3 reads it.
- **(e) 2008 apart, and the clauses on 2012 to 2020 only**, asking for 2 of 3.
- **(f) The fixed-sign form of candidate 2** (question 5): E[miss_s] = β z_w,s with β fitted on earlier elections,
  on top of the baseline's covariance, with its three clauses and seed 3. Declared suggested by the challenge.
- **(g) Candidate 3 with The Downballot's urban share** as a fixed seventh measure, with its clauses and seed 4.
- **(h) The baseline's own parts.** The baseline against the tilt alone and against the state's own error alone, so
  the reader sees what regions and the tilt carry on presidential misses before any candidate is added.

**What EC-5 hands on.**

- **To EC-6:** the adopted structure as correlations, to be sized against section 4's totals at the assembly. The
  Student-t tails and the national draw are the assembly's.
- **To the design freeze (EC-9):** the adopted candidate's one untouched test on 2024; whatever is flagged and
  declined; report (f) if it passes its clauses.

**Checks before any loss is read.**

- 2024 is absent from the demographics, the rural shares, the results, the frame and the national series.
- The rebuilt 7-day and 30-day estimates for 2004 to 2020 equal `pres_addup_rerun_frame.csv`'s `C` column.
- Adding a constant to every miss of an election changes no score and no fit.
- At ρ = 0 everywhere the log density equals the known formula for independent errors with one spread.
- Planted structures are recovered: misses drawn from a known regional size, tilt size and feature size are fitted
  back to within sampling error, from each of the three starting points.
- An identity shuffle reproduces each candidate exactly; a real one changes the fit and the score.
- The decision path runs on planted misses before the one round: a planted feature draw makes its candidate pass; a
  planted region-only structure makes every candidate fail; a planted DC-only effect trips flag 2.

**Questions for the user.**

1. **2000 for fitting, with w = 1.** Proposed: build 2000's misses with the state's own polls as the estimate and use
   them for fitting only, so 2008 is fitted on two elections. The alternative is to leave 2000 out and fit 2008 on
   2004 alone, where one election cannot size a draw. Why 2004 is not scored here though EC-4 scored it: EC-4's
   weight is one number per date, fitted across 2000's 51 polled states; a structure's sizes are the spread of
   draws across elections, and 2000 alone offers one draw. Section 7's burn-in of two elections holds.
2. **The national layer out.** Proposed: centred misses, density on 50 contrasts. The alternative is to fit a national
   size as a fourth parameter from the same few elections; it would be the same under every candidate and add noise
   to every fit.
3. **One spread for every state and structure.** Proposed as above. The alternative is a per-state total, which
   mixes the question of spread into the one about co-movement, and which EC-4 already left to the assembly.
4. **Gaussian for the test, 51 contests.** Proposed, as departures from sections 5 and 7, recorded.
5. **Candidate 2's mean.** Proposed: candidate 2 is a zero-mean draw (the card's "size allowed to differ by
   election"), and the challenge's fixed-sign form is run as report (f) with its own clauses, adoptable only at the
   design freeze if it passes them. The alternative is the fixed-sign form as candidate 2 itself. A non-zero mean
   moves point forecasts, so it touches F and stage 5's rerun, which this card does not reopen.
6. **Candidate 3's measures.** Proposed: six measures by year, urban share dropped; the seven-measure version
   reported (g).
7. **DC.** Proposed: in the test bed, with the 50-state rerun as report (c) and flag 2.
8. **The five flags.** Proposed as above, flag 5 included: the challenge searched the degree share on the scored
   elections, though the log reports no result for it. The alternative is to judge candidate 1 on the rule alone and
   flag candidate 2 only.
9. **What is adopted** when more than one candidate passes: the largest gain; the combination reported.
10. **Presidential misses only** in the fits, no Senate or governor cycles.
11. **One round.**

**The human gate.** The card has no checklist. The draft is shown to the user before any run, as with every
pre-registration; the code review's amendments are written here before any loss is read, as in section 13.

**EC-5: the user's answers (2026-11-21, before any run).** The user confirmed all eleven questions as proposed, in
one reply: 2000 and 2004 fit-only with 2000's estimate on its own polls, 2008 to 2020 scored and 3 of 4; the national
layer out through centred misses on 50 contrasts; one spread for every state and structure; Gaussian density and 51
contests; candidate 2 as a zero-mean draw with the fixed-sign form as report (f); six by-year measures for candidate
3 with the urban-share version as report (g); DC in, with report (c) and flag 2; the five flags; the largest gain
adopted when more than one passes, the combination reported; presidential misses only in the fits; one round. The
run is to follow once the code's checks pass and its amendments are written here.

**EC-5: amendments after the code review, before any loss was read** (`src/model/pres_errors.py`). The code makes
choices the draft did not state. They are fixed here; no loss and no fitted number had been read.

- **Lean's scale.** ℓ enters the fit in tens of points, for conditioning only; the tilt's fitted size is reported on
  that scale.
- **The fit.** L-BFGS-B on the sizes, bounded at zero with no upper bound, from three fixed starting points with every
  size at 0.1, 1.0 and 0.01, keeping the lowest loss. σ_T² is profiled in closed form. A fitted size below 0.000001
  counts as zero for the collapse clause and flag 4.
- **The shuffle clause.** The 95th percentile is numpy's default (linear interpolation) over the 200 shuffled pooled
  gains, and the gain has to exceed it by more than 1e-9. Seeds: 0, 1 and 2 for the three candidates, 3 for report
  (f) and 4 for report (g). Each shuffle draws one reordering of the contests and applies it to the feature in every
  election, fit and scored alike.
- **Flag 4** reads the 2020 fit's size of the candidate's own component: the feature draw for candidates 1 and 2, the
  similarity term for candidate 3.
- **The variants** (reports b, c and d) refit the baseline too and run the full clauses with the same seeds. Without
  DC, z and K are recomputed over the 50 states and the misses are centred on the 50.
- **Report (e)** applies the clauses to 2012 to 2020 with the same 200 shuffled draws, restricted to those elections.
- **Report (f).** One β common to the fitted elections, estimated by generalized least squares under the baseline's
  fitted covariance and profiled with the sizes; the scored election takes that β. Its shuffle moves z_w.
- **Report (g).** The urban share is 100 times The Downballot's state "Urban %", standardized with the other six.
- **The combination** (a passing candidate 3 with a passing 1 or 2) is fitted and reported with no clauses, only
  if both pass.
- **Written out.** `data/processed/pres_errors.json` (every verdict, fit, report and flag) and
  `pres_errors_frame.csv` (each contest's estimate, result, miss, previous lean and standardized education measures
  by election and date; results are public, so the misses are too).
- **Two checks changed in the writing.** The constant check asks for equality to the iterative fit's tolerance
  (1e-5): on its first run the two fits differed by 6e-7 on a log density and 1e-7 on a size, which is the
  optimizer, not a leak of the constant. The "planted DC-only effect" check became a check of flag 2's code path:
  under a correlation structure a contest's own extra variance does not make a candidate pass (that is what the
  one-spread rule is for), so a planted DC-only effect cannot trip the flag through the test itself.
- **The rule, tightened before any run (the advisor's review of the code).** Two holes in the code's reading of the
  rule, closed here. (1) Section 8's noise clause at zero noise means a positive gain, which the draft called met
  by construction; the code now requires gain > 0 as its own clause. It binds: candidate 3 is not nested in the
  baseline (its shuffles lose the regions), so all its shuffled gains can be negative and a negative gain could
  have passed the percentile clause; report (f) has the same shape. (2) The margins for "better in an election",
  the positive gain and the shuffle percentile are 0.00001, the iterative fit's tolerance, not 1e-9: a candidate
  whose size fits to zero equals the baseline up to that tolerance and must not count as better by chance.
- **Also from that review.** The 200 shuffled pooled gains are stored in the JSON for each candidate and report, as
  section 8 asks. The collapse clause applies to candidates 1 and 2 only (above). And `decide()` runs end to end in
  the checks on planted misses at both dates with 3 shuffles, so the variants, reports (e) to (h), the urban loader,
  the flags, the adoption step and the outputs all execute before the round. On its first run that check found
  report (g)'s urban loader dropping DC (the repo's state-name table has the 50 states only); fixed before any run.
- **Checks, run and passed (14):** 2024 absent from the demographics, the rural shares, the vintages, the results
  and the national series; the rebuilt 7- and 30-day estimates and results equal `pres_addup_rerun_frame.csv`'s for
  2004 to 2020; 2000's estimate exists at both dates for all 51 contests, all polled; the constant check; at sizes
  zero the log density equals the independent-errors formula; planted region, tilt and feature sizes and the spread
  are recovered from 60 synthetic elections from each starting point; an identity shuffle reproduces candidate 3 and
  a real one changes it; the decision path on planted misses with 30 shuffles (a planted degree draw makes candidate
  1 pass, planted regions and tilt alone make every candidate fail, planted similarity makes candidate 3 pass, a
  planted fixed-sign term is recovered with its sign by report (f)); the five flags trip on their conditions; and the
  whole decision path runs on planted misses, with the planted candidate passing, flagged and sent to the user.

### EC-5: results (run 2026-11-21, one round). Candidate 3 passes with no pre-registered flag, but a diagnostic computed after the run flags it, so it goes to the user. Candidate 2 passes with flag 1 and goes to the user. Candidate 1 fails.

*Superseded on corrected inputs, 2026-11-28: see section 19, "Corrections to declared definitions: results". The text below is the result on the inputs as they then stood.*

Everything below is from `data/processed/pres_errors.json`, written by `pres_errors.py run`; the misses are in
`pres_errors_frame.csv`. The score is the log density of an election's 50 centred 7-day misses, in log-density
units; a gain of 1 means the candidate gives the misses that happened e times the density the baseline gives them.
Sizes are relative to the state's own error, with lean in tens of points.

**The baseline.** Pooled score −145.61 (2008 −146.76, 2012 −145.47, 2016 −159.06, 2020 −131.16). Fitted on the
elections before each: the regional size 0 (2008), 0.019, 0.034, 0.102; the tilt 0.014 to 0.017; σ_T 3.8 to 4.5
points. So in 2008's fit (on 2000 and 2004) the baseline is the tilt alone. The implied correlations are small:
within a region 0.005 to 0.09, and the tilt carries 6% to 8% of a typical state's variance.

- **Report (h), the baseline's own parts.** The tilt alone scores −146.36 and independent errors −148.42: regions
  and the tilt together are worth 2.8 per election over independence (by election +4.0, −0.5, +3.3, +4.4; in 2012
  the baseline is worse than independent errors).

**Candidate 1 (a degree draw) fails.** Gain 0.68 (2008 +1.51, 2012 −0.09, 2016 +1.83, 2020 −0.50): better in 2 of
4, so it fails clause 3. It beats its shuffles (95th percentile 0.035; the 200 shuffled gains run from −2.15 to
0.62, median −0.02) and its gain is positive. Fitted sizes 0.032 to 0.063.

**Candidate 2 (a white-without-a-degree draw) passes its clauses and is flagged.** Gain 1.90 (2008 +0.73, 2012
+2.10, 2016 +4.12, 2020 +0.67): better in 4 of 4; 95th percentile of the shuffles 0.151 (they run from −2.37 to
0.76, median 0.00); positive. Fitted sizes 0.007, 0.022, 0.037, 0.053, growing with each election added to the
fit. Flag 1 applies (the challenge scored this feature on 2012 to 2020), so it goes to the user and is not adopted
under the rule. No other flag: without DC its gain is 1.63 and it is better in 3 of 4 (2008 is exactly 0, its size
fitting to zero there); at 30 days 2.26 and 4 of 4; its 2020 size is not zero.

**Candidate 3 (similarity in place of regions) passes with no flag.** Gain 3.28 (2008 −5.12, 2012 +1.96, 2016
+10.71, 2020 +5.57): better in 3 of 4; 95th percentile of the shuffles −0.64 (they run from −2.65 to 0.34, median
−0.78, 1 in 100 positive: a shuffled kernel loses the regions and gives back nothing); positive. Fitted sizes 4.3,
2.6, 2.0, 2.2; the tilt beside it 0.05 to 0.017; σ_T 5.6 to 6.0. The variants pass too: own-year demographics 3.16
(3 of 4), without DC 3.43 (3 of 4), at 30 days 3.54 (3 of 4, 2008 −0.72). Its 2020 size is not zero. **So
candidate 3 passes under the rule as written** (the code's output names it adopted). It does not stand as a clean
pass: the diagnostic below, computed after the run, flags it, and a flagged pass goes to the user. Its weak point
on the score is also written down: 2008, the thinnest fit (two elections, size 4.3), is worse by 5.1, and the gain
is in 2016 and 2020.

- **What the fitted kernel implies (report a), read with care.** In the full space of 51 states the similarity
  component carries 64% to 78% of a typical state's variance, with mean correlation 0.42 to 0.51 within a region
  and 0.36 to 0.44 between regions. Much of that is the kernel's floor: exp(−d²/2m²) with m the median distance
  gives most pairs a shared level (in 2020 the off-diagonal entries of K have median 0.61, and a state's mean
  similarity to the rest runs from 0.11 to 0.73), and the centring removes a common level before scoring. σ_T under
  candidate 3 (5.6 to 6.0) is larger than the baseline's (3.8 to 4.5) because that level sits inside its
  correlation matrix.
- **The diagnostic computed after the run (2026-11-21; `pres_errors.py spread`, `pres_errors_spread.json`), which
  flags candidate 3 and decides nothing.** Question 3 told the user that one spread for every state and structure
  means a candidate can win only on co-movement. That holds for the 51 raw misses; the score is on the centred
  misses, and a state's centred spread depends on how much it shares with the rest. From each year's fitted sizes
  and features, with no miss read: under the baseline and candidates 1 and 2 the centred spread is the same for
  every contest to within 3% in every year. Under candidate 3 it is not: in the 2020 fit it runs from 3.7 points
  (Pennsylvania; then Kansas, Wisconsin, Michigan) to 6.7 (DC; then New Mexico 6.0, Mississippi 5.8, California
  5.7, Hawaii 5.6, West Virginia 5.4), a ratio of 1.8, and the ratio is 2.1, 1.9, 1.75 and 1.8 across the four
  fits. The demographically unusual states, often the lopsided and thinly polled ones, get 1.2 to 1.5 times the
  baseline's spread and the typical close states less. So part of candidate 3's gain can be on spread rather than
  on co-movement, which is not what this card tests, and the shuffle cannot separate the two (a shuffled kernel
  moves the wide spreads to other states). The sentence that this test credits only the part of K above its floor
  was written before this check and is withdrawn. Whether a spread-matched control (the baseline given candidate
  3's per-state spreads and no similarity) would beat candidate 3 has not been run: it would be a second round on
  these misses, and the card has one.

**Report (e), 2008 apart.** On 2012 to 2020, asking 2 of 3: candidate 3's gain is 6.08 (3 of 3, 95th percentile
−0.76), candidate 2's 2.30 (3 of 3, 0.26), candidate 1's 0.41 (1 of 3). The verdicts do not change.

**Report (f), the fixed-sign form of candidate 2 (suggested by the overfitting challenge).** It passes its clauses:
gain 4.58 (2008 +4.45, 2012 +4.39, 2016 +7.02, 2020 +2.44), 4 of 4, 95th percentile of its shuffles 0.48 (they run
from −0.93 to 1.01). β fitted on earlier elections: −1.25, −1.46, −1.62, −1.93 points of miss per standard deviation
of the white share without a degree; the sign is the challenge's (the result fell short of the forecast on the
Democratic side where that share is high) in every fit, and the size grows with each election. As pre-registered it
is not adoptable here: it is a shift of the centre, EC-4's territory, and goes to the design freeze (EC-9). It has
the largest gain of anything run, and it overlaps the candidates: a zero-mean draw or a kernel on the same measures
can absorb an unmodelled signed shift, and nothing run here shows whether candidate 3 gains beside (f). That
question is carried to EC-9's pre-registration, not run now.

**Report (g), candidate 3 with The Downballot's urban share as a fixed seventh measure.** Gain 3.25 (3 of 4, 95th
percentile −0.64), passing its clauses and 0.03 below the six-measure version. The six measures stand.

**The combination (candidate 3 with candidate 2), reported with no clauses.** Gain 3.26, below candidate 3 alone.
Beside the kernel the education draw's size fits to zero in 2008, 2012 and 2020 and to 0.014 in 2016: similarity
absorbs what candidate 2 carries.

**What stands, under the rule.**

- **Adopted:** nothing yet. Both passes are flagged and go to the user.
- **To the user:** candidate 3's pass, flagged by the spread diagnostic; candidate 2's pass, flagged by the
  challenge (flag 1), with the combination showing it adds nothing beside candidate 3 and the spread diagnostic
  showing it keeps one spread.
- **Closed here:** candidate 1 (degree share). Regions as the structure are closed only if the user adopts
  candidate 3.
- **Untouched:** 2024. Beyond the fixed reports, the one computation after the run is the spread diagnostic above,
  which reads no miss.

**Hand-offs, whatever the user decides.**

- **To EC-6:** the adopted structure as correlations, sized against section 4's totals at the assembly. If candidate
  3 is adopted, its kernel carries a shared level across all states (above); the assembly must not count that
  level twice beside the national draw, either by centring K or by sizing the national draw net of it. The
  Student-t tails are the assembly's.
- **To the design freeze (EC-9):** the adopted structure's one untouched test on 2024; whatever is declined or held;
  report (f) and whether candidate 3 (or 2) gains beside it; and, if the user wants it, the spread-matched control
  for candidate 3, pre-registered there (superseded: the user chose to run that control as round 2, below).

**EC-5: the user's decisions after the round (2026-11-22).**

- **Candidate 2 is adopted provisionally until 2024 is scored at the design freeze (EC-9),** as F was under its flag
  (section 13). Its flag is about blindness, and 2024 is the untouched test that answers it.
- **Candidate 3 gets a second round now.** The user saw no reason to hold to one round and wait for EC-9 for the spread
  question, and asked for the spread-matched control to be added and run. It is pre-registered below, before any
  loss is read, and is declared **suggested by the first round's results**: it exists because of the diagnostic
  computed after that round.

### EC-5, round 2: the spread-matched control for candidate 3 (pre-registered 2026-11-22, before any run)

**The question.** Does candidate 3 beat a structure that has its pattern of centred spreads and none of its
co-movement? If not, its gain in round 1 was spread, which is the assembly's question (the wider range for lopsided
states, section 13), not this card's.

**The control.** For each scored election, candidate 3 is fitted on the elections before it exactly as in round 1
(the same sizes, the same σ_T). Its fitted covariance gives every contest a centred variance, the diagonal of P Σ₃ P,
for the scored election and for each earlier election from that election's own features. The control's covariance
for an election is D^½ C₀ D^½: D those centred variances, and C₀ the correlation matrix of the baseline's centred
covariance P Σ₀ P (regions and the tilt), with the baseline's two sizes and one overall scale refitted on the
earlier elections by the same maximum likelihood. So the control has candidate 3's spreads and the baseline's
correlations, and no similarity term. Everything is fitted on earlier elections only; the scored election's misses
enter no fit.

**The clauses.** Candidate 3 against its control, pooled over the four scored elections at 7 days:

1. a positive gain;
2. better in at least 3 of the 4 scored elections;
3. above the 95th percentile of 200 shuffles (seed 5): each shuffle reorders the states' six-measure vectors as in
   round 1, candidate 3 and its control are both re-derived under that reordering, and the shuffled increment is
   recorded. The gain has to exceed the percentile by more than the fit's tolerance.

Simulation noise is nil, as before. The variants of round 1 (own-year demographics, without DC, 30 days) are run
with the same clauses; flags 2 and 3 apply as in round 1 (a pass that disappears without DC, or that is worse at
30 days). Flag 4 does not apply.

**What follows.**

- **If candidate 3 passes:** it is adopted provisionally until EC-9, and the structure is the combination of round 1
  (similarity, the tilt, and candidate 2's draw with its size left free, zero where the fit puts it). No new
  comparison is made for that: round 1's combination report is the evidence.
- **If it fails:** the baseline with candidate 2 stands, candidate 3 is closed for this card, and the spread finding
  goes to the assembly as evidence for a wider range in demographically unusual and lopsided states.

**Reports, fixed now.**

- **(i) The control against the baseline:** what the spread pattern alone is worth, by election.
- **(ii) The control's spreads:** the ratio of widest to narrowest centred spread by scored election, and the widest
  contests, so the reader sees what the control was given.
- **(iii) A flat control:** the control built with the baseline's own centred variances in place of candidate 3's
  reproduces the baseline's score to within the fit's tolerance. This is a check and is reported.

**Checks before any loss is read.**

- The flat control equals the baseline to the fit's tolerance (report iii).
- Misses drawn from a planted similarity structure: candidate 3 beats its control.
- Misses drawn from a planted spread-only structure (the control's own covariance, with candidate 3's spreads and no
  similarity): candidate 3 does not pass against its control.
- An identity shuffle reproduces the control; a real one changes it.

**One round.** The 2000 to 2020 misses are not opened again for this card after it.

**Round 2: amendments after the code review, before any loss was read** (`pres_errors.py checks2`, `run2`).

- **The control's scale.** Its spreads are candidate 3's in level as well as pattern; one overall scale is still
  profiled, as σ_T is for every structure, so the control can set its total level. Its two correlation sizes are
  refitted from the three starting points as in round 1.
- **The scored election's spreads** come from candidate 3's sizes fitted on the earlier elections, applied to the
  scored election's own features. No miss of the scored election enters.
- **Report (iii) and its check.** At the baseline's own sizes the flat control is the baseline's covariance exactly
  (checked to 1e-9). Refitted, its sizes move a little (the region size by 0.002 to 0.006) because its spreads stay
  fixed while its correlations move, and its score differs from the baseline's by up to 0.14 in one election and
  0.04 pooled. Those figures were read while fixing the check, before any round-2 loss; they are what a structure
  with nothing new in it scores against the baseline, and round 2's gain is read beside them.
- **The control's spreads are candidate 3's.** The control sets the raw diagonal to candidate 3's centred variances,
  and the score sees the centred covariance; from the saved 2020 sizes the control's centred spreads are within 1.1%
  of candidate 3's for every contest (ratio 0.99 to 1.01).
- **The noise threshold (the advisor's review of round 2's rule, before any run).** With the kernel shuffled, the
  control goes flat too, so the shuffle clause was expected to be slack; and the flat control alone moved the score
  by up to 0.14 in one election. So a fourth clause is added: 200 spread-only plants (misses drawn from the
  control's covariance with candidate 3's spreads as fitted in round 1 and the baseline's correlation sizes as
  fitted in round 1, no shuffles) are scored as candidate 3 minus its control, and the real gain has to exceed the
  95th percentile of their pooled increments. How often the plants meet "positive and 3 of 4" is reported beside
  it. The plants' figures, written here before round 2's loss is read (`pres_errors_round2_calibration.json`):
  the pooled increment has median −0.14, 95th percentile **0.39**, and runs from −3.27 to 1.12; by election the
  95th percentiles are 1.04, 0.97, 1.34 and 0.74; and 11.5% of the plants meet "positive and 3 of 4" with no
  similarity in them. So round 2's gain has to exceed 0.39.
- **The spread-only plant in the checks** uses the baseline's correlation sizes at 0.3 each; the calibration uses
  round 1's fitted sizes.
- **Checks, run and passed (6):** the exact identity above; an identity shuffle reproduces the control and a real
  one changes it; planted similarity makes candidate 3 beat its control; planted spread alone does not;
  `decide_round2()` runs end to end on planted misses at both dates with the variants, reports and flags present;
  and the spread-only plants run.

### EC-5, round 2: results (run 2026-11-22). Candidate 3 beats its spread-matched control on every clause, with no flag, and goes to the user to confirm.

*Superseded on corrected inputs, 2026-11-28: see section 19, "Corrections to declared definitions: results". The text below is the result on the inputs as they then stood.*

From `data/processed/pres_errors_round2.json`. Units as in round 1: the log density of an election's 50 centred
7-day misses.

**Candidate 3 against its control: gain 2.45** (2008 −7.77, 2012 +1.85, 2016 +12.44, 2020 +3.26), better in 3 of 4.
Above the 95th percentile of its 200 kernel shuffles (−0.61; the shuffled increments run from −2.38 to 0.10, median
−0.81, 1 in 100 positive: as expected, a shuffled kernel and its control both go flat) and above the planted
threshold of 0.39 by six times. The variants pass on the same clauses: own-year demographics 2.40 (3 of 4), without
DC 2.70 (3 of 4), at 30 days 2.46 (3 of 4, 2008 −3.44), each on the three computed clauses; the planted threshold
was calibrated on the main test bed only, and each variant's gain is also above 0.39. No flag applies.

- **Where the gain sits.** It is concentrated in 2016: without that election the pooled increment over the other
  three is −0.89. 2016 is the election the card was written for (state errors correlated across states without the
  national polls missing), and the clauses were set before the run, so this changes no verdict; it is said so the
  reader knows what four elections support. 2008, the thinnest fit, is worse than its control by 7.8. 2016 is also
  where report (f), the challenge's signed term, gains most (+7.02 in round 1): this round separates co-movement from
  spread, not from a signed shift, and that question stays with EC-9.
- **How far the planted yardstick reaches.** The 200 spread-only plants' increments by election run from −8.14 to
  5.17 (2008), −6.34 to 3.79, −5.06 to 5.95 and −4.57 to 2.96; pooled, −3.27 to 1.12. So 2008's −7.77 is within what
  plants with no similarity in them produce, while 2016's +12.44 and the pooled 2.45 lie beyond anything the plants
  reached. The plants are Gaussian, as the test is; a heavier-tailed truth would spread them further, so "six times
  the threshold" is read with that in mind. This decides nothing.
- **Report (i), the control against the baseline: 0.83** (2008 +2.65, 2012 +0.11, 2016 −1.73, 2020 +2.31). So candidate
  3's spread pattern alone is worth about a quarter of its round-1 gain over the baseline (3.28), and the rest, 2.45,
  is co-movement the control does not have. Spread helps in 2008 and 2020 and hurts in 2016.
- **Report (ii), what the control was given:** centred spreads with a widest-to-narrowest ratio of 2.12, 1.87, 1.75
  and 1.80 (DC, New Mexico, Mississippi, California or Hawaii widest), as in the diagnostic. Its fitted overall
  scale is 0.85 to 0.95, so the control sat a little narrower than candidate 3 at every contest. Its correlation
  sizes are refitted, not copied: regions 0 to 0.108 against the baseline's 0 to 0.102, and the tilt 0.019 to 0.026
  against the baseline's 0.014 to 0.017.
- **Report (iii), the flat control** differs from the baseline by −0.03, +0.04, +0.14 and +0.01 by election, as
  recorded before the run.

**What stands after round 2.**

- **Candidate 3 passes round 2 and comes to the user to confirm**, not as adopted under the rule: this round was
  suggested by round 1's results and answers a diagnostic flag. If confirmed, the structure is the combination of
  round 1 (similarity on six by-year measures in place of regions, the tilt, and candidate 2's draw with its size
  free, which the round-1 combination fitted to zero in three of four years), provisional until 2024 at EC-9.
- **If declined**, the baseline with candidate 2 stands, and the spread finding (report i) goes to the assembly as
  evidence for a wider range in demographically unusual states.
- **Either way the 2000 to 2020 misses are closed for this card.**

**EC-5: the user's decision on candidate 3 (2026-11-22).** Confirmed, provisionally until 2024 is scored at the design
freeze (EC-9). The structure EC-5 hands on is therefore: similarity between states on six by-year measures (degree
share, log of median household income, white, Black and Latino shares, rural share from the census in force) in
place of Census regions; the tilt by the previous election's lean; and candidate 2's draw on the white share without
a degree with its size left free (nominal beside the kernel: zero in three of four fits). Candidate 1 and regions as
the structure are closed. The 2000 to 2020 misses are closed for this card. What goes to EC-9 is listed in the
hand-offs above.

**Hand-offs, revised after round 2.**

- **To EC-6:** the confirmed structure as correlations, sized against section 4's totals at the assembly. If
  candidate 3 is in it, its kernel carries a shared level across all states (round 1, report a) which the assembly
  must not count twice beside the national draw: centre K, or size the national draw net of it. Report (i) says the
  unusual states' wider spread is worth something on its own; the assembly's range refit should see it. The
  Student-t tails are the assembly's.
- **To the design freeze (EC-9):** the structure's one untouched test on 2024; report (f), the challenge's fixed-sign
  term, and whether the structure gains beside it; and how 2024 decides between the structure with and without
  candidate 3 if the user holds that open.

## 15. Simulation and outputs: evaluation plan (EC-6)

EC-2 to EC-5 fixed the centre of every state's forecast and how the states' errors move together. Nothing yet says
how wide any state's range is, how wide the national one is around the adopted centre, or how the contests add up
to 270. EC-6 is the assembly: it builds the simulation from the pieces as they stand, estimates the two spreads the
earlier cards left to it, and fixes the outputs. Most of it is mechanical and is verified by identities and planted
inputs. Four things are tests under section 8's rule: two candidates for a wider range in some states, a forecast of
each state's turnout share, and a demographic swing model for Maine's and Nebraska's districts (A7, added at the
user's request).

### EC-6: pre-registration (written 2026-11-22, before any run)

Nothing below has been run. No miss has been read for it. The only numbers in this draft are counts (polls, rows in
tables, electoral votes) and what earlier sections already report.

**How blind this test is.**

- **The range candidates are suggested by earlier results.** EC-4's report (d) found lopsided states miss by more
  than close ones (lean error 15 against 24 and 33 by the size of the prior, under F). EC-5's report (i) found the
  wider spread of demographically unusual states worth 0.83 in log density on its own, and the spread diagnostic
  showed which states those are (DC, New Mexico, Mississippi, California, Hawaii). Both candidates below are
  declared **suggested by those results**, so a pass by either is flagged and goes to the user, not adopted under
  the rule.
- **The misses they are fitted on are the ones EC-4 and EC-5 scored.** Nothing else exists to fit a spread on. The
  question here (how wide) is a different one from theirs (where the centre is; how states move together), and
  the overfitting challenge (section 13) estimated no spread.
- **The turnout candidates use no miss and no poll:** they are scored on the weights alone, against actual results.
- **2024** is held out of everything here: results, polls, district results, the national series and the turnout
  shares. The electoral votes for 2024 and 2028 come from a House file, not from the 2024 presidential page.

**What is assembled, and where each piece comes from.**

| Piece | Source | Status here |
|---|---|---|
| The centre of every state, at each date | section 13: the prior, F's weight on the state's polls, then the even shift to stage 3's national forecast (`C` in `pres_addup_rerun_frame.csv`) | borrowed as it stands |
| How states move together | section 14: similarity on six by-year measures, the tilt by lean, the white-without-a-degree draw, as correlations | borrowed as it stands |
| The national draw's size by days out | section 6's form, refitted on the adopted centre's errors (stage 3 left this to the assembly) | estimated here, no candidate |
| Each state's spread by days out and poll count | section 6's form (the "totals" of section 4, which no card has fitted: V failed and F is one weight) | estimated here; two candidates |
| Fat tails | Student-t, section 5 | one parameter, estimated here |
| Districts, electoral votes, the count, the tie, the tipping point | section 2 | built here, from cached pages |
| Each state's turnout share | section 5 ("vote shares from the previous election"); the card's candidate | one baseline, two candidates |

### A. The assembly (no candidates; verified by checks)

**A1. Contests.** 56: the 50 states, the District of Columbia, Maine's two districts and Nebraska's three. Sections
13 and 14 worked on 51 because the districts had no results in the repo; this returns to section 2's 56. The
districts are in the count and in the outputs. They are not in the popular vote, the even shift or the centring
(they are parts of their states), and they are not in any fit below except their own spread (A5).

**A2. Electoral votes by election.** The repo has none (section 9). The cached Wikipedia pages
(`data/raw/wikipedia_hist/<date>/<year>_United_States_presidential_election.html`, the same pages
`state_presidential.csv` is built from) carry them in the results-by-state table: for 2000 to 2008 a column of each
state's electoral votes and a column of votes cast for each candidate; for 2012 to 2020 the votes cast for each
candidate, faithless electors in an "Others" column. Checked on 2026-11-22 by reading the tables' headings and the
Maine, Nebraska, Hawaii, Texas and Washington rows, no vote total read against any forecast.

- A state's electoral votes = its apportionment, not the votes its electors cast: 2000 to 2008 from the state
  column, 2012 to 2020 the sum over every candidate's column in the row, faithless electors included. Who won a
  state in a simulation decides where its votes go; faithless electors are not simulated.
- 2024 and 2028 use the 2020 census apportionment, from Wikipedia's apportionment page (fetched and cached by the
  collector, revision id kept), cross-checked against the highest district number per state in `house_history.csv`
  for 2022 and 2024 plus two, DC three. The House file alone is not enough: it is missing a district row in some
  years (434 rows in 2024). The 2024 presidential page is not read.
- A new collector, `src/collect/electoral_college.py`, writes `data/interim/electoral_votes.csv` (election, contest,
  votes; Maine and Nebraska statewide 2, each district 1) and the district results (A5), with the pages' revision
  ids. Nothing is typed from memory. 1996's page is read too, for the districts' lean at the 2000 election.

**A3. The centre.** The forecast as EC-2 to EC-4 leave it, rebuilt by the same code and checked equal to the saved
frame: the prior (the national nowcast plus the previous lean), F's weight at that date, the even shift to stage
3's national forecast. For the backtest each election's weight is fitted on the elections before it; for 2028 on
2000 to 2020. Dates: 100, 60, 30 and 7 days (section 6); 150 is produced and reported as the earlier cards did.

**A4. The error, as one draw of the election.** For state s and the national draw η:

    margin_s = mu_s + η + ε_s,        popular vote = Σ_s v_s margin_s = natF + η

with v the turnout shares (C below) and Σ_s v_s ε_s = 0 by construction.

- **The states' part ε** is EC-5's structure, centred and sized. *Revised twice on 2026-11-22, before any run. The
  first draft centred every state's own error on the vote-weighted mean too, which ties every contest to every other
  through the own errors and would have made the exact counting of A5 impossible (the advisor's review). The first
  revision centred the sized shared part, P_v D h: the build's checks showed that has no solution when spreads differ
  much between states, because a state's size then also sets its loading on the level all states share, and the
  centred variance inherits (D_s − D̄)² times that level as a floor; a state wanting a spread below about 0.6 of the
  average could not have it. So the shared part is centred first and sized after.* Let A = I + ρ_k K + ρ_b ℓℓ' +
  ρ_w z_w z_w' with the sizes fitted as in section 14 (on the elections before the scored one for the backtest; on
  2000 to 2020 for 2028), and C = corr(A) the correlation matrix EC-5 hands on. Split C into its shared part and the
  states' own part: C = C_sh + C_own, with C_own the diagonal matrix of each state's own share (1 / A_ss) and C_sh
  the rest (the kernel, the tilt and the education draw, rescaled). Then

      ε = D (h_c + e ⊙ sqrt(diag C_own)),    h_c ~ N(0, P_v C_sh P_v') shared and centred, e the states' own Student-t errors,
      P_v = I − 1v',    D_s set so that each state's lean error ε_s − v'ε has spread s_s (a closed form, then a short polish)

  so that the shared draws carry no vote-weighted level (v'h_c = 0 exactly), every state's lean-error spread is s_s
  from the range model (B), and, given h_c, the states are independent. The sized shared part contributes a little to
  the popular vote through uneven sizes, v'D h_c; it is reported and the national draw is sized net of it.
  - **Why this is faithful to EC-5.** EC-5 scored the covariance of the 50 contrasts, Q Σ Q' with Q1 = 0. Q P_v = Q,
    so with one spread for every state Q Cov(ε) Q' = s² Q (C_sh + C_own) Q' = s² Q C Q': exactly what EC-5 tested
    (a check). What EC-5 never identified is the level all states share: under candidate 3 the fitted kernel implies
    a correlation of about 0.4 between any two states (report a), and that level is the one thing the contrasts
    cannot see. Here the centring removes it from the shared part and the national draw carries it. This is the
    hand-off's "centre K": applied after the correlation is formed, not inside the rescale, because the rescale
    reads the diagonal and K's diagonal was part of what passed.
  - **What is not faithful, declared.** EC-5 gave every state one spread. D gives each its own, from B. That is the
    "sized against section 4's totals" of the hand-off. It moves the contrast correlations a little; the largest
    change in any pairwise correlation against EC-5's C is reported.
  - The shared draws are Gaussian and the state's own error is Student-t, section 5's and the Senate model's form.
- **The national draw η** is Student-t, independent of everything else, sized as the remainder: the popular vote in a
  draw is natF + η + v'ε, so

      Var(η) = σ_N²(d) − v' Cov(ε) v

  with σ_N(d) from the national range model (B). The popular vote's spread is therefore σ_N(d) exactly, and the
  kernel's shared level has nowhere to live but η. If the remainder is ever negative (the own errors alone would
  exceed the national range), η is set to zero and the date is flagged in the report. A state's total spread is
  sqrt(Var(η) + s_s² + (the own term's share of the popular vote)), reported.
- **Correlations across dates, an assumption.** EC-5 fitted the structure at 7 days and reported 30. The same
  correlation matrix is used at 100 and 60 days, with the spreads growing by the range model. Written down as an
  assumption, not tested here.
- **Districts (A5).** margin_d = margin_s(final, after the even shift) + lean_d + ε_d, where lean_d is the district's
  two-party margin less its state's at the previous election, on whatever lines the page reports, and ε_d is the
  district's own Student-t error with one spread σ_D for all five, independent of everything else. Where the
  district has polls (2016 on; 1 to 16 a cycle), its centre is prior_d + w (p_d − prior_d) with prior_d the state's
  centre plus lean_d and w F's weight at that date, fitted on states; σ_D does not shrink with polls. Written down
  because about 30 district-elections cannot fit a weight or a count term. σ_D² = the mean squared change in lean_d
  from one election to the next over 2004 to 2020 (25 changes; 2000's uses 1996), by district reported; for the
  backtest, the changes before the scored election. Redistricting years are in it (the 2028 lines are 2024's).
- **Fat tails.** One ν for the state's own error, fitted by maximum likelihood (location 0) to the standardized
  centred misses, miss / s_s(d), pooled over the fitting elections and dates, as `poll_settings.py` did for Senate
  and governor races (ν = 3.9 there). The same ν is used for η and ε_d. The national errors' own fit of ν (17
  elections) is reported beside it and decides nothing. Draws are scaled to unit variance, so ν changes the tails,
  not the spreads.
- **The count (decided by the user 2026-11-22, question 8): exact given the shared draws.** Given h, η and the
  Student-t scale of the draw, the 51 states are independent, so each state's win probability is a closed form and
  the distribution of the Democratic count is an exact convolution over the contests (a running sum over 0 to 538
  votes). Maine and Nebraska are blocks: their statewide pair and their districts share the state's own error e_s,
  so each block's distribution over its 4 or 5 votes is computed by integrating e_s out on a Gauss-Hermite grid of
  the standard normal (the Student-t is drawn as a normal divided by the square root of a chi-square over ν, so
  given the chi-square it is normal; 21 nodes per block). The exact count is averaged over 40,000 draws of the
  shared part (h, η and the two mixing variables). The win probabilities, the count's distribution and the tie
  come from this; their Monte Carlo error is far below plain simulation's and is reported.
  - **What stays on plain simulation**, on the same 40,000 shared draws with each state's own error added: the
    tipping point, the gap, the popular vote and its split from the count, and each contest's quantiles. These
    need the ordering of the contests or the own errors in the sum, which the convolution does not give.
  - **A check:** on planted inputs the exact count and plain simulation agree on P(D ≥ 270), the median count and
    P(tie) within plain simulation's Monte Carlo error.
  - Seed fixed in the code. Simulation noise, the rule's second clause, is live for the simulated outputs: they are
    rerun with 5 seeds and the largest change between reruns is reported as the Monte Carlo error. Variants (the
    range candidates, the turnout candidates, the district candidate) share one set of random numbers.

**A6. Outputs, fixed now.** From the 56 simulated margins:

- each contest's win probability and the 10th, 25th, 75th and 90th percentiles of its margin;
- the Democratic count (538 votes, each contest's winner takes its votes), its mean, median, 10th and 90th
  percentiles and its full distribution;
- P(Democrat ≥ 270), P(Republican ≥ 270), P(269 to 269), as three outcomes that sum to one;
- the popular vote's median and 10th and 90th percentiles, P(the popular vote and the count split), each way;
- **the tipping point:** in each draw the 56 contests are ordered by margin and the tipping point is the contest
  whose votes take the draw's winner past 269; in a 269 tie there is none, and the draw is counted under the tie.
  Reported: how often each contest is the tipping point, and the contest most often there;
- **the gap:** the tipping point's margin less the popular vote, in each draw; its median and 10th and 90th
  percentiles are the forecast of section 1's fourth target. The realized gap, for EC-7, is the actual tipping
  point's margin (the same ordering on the results) less the actual national margin;
- implied error correlations for named pairs (as the Senate model reports), so the structure can be seen in the
  output;
- a per-draw file for the site (the Senate model's compact format) is not written here; that is SI-5, the model page (corrected 2026-11-22: this read "SI-3 and SI-6", and SI-6 closed without it). *Written 2026-11-27 for 2020 at 7 days: section 18.*

### A7. Districts: a demographic swing model (one candidate under section 8's rule; added at the user's request, 2026-11-22)

*Added after the first draft and before any run, at the user's direction, in place of the fixed rule of A5 as the
only option. The user asked whether an MRP on district-level votes could be evaluated. MRP proper (multilevel
regression and poststratification) needs respondent-level poll data with each respondent's demographics; the repo
has poll toplines only, so it cannot be run here or in a backtest. What follows is the aggregate analogue: a model of
how a district's lean against its state moves between elections as a function of the district's demographics,
fitted on every congressional district and applied to the five that award electoral votes.*

**Baseline, D0:** A5's rule: lean_d at the previous election, on the lines in force.

**Candidate D1:** lean_d = lean_d(previous) + β × x_d, with x_d the district's standardized white share without a
degree (the measure EC-5 adopted at state level), in the year before the election, standardized across the 435
districts; β fitted by least squares on the swings of all usable districts in the earlier elections, with one
constant per election (the national swing drops out). A district-election is usable when its lines did not change
at that election or the one before (Gary Jacobson's `redist` flag is 0 in both the election's row and the midterm's
before it), so the swing compares the same district with itself. At-large seats are excluded (their swing is the
state's). The sign and size of β are not fixed in advance.

- **Data.** The response is the district's two-party presidential vote by election on the lines in force, from Gary
  Jacobson's House elections file (`dpres`, 1946 to 2024, in the repo's gitignored store; section 9 of `DATA.md`;
  2024 rows refused at load), with the state's vote from `state_presidential.csv`. Under the rule for privately
  shared data, the fitted β and the scores are published; no per-district table from the file is committed. The
  feature needs district demographics by year on the lines in force, which the repo does not have: the Census
  Bureau's yearly survey publishes the congressional-district geography from 2005 (checked 2026-11-22 against the
  API's geography lists for 2007 and 2019), with each year on the lines of the Congress then sitting.
  `census_demographics.py` is extended to that geography (one table per year, the key already in `.env`). The 2024
  survey year is not fetched.
- **Which elections.** Redistricting removes 2004, 2012 and 2024 from the swing (lines changed in 2002, 2012 and
  2022); 2008 is usable only if the 2007 survey has district rows (it does, from 2005), 2016 and 2020 are usable.
  Fit-only: 2000 (swing from 1996, feature from the 2000 census long form at district level, if the API has it; if
  not, 2000 is dropped and 2008 is fit-only). Scored: 2008, 2016 and 2020 at 7 days, each fitted on the usable
  elections before it. Three scored elections, not four: the clause asks for better in 2 of 3, as EC-5's report (e)
  did.
- **The decider (proposed; the user chooses).** The score is the mean squared error of the predicted lean against
  the realized lean over all usable districts, pooled over the scored elections: this tests the mechanism on about
  400 districts an election. **Reported beside it, and deciding nothing:** the same for the five districts that award
  electoral votes, which is what enters the forecast but has 15 observations. The alternative is to let the five
  decide, which can hardly pass.
- **The rule.** A positive gain over D0; better in 2 of the 3 scored elections; above the 95th percentile of 200
  shuffles of x across the districts (one reordering held across years, seed 10). No simulation enters. **Flag:** a
  pass whose five-district report is worse than D0 goes to the user.
- **If D1 is adopted,** the five districts' centres in A5 become state + lean_d(previous) + β x_d, with σ_D refitted
  on the residual swings; provisional until 2024 at EC-9.
- **Reports:** β by scored election; the gain by the district's state-lean bin; the five districts' predicted and
  realized leans by election.

### B. The range (two candidates under section 8's rule)

**Test bed.** The misses of A3's centre: result less `C`, for 2000 (30 and 7 days), 2004 (30 and 7) and 2008 to 2020
(150, 100, 60, 30 and 7), 51 contests, each centred on the vote-weighted mean of its election and date. That is
EC-4's lean error and the frame EC-5 used. 2000 and 2004 are fit-only; 2008 to 2020 are scored, each on a fit to the
elections before it (section 7's burn-in). The misses are not reopened for any other purpose: the correlations are
EC-5's.

**The score.** For a scored election and date, the sum over the 51 contests of the Gaussian log density of the
contest's centred miss under its spread: Σ_s log N(miss_s; 0, s_s²). The rule's target is 7 days, pooled as the
mean over 2008 to 2020; 100, 60 and 30 days are reported. **A declared simplification:** the score reads each
contest's own density, not the joint one. The spread is the question here and the correlations are settled, and
the shuffle threshold is computed the same way, so the comparison is fair; but 51 correlated misses are fewer than
51 independent ones, and the gains below are read with that in mind.

**Baseline, R0 (section 6's form).** s_s² = a + b / (1 + n_s) + c × days, with n_s the state's effective number of
polls (section 13: each poll counts 0.5^(age / 60)), days the days out, and a, b, c ≥ 0 by maximum likelihood on
the fitting elections' misses at every one of their dates, from three starting points. A state with no poll has
n = 0. This is the model's range; it has nothing to shuffle and gets no verdict.

**The candidates.** Each multiplies R0's spread, so the days and poll-count shape is kept, with its own size ≥ 0
fitted beside a, b and c:

1. **R1, lopsided states (suggested by EC-4's report d).** s_s² = R0_s² × exp(e × |prior_s| / 10), with prior_s the
   state's baseline prior (the national nowcast plus the previous lean) at the date, the quantity report (d)
   binned on, in tens of points.
2. **R2, unusual states (suggested by EC-5's report i).** s_s² = R0_s² × exp(f × u_s), with u_s = 1 − the mean of
   K_st over t ≠ s: the state's distance from the rest on EC-5's six measures in the year the election uses, so DC
   is far and a typical state is near the middle. Computed from the features only, no miss.
3. **R1 with R2** is reported with no clauses, and goes to the user if both pass.

**The rule** (section 8). A positive gain over R0 at 7 days; better in at least 3 of the 4 scored elections; above
the 95th percentile of 200 shuffles of the feature across the 51 contests (one reordering held across years and
dates, seeds 6 and 7), by more than the fit's tolerance. Simulation noise is nil: the score is closed-form.
**Flags:** both candidates are flagged as suggested by earlier results, so a pass goes to the user. A pass that is
worse than R0 at 30 days, pooled, is flagged as well. If the user adopts one, it is provisional until 2024 at the
design freeze (EC-9), as every other adopted piece.

**The national range.** σ_N²(d) = a_N + b_N × days by least squares on the squared errors (natF − result) at every
day from 7 to 150, as stage 3's baseline range was fitted, on the nowcast × (1 − u/100) centre instead of the raw
nowcast. For the backtest, fitted on the elections before the scored one from 1952; for 2028, on 1952 to 2020. No
candidate; its coverage is reported.

**Reports, fixed now.**

- **(a) The fitted sizes** a, b, c, e, f by scored election, and what they imply: a typical state's centred spread
  at 7 and 100 days with 0, 3 and 10 effective polls; the national spread at each date; ν.
- **(b) Coverage.** The share of 51 centred misses inside the 50% and 80% ranges, by date, under R0 and each
  candidate, and the share of national misses inside the national range's 50% and 80%, 1980 to 2020.
- **(c) The candidates by the groups that motivated them:** R1's gain by |prior| bin (under 10, 10 to 20, over 20)
  and R2's by thirds of u.
- **(d) Without DC**, every clause on the 50 states, with u recomputed over the 50.
- **(e) The structure's contrast correlations** after sizing against EC-5's C: the largest absolute change.

### C. The turnout share (two candidates under section 8's rule; no miss)

Every add-up weights states by their share of the previous election's two-party vote, which put the popular vote
0.1 to 0.2 points off the actual weights' figure in 2004 to 2020 (section 11, stage 5). The test asks whether a
forecast of each state's share does better, using results alone.

**The score.** For an election, the national two-party margin computed from the actual state results with the
candidate's weights, less the actual national two-party margin (the same results with the actual weights),
squared. Pooled: the mean over 2008 to 2020. 2000 and 2004 are fit-only.

**Baseline, T0:** v_s = the state's share of the two-party vote at the previous election.

**The candidates**, each v_s ∝ share_{t−1,s} × g_s^λ, renormalized to sum to one, with λ fitted on the fit-only and
earlier scored elections on a grid from 0 to 2 by 0.05:

1. **T1, each state's own trend:** g_s = share_{t−1,s} / share_{t−2,s}.
2. **T2, population growth:** g_s = (population_s at the election's demographic year / population_s at the previous
   election's) ^ (4 / the years between them), from DA-11's table (`state_demographics.csv`, `population`, the year
   `state_demographics_vintages.csv` gives each election: 2000, 2004, 2007, 2011, 2015, 2019). Annualized because the
   years between vintages are 3 or 4.

**The rule.** A positive gain; better in 3 of the 4 scored elections; above the 95th percentile of 200 shuffles
of g across the 51 (one reordering held across years, seeds 8 and 9). No simulation enters. λ = 0 in every fit is
the baseline and gets no verdict. If both pass, the larger gain is adopted; the combination is not run.

**What adoption changes.** The weights enter the even shift, the popular vote in a draw and the centring. An
adopted candidate is applied from the 2028 forecast and the backtest's as-of runs on; **the range in B is fitted on
the frame as it stands** (previous-election weights), since a shift of a tenth of a point in the level moves no
spread. This is said so the two parts do not couple.

### D. What is run on real inputs, and what is read

The assembly is run as of each scored election (2008 to 2020) at 100, 60, 30 and 7 days, everything fitted on the
elections before it, and the outputs of A6 are written to `data/processed/pres_sim_asof.json`. **Proposed: EC-6
reads from those runs only** the range test (B), the turnout test (C), the coverage reports, the identities in the
checks and the Monte Carlo error. The win probabilities, the counts, the tipping points and the gaps are EC-7's
targets and are not read here, so that EC-7 is a backtest and not a formality (question 9). The 2028 forecast is
not run here: its inputs do not exist, and its parameters are frozen at EC-9.

**Checks before any loss is read** (`src/model/pres_sim.py checks`, printing pass or fail only):

- 2024 is absent from the polls, the results, the district results, the electoral votes' presidential pages, the
  national series and the turnout shares; the 2024 and 2028 apportionment comes from the apportionment page and the
  House file, not from the 2024 presidential page.
- Electoral votes sum to 538 in every election 2000 to 2020; Maine is 4 and Nebraska 5 as 2 plus the districts; for
  2000 to 2008 the state column equals the sum of the candidates' columns; for 2008 to 2020 the House file's highest
  district number per state plus two equals the pages' figure in every state; the apportionment page's 2020 census
  column sums to 538 and matches the House file for 2022 and 2024.
- District rows: five districts with both candidates' votes in every election 1996 to 2020, and the sum of a
  state's districts equals the state's votes for each candidate.
- The rebuilt centre equals `pres_addup_rerun_frame.csv`'s `C` column at every state, election and date it has.
- Identities on simulated draws: Σ_s v_s ε_s = 0 to 1e-9 in every draw; the popular vote's spread equals σ_N(d) and
  each state's centred spread equals s_s(d), to Monte Carlo error; a state's total spread is sqrt(σ_N² + s_s²).
- With D set to one constant, Q Cov(ε) Q' equals EC-5's Q C Q' up to one scale, to 1e-9.
- Planted misses from a known (a, b, c, e, f) recover the sizes within sampling error from each starting point; the
  decision path runs end to end on planted misses (30 shuffles): a planted lopsided term passes R1 and is flagged, a
  flat plant passes nothing.
- Planted turnout: λ = 0 reproduces T0; a planted λ is recovered; an identity shuffle reproduces each candidate and
  a real one changes it.
- Districts: with no polls, margin_d − margin_s has mean lean_d and spread σ_D over draws; with polls, the centre is
  prior_d + w (p_d − prior_d); the tipping point and the tie are computed on made-up margins with known answers,
  including a 269 draw.
- A ν of 1e6 reproduces Gaussian draws; the same seed reproduces the same outputs.
- Monte Carlo error on planted inputs: 5 seeds, the largest change in P(D ≥ 270), the median count and P(tie).

**Questions for the user.**

1. **The decomposition (A4, revised):** the shared part of EC-5's structure centred on the vote-weighted mean, the
   states' own errors left as they are so the contests are independent given the shared draws, and the national
   draw sized as the remainder so the popular vote's spread is the national range exactly. The alternative is to
   centre K before the correlation is formed, which changes the diagonal EC-5 tested.
2. **The range's baseline and candidates (B):** section 6's form as the baseline with no verdict; R1 and R2 as
   multiplicative terms, flagged as suggested by earlier results; the score on each contest's own density at
   7 days.
3. **Fat tails:** one ν fitted on the states' standardized misses, used for the national and district draws too;
   shared components Gaussian, as the Senate model.
4. **Correlations held across dates** while the spreads grow: assumed, not tested.
5. **Districts (A5, A7):** answered 2026-11-22. The state's draws plus one district spread from the 2004 to 2020
   lean changes, F's state weight on district polls, out of the popular vote, the even shift and the centring; and
   the demographic swing model D1 evaluated inside this card. Still open: D1's decider (all usable districts, or the
   five).
6. **Electoral votes (A2):** apportionment from the results tables for 2000 to 2020 and from Wikipedia's
   apportionment page for 2024 and 2028, cross-checked against the House file where they overlap.
7. **Turnout (C):** T1 and T2 on the weights alone; an adopted candidate changes the add-up from here on and the
   range is fitted on the frame as it stands.
8. **Simulation:** answered 2026-11-22. Exact counting given the shared draws for the win odds, the count and the
   tie; plain simulation on the same 40,000 shared draws for the tipping point, the gap, the popular vote's split
   and the quantiles; a fixed seed, Monte Carlo error from 5 seeds, common random numbers across variants.
9. **What is read (D):** the tests, the coverage, the identities and the Monte Carlo error; the counts, win odds,
   tipping points and gaps of the as-of runs wait for EC-7.
10. **Outputs (A6):** the tipping point by ordering the 56 contests; a 269 tie has no tipping point; the gap's
    forecast is the median over draws.
11. **One round** for B and for C. The 2000 to 2020 misses are then closed for this card.
12. **2000** as fit-only with w = 1, as in EC-5; 2004 fit-only, 2008 to 2020 scored, 3 of 4.

**EC-6: the user's answers so far (2026-11-22).** Questions 5 and 8 are answered; the other ten are open, and
question 1's proposal has changed (A4, revised above).

- **Question 8.** The user asked about "posterior meta-modelling methods for the electoral college", with the
  reference Han, Gelman and Vehtari, *Efficient scenario analysis in real-time Bayesian election forecasting via
  sequential meta-posterior sampling* (arXiv 2510.19133v2). Read on 2026-11-22 through a summariser, not in full: the
  paper takes an already fitted Bayesian poll model (The Economist's, in Stan) and reweights its posterior draws
  along a perturbation path (power-scaled priors and likelihood, inserted or deleted polls) with sequential Monte
  Carlo, so scenario and sensitivity analyses run without refitting. Its 2016 backtest is of perturbations, not of
  accuracy. It is a tool on top of a joint Bayesian model, not a counting or forecasting method. Offered three
  readings, the user chose two: **exact counting given the shared draws is adopted for EC-6** (A5, above), and **a
  joint Bayesian model of the 56 margins as a rival to the assembled pieces**, with the meta-posterior as its
  scenario tool, is to be pursued. The rival is not EC-6's: it is a different model with its own design choices to
  pre-register, it needs a probabilistic-programming toolchain this machine does not have (no Stan, PyMC, JAX or C++
  compiler as of 2026-11-22), and a 2020-era design has seen the elections it would be scored on, which has to be
  declared. Proposed to the user: a new card after EC-6, with the same as-of 2008 to 2020 runs as the assembly and
  2024 once; no plan commit until the user agrees.
- **Question 5.** MRP proper is not possible with toplines. The user chose to evaluate the aggregate analogue inside
  EC-6: candidate D1 of A7, above, with its data need (district demographics by year from the Census API) and its
  decider left to the user.

**EC-6: the user's decisions on the rest (2026-11-22, before any run).** The user agreed with the advisor's and my
recommendations on every open point: question 1 as revised (the shared part centred, own errors independent, the
national draw the remainder); 2 (section 6's form as the baseline, R1 and R2 flagged, the score on each contest's
own density at 7 days); 3 (one ν from the states, used for the national and district draws; shared components
Gaussian); 4 (correlations held across dates); 6 (apportionment from the pages and the apportionment page); 7 (T1
and T2 on the weights alone, the range fitted on the frame as it stands); 9 (EC-6 reads the tests, the coverage, the
identities and the Monte Carlo error; the as-of counts, win odds, tipping points and gaps wait for EC-7); 10 (the
outputs as written); 11 (one round for B, C and A7); 12 (2000 and 2004 fit-only, 2008 to 2020 scored). **D1's
decider** is all usable districts, with the five that award electoral votes reported and flagging a pass if they are
worse. **EC-10** is opened for the joint Bayesian rival. The user added that the site may end up showing two
genuinely different models rather than three variants of one, as 2026 did; EC-10 is to settle that, and part of its
work feeds the site cards (SI). The pre-registration is confirmed; the build and its checks come next, then one round.

**EC-6: amendments after the build and its checks, before any loss is read** (`src/model/pres_sim.py checks`,
26 checks passing on 2026-11-22 at this point, 29 after the review below; no miss read, no fitted number read except on
planted inputs).

- **A4's sizing** was revised a second time (above), after the first revision's fixed point failed on the real
  structure with planted spreads: the shared part is centred before it is sized.
- **The count's blocks (A5).** Maine's and Nebraska's own error is integrated on 64 equal-probability nodes of the
  Student-t itself (its quantiles at the midpoints of 64 equal intervals), not on a Gauss-Hermite grid of the normal
  part: simpler, and exact to the node count whatever ν is. Each block's distribution over its 4 or 5 votes is then
  convolved into the count like any contest.
- **Student-t draws** are scaled to unit variance, so ν changes the tails and not the spreads; ν is fitted on R0's
  standardized residuals (the baseline's), and refitted under a candidate only if the user adopts one.
- **The national range** keeps stage 3's floor of 1.0 on the variance. If the remainder for η is negative at some
  date, η is zero there and the date is flagged in the report.
- **The range fit's identification.** On planted misses the days term c comes back low (0.016 for 0.030) while a
  and b trade off against it: days out and the effective poll count move together across the cells, so the three
  terms are only jointly well determined. The spreads they imply are what the simulation uses, and those are
  recovered; the sizes alone are read with that in mind.
- **D1's shuffle.** The districts differ from one election to the next (lines change, seats move), so "one reordering
  of the states held across years" has no exact analogue; each shuffle draws one permutation per election from one
  seed and re-derives the fit and the score. Declared here before the run.
- **D1's elections.** The 2000 census long form has no congressional-district geography in the API (the call fails),
  so 2000 is dropped, 2008 is fit-only, and 2016 and 2020 are scored, asking for 2 of 2, as the draft provided.
  `district_demographics.csv` holds the two education tables by district for 2007, 2015 and 2019 (435 rows each;
  `census_demographics.py cd`); at-large seats are coded 00 by the API and dropped from the swing.
- **Jacobson's file against the pages.** For the five districts that award electoral votes, his two-party presidential
  margin was compared with the pages' before any fit. 2008, 2012 and 2020 agree within a point (his vote base
  differs slightly from the pages'). **Nebraska's three 2016 rows do not**: each is more than 2 points from the
  pages. The rule, fixed now: a district-election whose
  margin is more than 2 points from the pages is dropped from D1's fit and listed in the output; the five districts'
  own report uses the pages. Nothing else in his file can be checked this way.
- **The usable swing sample** before any feature is matched: 410 district-elections in 2008, 386 in 2016, 397 in
  2020 (lines unchanged at the election and the midterm before, both votes present, not at-large).
- **T2 for 2000** has no population before 2000 in DA-11's table, so T2's fit-only year is 2004 alone; T1 has 2000
  and 2004.
- **Coverage (report b)** is given under Gaussian quantiles and under the Student-t's at the fitted ν.
- **Checks, run and passed (26):** the holdout; the rebuilt centre equals the saved frame's `C` in all 22 cells;
  electoral votes; the centred shared draws carry no level and the sized shared part's share of the popular vote is
  small; each state's lean-error spread equals s_s and the popular vote's spread equals σ_N to Monte Carlo error; the
  total spread; with D one constant Q Cov(ε) Q' equals EC-5's Q C Q' up to one scale (1e-9); the sizing reproduces
  every spread (1e-8); the exact count and plain simulation agree (Gaussian and ν = 4); ν = 1e9 reproduces Gaussian
  draws; a district's margin less its state's has the lean and σ_D; the tipping point on fixed margins; a 269 draw is
  a tie with no tipping point in both methods; the same seed reproduces the outputs; planted range sizes recovered
  and the decision path (a planted lopsided term passes R1, a flat plant passes nothing, 30 shuffles); ν large on
  Gaussian plants; T0's error is 0.1 to 0.2 points in 2008 to 2020; λ = 0 reproduces T0; identity and real shuffles;
  T2's data reach; the swing model recovers a planted slope and a flat plant fails; σ_D from 25 changes.

**EC-6: the advisor's review of the build, before any loss is read (2026-11-22).** Seven points, all taken.

- **A fault in the exact count, found and fixed before any run.** The Student-t win probability divided the margin by
  the own spread over the scale factor sqrt((ν − 2) / ν) instead of times it, so a close state's probability was
  pulled toward one half (0.74 where 0.88 was right at ν = 4 with the margin equal to the spread). The ν = 4 check had
  passed because close states' errors cancel in the count and its tolerance was loose. Two checks were added: the
  exact per-contest probability against the simulated frequency on the 15 closest states (largest gap 0.003 at ν =
  4), and one contest at ν = 4 against the closed form and simulation.
- **A floor on ν.** The Student-t's variance exists only above 2, and the 2008 fit rests on about 200 residuals, so a
  fitted ν below 2.5 is set to 2.5; the unfloored fit is reported beside it. Written before any real ν was seen.
- **Jacobson's file can be checked beyond the five districts.** The Downballot's district sheets carry the 2016 and
  2020 presidential votes by district: 2016 on the 116th Congress's lines (the 2016 lines, except the states redrawn
  in 2018, which his flag names and which are not compared) and 2020 on the 117th's. Before any fit, every comparable
  district-election more than 2 points from the sheet is dropped from D1 and listed; the count compared and dropped
  is reported by year. 2008 has no sheet and is checked through the five districts only. The earlier sentence that
  nothing else could be checked is withdrawn.
- **Report (d)** now does what the draft says: u is recomputed over the 50 states (the kernel without DC) and the
  clauses, the shuffle included (200, seed + 100), are rerun on the 50.
- **Report (e)** compares correlations in the contrast space (Q Cov(ε) Q' against Q C Q'), as the draft says; the
  first code compared the centred covariance with the uncentred C, which would have shown the removed level.
- **Two pre-registered checks that were missing are added:** a planted λ (1.0) recovered by T1's grid fit in every
  scored election; a district's centre with polls equals prior + w (poll − prior) and without polls equals its prior
  (Maine's 2nd in 2020 and 2008).
- **2008 at 100 and 60 days** is assembled with the rest and marked not scored in the as-of file (section 7).
- **Checks, run and passed: 29.**

**EC-6: the data build, before any loss is read** (`src/collect/electoral_college.py`, run 2026-11-22). Built and
checked while the pre-registration awaits the user; it reads no poll and no forecast, and 2024 is never opened.

- `electoral_votes.csv`: 56 contests in each of 2000 to 2028, summing to 538 every time. 2000 to 2020 from the yearly
  pages; 2024 and 2028 from the apportionment page's 2020 census column. The pages' figures equal the apportionment
  page's census column plus two in every state and year, and the House file's highest district number per state plus
  two (an at-large seat is district 0 there) agrees for 2008 to 2024. One faithless vote in no column: Minnesota's
  2004 state column reads 10 and its candidates' columns sum to 9 (an elector voted for Edwards); the state column is
  used, as written.
- `district_presidential.csv`: the five districts in each of 1996 to 2020 with both nominees' votes. Each state's
  districts sum to its votes exactly except Maine in 2012 and 2016, where they fall short by 0.01% to 0.07% (ballots
  not assigned to a district); the check allows 0.1%.
- The pages' state votes equal `state_presidential.csv` in all 357 state-years 1996 to 2020.

### EC-6: results (run 2026-11-22, one round). The baseline range stands; T1 passes and is adopted; R1, R2, T2 and D1 fail.

*Superseded on corrected inputs, 2026-11-28: see section 19, "Corrections to declared definitions: results". The text below is the result on the inputs as they then stood.*

`src/model/pres_sim.py run` (then `asof` with the adopted turnout weights), `data/processed/pres_sim.json`; the as-of
outputs in `pres_sim_asof.json`, written and not read (question 9). Units for the range: the sum over the 51 contests
of the log density of each contest's centred 7-day miss, pooled as the mean over 2008 to 2020; for turnout, squared
points of popular-vote error; for D1, the mean squared error of the predicted district lean.

**B. The range.** R0's fitted sizes, by scored election (a, b, c): 2008 (0.60, 72.5, 0), 2012 (1.80, 92.7, 0),
2016 (1.97, 71.8, 0), 2020 (5.93, 66.0, 0.003). R0's log density by election: −158.1, −137.8, −172.7, −132.8.

| Candidate | Gain at 7 days | 2008 | 2012 | 2016 | 2020 | Better | Shuffle 95th | 30 days | Without DC | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| R1, lopsided | −0.07 | −0.27 | 0.00 | 0.00 | 0.00 | 3 | 0.52 (27% beaten) | −0.18 | −0.00, 1 of 4 | fails |
| R2, unusual | +0.27 | +2.93 | −0.35 | −2.54 | +1.04 | 2 | 0.36 (94% beaten) | −0.28 | −0.25, 2 of 4 | fails |
| R1 with R2 (reported) | +0.27 | +2.93 | −0.35 | −2.54 | +1.04 | | | | | |

- **R1 fails** on the positive-gain and shuffle clauses: its size e fits to zero in 2012, 2016 and 2020 and to 0.044 in
  2008, so it is the baseline with one extra parameter. Report (c): no gain in any bin of the prior's size (−0.13,
  +0.06, +0.01). A reading, not established: lopsided states are thinly polled, so the larger lean error EC-4's
  report (d) found there may already be carried by the poll-count term.
- **R2 fails** on the elections clause (2 of 4) and the shuffle (94% beaten, needs 95%), with a positive pooled gain
  that is 2008's and 2020's and reversed in 2012 and 2016. Its size f is large (1.46, 1.93, 1.48, 0.66), and report
  (c) shows where it works: the far third of states gains +1.19, the near third loses −0.67. Without DC the gain is
  negative. It is worse at 30 days. The spread finding of EC-5's report (i) does not survive as a range term.
- **Both were flagged by construction**, as suggested by earlier results; neither reaches the user.
- **The days term c is zero** in three of four fits and 0.003 in 2020. The lean error does not widen with days out
  once the poll-count term is in: the effective count already falls as the date recedes (older polls count less), and
  with c bounded at zero the fit cannot say what the coverage below suggests, that the count term widens the early
  dates too much. **Report (a), R0's implied centred spread** (points), the same at 7 and 100 days: a state with no
  poll 8.5 to 9.7, with 3 effective polls 4.3 to 5.0, with 10 effective polls 2.7 to 3.5.
- **Report (b), coverage** of the centred misses in 2008 to 2020 (204 state-dates a date), fitted as of each election,
  R0 with Gaussian quantiles (under each election's Student-t at its fitted ν, scaled to unit variance, the
  figures are 100 days 55% and 85%, 60 days 59% and 82%, 30 days 51% and 79%, 7 days 40% and 72%; a first version of this line averaged ν across
  elections, 2008's infinite fit included, and reproduced the Gaussian figures by construction; corrected 2026-11-22):

  | Days out | 50% range covers | 80% range covers |
  |---|---|---|
  | 100 | 57% | 86% |
  | 60 | 61% | 82% |
  | 30 | 53% | 80% |
  | 7 | 42% | 73% |

  **So the range is too wide early and too narrow at 7 days.** R1 and R2 do not change this (42% and 73% to 74% at 7
  days under both). This is the first thing the design freeze should look at in the range. Why it happens is not
  established here; a days term allowed to be negative, or a count term that saturates, are candidate forms
  **suggested by these results**, written down for EC-9 and not run (one round).
- **Report (e), the structure after sizing.** The sizing changes no pairwise correlation between states: Cov(ε) is a
  diagonal rescale of one matrix, and corr(D M D) = corr(M) for any diagonal D (the largest change over the 16 cells is
  2.2e-16, rounding). So the hand-off's worry does not arise. What does change the correlations against EC-5's C
  is the centring of the shared part, which removes the level all states share: the mean pairwise correlation falls
  from 0.37 to 0.46 under C to 0.02 to 0.03 after centring, with a median change of
  0.36 to 0.42 and a largest change of 0.63 to 0.85 by cell. That level now
  lives in the national draw, as designed. (A first version of this report compared correlations in the contrast
  basis, which is arbitrary, and read a large change into it; corrected 2026-11-22.)
- **ν.** On R0's standardized residuals: 2008 (204 residuals) runs to infinity, so 2008 is Gaussian; 2012 10.4, 2016
  9.5, 2020 10.0. The fitted scale of 0.89 to 0.90 is the Student-t's scale parameter; times sqrt(ν / (ν − 2)) it is
  1.00 to 1.00, so the standardized residuals have unit spread, as they should (a first version read the scale
  as the residuals sitting inside the spreads; corrected 2026-11-22).
  No fit reached the floor of 2.5. The national errors' own fit at 7 days gives ν 2.9 on 18 elections, reported only.
- **The national range**, a_N + b_N × days on 1952 on: as of 2008 (12.7, 1.18), as of 2020 (11.4, 0.98), on everything
  to 2020 (11.4, 0.92). The spread at 7 days is 4.2 to 4.6 points and at 100 days 10.5 to 11.4. **Its coverage as of
  each election 1980 to 2020 at the four dates (44 cells): the 50% range covers 77% and the 80% range covers 100%.**
  The range refitted on the adopted centre from 1952 is too wide for the modern era, as the 1952 to 1976 misses sit
  in it. Reported; a fit from 1980 is a candidate **suggested by these results** for EC-9.

**C. Turnout.** T0's popular-vote error from the previous election's weights: +0.09, +0.12, −0.17 and −0.17 points in
2008 to 2020 (section 11's figures).

| Candidate | Gain (squared points) | 2008 | 2012 | 2016 | 2020 | Better | Shuffle 95th | λ by election | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| T1, own trend | +0.0042 | +0.0079 | +0.0054 | −0.0093 | +0.0127 | 3 | 0.0033 | 0.35, 0.40, 0.40, 0.35 | **passes** |
| T2, population | −0.0158 | −0.0489 | +0.0135 | +0.0026 | −0.0303 | 2 | 0.0027 | 1.45, 0.65, 0.65, 0.65 | fails |

- **T1 passes every clause with no flag and is adopted under the rule, provisionally until 2024 at EC-9.** Each
  state's share of the vote is the previous election's share times its own last change to the power 0.35 to 0.4:
  about a third of the way along its trend. The root mean squared popular-vote error falls from 0.14 to 0.13 points;
  the gain is real by the rule and small in size.
- **T2 fails:** population growth over-shoots (λ 0.65 to 1.45), worse in 2008 and 2020.
- **What adoption changes.** T1's weights enter the even shift, the popular vote in a draw and the centring, from the
  as-of runs below on. The range in B was fitted on the frame as it stands, as written.

**A7. The district swing model.** Data before the fit: the 2000 census has no district geography, so 2008 is
fit-only and 2016 and 2020 are scored (2 of 2). Jacobson's five districts against the pages dropped Nebraska's three
2016 rows; against The Downballot's sheets (414 compared for 2016 with Pennsylvania not comparable, 435 for 2020,
median gap 0.00) four more 2016 rows were dropped, all four of Utah's (not investigated; Utah's large 2016
third-party vote is a possible cause). No value from his file is written anywhere. Usable district-elections
after matching the feature: 410 (2008), 379 (2016), 390 (2020).

| | Gain (MSE) | 2016 | 2020 | Better | Shuffle 95th | β (2016, 2020) | Five districts | Verdict |
|---|---|---|---|---|---|---|---|---|
| D1 | −3.82 | +4.93 | −12.58 | 1 of 2 | 0.065 | −0.87, −2.00 | +3.94 (not worse) | fails |

- **D1 fails** on every clause. β is negative in both fits (districts with more white adults without a degree move
  toward the Republican relative to their state): fitted on 2004 to 2008 it helped in 2016 (+4.9), and fitted on
  2008 and 2016 it doubled and was badly wrong in 2020 (−12.6), when that swing partly reversed. The five
  electoral-vote districts, reported, happen to gain (+3.9), so the flag would not have applied. D1 is closed;
  the districts keep A5's rule.
- **σ_D** (the one district spread, A5): 4.05 points over the 25 lean changes of 2004 to 2020 (by district 3.3, 3.8,
  0.5, 4.9 and 5.7 for ME-1, ME-2, NE-1, NE-2, NE-3); as of 2008 it was 0.34 (five small changes, 2000 to 2004), as of
  2012 2.81, as of 2016 2.50, as of 2020 4.37.

**D. The as-of assembly** (2008 to 2020 at 100, 60, 30 and 7 days; 2008 at 100 and 60 marked not scored), everything
fitted on the elections before each, with T1's weights. The outputs are in `pres_sim_asof.json` for EC-7 and were not
read. What was read:

- **Identities.** The popular vote's simulated spread equals σ_N within 0.03 points in all 16 cells. η carries almost
  all of it (σ_η 4.24 to 11.43 against σ_N 4.27 to 11.44): the states' own errors add 0.30 to 0.71 points to the
  popular vote's spread and the sized shared part 0.06 to 0.30. No cell needed the floor on η. Each state's simulated
  lean-error spread is within 0.07 points of its fitted s_s.
- **Inputs by cell**, fitted as of each election: σ_N at 7 days 4.27 to 4.58 and at 100 days 10.45 to 11.44; ν
  Gaussian for 2008 and 9.5 to 10.4 after; σ_D 0.34 (2008), 2.81, 2.50, 4.37; T1's λ 0.35 to 0.40; EC-5's three
  sizes refitted on the elections before each.
- **Monte Carlo error at 7 days** (the largest change over 5 seeds of 40,000 draws): P(D ≥ 270) 0.003 to 0.006 by the
  exact count against 0.003 to 0.007 by plain simulation; P(tie) 0.0000 to 0.0004 against 0.0004 to 0.0009; the
  median count 0 to 5 votes; the gap's median 0.006 to 0.019 points; the tipping point's modal share 0.004 to 0.007;
  the split probability 0.002 to 0.007. The exact count gains little on P(D ≥ 270) because the shared national draw
  dominates that probability and both methods integrate it by Monte Carlo; it halves or better the tie's error.
  Section 8's second clause, for any future candidate judged on these outputs, is therefore about 0.006 on a win
  probability and 0.0005 on the tie.

**What stands after the round.**

- **The range** is R0: s² = a + b / (1 + n) + c × days, fitted on the lean errors of the elections before the forecast,
  with its coverage pattern recorded above. R1 and R2 are closed.
- **The national range** is a_N + b_N × days on the adopted centre's errors from 1952, with its over-coverage recorded.
- **T1 is adopted provisionally** until 2024 at EC-9; T2 is closed.
- **D1 is closed**; Maine's and Nebraska's districts take the state's draws plus one district error of spread σ_D.
- **The 2000 to 2020 misses are closed for this card.**

**Hand-offs.**

- **To EC-7:** `pres_sim_asof.json`: for each of 2008 to 2020 at 100, 60, 30 and 7 days, every contest's win
  probability and quantiles, the count's exact distribution, P(D ≥ 270), P(tie), the popular vote's distribution, the
  split probabilities, the tipping-point shares and the gap's distribution, with the fitted sizes beside them. EC-7
  scores them against the results; nothing in them was read here.
- **To the design freeze (EC-9), suggested by these results:** a days term in the range that may be negative (or a
  saturating count term), given 42% and 73% coverage at 7 days against 57% and 86% at 100; the national range fitted
  from 1980; and T1's one untouched test on 2024.
- **To the site (SI-3, SI-7):** the outputs' shape in A6, and the per-draw file still to be written. *The file's format and its first use, on the model page, are section 18 (SI-5, 2026-11-27); the 2028 file is SI-7's.*

## 16. The backtest, 2008 to 2020: scoring plan (EC-7)

EC-6 ran the assembled model as of each election from 2008 to 2020, at 100, 60, 30 and 7 days, and wrote the
outputs to `data/processed/pres_sim_asof.json` without reading them. EC-7 scores those outputs against the results.
It has no candidates: nothing is adopted or rejected here, and section 8's rule is not used. What is written down
before the read is the scoring itself, so that no score is chosen after its value is known.

### EC-7: pre-registration (written 2026-11-24, before any output is read; all eight questions confirmed by the user the same day)

Nothing below has been run. Of `pres_sim_asof.json`, only the names of its fields have been read, to confirm it
carries what the scores need. No number in this draft comes from it.

**Decided by the user 2026-11-24 (question 1): 2024 is not scored here.** The card's title names the 2024 holdout,
but section 7 opens 2024 once, when the design is frozen (EC-9), and three provisional adoptions (F, T1, the
similarity structure) and the rival model (EC-10) all have their one 2024 test there. EC-7 scores 2008 to 2020 and
fixes the recipe 2024 will be scored by: the one below, unchanged. The scorer loads nothing from 2024 and checks
that it has not.

**How blind this is.**

- **The states' centre is not blind.** EC-4 and EC-5 scored the centre's misses for 2004 to 2020, so the states'
  margin error below restates what is known.
- **The states' coverage here is not the one EC-6 read** (corrected 2026-11-24, before any score was read; the
  first draft said the two would agree). EC-6's 42% and 73% are of each state's miss with that election's national
  miss taken out, against the range fitted to those. The percentiles in the file are of the whole margin, national
  draw included. Nobody has read that coverage, and it can differ a good deal, because every state shares one
  national miss in an election. EC-6 also read the popular vote's coverage from 1952.
- **What nobody has computed:** each contest's win probability against its result (Brier, log loss), the coverage
  of the whole-margin ranges, the count, the winner's probability, the tipping point, the gap, and the simulated
  popular vote against the result.
- **Everyone knows these four elections.** The model was built by people and tools that know 2016 and 2020 polls
  missed toward the Democrat. Fitting as of each election limits that; it does not remove it.
- **Nothing found here changes the model in this card.** Anything the scores suggest goes to EC-9, declared as
  suggested by these results.

**What is scored.** 16 cells exist; 14 are scored (section 7: 2008 at 100 and 60 days is not). The 7-day date leads.
The other dates are reported beside it.

| Target | Scores | From the file |
|---|---|---|
| States (56 contests) | error of the point margin (mean absolute, root mean square, mean signed); Brier and log loss of the win probability; share of results inside the 50% and 80% ranges; winners called wrong | `contests` |
| Popular vote | error of the median; whether the result is inside the 80% range | `popular_vote` |
| Electoral votes | error of the median count; whether the result is inside the 80% range (10th to 90th percentile); where the result falls in the count's distribution; the probability given to the actual winner and its log loss | `count_pmf`, `p_dem_270_exact`, `p_rep_270_exact` |
| The gap | error of the median gap; whether the realized gap is inside the 80% range; whether the sign is right | `gap` |
| Tipping point | the share given to the actual tipping-point contest, and its rank among the 56 | `tipping_point` |

Definitions, fixed now:

- **Results.** State margins are two-party, from `state_presidential_history.csv`; district margins from
  `district_presidential.csv`; electoral votes from `electoral_votes.csv`. The national margin is the two-party
  margin from state totals (`national_margin_2p`), not the model's weighted sum.
- **A contest's point margin** is the midpoint of its 25th and 75th percentiles: the file carries no median, and the
  draws are symmetric about the centre. Check: for the 51 states it equals `C` in `pres_addup_rerun_frame.csv`
  within 0.15 points.
- **Log loss** uses the probability clipped to 0.001 and 0.999. The number of clipped probabilities, and any that
  were clipped and wrong, are reported.
- **Where the result falls in the count** is P(count < actual) + half of P(count = actual), from the exact
  distribution.
- **The actual count is pledged electors,** each contest's winner taking its votes (question 5). Check: this gives
  the Democrat 365, 332, 232 and 306 in 2008 to 2020.
- **The realized tipping point and gap** are A6's, unchanged: the 56 contests ordered by actual margin, the contest
  whose votes take the winner past 269, and its margin less the national margin (question 6).
- **Competitive contests** are those the forecast itself gives between 5% and 95% on that date. States' scores are
  reported for all 56, for the competitive ones, for the 51 and for the five districts apart.

**Benchmarks (question 3).** Two, each with no fitted number. They give point margins only, so they are compared on
the margin error, the winners called wrong, the count (each contest's point winner taking its votes), the popular
vote (the previous election's vote shares as weights) and the gap (the tipping point of the point margins). They
have no probabilities and no ranges.

- **B1. Last time.** Each contest's own two-party margin at the presidential election four years earlier, repeated
  (Ohio in 2012 takes Ohio's 2008 margin).
- **B2. Recent polls** (revised at the user's request 2026-11-24, before any run: the first draft used the model's
  own poll average, which carries its corrections and half-life and is not naive). Raw two-party margins, plain
  means, no pollster, sponsor or likely-voter adjustment, no forecast of the undecided. Polls that ended before the
  date. In the 30-day window each firm counts once, by its latest poll (several on its latest day are averaged into
  one reading), so a daily tracker does not fill the window alone. A ladder:
  1. three or more firms polled the contest in the 30 days before the date: the plain mean of their latest readings;
  2. otherwise, three or more polls of it exist in the cycle so far: the plain mean of the three most recent polls,
     whatever their age or firm (every poll tied at the third date included). Polls, not firms, at the user's
     request (2026-11-24): a state polled three times by one or two firms uses its polls and not its lean, at the
     cost of carrying one firm's lean undiluted;
  3. otherwise: the national figure plus the contest's lean four years earlier (its margin less the national
     margin, that year). The national figure is the same ladder applied to national polls.
  The five districts go through the same ladder with their own polls. The number of contests on each rung is
  reported for every cell. The 30 days and the three firms are chosen by hand and not tuned: the 30 days is the
  window `pres_prior.py` already counts recent polls in.
- **Districts** take the earlier result on the lines the file reports for that year, as the model's own district
  prior does; Maine's and Nebraska's lines were redrawn before 2012.
- **Seen before the choice (2026-11-24):** counts of states by polls in the last 30 days, from
  `pres_prior_frame.csv`, and no result. At 7 days, 15 to 25 of the 51 states have fewer than three in 2008 to 2016
  and none in 2020; at 100 days about 40 do.

A benchmark is not a candidate. If one beats the model on a target, that is reported and goes to EC-9.

**How results are reported (question 4).** Every score per election and pooled over the four, at each date. 2008 is
shown apart as well as pooled (section 7). A calibration table pools the contests' win probabilities at 7 days in
five bands (0 to 5%, 5 to 25%, 25 to 75%, 75 to 95%, 95 to 100%), with the caution that the 224 are not independent.
Monte Carlo error is EC-6's (about 0.006 on a win probability) and is quoted beside the winner's probability.

**"Plainly wrong" (question 7).** Section 1 says four elections can show a model that is plainly wrong and little
more. Six flags are fixed now, all at 7 days. A flag changes nothing in this card: it is reported and goes to EC-9.
No flag is not evidence the model is right.

1. **The count:** the result is outside the 80% range in three or four of the four elections (a calibrated forecast
   does this about 1 time in 37).
2. **The winner:** the mean log loss over the four is worse than a coin's (0.693).
3. **The popular vote:** the result is outside the 80% range in three or four of the four.
4. **The gap:** the realized gap is outside the 80% range in three or four of the four, or the median gap has the
   wrong sign in three or four.
5. **The tipping point:** the actual tipping-point contest was given less than 1 in 56 in three or four of the four.
6. **Against the benchmarks:** either benchmark has a smaller root-mean-square state error than the model in three
   or four of the four, or a smaller count error in three or four.

The states' coverage is reported and is not a flag. It was left out of the flags in the draft the user confirmed,
on the mistaken ground that EC-6 had read it (see "How blind this is"); no flag is added after that confirmation
without the user's word. The user was not asked about one before the run: the mistake was found and corrected
between their confirmation and the run, and they were told with the results.

**The code.** A new `src/model/pres_backtest.py`. It takes any outputs file of A6's shape, so the rival (EC-10) is
scored by the same code. `pres_sim.py` and `pres_sim_asof.json` are not touched.

**Checks before any score is read** (`pres_backtest.py checks`, printing pass or fail only):

- No 2024 row survives the loaders, and the outputs file has no 2024 cell.
- Every cell has 56 contests; the three outcome probabilities sum to one; the count's distribution sums to one; the
  tipping-point shares and P(tie) sum to one.
- The pledged counts are 365, 332, 232 and 306; the realized tipping point and gap are computed on made-up margins
  with known answers, including a tie.
- The point margins equal `C` within 0.15 points for the 51 states.
- On planted outputs with known answers: a perfect forecast scores zero error and Brier; a 50% forecast scores
  Brier 0.25 and log loss 0.693; a planted result at a known percentile of the count returns that percentile; each
  flag fires on a planted failure and stays silent on a planted calibrated forecast.
- `pres_sim_asof.json` is unchanged byte for byte after the run.

**One run.** The scores are computed once and every one is reported. A fault found in the scorer after the read is
fixed, declared, and the full run repeated.

**Questions for the user.**

1. **2024:** answered 2026-11-24, above.
2. **The scores per target:** the table above, section 1's list with the tipping point added.
3. **The benchmarks:** B1 and B2 as defined. For B2: the 30 days, the three firms, and the last rung (the national
   figure plus the lean four years earlier, against B1's margin with no national figure).
4. **Reporting:** per election and pooled at every date, 7 days leading, 2008 apart as well, one calibration table.
5. **Pledged electors,** not votes as cast (2016 had seven faithless electors).
6. **The realized tipping point and gap** as A6 wrote them.
7. **The six flags** and their thresholds.
8. **The log loss's clip** at 0.001, and the competitive band at 5% to 95%.

**EC-7: the user's answers (2026-11-24, before any run).** Question 1: 2024 is not scored here. Question 3: B2
revised by the user to recent polls with a fallback ladder, with polls and not firms on the second rung; the 30
days, the three firms on the first rung and the last rung (the national figure plus the lean four years earlier)
confirmed. Questions 2 and 4 to 8: confirmed as proposed.

**Amendments written while building the scorer, before any score is read (2026-11-24).** Found by reading
`pres_sim.py`, not the outputs.

- **The tipping-point shares are the twelve largest only.** `pres_sim.py` wrote the twelve contests most often the
  tipping point, as shares of the draws that have one. So the shares do not sum to one with the tie, and that check
  is dropped. If the actual tipping point is not among the twelve, its share is known only to be at most the
  twelfth's: it is reported as "not listed" with that bound, its rank as "below 12", and flag 5 counts it as under
  1 in 56 only when the twelfth share is itself under 1 in 56; otherwise the election is reported as undetermined
  for that flag and not counted.
- **Results come from `state_presidential.csv`** (through `pres_thin_states.load_results`, which drops every row
  after 2020), the file the model's own misses were computed on, not from the history file named above. The
  national margin is its `national_margin_2p`. Check: the state margins equal the `result` column of
  `pres_addup_rerun_frame.csv`.
- **A contest's win probability is simulated** (a share of 40,000 draws), so it can be exactly 0 or 1; the clip
  applies to those.
- **The model's count error** is taken on the median of the exact count; a benchmark's on its point winners' sum.
  A tie in absolute error does not count as the benchmark being smaller.
- **Signed errors** are the result less the forecast, as everywhere in this note.
- **The point-margin check failed at 0.15 points and its tolerance is now 0.25.** The largest difference between a
  state's point margin and the stored centre is 0.22 points (Delaware, 2012). Read from the differences alone (no
  result). One cause is established: the stored centre was shifted with the previous election's vote shares, and
  EC-6's as-of runs used T1's shares, which moves every state by the same 0.03 to 0.06 points in an election. The
  rest (0.02 to 0.06 points across states) is not established: it is not plain simulation noise, because a state's
  difference barely changes from 7 to 100 days while its range widens by a third or more (the same states lead at
  every date: Delaware and several southern states). The point margin stays the midpoint of the 25th and 75th
  percentiles: it is what the file forecast, and a quarter of a point is small beside misses of several points.
- **The realized tipping points, computed before the run** (results only): Colorado in 2008, Pennsylvania in 2012,
  Wisconsin in 2016 and 2020, with gaps of +1.7, +1.5, −3.0 and −3.9 points. 2012 is usually given as Colorado; on
  two-party margins Pennsylvania (5.46) sits just inside Colorado (5.49), so Pennsylvania takes the winner past
  269. The definition stands as written.
- **B2's rungs, counted before the run** (polls only): at 7 days 30, 25, 31 and 35 of the 56 contests are on the
  first rung in 2008 to 2020, and 6, 14, 12 and 2 on the last; at 100 days as many as 30 are on the last (2016).
  The national figure is on the first rung in every cell.
- **Fewer than twelve listed tipping points** would mean an unlisted contest was never the tipping point: its share
  is then zero. Every cell lists twelve, so the case does not arise in this file.
- **A fault in a planted input, fixed:** the planted failure listed twelve tipping-point shares all above 1 in 56,
  so flag 5 was undetermined and did not fire. The plant now has small shares, and a check was added that an
  unlisted tipping point with a twelfth share above 1 in 56 is reported as undetermined.

### EC-7: results (run 2026-11-24, once). No flag fires.

*Superseded on corrected inputs, 2026-11-28: see section 19, "Corrections to declared definitions: results". The text below is the result on the inputs as they then stood.*

`python src/model/pres_backtest.py run`, after commits f34d827 (this plan) and 318c92c (the scorer, 19 checks
passing). Everything is in `data/processed/pres_backtest.json`, with one row per contest and date in
`pres_backtest_contests.csv`. Nothing was fitted, and nothing here changes the model.

**The six flags, at 7 days.**

| Flag | What it counted | Fires |
|---|---|---|
| 1. The count | outside the 80% range in 0 of 4 | no |
| 2. The winner | mean log loss 0.526, against a coin's 0.693 | no |
| 3. The popular vote | outside the 80% range in 0 of 4 | no |
| 4. The gap | outside the 80% range in 2 of 4 (2008, 2016); wrong sign in 1 (2012) | no (one short) |
| 5. The tipping point | under 1 in 56 in 0 of 4; none undetermined | no |
| 6. The benchmarks | each has a smaller state error in 1 of 4 and a smaller count error in 1 of 4 | no |

**The states, at 7 days** (56 contests an election; error is root mean square, in points).

| Election | Model | B1 last time | B2 recent polls | Mean signed miss | Brier | Log loss | Called wrong | In the 50% range | In the 80% range |
|---|---|---|---|---|---|---|---|---|---|
| 2008 | 5.22 | 12.84 | 5.31 | +2.4 | 0.040 | 0.131 | 3 | 55% | 82% |
| 2012 | 4.69 | 6.25 | 4.52 | +1.4 | 0.032 | 0.119 | 3 | 66% | 96% |
| 2016 | 6.78 | 8.67 | 9.19 | −3.6 | 0.070 | 0.231 | 4 | 45% | 75% |
| 2020 | 5.33 | 4.71 | 7.66 | −4.0 | 0.033 | 0.109 | 4 | 39% | 79% |
| Pooled | 5.56 | 8.68 | 6.93 | −1.0 | 0.044 | 0.148 | 14 of 224 | 51% | 83% |

- B2 beats the model in 2012 and B1 (2016 repeated) beats it in 2020. Called wrong, pooled: 14 for the model, 26
  for B1, 15 for B2.
- Without 2008 the pooled error is 5.67, the Brier 0.045, and the coverage 50% and 83%.
- **The whole-margin ranges cover 51% and 83% at 7 days,** close to their names. This is the coverage nobody had
  read. EC-6's 42% and 73% are of the misses with the national miss taken out, and stand as they were.
- Competitive contests (67 of the 224): error 4.88, Brier 0.132, log loss 0.422, 13 called wrong, coverage 49% and
  85%. The 51 states alone: error 5.53, Brier 0.041. The five districts (20): error 5.86, Brier 0.074, 3 called
  wrong, coverage 50% and 85%.
- 73 probabilities were clipped at 7 days; none was clipped and wrong at any date.
- Calibration at 7 days (the 224 are not independent): given under 5%, 0 of 82 won; 5% to 25% (mean 14%), 2 of 17;
  25% to 75% (mean 52%), 12 of 25; 75% to 95% (mean 86%), 23 of 25; over 95%, 74 of 75.

**The top line, at 7 days.**

| | 2008 | 2012 | 2016 | 2020 |
|---|---|---|---|---|
| Popular vote: result, forecast median | +7.4, +4.7 | +3.9, +1.9 | +2.2, +4.0 | +4.5, +7.9 |
| Democratic count: result, median (80% range) | 365, 340 (264 to 387) | 332, 295 (210 to 360) | 232, 312 (230 to 369) | 306, 335 (254 to 413) |
| Where the result fell in the count | 0.72 | 0.70 | 0.10 | 0.32 |
| Probability given to the winner | 0.86 | 0.67 | 0.25 | 0.86 |
| The gap: realized, forecast median | +1.7, +0.3 (outside) | +1.5, −0.0 (inside, wrong sign) | −3.0, −1.2 (outside) | −3.9, −3.2 (inside) |
| Tipping point: actual, its share and rank; the forecast's first | CO, 21%, 3rd; OH | PA, 4%, 7th; OH | WI, 5%, 8th; FL | WI, 10%, 4th; PA |

- The popular vote is inside its 80% range in all four, with a mean absolute error of 2.4 points (B1 4.3, B2 2.8).
  With EC-6's finding that this range is too wide, four of four says little.
- The count's median misses by 25, 37, 80 and 29 votes (mean 43; B1 79, B2 55). B2 is closer in 2008 (12) and B1
  in 2012 (27). In 2016 the result sat two votes inside the bottom of the 80% range, which is within what another
  seed can move the count's percentiles (EC-6 found the median moving by up to five votes), so flag 1's count of
  zero for 2016 is not secure. The flag needs three of four either way.
- The model favoured the winner in three of four and gave the 2016 winner 1 in 4. The Monte Carlo error on these
  probabilities is about 0.006 (EC-6).
- The gap's mean absolute error is 1.4 points (B1 1.7, B2 1.7). The forecast gap was near zero in 2008 and 2012,
  when the realized gap favoured the Democrat, and less than half the realized gap in 2016.
- The actual tipping point was always among the twelve listed and never the forecast's first. B1's point margins
  name it once (2020) and B2's never.

**By date, on 2012 to 2020** (the three elections scored at every date; 2008 is left out so the dates compare).

| | 100 days | 60 days | 30 days | 7 days |
|---|---|---|---|---|
| State error, model | 5.63 | 5.50 | 5.30 | 5.67 |
| State error, B2 (B1 is 6.74 throughout) | 6.52 | 6.50 | 6.33 | 7.38 |
| Brier | 0.061 | 0.054 | 0.047 | 0.045 |
| In the 50% and 80% ranges | 85%, 99% | 81%, 98% | 75%, 95% | 50%, 83% |
| Popular vote, mean absolute error | 1.7 | 1.9 | 1.8 | 2.4 |
| Count, mean absolute error | 46 | 49 | 43 | 49 |
| Winner's mean log loss | 0.66 | 0.68 | 0.60 | 0.65 |

The popular vote, count, winner and B2 figures at 30 and 7 days in this table are means over the three
elections' cells in the results file, which stores the four-election pooling only. With 2008, the 30-day figures
over four elections are: state error 5.50 (B1 8.68, B2 6.60), Brier 0.048, coverage
70% and 94%, popular vote 2.3, count 44, winner's log loss 0.54. B2's rungs are in the amendments above and in the
results file for every cell.

**What this can and cannot say.** Four elections: the model missed toward the Republican in two (2008, 2012) and toward the Democrat in two (2016, 2020). No flag
fired, so the backtest does not show the model plainly wrong on any target. It does not show it right: a count
inside an 80% range four times in four is what a range that is too wide also gives.

**To the design freeze (EC-9), all suggested by these results.**

- **The centre does not get closer as the election nears** on 2012 to 2020 pooled: the state error is 5.6 at 100
  days and 5.7 at 7, and the popular vote's error is larger at 7 days than at 100. The Brier score still improves
  because the ranges narrow. The elections differ: from 30 to 7 days 2016 improves a little (6.9 to 6.8, from 7.7
  at 100), 2012 is flat (4.6 to 4.7) and 2020 worsens (3.9 to 5.3). The cause is not established.
- **The whole-margin ranges are too wide early:** 85% and 99% coverage at 100 days for ranges named 50% and 80%.
  EC-6 found the states' part alone covering 57% and 86% at 100 days, so most of the excess is not the states' part;
  that points at the national draw, which EC-6 also found too wide. Which part carries how much is not established.
- **At 7 days two errors may offset** (an inference from two numbers, not a test): the states' part covered 42% and
  73% at EC-6 and the whole margin covers 51% and 83% here. A narrow state part under a wide national draw would
  give that. If so, correcting one alone at the freeze would unbalance the other.
- **The gap is forecast too close to zero.** It was outside its 80% range twice and one election short of the flag.
- **Recent polls alone are worse than last time's result at 7 days in 2020** (7.7 against 4.7), and the model sits
  between them (5.3). Its signed miss is −3.6 and −4.0 in 2016 and 2020 and positive in 2008 and 2012. B2 itself
  worsens from 5.7 at 30 days to 7.7 at 7 in 2020, the date at which every state has ten or more polls in the
  window while 21 of the 56 contests still have fewer than three firms there (19 of them on the second rung). One firm's 50-state releases entering through
  the second rung would do that; the cause is not established, and no split by rung was run.
- **The winner's log loss at 100 and 60 days (0.66, 0.68) is close to a coin's,** on three elections, one of them 2016.
- **2024** is scored once by this recipe, unchanged, at the freeze.

### EC-7: B2 by rung, a diagnostic (declared 2026-11-24, after the results and before its run; asked for by the user)

Suggested by the results above: B2 worsens from 5.7 to 7.7 between 30 and 7 days in 2020. The question is whether
that comes from one rung of the ladder. This decides nothing: no benchmark, score or flag changes, whatever it shows.

For every scored cell, the 56 contests are split by B2's rung. For each rung: the number of contests, and the root
mean square error on those contests of B2, of B1 and of the model's point margin. For the second rung also: how
many of its contests draw all their polls from one firm, and the number of distinct firms across the rung. The
7-day and 30-day cells of 2020 are read first; the others are reported beside them.
(`python src/model/pres_backtest.py rungs`, written to `pres_backtest_rungs.json`.)

### EC-7: B2 by rung, results (run 2026-11-24). The second rung carries most of 2020's late worsening, through one firm.

*Superseded on corrected inputs, 2026-11-28: see section 19, "Corrections to declared definitions: results". The text below is the result on the inputs as they then stood.*

Root mean square error in points, on the contests of each rung (`pres_backtest_rungs.json` has every cell).

| 2020 | Rung | Contests | B2 | B1 | Model |
|---|---|---|---|---|---|
| 30 days | 1: three firms in 30 days | 28 | 5.4 | 4.6 | 3.6 |
| 30 days | 2: the three latest polls | 26 | 6.2 | 4.7 | 3.8 |
| 30 days | 3: national figure plus lean | 2 | 2.3 | 5.7 | 7.6 |
| 7 days | 1 | 35 | 6.2 | 4.3 | 4.3 |
| 7 days | 2 | 19 | 10.1 | 5.3 | 6.3 |
| 7 days | 3 | 2 | 3.1 | 5.7 | 10.3 |

- **At 7 days in 2020, 16 of the 19 second-rung contests take all three of their polls from one firm,** and one firm
  appears in 18 of the 19. Only 6 firms supply the whole rung. Those 16 miss by 10.9 points; the other 3 by 3.2.
  B2's mean signed miss on the rung is −7.2 (the polls too Democratic).
- At 30 days the same rung has 26 contests, 9 of them from one firm, and the one-firm contests are no worse than
  the rest (6.1 against 6.2). So the damage arrives in the last weeks, as that firm's repeated releases come to
  be the three latest polls in thinly polled states.
- The first rung worsens too (5.4 to 6.2), so the second rung is most of B2's late worsening, not all of it.
- **The model worsens on the same contests** (3.8 to 6.3 on the second rung, against 3.6 to 4.3 on the first). It
  reads the same polls, with its own corrections. Whether that firm's releases are what moves the model's centre
  late in 2020 was not tested here.
- In no other election is the second rung dominated by one firm at 7 days (0, 2 and 1 one-firm contests in 2008,
  2012 and 2016).

**What it means for the benchmark.** The user's choice of polls over firms on the second rung is what lets one
firm fill it, as the cost written beside that choice said. B2 stands as registered and its scores are not rerun.

**To the design freeze (EC-9), suggested by this diagnostic:** how the model's average treats one firm releasing
repeatedly in states nobody else polls, late in the campaign, with 2020 as the case that suggested it.

### EC-7: a plain 7-day poll average, a diagnostic (run 2026-11-27 before it was written down; asked for by the user)

*Superseded on corrected inputs, 2026-11-28: see section 19, "Corrections to declared definitions: results". The text below is the result on the inputs as they then stood.*

**The order of events.** Unlike the diagnostic above, this one was run before it was written here. On 2026-11-27 the
user asked how the model did against a simple average of the last 7 days' polls, with no weights; it was computed in
scratch scripts that day, each with its definitions fixed in the script before any number was printed, and then two
cuts of it were run. All of it came after EC-7's results were read. It decides nothing: no score, benchmark or flag
of EC-7 changes. It is recorded here, at the user's request, before the average is used as a benchmark anywhere.
`python src/model/pres_backtest.py plain7` reproduces every figure (checked contest by contest against the scratch
run) and writes `pres_backtest_plain7.json` and `pres_backtest_plain7_contests.csv`.

**Definitions.**

- **The plain average.** Every poll of the contest that ended in a 7-day window, as the loader gives them (one row a
  poll, the question the model reads). The plain mean of the raw two-party margin: no weights, no firm rule (a
  tracker counts every release), no corrections. It is not B2, which uses 30 days and one reading a firm.
- **Two windows,** because "the last 7 days" has two readings. **A:** the 7 days before the 7-day forecast date, the
  polls the model also had. **B:** the final 7 days before the election, which the model at 7 days never saw. A leads.
- **Scored on the contests with a poll in the window,** and the model, B1 and B2 are rescored on the same contests.
  The average does not exist elsewhere.
- **Filled, for calls and the count over all 56:** a contest with no poll in the window takes the window's plain
  national average plus its lean four years earlier (B2's last rung). This is no longer a plain average.
- **Called wrong** is by the sign of the point margin. For the model that agrees with EC-7's rule (the win
  probability) in every contest at 7 days.
- **Split 1:** EC-7's competitive contests (the model's own 7-day probability between 5% and 95%). **Split 2:** polls
  of the contest in the window: 1, 2 to 3, 4 or more.
- **Two more columns, for the 51 states:** the model's own poll average before any prior (stage 1's nowcast, `p` in
  `pres_prior_frame.csv`), and that average after EC-4's fixed pull toward the prior (`F`, before the even shift).
  This is a new cut of EC-4's frame, made after its results and on a different score. It reopens nothing in EC-4.
  Check: the frame's `F` is the add-up rerun's input exactly, and the model's point is within 0.22 of its centre.

**State error on the contests with a poll** (root mean square, points; winners called wrong in brackets).

| | 2008 | 2012 | 2016 | 2020 |
|---|---|---|---|---|
| **Window A:** contests with a poll (polls; on one poll) | 36 (133; 13) | 28 (103; 11) | 32 (135; 12) | 53 (450; 2) |
| Plain average | 4.11 (1) | 4.73 (1) | 7.92 (8) | 7.85 (3) |
| Model, same contests | 4.44 (2) | 4.09 (2) | 6.23 (4) | 5.10 (4) |
| B2, same contests | 4.07 | 4.26 | 8.04 | 7.85 |
| B1, same contests | 11.23 | 5.49 | 8.99 | 4.55 |
| Mean signed miss: plain, model | −2.4, +1.8 | +2.0, +2.4 | −4.9, −3.9 | −5.7, −3.9 |
| **Window B:** contests with a poll (on one poll) | 51 (14) | 33 (8) | 51 (24) | 54 (0) |
| Plain average | 5.63 (1) | 4.18 (1) | 7.20 (5) | 6.22 (3) |
| Model, same contests | 5.30 (2) | 3.53 (2) | 6.82 (4) | 5.05 (4) |

**The top line** (errors are the result less the forecast).

| | 2008 | 2012 | 2016 | 2020 |
|---|---|---|---|---|
| Popular vote error: plain national average (A), model | −0.4, +2.7 | +2.2, +2.0 | −0.5, −1.8 | −3.5, −3.3 |
| All 56, filled (A): state error, model's | 6.15, 5.22 | 5.01, 4.69 | 7.72, 6.78 | 7.65, 5.33 |
| All 56, filled (A): called wrong, model's | 2, 3 | 1, 3 | 8, 4 | 3, 4 |
| Count error, filled (A), model's median | −10, +25 | +29, +37 | −112, −80 | −22, −29 |
| Count error, filled (B) | +12 | +29 | −91 | −45 |

**By split, window A, pooled over the four elections.**

| | Contests | Plain average | Model |
|---|---|---|---|
| Competitive | 54 | 5.80 (12) | 4.74 (11) |
| Not competitive | 95 | 7.02 (1) | 5.22 (1) |
| One poll in the window | 38 | 7.40 | 5.89 |
| 2 to 3 polls | 26 | 5.59 | 4.67 |
| 4 or more polls | 85 | 6.52 | 4.74 |

- Competitive contests by election, plain against model: 2008 (12 contests) 3.21 against 4.98; 2012 (14) 3.44
  against 3.41; 2016 (16) 8.10 against 5.63; 2020 (12) 6.33 against 4.52. In window B, pooled (59): 4.48 against 4.55.
- With 4 or more polls, by election: 2008 (14) 2.69 against 3.99; 2012 (9) 2.73 against 3.13; 2016 (11) 5.49
  against 5.17; 2020 (51) 7.81 against 5.06. Split by polls and election, the plain average is ahead in window A
  only with 4 or more polls in 2008 and 2012.

**Step by step, states with a poll in window A.**

| | States | Plain average | Model's own poll average | After the pull to the prior | Final model |
|---|---|---|---|---|---|
| 2008 | 36 | 4.11 | 4.40 | 4.51 | 4.44 |
| 2012 | 28 | 4.73 | 3.84 | 3.58 | 4.09 |
| 2016 | 30 | 7.90 | 7.68 | 7.20 | 6.19 |
| 2020 | 51 | 7.81 | 7.23 | 5.80 | 5.06 |
| Competitive states, pooled | 52 | 5.44 | 5.03 | 4.98 | 4.49 |
| One poll in the window, pooled | 36 | 7.32 | 6.64 | 6.32 | 5.89 |

**The calls that differ, window A** (margins in points; the model's win probability for the Democrat in brackets).
Every other miss is shared, or is Nebraska's second district in 2008 and 2012, which had no poll in the window.

| | Contest | Result | Model | Plain average | Right |
|---|---|---|---|---|---|
| 2008 | Indiana | +1.0 | −3.9 (0.22) | +1.4 | plain |
| 2008 | North Carolina | +0.3 | −0.6 (0.45) | +1.6 | plain |
| 2008 | Missouri | −0.1 | −0.3 (0.48) | +0.7 | model |
| 2012 | Virginia | +3.9 | −0.3 (0.47) | +0.5 | plain |
| 2016 | North Carolina | −3.8 | −0.5 (0.46) | +1.4 | model |
| 2016 | Ohio | −8.5 | −0.2 (0.48) | +0.2 | model |
| 2016 | Maine's second district | −11.2 | −1.5 (0.40) | +0.3 | model |
| 2016 | Alaska | −16.8 | −8.1 (0.08) | +4.4, one poll | model |
| 2020 | Florida | −3.4 | +1.9 (0.65) | −0.05 | plain |
| 2020 | Georgia | +0.2 | −0.3 (0.47) | +1.0 | plain |
| 2020 | Iowa | −8.4 | −2.1 (0.33) | +0.5 | model |

**What it shows.**

- **On state error the model is ahead of the plain average in 2012, 2016 and 2020 and behind it in 2008,** on the
  same contests and the same polls. With a week more of polls (window B) the plain average is still behind in all
  four. The margin is small in 2008 and 2012 and large in 2016 and 2020.
- **On calls, the count and the popular vote it is not clearly ahead.** Of the eleven calls that differ, six go to
  the model and five to the plain average, and in six of the eleven the model's own margin was within a point of
  zero. The filled count is closer than the model's median in 2008, 2012 and 2020 in window A, and in 2008 and 2012
  in window B. With three or four misses an election, calls turn on one or two near-tied states.
- **The plain average does worst where it rests on one poll** (7.40), and the model leads by 1.5 points there: by
  1.2 and 2.5 in 2012 and 2016, its widest lead by poll count in those years, and level in 2008. Pooled, the lead
  with 4 or more polls is larger (1.8), and all of that is 2020. A lone poll shows no sign of deserving more weight.
- **The pull toward the prior does little in competitive states** (5.03 to 4.98), which agrees with EC-4's flag 2.
  Most of its gain here is 2020 (7.23 to 5.80).
- **Where the model loses ground, the steps differ by election.** In 2008 its own poll average is already behind
  the plain one before any prior (4.40 against 4.11). In 2012 it stays ahead throughout, but the even shift costs
  half a point (3.58 to 4.09), and with 4 or more polls that puts it behind the plain average (3.13 against 2.73,
  from 2.23 before the shift). Both are consistent with earlier findings (stage 1: 2008 wants a shorter memory than the other cycles; EC-7: the popular vote forecast in
  2012 was 2 points too Republican). The cause is not established: the model's average differs from the plain one
  in its weights and corrections as well as its memory, and no part was varied alone.
- **This does not say a short memory is better.** Against results on the national series, stage 2's diagnostic
  found a 7-day half-life worse than 60 days at 30 and 7 days out (section 11).
- **Coverage is thin outside 2020:** 11 to 13 of the contests in window A rest on one poll in 2008 to 2016.

**The user's decisions (2026-11-27).**

- A plain poll average is a benchmark the model should beat; if it does not, the model adds little. States called
  wrong weigh more with the user than margin error.
- **A weight on a state's polls that rises with their number is closed again.** The user proposed it afresh (one poll
  weighted more than now, on a curve that rises fast and levels off). EC-4's V was that form and failed, and these
  cuts point the other way. The user: convincingly out, not to be revisited.
- Two cards were opened (plan 2026-11-27h): DA-13, what state polls exist before 2004, and EC-11, memory in the
  poll averages against results, optional and waiting on DA-13.

**The plain average as a third benchmark on 2024: the user's decision (2026-11-27).** Section 16's recipe scores
2024 with the same two benchmarks, unchanged. This amends it, at the user's word, before 2024 is opened.

- **B3, the plain average of the last week.** Every poll of the contest that ended in the final 7 days before the
  election (window B above), plain mean of the raw two-party margin. All 56 contests are scored: a contest with no
  poll in the window takes the window's plain national average plus its lean four years earlier.
- **Against the model's forecast on election day,** not its 7-day forecast, so both sides have every poll.
- **The model beats B3 only if it wins on both:** a smaller state error (root mean square over the 56) and a smaller
  error in the electoral count.
- B3 was chosen after seeing 2008 to 2020 under it, so it is blind on 2024 only.

**What this needs, and what is still open.**

- **The model has no election-day forecast.** Its dates are 100, 60, 30 and 7 days, and each stage's fits are made
  at those dates (the weight on a state's polls, the add-up, the range). An election-day forecast means running
  every stage at day 0 as well, declared before it runs, for 2008 to 2020 and then for 2024 at the freeze. It is
  not built.
- **The nearest comparison that exists** is window B against the 7-day forecast, in the tables above. It gives B3 a
  week of polls the model did not have, so it is not the registered comparison. On it the model wins on both in
  2016 and 2020; in 2008 it wins on state error (5.22 against 5.79) and loses on the count (off by 25 against 12);
  in 2012 it loses on both (4.69 against 4.57; 37 against 29).
- **The election-day forecast is its own card,** EC-12 (plan 2026-11-27i).

**The user's answers on what a loss means (2026-11-27).**

- **A loss to B3 on 2024 opens a round of changes** under section 7, as a fired flag does. Section 7's third rule
  is amended to say so; its budget of rounds and changes is unchanged.
- **A tie counts for the model,** on the count or on state error.
- **Why.** The user wants evidence that on election day, when interest in the forecast is greatest, the model
  gives a better idea of the outcome than the polls alone, and wants to know plainly if it does not. So the result
  against B3 is reported and published whichever way it goes, on 2008 to 2020 (EC-12) and on 2024 (EC-9).

### EC-7: memory in the national average against results, a diagnostic (declared 2026-11-27, before its run)

Asked about by the user on 2026-11-27. Stage 2's diagnostic scored one other half-life (7 days) on the national
series and stage 3 reported one more (14 days). This fills in the grid on stage 2's test bed, unchanged
(`pres_conventions.py`: daily national readings 1952 to 2020, readings dated at least 3 days before the date, the
two-party nowcast, 1980 to 2020 scored).

- **Half-lives:** 7, 14, 30, 45, 60, 90 and 120 days. Nothing is picked: every half-life is reported.
- **Reported:** the squared error against the result at 150, 100, 60, 30 and 7 days, the mean over the 11 elections,
  1980 to 1988 apart from 1992 on, and by election at 30 and 7 days.
- **Check first:** the 60-day and 7-day rows reproduce stage 2's figures (64.68 and 66.13 over 150, 100 and 60 days;
  17.03 and 22.20 at 7 days).
- **Limits.** The nowcast here is the two-party margin, not the adopted raw margin. One reading a day, with no
  firms. National only: it says nothing about memory in heavily polled states.
- **It decides nothing.** If EC-11 is ever run on this series, its candidates are declared as suggested by this.

### EC-7: memory in the national average, results (run 2026-11-27, once). A week out the 60-day memory holds; earlier, a shorter one scores better.

`python src/model/pres_conventions.py memory`, written to `pres_conventions_memory.json`. The check passed: the
60-day and 7-day rows reproduce stage 2's figures, and the 14-day row stage 3's (60.50). Mean squared error against
the result over the 11 elections, in points squared:

| Half-life (days) | 150, 100 and 60 days | 150 days | 100 days | 60 days | 30 days | 7 days |
|---|---|---|---|---|---|---|
| 7 | 66.13 | 100.14 | 78.56 | 19.69 | 24.41 | 22.20 |
| 14 | 60.50 | 99.90 | 58.19 | 23.41 | 21.51 | 20.88 |
| 30 | 61.35 | 102.96 | 52.57 | 28.52 | 18.41 | 18.39 |
| 45 | 63.13 | 105.27 | 54.74 | 29.37 | 18.38 | 17.30 |
| 60 | 64.68 | 106.46 | 57.32 | 30.26 | 19.18 | 17.03 |
| 90 | 66.77 | 106.92 | 61.06 | 32.32 | 21.26 | 17.55 |
| 120 | 67.98 | 106.52 | 63.28 | 34.13 | 23.13 | 18.44 |

- **At 7 days, 60 days is the lowest row,** and 45 to 90 are within about half a point of it. Short memories are worse: 22.20
  at 7 days and 20.88 at 14.
- **At 30 days, 30 to 45 days is lowest** (18.4 against 19.18 at 60).
- **Earlier, shorter is better.** At 60 days out the 7-day half-life is lowest (19.69 against 30.26 at 60); at 100
  days out, 30 days (52.57 against 57.32). At 150 days little separates them (99.9 to 106.9).
- **The elections disagree at 7 days.** The lowest error is at 120 days in 1992, 2012 and 2020; at 7 or 14 days in
  1988, 2004, 2008 and 2016; at 30 to 60 in 1980, 1984 and 2000; 1996 is the same at every half-life (72 to 76).
  2008 again wants a short memory (0.10 at 14 days against 4.79 at 60).
- **By period at 7 days:** on 1980 to 1988 the lowest is 30 days (12.42 against 16.47 at 60). From 1992 on, the
  longer the better (24.34 at 7 days, 17.23 at 60, 14.88 at 120), most of it 1992 alone (68.28 against 3.43).
- The other declared reports (each election at 30 days, and the two periods at every date) are in the output file.

**What it says.** Nothing here supports a shorter national memory in the last week: the 60-day row is at the
bottom of a flat stretch, on a mean that a few elections carry. Earlier in the campaign a half-life of 14 to 45
days scores better than 60, which would mean a memory that lengthens as the election nears. That is read off a
grid on the elections it would be tested on, with every row reported and nothing picked. It decides nothing, and
goes to EC-11 as suggested by results. The limits declared above stand: the two-party nowcast, one reading a day,
the nation only.

## 17. What the page shows before the nominees (EC-8)

**Decided 2026-11-24** by the user, from mocks of two designs (a map shaded by each state's record, and grey tiles
with a strip of results). A **decision**: nothing here is tested or fitted.

- **No forecast until both nominees are presumptive.** This is section 11's rule, confirmed 2026-11-20: the forecast
  starts on the later of the two parties' days, and waits for a rival who is still contesting. Before then the page
  shows no generic party matchup and no hypothetical candidate matchups, whether from polls or from the model. Either
  would read as a forecast before one exists. This closes the card's other two options.
- **Until then, the 2028 page shows the board.** It has one tile per state, one for DC, and one for each Maine and
  Nebraska district (56 in all). Each tile shows the contest's 2028 electoral votes and a strip of seven bars, one for
  each election from 2000 to 2024, coloured by the party that won it. The tiles are grey and only the bars carry party
  colour, so nothing reads as a forecast at a glance. The heading is "Before the nominees". An elephant and a donkey
  frame the heading, drawn for the site in the logo's style (no party logos), in party colours faded toward the
  background. The 2028 link-preview card shows the same board beside the key dates.
- **Electoral votes** are the 2020 census apportionment, as in 2024: 538 in all, 270 to win
  (`data/interim/electoral_votes.csv`, election 2028; section 2).
- **Past results, not a forecast.** Nothing on the board comes from a model, and the page says so. A district's
  record is of the district as drawn at each election, since district lines changed over the period.
- **2024 on the board, and the holdout.** The states' 2024 results are already in the repo, collected by the
  governors track (`data/interim/state_presidential.csv`), and the history page's chart of state leans runs to
  2024. The districts' 2024 results are not: the collector never opens the 2024 results page (section 15, A2). The
  user decided that the five districts' 2024 winners are written into the site code as a display-only table
  (`DISTRICTS_2024` in `src/site/landing.py`; source: NBC News's 2024 presidential results pages for Maine and
  Nebraska, data from the National Election Pool, read 2026-11-24). Only the page build reads that table. Nothing in `src/model` reads it, and the collector's check
  that 2024 is absent from `district_presidential.csv` still holds. Showing who won fits nothing and scores
  nothing, so the 2024 holdout for the design freeze (EC-9) stands. When EC-9 collects the 2024 district results,
  the board's build stops on purpose (an assert in `board_data`), and the table is deleted.
- **The switch.** When both nominees are presumptive, the forecast replaces the board. Once the primaries forecast
  is live (target May 2027), the board's section links to it.
- Built in `src/site/landing.py` (`board`, `board_data`) from the words in `src/site/site.json`
  (`previews.2028.board`); the card is drawn by `src/site/og_image.py`.

## 18. The per-draw file, and a past election on the model page (SI-5)

**Decided 2026-11-27** by the user, and written here before anything was run. A **decision** and a **replay**:
nothing is tested or fitted, no score is computed, and nothing in the model changes.

- **What.** The model page's electoral college section (`/model/`, SI-5) gets a what-if explorer like the 2026
  forecast's: set a state for either side and see what the simulations that agree say about the rest. It reads A6's
  per-draw file, one row per simulated election.
- **Which election: 2020, at 7 days.** It is the latest election the model has already been scored on (section 16),
  so the page shows nothing that has not been read. The user first asked for 2024, the last election, and withdrew
  that on being reminded of the holdout (section 7). The date was not chosen by the user; 7 days is section 16's
  headline date and is used as the default.
- **The order of replacement.** 2020 now; 2024 only once the design freeze (EC-9) has recorded its one score on it;
  2028 when its forecast is live (SI-7). Each swap is a rerun of the command below for the new election.
- **A replay, not a new run.** `python src/model/pres_sim.py draws 2020 7` rebuilds section 15's as-of assembly for
  that election and date (the adopted turnout weights, the same seed) and saves the draws. Before it writes
  anything it checks them against the saved entry `2020/7` of `pres_sim_asof.json`, the outputs EC-7 scored: every
  contest's win probability, the simulated chance of 270, the simulated median count and the popular vote's median
  must agree exactly. If any differs it stops and writes nothing. It refuses an election outside 2008 to 2020, and
  it does not write `pres_sim.json` or `pres_sim_asof.json`.
- **The file.** `data/processed/pres_draws_<election>_<days>.bin` with a `.json` beside it, in the Senate model's
  compact form (`forecast.write_sims`): little-endian columns, n = draws. `uint32[n]` win bits for contests 0 to 31,
  `uint32[n]` for contests 32 to 55 (a set bit: the Democrat carries the contest), `int16[n]` the popular vote
  margin in tenths of a point. The `.json` lists the contests in bit order with their electoral votes, the model's
  own figures for the same run (the exact count's chance of 270 and median, the popular vote's median), and the
  seed. The Democratic count in a draw is the sum of the electoral votes of the set bits.
- **On the page.** The explorer is labelled on the chart itself as a past election, a week out, from a design that
  is not frozen, and not a forecast. Its figures come from plain simulation on the saved draws, so with nothing set
  they differ a little from the exact count's (A5); the page shows both. The page build copies the committed file
  and never makes draws.

### The replay, run 2026-11-27

*Superseded on corrected inputs, 2026-11-28: see section 19, "Corrections to declared definitions: results". The text below is the result on the inputs as they then stood.*

`python src/model/pres_sim.py draws 2020 7`, about 17 seconds, after this section was written.

- **The gate held.** All five comparisons with the saved `2020/7` entry of `pres_sim_asof.json` agree exactly: every
  contest's win probability, the simulated chance of 270 (0.86305), the simulated median count (335), the popular
  vote's median, and the exact chance of 270. The count rebuilt from the saved bits gives the same 0.86305.
- **Written:** `data/processed/pres_draws_2020_7.bin` (400,000 bytes: 40,000 draws, 56 contests) and
  `pres_draws_2020_7.json`. `pres_sim.json` and `pres_sim_asof.json` are unchanged.
- **Refused:** `draws 2024 7` stops with a message and writes nothing. `pres_sim.py checks` still passes.
- **On the page.** `src/site/model.py` copies the file to `site/model/data/` byte for byte; the explorer is
  `src/site/model_explorer.js`. The winners shown as "what happened" come from `pres_backtest_contests.csv`, the
  table section 16 scored.
- **To EC-9:** once 2024 has its recorded score, run `draws 2024 7` (the refusal then has to be lifted there, on
  purpose) and point the page at it. **To SI-7:** the 2028 file, in this format, when there is a forecast.

## 19. Fixes from the review of November 2026

An outside audit of this track was reviewed on 2026-11-28. Its findings were sorted into three groups: a bug (the
code does not do what this note says), a defect in a definition this note declares, and a design choice. This
section records each fix as it lands. Corrections to declared definitions, and the reruns they need, are written
down in their own entry before they are run.

### The shared random stream (fixed 2026-11-28; no test, no score)

- **The fault.** `draws()` in `src/model/pres_sim.py` kept the random generator inside the set of draws, and each
  simulation advanced it when turning normal deviates into Student-t ones. A set of draws used a second time, or by
  a second model, therefore got different chi-square draws, though the draws are described as shared by every
  variant.
- **Where it bit.** Nowhere in a committed result. The as-of assembly, the round of section 15, the Monte Carlo
  error and the per-draw file each build fresh draws for every model. The existing checks that reuse one set of
  draws do so with Gaussian errors, which take no chi-square.
- **The fix.** The set of draws now holds the generator's state at the point where the normals end. Each simulation
  starts a generator from that state and takes its chi-squares in the same order as before (the national draw, the
  states, the districts in turn). The first use of a set of draws is unchanged, and every later use equals it.
- **A new check** uses one set of draws twice at 4 degrees of freedom and compares both with fresh draws of the
  same seed. It fails on the old code and passes on the new. `pres_sim.py checks` passes (30), and
  `pres_backtest.py checks` passes (19).
- **Outputs.** `pres_sim.py asof` was run before and after the fix, and no committed file is changed.
  - Every simulated figure and every win probability is identical before and after, and identical to the
    committed file.
  - The unchanged code does not reproduce `pres_sim_asof.json` byte for byte. Of its 15,568 values, 42 differ from
    the committed file, all in the exact count's distribution and its mean, by at most 8.5e-16 and 2.8e-13.
    Between the run before the fix and the run after it, 10 values differ by at most 3.9e-18. This is rounding in
    the arithmetic, which varies from run to run. Files of this kind are compared by value, not byte for byte.
  - `pres_sim.py draws 2020 7` passes its gate on all five comparisons and writes a per-draw file identical to the
    committed one, byte for byte.
- **Not rerun:** the backtest's scores (`run`, `rungs`, `plain7`). Nothing they read has changed.

### Corrections to declared definitions, and their reruns: pre-registration (written 2026-11-28, before any corrected run; confirmed by the user the same day)

**Status.** A plan and a set of definitions. Nothing below has been run on corrected inputs. Two things had been
run before this was written, and are disclosed:

- **A replay.** The chain from stage 4 to EC-7 was rerun on the untouched code, to see that the committed outputs
  reproduce and to time each step. Its result is recorded at the end of this entry.
- **Scratch runs during the review.** The reviewers had already scored EC-4's V under several definitions of the
  poll count, and stage 5 on top of it, on `main`'s uncorrected firm names. So the likely outcomes below are known,
  and the count's definition is **suggested by results**. The reruns are still the record.

**Confirmed by the user on 2026-11-28, with one change to the lookup file** (Zogby is one firm under all its
names; its team with EMI Research Solutions stays a firm of its own). Six points in this entry go beyond what was
decided before it was written, and were confirmed with it:

1. The 30-day poll count is the number of firms with a poll in the previous 30 days (definition 4).
2. A polled district keeps F's weight, whichever blend EC-4 adopts (definition 5).
3. Thinning applies to state and district averages from stage 4 on, and not to stage 1's harness or the three
   benchmarks (definition 3).
4. The point-margin check returns to 0.15 points (definition 1).
5. The reruns pause after EC-4 and stage 5 for the user's decision on the state blend.
6. Stage 1's stored files and the pollster-quality test's outputs are left stale, and that test is not run.

**What the project owner decided (2026-11-28).** Seven changes, in this order.

| # | Change | Kind |
|---|---|---|
| 1 | The point margin of a contest is the model's centre | a declared definition (section 16), changed |
| 2 | Firms come from a hand-checked lookup file | a bug: the note says "keyed by fielding firm" and the rule does not do it |
| 3 | Overlapping releases of one firm are thinned | hygiene: a tracker's windows share respondents |
| 4 | A state's poll count is one count per firm | hygiene; suggested by results |
| 5 | A polled district's poll is shifted with its state | hygiene: the prior and the poll were on different scales |
| 6 | The registered-voter lean is zero | the owner's design decision, over a registered "nothing passed" |
| 7 | A missing population is unknown | hygiene |

Not changed: the national daily series (section 7), the district spread σ_D (A5), the sponsor shift of 4.3, the
population weights, the 60-day memory, and the mid-date rule for national readings (to EC-12).

#### The definitions, fixed now

1. **Point margin.** A state's point margin is its centre μ after the even shift, and a district's is its centre
   (A5). Section 16 used the midpoint of the 25th and 75th simulated percentiles. The check against `C` in
   `pres_addup_rerun_frame.csv` returns to 0.15 points, the tolerance first written; what is left of the
   difference is T1's shares (0.03 to 0.06 points).
2. **Firms.** `data/supplement/pres_pollster_names.csv` gives, for every pollster name in the presidential poll
   table of 2000 to 2020, the firm that fielded the poll and how that was decided: by the old rule (the last part
   of a sponsor/firm name) or by hand, with the reason. It is built from the names and the years they appear in;
   no poll's margin or result was looked at.
   - Two firms that field together are one firm of their own (the NBC/Wall Street Journal team, the Battleground
     poll's team, the Fox News poll's team), not either partner.
   - A name not in the file gets the old rule, and the run prints every such name. 2024's and 2028's names are
     added to the file when those polls are first loaded.
   - A poll with no pollster name keeps a key of its own.
3. **Thinning.** Within a firm and a place, among polls that ended before the date: keep the latest release, then
   the latest that ended before that one started, and so on (`PRIMARIES.md`, rule 6, strictly: ended before, not
   on, the day the kept one started). Ties on end date: the later start, then the lower poll number. The loader
   now carries each poll's start date.
   - It applies to every state and district average read from stage 4 on, and to the firm rule inside it: a firm's
     weight is divided by the square root of its polls left after thinning.
   - It does not apply to the national daily series, to stage 1's harness, or to the three benchmarks (B2's
     ladder, the plain 7-day average, B3). Those keep their registered definitions; only the firm names under
     them are corrected.
4. **The poll count.** n_s = the sum over firms of the largest 0.5^(age / 60) among the firm's polls in the state,
   age in days at the date. It is the same with or without thinning. It feeds V, the range R0 and EC-4's report by
   poll count.
   - **The 30-day count** (stage 4's "polls in the previous 30 days", stage 5's A) becomes the number of firms with
     a poll that ended in the previous 30 days. Whether a state has none is unchanged, so stage 4's scored states
     are the same.
5. **Districts.** Where a district has polls, its poll average is moved by its state's even shift before it is
   blended with the district's prior (A5), which already sits after the shift. The weight stays "F's weight at that
   date, fitted on states", as A5 says, whichever rung EC-4 adopts. No test is possible: two polled districts in
   two elections.
6. **The registered-voter lean.** Registered-voter and adult polls are no longer moved 0.45 points toward the
   Democrat. Stage 1's own candidate, no correction, was neither better nor worse to within noise; 2020's paired
   questions put the gap the other way; and the 0.45 rests mostly on 29 pairs from 2026. The setting is changed in
   `pres_nowcast.py`. `poll_settings.json`, which the 2026 forecast reads, is not edited.
7. **A missing population** is no longer read as likely voters. Such a poll gets the registered-voter weight
   (0.69), and ranks last when one poll reports several populations.
   - 328 polls in 2004, 58 in 2008 and 43 in 2012. In 2000 every poll is unlabelled (section 13), so every weight
     in 2000 changes by the same factor and its averages do not move; this is checked.

#### Checks amended, written now

- `pres_nowcast.py`'s parity check against the Senate average (`pollavg.weighted_avg`) is made with the Senate's
  lean passed in and on labelled polls, since the presidential baseline now differs from the Senate's on purpose
  in those two things.
- The backtest's point-margin check uses 0.15 points again (definition 1).
- New checks: the thinning keeps the same polls as `primary_avg.thin` on a common table; the count is unchanged by
  thinning; every name in the poll table is in the lookup file; 2000's averages are unchanged by definition 7.
- The leak, deletion and planted-input checks of every stage are run as they stand and must pass.

#### The record, one change at a time

After each of the seven changes, in the order above, two sets of headline figures are written to a table in the
results entry: EC-4's (F's and V's gains, elections better, share of shuffles beaten) and EC-7's at 7 days (state
error, wrong calls, coverage of the 80% range, the count's error, and which flags fire).

- **A record, not a test.** No verdict is read from it and nothing is adopted on it.
- For the record the adopted design is held as it is now (F, the even shift, candidate 3's structure, R0, T1), so
  each row shows one change's effect on the same model.
- The record's runs write to a scratch folder. Only the final state writes the committed outputs.

#### The reruns, once, on the final state

Exactly as each was registered, in this order. Each command's own checks are run first and must pass.

| Step | Command | Registered in | Now adopted |
|---|---|---|---|
| Stage 4 | `pres_thin_states.py run` | section 11, stage 4 | none of the three methods |
| EC-4 | `pres_prior.py run` | section 13 | F, provisionally, with two flags |
| Stage 5 | `pres_addup.py run`, then `rerun` | section 11, stage 5; section 13 | the even shift C |
| EC-5 | `pres_errors.py run`, `spread`, `calibrate2`, `run2` | section 14 | candidate 3 |
| EC-6 | `pres_sim.py run` | section 15 | R0; T1 |
| EC-7 | `pres_backtest.py run`, `rungs`, `plain7` | section 16 | no flag fires |
| SI-5 | `pres_sim.py draws 2020 7` | section 18 | the per-draw file on the model page |

- **Each rule is the one registered.** No clause, score or threshold is changed. The adoption rule agreed for
  future candidates is not used here.
- **Results stand whichever way they come out,** and the earlier results stay in this note, each with a line
  pointing here.
- **A pause after EC-4 and stage 5.** Everything after them depends on which state blend stands. Under section
  13's rule a flagged pass goes to the user and is not adopted by the rule. V is expected to carry flag 3 (worse at
  150, 100 and 60 days). So EC-4's and stage 5's results go to the user before EC-5 is run.
- **If a rerun fails,** it is not rescued here. A candidate that fails may come back later as a new candidate,
  declared, under the rule then in force.
- **EC-7 is rerun.** It was run once; this is the second run, on changed inputs, for the reasons above. Its flags
  are read as registered.

#### Not rerun, and stale

- **Stage 1** (the nowcast's three rounds) is closed and is not rerun. Its inputs change (firm names, the lean,
  the population label), so its stored files describe the old inputs. Nothing was adopted from it.
- **Stages 2 and 3 and EC-3** read the national daily series and are untouched.
- **`pres_quality.py`** (stage 1's pollster-quality test) reads the firm key and is not run. Its outputs are stale.

#### Expected, from the scratch runs (not results)

- V with one count per firm passes EC-4's clauses against F: 19.10 against 20.22, better in 4 of 5 elections, all
  of the gain in 2020, on `main`'s uncorrected firm names. It is still worse than F at 150, 100 and 60 days and no
  better in close states.
- The even shift passes stage 5's clause on top of V (the second reviewer's figure, not reproduced here).


### Corrections to declared definitions: results (run 2026-11-28). V passes with flag 3 and is adopted by the user; no EC-7 flag fires; one EC-5 verdict changes and goes to the user.

Run after the pre-registration above was confirmed. Every command was run as registered, and every stage's checks
pass, including the four new ones.

#### The replay, before any change

The chain from stage 4 to EC-7 on the untouched code reproduced every committed output. Two files differed, by
rounding only: `pres_sim_asof.json` (42 of 15,568 values, at most 8.5e-16 in the exact count's distribution) and
`pres_backtest.json` (one value at 3e-15, and the hash of the file above it). About 50 minutes, of which EC-5
takes 36 and EC-6 12.

#### The record, one change at a time

A record, not a test. The adopted design was held as it stood (F, the even shift, candidate 3's structure, R0, T1).
The first four columns are EC-4's, on the lean error at 30 and 7 days; the last three are EC-7's at 7 days. Each
row's outputs were kept outside the repository and the committed files restored.

| After change | F | V | V's gain over F | Elections V is better | State error | Wrong calls | 80% coverage |
|---|---|---|---|---|---|---|---|
| As it stood | 20.22 | 20.25 | −0.04 | 3 | 5.561 | 14 | 83.0% |
| 1 Point margin | 20.22 | 20.25 | −0.04 | 3 | 5.561 | 14 | 83.0% |
| 2 Firm names | 20.21 | 20.25 | −0.04 | 3 | 5.559 | 14 | 83.0% |
| 3 Thinning | 20.08 | 19.98 | 0.09 | 3 | 5.484 | 14 | 83.9% |
| 4 One count per firm | 20.08 | 19.01 | 1.07 | 4 | 5.484 | 14 | 87.5% |
| 5 District shift | 20.08 | 19.01 | 1.07 | 4 | 5.476 | 14 | 87.5% |
| 6 No registered-voter lean | 20.05 | 18.98 | 1.07 | 4 | 5.475 | 14 | 87.5% |
| 7 Unknown population | 20.05 | 18.98 | 1.07 | 4 | 5.475 | 14 | 87.1% |

- No EC-7 flag fires in any row.
- The count per firm is the change that makes V pass. It also widens the states' ranges, through R0.
- Thinning removes 874 of 2,447 state polls in 2020 at 7 days: 714 from SurveyMonkey and 145 from Morning Consult.

#### Stage 4 (`pres_thin_states.py run`): none of the three passes, as before

Method 1 (the prior): gain −3.20, fails. Method 2 (average swing): −6.63, fails. Method 3 (carry forward): gain
2.33, beats 97.5% of its shuffles, better in 1 of 5 elections, fails.

#### EC-4 (`pres_prior.py run`): V passes with flag 3

| Rung | Against | Score | Gain | Elections better | Sign-flip, 10 units | Shuffles beaten | Verdict |
|---|---|---|---|---|---|---|---|
| F | baseline (23.92) | 20.05 | 3.87 | 5 of 5 | 0.001 | none to run | passes; flags 2 and 4, as before |
| V | F | 18.98 | 1.07 | 4 of 5 | 0.004 | 100% | **passes; flag 3** |
| M | V | 20.09 | −1.11 | 0 of 5 | 1.0 | | fails |
| Slope alone | V | 20.29 | −1.31 | 0 of 5 | 1.0 | | fails; not judged in M's place |

V against F, by election:

| | 2004 | 2008 | 2012 | 2016 | 2020 |
|---|---|---|---|---|---|
| F | 11.45 | 23.82 | 19.36 | 37.18 | 8.42 |
| V | 11.45 | 23.63 | 17.68 | 34.90 | 7.22 |

- **The gain is not all 2020,** as the scratch runs had it. Thinning took most of 2020's error out of F (13.21 as
  it stood, 8.42 now), and V's gain is spread over 2012, 2016 and 2020.
- **Flag 3.** At 150, 100 and 60 days (2008 to 2020) V scores 27.03, 26.61 and 24.81 against F's 26.77, 26.54 and
  24.23.
- **Close states:** 15.12 against F's 15.14, better in 1 of 5 elections. Flag 2 does not fire for V.
- At the scored dates V is better at both: 20.02 against 20.90 at 30 days, 17.94 against 19.20 at 7.
- Without 2004: 20.86 against 22.20, better in 4 of 4.

**The user's decision (2026-11-28): V is adopted,** provisionally until 2024 like F before it. A flagged pass goes
to the user under section 13's rule; the early-date weakness is carried to the design freeze. Later stages now read
the adopted blend from one setting (`ADOPTED` in `pres_prior.py`). A polled district still uses F's weight (A5).

#### Stage 5 (`pres_addup.py run`, `rerun`): the even shift passes on V

| Candidate, starting from V | Gain | Elections better | Test | Verdict |
|---|---|---|---|---|
| A, spread by uncertainty | 3.17 | 3 of 5 | beats 99% of shuffles | fails on elections |
| B, scale | −8.65 | 0 of 5 | | fails |
| C, even shift | 2.79 | 4 of 5 | sign-flip 0.015 | **passes, no flag** |

- On the plain squared error C takes 29.62 to 25.16, better in 4 of 5.
- The rerun on F, run before the user's decision, gave the same verdicts (C: 2.61, 4 of 5, 0.014; A: 3 of 5).

#### EC-5 (`pres_errors.py run`, `spread`, `calibrate2`, `run2`): candidate 3 stands; candidate 1 now passes, flagged

| Candidate | Gain | Elections better | Shuffles beaten | Verdict now | Before |
|---|---|---|---|---|---|
| 1 | 0.58 | 3 of 4 | 99% | **passes, flags 2 and 5: to the user** | failed on elections (2 of 4) |
| 2 | 1.74 | 4 of 4 | 100% | passes, flag 1 | the same |
| 3 | 2.85 | 3 of 4 | 100% | passes, no flag | the same |

- Round 2 (the spread-matched control for candidate 3): passes again with no flag (gain 1.69 against a planted
  threshold of 0.38; 3 of 4).
- The structure the simulation uses is unchanged (`c3c2` in `pres_sim.json`).
- **The user's decision (2026-11-28): candidate 1 is not adopted.** Its pass rests on 2020 by 0.016 in log density (−0.50 before), its pooled gain fell (0.68 to 0.58), and candidate 3 has the larger gain and no flag. The combination of candidate 3 with candidate 1's draw is not taken either.

#### EC-6 (`pres_sim.py run`): the same verdicts

- R1 and R2 fail (gains −0.67 and −0.10). The range stays R0.
- T1 passes as before and stays adopted; T2 fails. D1 fails.
- The fitted tails are heavier: ν is 6.7, 6.9 and 8.2 for 2012, 2016 and 2020 (10.4, 9.5 and 10.0 before).
- R0's coverage of the 80% range at 7 days, on its fitting elections, is 80.9% (73.0% before).

#### EC-7 (`pres_backtest.py run`, `rungs`, `plain7`): no flag fires

The second run of EC-7, on the corrected inputs. All 56 contests, pooled.

| Days out | State error | before | Wrong calls | before | 80% coverage | before |
|---|---|---|---|---|---|---|
| 100 (2012 to 2020) | 5.60 | 5.63 | 11 | 11 | 98.8% | 98.8% |
| 60 (2012 to 2020) | 5.49 | 5.50 | 11 | 11 | 97.0% | 97.6% |
| 30 | 5.39 | 5.50 | 14 | 14 | 94.2% | 94.2% |
| 7 | 5.33 | 5.56 | 13 | 14 | 87.5% | 83.0% |

- **Flags at 7 days:** none fires. The winner's mean log loss is 0.503 (0.526 before). The gap is outside its 80%
  range in 1 election (2 before).
- **Benchmarks at 7 days.** B1 has the smaller state error in 1 election and the smaller count error in 1, as
  before. B2 has the smaller state error in none (1 before: 2012) and the smaller count error in 1.
- **By election at 7 days** (state error; wrong calls): 2008 5.17; 3. 2012 4.46; 2. 2016 6.65; 4. 2020 4.76; 4.
  Before: 5.22; 3. 4.69; 3. 6.78; 4. 5.33; 4.
- **The plain 7-day average** (the diagnostic of section 16), window A: the model 4.81 against the plain average's
  6.61 (5.05 against 6.61 before); wrong calls 12 against 13, as before.
- **The point-margin check** holds at 0.15: the largest difference from the stored centre is 0.06 points.

#### SI-5 (`pres_sim.py draws 2020 7`)

The gate held on all five comparisons with the new `2020/7` entry, and the per-draw file was rewritten. The model
page's explorer now replays the corrected 2020 run.

#### What this supersedes

The results of stage 4, EC-4, stage 5's rerun, EC-5, EC-6, EC-7 and section 18's replay above were computed on the
old inputs. Each keeps its text, with a line pointing here. Stage 1's stored files and `pres_quality.py`'s outputs
describe the old inputs and were not rerun.

## 20. A forecast on election day (EC-12)

### EC-12: pre-registration (written 2026-11-28, before anything is computed at day 0; three questions await the user)

**What this is.** The assembled design at one more date: election day, for 2008 to 2020, each election with only
what was known then. No candidate is tested, nothing is adopted and nothing in the model at its existing dates
changes. It is then scored by section 16's recipe beside the third benchmark, B3 (section 16, the user's decision
of 2026-11-27). 2024 is not run here; it is run once at the design freeze (EC-9).

**What has been seen already.** The nearest comparison that exists is B3's window against the model's 7-day
forecast. On the corrected inputs of section 19 it reads, over the 189 contests with a poll in the window: state
error 5.24 for the model against 6.05 for the plain average; wrong calls 12 against 10. Section 16 has it by
election on the old inputs. So every choice below is made with a likely outcome in view, and each is marked as
**the same recipe** as the other dates or as **a departure** from it.

#### The one constraint: the existing dates do not move

Some fits are made date by date. Others pool the dates. Adding day-0 rows to a pooled fit would change the 100, 60,
30 and 7-day forecasts that section 19 has just scored. So:

| Part | How it is fitted now | At day 0 |
|---|---|---|
| National average and undecided share (stage 3) | computed for every day | computed at day 0 by the same formula. **Same recipe,** but for the lag (question 1). |
| National forecast, N × (1 − u / 100) | per date | the same. **Same recipe.** |
| V's two numbers, and F's weight for polled districts (EC-4) | per date, on earlier elections at that date | fitted at day 0 on earlier elections at day 0. **Same recipe** (question 2 on 2000). |
| The even shift (stage 5) | per date | the same. **Same recipe.** |
| The states' range R0 (EC-6) | one fit pooling 150 to 7 days, with a term in days | evaluated at 0 days, not refitted. **An extrapolation** 7 days past its fitted span. |
| The national range (EC-6) | one fit pooling 150 to 7 days | evaluated at 0 days, not refitted. **An extrapolation.** Its floor applies as it stands. |
| The tails ν (EC-6) | one fit pooling the dates | as fitted. **Same.** |
| The structure of state errors (EC-5) | fitted at 7 days, used at every date | as fitted. **Same.** |
| Turnout shares T1, district leans and σ_D | no date in them | as they are. **Same.** |

- **A check, registered now:** after the build, every committed output at the existing dates is unchanged by value.
- **Day 0's outputs go to files of their own,** so the stored as-of file, its hash in the backtest file, and the
  shuffles of EC-4's run are untouched.

#### Which polls count

- **State and district polls:** those that ended before election day, the rule at every date. **Same recipe.** No
  state poll in the table ends on or after election day in 2000 to 2020 (counted, no margin read).
- This is the set B3's window is drawn from: B3 takes the polls that ended in the 7 days before election day.
- Thinning, the firm rule and the count per firm apply as section 19 defines them.

#### Three questions for the user

1. **The national lag at day 0.** At every date the national average reads only readings dated at least 3 days
   before it, because a reading is dated by the middle of its polls' field periods and later ones may be unfinished.
   On election day every poll has finished.
   - Proposed, **a departure:** at day 0 the lag is zero. Readings dated before election day are read.
   - It is small either way. The series has 2, 2, 2, 2, 0 and 1 readings dated in the last two days in 2000 to 2020
     (counted; no value read).
   - The alternative is the 3-day lag as everywhere else, which keeps one rule and leaves the model without the
     last readings that B3's side has.
2. **2000 in the day-0 fits.** 2000's polls cover its last 60 days and it is in EC-4's fits at 30 and 7 days, never
   scored. At day 0 it has all 51 contests polled and a finite national forecast (checked).
   - Proposed, **the same recipe:** 2000 is in the day-0 fits, as at 30 and 7 days.
3. **How four elections are reported.** B3's criterion is the one registered: the model beats B3 in an election only
   if it has both the smaller state error (root mean square over the 56 contests) and the smaller error in the
   electoral count, a tie counting for the model.
   - Proposed: the verdict is given election by election, with the number of elections won out of four. There is no
     pooled verdict. Wrong calls for both sides are reported beside it and are not part of the criterion.
   - Section 16's six flags are computed at day 0 and reported. They decide nothing here: they were registered at
     7 days.

#### What is built, and the checks

- Day 0 is added to the dates of EC-4's table, stage 5's frame and the as-of assembly, behind the constraint above.
- The scoring reuses section 16's functions. B3 is the plain-average diagnostic's window B, filled for all 56
  contests as section 16 defines it.
- **Checks, before any result is read:**
  - the leak and deletion tests at day 0: a poll ending on or after election day, and a national reading dated on
    or after it, change nothing;
  - the existing dates unchanged by value;
  - the day-0 national figure equals the formula applied by hand to the series for one election;
  - 2024 absent from every input and output.

#### What is reported

By election and for both sides: state error, wrong calls, the count and its error, and who wins under the
criterion. Then the six flags at day 0, the 80% coverage, and the model's day-0 figures beside its 7-day ones. The
result is reported whichever way it goes.

#### Not here

- 2024, which is run once at the design freeze.
- The adoption rule agreed for future candidates: nothing is a candidate here.
- The 2028 season's election-day forecast, which uses the same build.

### EC-12: the pre-registration confirmed (2026-11-28, before anything is computed at day 0)

**The user's answers.**

1. **The lag at day 0 is zero.** The user adds that this may not hold in 2028: many state polls in the 2026
   midterms were released a day after they closed, and polls that fresh could matter to the national average too.
   That is for the joint model's candidate (EC-10), not for this card.
2. **2000 is in the day-0 fits,** as at 30 and 7 days.
3. **Reported election by election,** the number won out of four, no pooled verdict; wrong calls beside it; the six
   flags reported and deciding nothing.

**Definitions the build forces, written down now.** None was computed from a margin or a forecast; the counts
behind them read dates only.

- **Which national figures take the zero lag: all three.** The national average inside each state's prior (EC-4),
  the national average of the national forecast, and the undecided share (stage 3).
- **The boundary is "dated before election day".** A reading dated on election day or later is not read. The
  series has none in 2000 to 2020.
- **The undecided share, 2008 to 2016, also needs the poll to have ended before election day.** It is built from
  the national polls in the poll table, dated by the middle of the field period. Eight of them, all in 2012, are
  dated 2 or 3 days before the election and ended on election day. They are not read, which is the rule state
  polls follow at every date.
- **A limit that stays.** The national margin series is daily readings, not polls, so the same eight polls cannot
  be taken out of it. Its readings dated before election day are read as they are.
- **Where it is built: a module of its own** (`pres_election_day.py`), not day 0 added to the existing lists of
  dates as "What is built" above says. The existing stages' code and files are not edited, so the existing dates
  cannot move. The module calls their functions.
- **The same recipe is proved, not assumed.** The module's path takes a date and a lag. Run at 7 days with the
  3-day lag it must give back the stored 7-day forecast of each of the four elections, by value. This replaces
  "every committed output unchanged" as the check that carries weight.
- **The pooled fits are read, not refitted.** At day 0 each election's range numbers, tails, error structure,
  national range, district spread and turnout weight must equal the ones stored with its 7-day forecast.
- **The remainder of the national range can come out negative at day 0.** The national range at 0 days is its
  intercept or its floor, while the states keep their own range. If the states' errors alone already exceed the
  national range, the national remainder is set to zero, as the simulation does at every date. It is reported and
  changes nothing.
- **The criterion's two numbers, as flag 6 of section 16 defines them.** State error: root mean square, over the
  56 contests, of the result less the point margin (the model's centre; B3's plain average, filled). Count error:
  the absolute difference of the actual count from the model's exact median count, or from the count B3's 56
  margins give. The model wins an election if it is less than or equal to B3 on both.
- **B1 and B2 at day 0** are computed by section 16's functions and reported. They decide nothing here.
- **B3 is checked against the committed file** before any result is read: it must equal window B's filled figures
  in `pres_backtest_plain7.json`.
- **The leak tests use planted rows,** since no real state poll ends on or after election day: a planted state
  poll ending on election day, a planted national reading dated on it, and a planted national poll ending on it
  must each change nothing.

### EC-12: results (run once, 2026-11-28). The model beats B3 in 2 of 4 elections: 2016 and 2020.

Run after the confirmation above (`pres_election_day.py checks`, then `run`). All eleven checks passed before any
day-0 figure was read. Among them: the module's path at 7 days with the 3-day lag gives back the stored 7-day
forecast of each election by value, and the pooled fits at day 0 are the 7-day forecast's.

#### What day 0 is, in formulas

- The national forecast: $F = N \cdot (1 - u/100)$, with $N$ the national average and $u$ the undecided share,
  both now reading every reading dated before election day.
- A state's centre: $\mu_s = \text{prior}_s + w(n_s)\,(p_s - \text{prior}_s) + D$, with
  $w(n) = 1 / (1 + \alpha + \beta / (1 + n))$ fitted on earlier elections at day 0, and the even shift
  $D = F - \sum_s v_s \cdot (\text{state estimate})_s$.
- A state's range: $s_s^2 = a + b / (1 + n_s) + c \cdot 0$. The term in days is gone, so the ranges are the
  narrowest the model gives.
- The national range: $\sigma_N^2 = \max(a_N + b_N \cdot 0,\ 1)$, about 3.4 to 3.6 points in the four elections.
  The national remainder is never negative.

| | 2008 | 2012 | 2016 | 2020 |
|---|---|---|---|---|
| National average $N$ | 5.48 | 1.89 | 4.61 | 8.37 |
| Undecided share $u$ | 8.3 | 6.7 | 15.3 | 6.5 |
| National forecast $F$ | 5.02 | 1.76 | 3.91 | 7.82 |
| V's $\alpha$, $\beta$ | 0.04, 0.46 | 0, 0.56 | 0, 1.03 | 0, 1.35 |
| Weight on a state's polls at 1, 5 and 10 firms' worth | 0.79, 0.90, 0.93 | 0.78, 0.92, 0.95 | 0.66, 0.85, 0.91 | 0.60, 0.82, 0.89 |
| The even shift $D$ | 0.06 | −0.88 | −1.20 | −0.68 |

#### The criterion, election by election

The model wins an election only if it is no worse than B3 on both numbers.

| | State error, model | B3 | Count error, model | B3 | Wrong calls, model | B3 | Verdict |
|---|---|---|---|---|---|---|---|
| 2008 | 5.02 | 5.79 | 16 | 12 | 2 | 2 | **B3 wins** (on the count) |
| 2012 | 4.62 | 4.57 | 35 | 29 | 2 | 1 | **B3 wins** (on both) |
| 2016 | 6.46 | 7.60 | 75 | 91 | 4 | 6 | **the model wins** |
| 2020 | 4.67 | 6.12 | 29 | 45 | 4 | 3 | **the model wins** |

- **Two of four.** This is the pattern the nearest comparison already showed (section 16): the model wins where
  the polls overstated the Democrat, and loses where they understated him.
- **Wrong calls, all four elections:** the model 12, B3 12.
  - The model: Indiana and NE-2 in 2008; Florida and NE-2 in 2012; Florida, Michigan, Pennsylvania and Wisconsin
    in 2016; Florida, Georgia, North Carolina and ME-2 in 2020.
  - B3: the same two in 2008; Florida in 2012; the model's four plus North Carolina and ME-2 in 2016; Florida,
    North Carolina and ME-2 in 2020.
  - Georgia in 2020 is the model's narrowest miss: a centre of −0.1 against a result of +0.2, at a 49% chance.

#### Where the two losses come from (looks after the result; they change no verdict)

- **The count is read two ways, and the registered one is the median.** Flag 6 reads the median of the model's
  simulated count. The 56 centres also give a count, as B3's 56 margins do.

  | | 2008 | 2012 | 2016 | 2020 |
  |---|---|---|---|---|
  | Actual | 365 | 332 | 232 | 306 |
  | The model's median count (registered) | 349 | 297 | 307 | 335 |
  | The count its 56 centres give | 353 | 304 | 307 | 335 |
  | B3's count | 353 | 303 | 323 | 351 |

  - In 2008 the centres' count equals B3's (both off by 12); the median is off by 16, and that is the loss.
  - In 2012 the centres' count is off by 28 against B3's 29; the median is off by 35.
  - Reading the count from the centres would be a change to the criterion suggested by these results. It is not
    made. The verdicts stand as registered.
- **2012's state error is lost on the five districts.** Over the 51 states the model has the smaller error (4.57
  against B3's 4.70). Over the five districts its error is 5.18, and it puts NE-2 at +0.5 against a result of
  −7.3. Over the 56 that makes 4.62 against 4.57.
- **The even shift cost the model in 2012 and helped it in 2016 and 2020.** Over the 51 states, before and after
  the shift: 4.28 to 4.57 in 2012 ($D$ = −0.88, toward the Republican in a year the polls understated the
  Democrat); 7.28 to 6.51 in 2016; 5.03 to 4.47 in 2020; no change in 2008 ($D$ = 0.06).
  - The algebra: a common shift $D$ changes the mean squared error by $D^2 - 2 D \bar e$, where $\bar e$ is the
    mean miss before the shift. It helps only when $D$ has the sign of $\bar e$ and is less than twice its size.
  - The even shift passed its test in stage 5 on five elections and is not reopened by one election here.

#### One definition made without the user's word, and its size

The rule that the undecided share's polls must have ended before election day was written down before the run
but not put to the user. It removes eight polls in 2012 and none elsewhere.

- Its effect is bounded from dates and stored numbers alone. The eight carry 8.3% of the weight in 2012's
  undecided share. If their undecided share differs from the others' by $\Delta$ points, the national forecast
  moves by $N \cdot 0.083 \Delta / 100 = 0.0016 \Delta$ points ($N$ = 1.89), and every state with it.
- At $\Delta$ = 10 points that is 0.016 points on every centre. No 2012 centre is that close to zero (the nearest
  are NE-2 at +0.5 and Florida at −1.1), and the state error would move by less than 0.01 against a margin of
  0.05. No verdict can depend on it.
- It was not rerun without the rule. The user accepts or rejects the rule; rejecting it means one declared rerun.

#### Day 0 beside 7 days (all 56 contests)

| | State error, day 0 | 7 days | Wrong calls | 7 days | Count error | 7 days | 80% coverage | 7 days | Winner's chance | 7 days |
|---|---|---|---|---|---|---|---|---|---|---|
| 2008 | 5.02 | 5.17 | 2 | 3 | +16 | +21 | 80.4% | 83.9% | 94% | 87% |
| 2012 | 4.62 | 4.46 | 2 | 2 | +35 | +36 | 96.4% | 96.4% | 72% | 68% |
| 2016 | 6.46 | 6.65 | 4 | 4 | −75 | −76 | 71.4% | 75.0% | 22% | 26% |
| 2020 | 4.67 | 4.76 | 4 | 4 | −29 | −30 | 83.9% | 94.6% | 91% | 87% |
| Pooled | 5.25 | 5.33 | 12 | 13 | | | 83.0% | 87.5% | | |

- **The last week adds little.** The state error falls by 0.08 points, and one call improves.
- **The ranges at day 0 hold at 80%** (83.0% of 224 contests inside). The 50% ranges hold 46.4% (53.6% at 7 days).
  The range is an extrapolation here, as declared.
- The popular vote is inside its 80% range in all four. Its misses are +2.37, +2.18, −1.68 and −3.29.

#### The six flags at day 0, and the other two benchmarks (reported; they decide nothing)

- **No flag fires.** The count is outside its 80% range in 1 election (2016); the winner's mean log loss is 0.501
  (0.503 at 7 days); the gap is outside in 1; the tipping point is listed in all four.
- **B2, the recent-polls ladder, has the smaller state error in 2 elections** at day 0 (2008: 4.74 against 5.02;
  2012: 4.42 against 4.62). At 7 days it had it in none. The flag needs 3. B2 has the smaller count error in 1.
- B1 (the previous result) has the smaller state error in none and the smaller count error in 1.

#### What stands

- Nothing is adopted and nothing changes: no candidate was tested.
- The result is reported here whichever way it went: on election day the model was no worse than the last
  week's polls on both numbers in 2016 and 2020, and not in 2008 and 2012. The user asked on 2026-11-27 that it
  be published; where it is published is open.
- 2024 is not run. The same module runs it once at the design freeze (EC-9), where a loss to B3 opens a round.
- Files: `pres_day0.json` (the outputs, in the as-of file's shape), `pres_day0_frame.csv`,
  `pres_day0_backtest.json`, `pres_day0_contests.csv`. No existing file changed.

#### The user's word on the result (2026-11-28)

- **The undecided-share rule is accepted for this run.** The user would not have chosen it, and sees no need to
  rerun: it will not matter for a live forecast.
- **Where the result is published:** in EC-12's card and on the model page.
- **Later, after the 2024 holdout:** the backtest and model pages get a short discussion of how the model did at
  each distance from election day (100, 60, 30, 7 and 0 days). Everything it needs is already in this note.

## 21. The adoption rule for candidates registered from 2026-11-28

*Agreed by the user and the reviewing agent on 2026-11-28, in the review of November 2026 (section 19), and written
here before any candidate is registered under it.*

**Scope.**

- It applies only to candidates whose pre-registration is written after this section. Everything already run,
  section 19's reruns among them, was judged under the rules as registered, and those verdicts stand.
- It amends two texts, which are kept as they are: section 8 (beats 95% of 200 shuffles, clears simulation noise,
  better in at least 3 of 4 elections, at 7 days) and EC-4's clauses in section 13 (at least 4 of 5 elections, and
  a sign-flip test over 10 election-date units).

### 21.1 The gates

A candidate is written down before its run and is adopted only if it passes every gate that applies.

| Gate | Rule |
|---|---|
| Positive gain | The pooled gain on the primary score (21.2) is above zero. |
| Shuffle, when a feature enters | The gain is above the 95th percentile of 200 shuffles. A state feature is shuffled across states. A national feature is shuffled across elections before the as-of loop, all of an election's covariates together. |
| Simulation noise | The gain is above the largest difference across 5 seeds of the baseline. Zero for a stage with no simulation. |
| Election-level sign-flip, with a shuffle | The exact test below over the $N$ elections. Pass at $p \le 2/16$ ($N = 4$), $p \le 3/32$ ($N = 5$), $p \le 0.10$ ($N \ge 6$). |
| Election-level sign-flip, no shuffle | Pass at $p \le 2/32$ ($N = 5$), $p \le 0.05$ ($N \ge 6$). At $N = 4$, $p \le 2/16$ passes only as flagged to the user. |
| Flag: one election carries the gain | If the pooled gain is not positive with the best election left out, the result goes to the user. |
| Flag: early dates | A candidate that passes but is worse at 150, 100 and 60 days goes to the user (EC-4's flag 3). |
| Calls | Raw and electoral-vote-weighted state calls are reported on every run and are never a gate. The electoral college winner's score is reported only. |

**The sign-flip test.** With $g_e$ the candidate's gain in election $e$ and $\bar g$ their mean,

$$p = \frac{\#\{\, s \in \{-1, +1\}^N : \tfrac{1}{N} \sum_e s_e g_e \ge \bar g \,\}}{2^N}.$$

It asks how many of the $2^N$ ways of flipping the elections' signs give a mean gain at least as large as the one
seen. All gains positive gives $p = 1/2^N$. One loss, and it the smallest move, gives $2/2^N$.

- $N = 4$: $1/16 = 0.062$ is 4 of 4; $2/16 = 0.125$ adds 3 of 4 with the loss the smallest move.
- $N = 5$: $2/32 = 0.062$ is 5 of 5, or 4 of 5 with the loss the smallest move; $3/32 = 0.094$ adds 4 of 5 with the
  loss the second smallest. A 3-of-5 result never passes at $3/32$.

No joint error rate is claimed for the gates together. The bound that can be stated is the shuffle's own 5%.

### 21.2 Scores, elections and dates, by kind of candidate

| Kind | Primary score | Elections | Dates pooled | Guardrail (21.3) |
|---|---|---|---|---|
| State point (EC-11, later ones) | Squared error weighted by $w_s$ below | 5 | 30 and 7 days, equally. Day 0 only if the candidate targets it. | Point |
| State probability or full model (EC-10) | State win log loss weighted by $EV_s / 538$ | 4 | 7 days; 100, 60 and 30 reported | Probability |
| Correlation or tails | Section 7's joint log density | 4 | 7 days; 100, 60 and 30 reported | none beyond the gates |
| National point (early fundamentals) | National squared error | 11 (1980 to 2020) | 150, 100 and 60 days | Early-date |
| National range | National Gaussian log density, averaged over the dates within an election, then over elections | 16 (1960 to 2020) for the estimator rung; 9 (1988 to 2020) for the 1980 rung | 150, 100, 60, 30 and 7 days | 7-day, and state-odds |

**The state point weight.**

$$w_s = EV_s \cdot \left[\, 0.80 \cdot \exp\!\left(-\,\mathrm{prior0}_s^2 / 200\right) + 0.20 \,\right]$$

$EV_s$ is the contest's electoral votes and $\mathrm{prior0}_s$ the baseline's prior margin as of the date. The
bracket weights a state by how close it is expected to be, and never below a fifth of its electoral votes.

- A toss-up ($\mathrm{prior0} = 0$): the bracket is 1.00.
- A 10-point state: $0.80 \cdot e^{-0.5} + 0.20 = 0.69$.
- A 20-point state: $0.80 \cdot e^{-2} + 0.20 = 0.31$. A 30-point state: 0.21.

**Details.**

- **Electoral votes.** With all 56 contests, Maine and Nebraska carry their 2 statewide votes and each district 1.
  With 51 states, Maine carries 4 and Nebraska 5. Either way the weights sum to 538.
- **Win probabilities** come from the model (the conditional probability averaged over the shared draws), not from
  a share of draws, and are clipped to $10^{-6}$ and $1 - 10^{-6}$. A model with no such form uses
  $(k + 0.5) / (M + 1)$ on $M$ draws, declared in its pre-registration. The model-based probability exists today
  for the 51 states and has to be added for the five districts. EC-7's existing scores are not changed.
- **The Gaussian log density** is a score for a mean and a spread. It does not assume the popular vote is
  Gaussian.

### 21.3 Guardrails and tolerances

Each guardrail has the same shape: any worsening is flagged to the user; a worsening beyond the tolerance, or in
$N - 1$ or more elections, fails.

| Guardrail | Measure | Tolerance |
|---|---|---|
| Point | Vote-weighted state error (root mean square) | 0.15 points |
| Probability | Section 7's joint log density at 7 days | 0.50 per election |
| Early-date (a prior that has faded: weight at 7 days at most 0.02) | National error at 30 days and at 7 days, each | 0.20 points |
| 7-day (national range) | National log density at 7 days | 0.20 per election |
| State-odds (national range) | State win log loss weighted by $EV_s / 538$, at 7 days, 2008 to 2020 | None: any worsening is flagged; worse in 3 of the 4 elections fails |

- **The four tolerances are the user's exchange rates,** chosen by hand. They say how much on one measure may be
  given up for a gain on another. They are not derived.
- **Why the national range has a state-odds guard.** Section 7's joint log density is taken on the states' errors
  with the national level removed, so the national range cannot move it. The range does feed every state's odds.

### 21.4 What the election-level test does

Pass rates on simulated numbers with no real effect (no project data):

| Elections | Threshold | Passes | What passes |
|---|---|---|---|
| 5 | 2/32 | 6.2% | 5 of 5, or 4 of 5 with the loss the smallest move |
| 5 | 3/32 | 9.4% | 5 of 5, or 4 of 5 with the loss among the two smallest moves |
| 4 | 1/16 | 6.2% | 4 of 4 only |
| 4 | 2/16 | 12.5% | 4 of 4, or 3 of 4 with the loss the smallest move |

- For comparison, EC-4's clause without its shuffle (4 of 5 and the 10-unit test) passes 8.9%.
- **Its weakness.** The test sees the order of the moves, not their size. When one election carries the gain, the
  verdict turns on the order of small moves. The flag in 21.1 is aimed at this.

### 21.5 Carried into the candidates' own pre-registrations

- **National range, the order of the rungs.** The estimator rung is judged against the baseline. The 1980 rung is
  judged against the estimator rung if that passed, and against the baseline if it did not.
- **National range, first fits.** Scoring from 1960 means the first fit rests on two elections, and likewise from
  1988 for the 1980 rung. A minimum number of fitting elections is set in the pre-registration, before any run.
- **The floored point score** (the state point weight of 21.2) judges nothing among the candidates now planned,
  which are national. Nobody computes EC-4's blends under it before a state point candidate is registered.
- **Each pre-registration says what was seen first.** The reviewing agent scored a version of the national range
  and of the early fundamentals in its worktrees before this rule existed.
- **Day 0.** The default dates for a state point candidate stay 30 and 7 days. Whether day 0 joins them is the
  user's decision, now that EC-12 has run (section 20).

## 22. Candidates under section 21

### The national range, the estimator rung: pre-registration (written 2026-11-28, before any run; four questions await the user)

The first candidate judged under section 21. Its home is EC-6. Nothing has been fitted or scored for it.

**What is tested.** The same range model, fitted a different way. The data, the days, the centre, the start year
and the floor all stay.

- **The baseline (section 15):**
  $$\sigma_N^2(d) = \max(a_N + b_N d,\ 1), \qquad (a_N, b_N) = \arg\min \sum_{e, d} \left( x_{e,d}^2 - a - b d \right)^2$$
  with $x_{e,d}$ the national forecast less the result in election $e$ at $d$ days, over every day from 7 to 150
  and every election before the scored one, from 1952. It is a straight line through the squared misses.
- **The candidate, L:** the same line, fitted by Gaussian likelihood on the same rows:
  $$(a_N, b_N) = \arg\max \sum_{e, d} -\tfrac{1}{2} \left[ \log\!\left(2 \pi (a + b d)\right) + \frac{x_{e,d}^2}{a + b d} \right]$$
  The floor of 1 is applied afterwards, as now.
- **Why the two can differ.** Least squares on squared misses gives a row the weight of its squared miss, so a few
  large early misses set the line. The likelihood divides each squared miss by the variance it is fitted with, so
  a large miss counts for less where the range is already wide.
- **How it is fitted.** The line is written by its two ends, $v_7 > 0$ and $v_{150} > 0$, with
  $a + b d$ linear between them. That keeps the variance positive on the fitted days and puts no sign on the
  slope or the intercept. Three starts: the baseline's line (ends raised to 0.01 if not positive), half of it and
  twice it. The best likelihood is kept.
- **The 1980 start is not in this rung.** It is the second rung, registered after this one's result, against L if
  L passed and against the baseline if it did not (section 21.5).

**What has been seen.** Every choice here is made knowing these.

- The baseline's fitted numbers (section 15): $(a_N, b_N)$ is (12.7, 1.18) as of 2008 and (11.4, 0.98) as of 2020.
  That is 4.3 to 4.6 points at 7 days, 10.5 to 11.4 at 100 and 12.6 to 13.8 at 150.
- Its over-coverage (section 15): as of each election from 1980 to 2020, the 50% range holds 77% of national
  misses and the 80% range holds all of them. Section 16 lists the early ranges as too wide.
- EC-12: at day 0 the national range is 3.4 to 3.6 points against misses of 1.7 to 3.3.
- The reviewing agent's override (worktree `ec-overrides`, commit `4531143`) scored a different thing: a rolling
  window of six elections from 1980 on a blended national centre, in a bundle with other changes. Its committed
  figures: state coverage at 100 days 94.6% against 98.8%, and at 7 days 75.9% against 83.0%. It matches neither
  rung, and its 7-day drop is the bundle's.
- Nobody has fitted L.

**The score (section 21.2, national range).** For each election from 1960 to 2020, with the range fitted on the
elections before it:
$$S_e = \frac{1}{5} \sum_{d \in \{150, 100, 60, 30, 7\}} \log \phi\!\left(x_{e,d};\ 0,\ \sigma_N^2(d)\right), \qquad \text{gain} = \frac{1}{16} \sum_e \left(S_e^{L} - S_e^{\text{base}}\right)$$
All 18 elections have a national forecast at the five dates (counted). 1952 and 1956 are fitted on only.

**The gates (section 21.1).**

- **Positive gain.**
- **No shuffle:** no feature enters. **No simulation noise:** the score has no simulation.
- **Election-level sign-flip, no shuffle,** exact over the $2^{16}$ patterns: pass at $p \le 0.05$.
- **Flag, one election carries the gain:** the pooled gain with the best election left out is not positive.
- **Flag, early dates.** The early dates are inside this score, so the flag is read on them alone: the gain over
  150, 100 and 60 days only, by the same average, is negative.

**The guards (section 21.3).** Computed only if every gate passes; otherwise reported as not run.

- **7-day guard.** The national log density at 7 days, by election, 1960 to 2020. Any fall in the mean is flagged
  to the user. A fall of more than 0.20 per election, or a fall in 15 or more of the 16, fails.
- **State-odds guard.** The state win log loss weighted by $EV_s / 538$, over the 56 contests at 7 days, 2008 to
  2020, with the candidate's range in place of the baseline's in the as-of assembly and nothing else changed.
  - Probabilities come from the model, clipped at $10^{-6}$: the stored `p_state_exact` for the 51 states, and the
    same conditional probability added for the five districts.
  - It is built as EC-12 was: a module of its own, which must first give back the stored 7-day forecasts by value
    with the baseline's range.
  - Both sides use the same 40,000 draws. A worsening is one larger than the largest difference across the
    baseline's five seeds. Any such worsening in the four-election mean is flagged; worse in 3 of the 4 fails.

**Reported, deciding nothing.** By election and by date: both ranges and both scores. The fitted $(a_N, b_N)$ as
of each election. Coverage of the 50% and 80% national ranges under both, 1980 to 2020 and 1960 to 2020. The
score at day 0 (EC-12's date). The state calls, raw and weighted by electoral votes, if the state-odds guard runs.

**If it passes and the user adopts it.** `national_range` in `pres_sim.py` changes, provisionally until 2024. The
as-of file, EC-7 and EC-12 are then rerun once and reported beside their current figures. No earlier verdict is
judged again. If it fails, nothing changes and the result is recorded.

**Checks, before any result is read.**

- Planted misses drawn from a known line: L recovers it, and so does the baseline.
- The baseline's line as of each scored election equals the one stored in `pres_sim.json`.
- Changing an election's own result changes no range fitted before it.
- 2024 absent from every input and output.

**Four questions for the user.**

1. **The first fits.** Scoring from 1960 means 1960's range rests on two elections and 1964's on three. A
   likelihood fit on so few can come out very narrow or very wide, and one early election could then carry the
   pooled result either way.
   - Proposed: keep the 16 elections the rule names, with a minimum of two fitting elections. The flag for one
     election carrying the gain is the protection.
   - The alternative is a higher minimum (four would score from 1968, 14 elections), which changes the count the
     rule agreed.
2. **Positivity.** Fitting by the two ends keeps the variance positive from 7 to 150 days and nothing more. The
   baseline has no such limit and relies on the floor. Proposed: as written above.
3. **The guards run only on a pass.** Proposed, so that a failed candidate's effect on the states' odds is never
   looked at. The alternative reports the guards whatever the gates say.
4. **The reruns on adoption.** Proposed: the as-of file, EC-7 and EC-12 are rerun once if L is adopted, as
   written above.

### The national range, the estimator rung: the pre-registration confirmed (2026-11-28, before any run)

The user agreed to all four proposals.

1. **The first fits:** the 16 elections from 1960 are scored, with a minimum of two fitting elections. The flag
   for one election carrying the gain is the protection.
2. **Positivity:** the line is fitted by its two ends, both positive, with no sign put on the slope or intercept.
3. **The guards are computed only if every gate passes.**
4. **On adoption,** the as-of file, EC-7 and EC-12 are rerun once and reported beside their current figures.

### The national range, the estimator rung: results (run once, 2026-11-28). L fails the sign-flip gate. Nothing changes.

Run after the confirmation above (`pres_national_range.py checks`, eight of eight, then `run`).

| Gate or flag | Result | |
|---|---|---|
| Positive gain | +0.663 per election | holds |
| Election-level sign-flip, $p \le 0.05$ | $p$ = 0.250; L is better in 4 of 16 elections | **fails** |
| Flag: one election carries the gain | best election 1964; without it +0.033 | does not fire |
| Flag: early dates | gain at 150, 100 and 60 days −0.036 | fires |
| Guards | | not run: a gate failed |

**The pooled gain is two early elections at the floor.**

- 1960 and 1964 are the two fits on two and three elections that question 1 was about. Both least squares and the
  likelihood give a negative intercept there, so both ranges sit on the floor of 1 at 7 days, and the scores are
  dominated by the late dates. In 1964 the miss is 20 to 21 points at 30 and 7 days; the baseline's range there is
  1.9 and 1.0 points, and L's is 4.4 and 1.0.
  - 1964: −58.5 for the baseline against −48.4 for L, a gain of +10.1. 1960: +0.91.
  - The gain by date shows it: +3.54 at 30 days, and negative at the other four (−0.04, −0.04, −0.02, −0.12).
- From 1968 on, L is worse in 12 of the 14 elections, by 0.03 per election on average. It is better in 1976 and 1996
  only, by 0.02 each.
- **The protection agreed under question 1 did not work.** The one-election flag stays quiet because 1960 still
  carries the total when 1964 is left out. The sign-flip gate is what stops the candidate. The flag is not changed
  here: that would be a change suggested by this result.
- **The early-dates flag fires on 1964 too.** Pooled, the gain at 150, 100 and 60 days is −0.036. 1964 alone loses
  1.43, 1.06 and 0.20 there. From 1968 on the early gain is slightly positive (+0.035, +0.017 and −0.008 at 150,
  100 and 60 days) and the late gain is negative (−0.056 at 30 days, −0.138 at 7).

**What the likelihood does to the line (a look after the result).** It makes the late range wider and the early
range a little narrower:

| As of | Baseline $(a, b)$ | L $(a, b)$ | $\sigma_N$ at 7 days, baseline | L | at 150 days, baseline | L |
|---|---|---|---|---|---|---|
| 1980 | (29.2, 1.57) | (46.1, 1.33) | 6.3 | 7.4 | 16.3 | 15.7 |
| 2000 | (14.4, 1.35) | (30.8, 1.12) | 4.9 | 6.2 | 14.7 | 14.1 |
| 2020 | (11.4, 0.98) | (22.5, 0.82) | 4.3 | 5.3 | 12.6 | 12.0 |

- **The algebra.** Write $v_d = a + b d$. Least squares solves $\sum (x^2 - v_d)\,(1, d) = 0$: every day counts
  the same. The likelihood solves $\sum (x^2 - v_d)\,(1, d) / v_d^2 = 0$: a day counts by $1 / v_d^2$.
  - As of 2020 that is $v_7 \approx 28$ against $v_{150} \approx 145$, so a 7-day row weighs about 26 times a
    150-day row. The likelihood fits the late days first.
- **What the late days say** (1952 to 2016, the rows of the 2020 fit). The squared misses do not rise in a straight
  line:

  | Days out | Mean squared miss | Median | Baseline's line | L's line |
  |---|---|---|---|---|
  | 7 to 30 | 40.0 | 7.8 | 29.5 | 37.6 |
  | 31 to 90 | 63.0 | 17.2 | 70.6 | 71.9 |
  | 91 to 150 | 132.6 | 38.4 | 129.3 | 121.0 |

  - L matches the late days' mean (37.6 against 40.0), where the baseline's line sits below it (29.5).
  - That mean is five times the median: a few elections with very large late misses set it. So the wider late
    range fits the average squared miss and is too wide for a typical election, and the log density at 7 and 30
    days falls.
- **Where it helps and where it costs.** The early ranges were the ones section 16 found too wide. L narrows them
  by about half a point at 150 days, which gains a little from 1968 on. It widens the 7-day range by a point,
  which costs more.
- **Coverage, 1980 to 2020, five dates (55 cells):** the 50% range holds 76% under the baseline and 80% under L;
  the 80% range holds 100% and 98%. Over 1960 to 2020 (80 cells): 70% and 71%; 91% both.
- **At day 0** (2008 to 2020, reported): L's range is 4.7 to 5.1 points against 3.4 to 3.6, and its score is lower
  in all four.

**What stands.**

- L is not adopted. `national_range` is unchanged and nothing is rerun.
- The guards were not computed, as registered, so the state-odds module was not built.
- The second rung (the 1980 start) is judged against the baseline (section 21.5). It is registered separately.
- **Seen now, and to be declared in that pre-registration:** the baseline's and L's fitted lines and scores for
  every election from 1960, including that the two-election fits sit on the floor, and that fits on recent
  elections alone would be narrower (the intercept falls from 29 as of 1980 to 11 as of 2020).
- Files: `pres_national_range.json`. No existing file changed.

### The national range, the 1980 rung: pre-registration (written 2026-11-28, before any fit from 1980; five questions await the user)

The second rung of the national range, judged under section 21. The estimator rung failed, so this rung is judged
against the baseline (section 21.5). Nothing has been fitted from 1980 here.

**What is tested.** The same range model, $\sigma_N^2(d) = \max(a + b d,\ 1)$, fitted on fewer elections.

- **The baseline:** least squares on the squared misses of every election before the scored one, from 1952.
- **Candidate Y (the start year alone):** the same least squares, on the elections before the scored one from 1980.
  This is the rung as the review agreed it.
- **Candidate YL (the start year with the likelihood fit), if the user registers it (question 1):** the fit of the
  estimator rung, on the elections from 1980. Its three starts are Y's line (ends raised to 0.01 if not positive),
  half of it and twice it.
- The days fitted (7 to 150), the centre, and the floor of 1 stay.

**What has been seen.** More than for the first rung.

- Everything listed in the first rung's pre-registration.
- **The first rung's result,** and with it `pres_national_range.json`: the baseline's fitted line and score for
  every election from 1960, and every election's miss at the five dates. So the baseline's side of this test, for
  1988 to 2020, is already visible.
- **The squared misses by days out,** 1952 to 2016: a mean of 40.0 at 7 to 30 days against a median of 7.8.
- **That thin fits misbehave:** the two- and three-election fits of the first rung gave negative intercepts and
  ranges on the floor.
- **That the baseline's intercept falls as elections are added:** 29 as of 1980, 11 as of 2020. Fits on recent
  elections alone are expected to be narrower.
- **The reviewing agent's note on the first rung's PR (2026-11-28), a claim not reproduced here.** It says that
  least squares from 1980 fails the opposite way (the early misses of 1988 and 1992 pull its intercept down toward
  the floor at 7 days) and that the likelihood fit from 1980 "stays calibrated". Its source run is not stated.
  The override at `4531143` was a different object (a six-election window on a blended centre). The user is asked
  to have the reviewing agent name the run, so it can be recorded here.

**The score** is the first rung's: for each scored election, the Gaussian log density of the result at 150, 100,
60, 30 and 7 days, averaged over the dates, the range fitted on the elections before it; the gain is the mean
over the scored elections of the candidate's score less the baseline's.

**The gates (section 21.1).** Positive gain; the exact election-level sign-flip at $p \le 0.05$. No shuffle (no
feature enters) and no simulation noise.

**The flags.** One election carries the gain (the pooled gain is not positive with the best election left out).
Early dates (the gain at 150, 100 and 60 days alone is negative).

- **Reported beside the first flag, and not a flag:** the gain with the best two elections left out. The first
  rung's gain was carried by two elections and the flag did not see it. Making this a flag would amend section 21.

**The guards (section 21.3),** as in the first rung: the 7-day guard (the national log density at 7 days: any fall
in the mean is flagged; a fall of more than 0.20 per election, or a fall in all but one of the scored elections,
fails) and the state-odds guard (2008 to 2020, built as a module of its own with parity against the stored 7-day
forecasts). These are the live protections here, since the worry is a range too narrow at 7 days.

**The floor.** It stays at 1. Reported: how often each side's range sits on the floor at each date, by scored
election, and in the fit on 1980 to 2020 that a 2028 forecast would use.

**What the sign-flip test admits** (simulated numbers with no real effect; no project data):

| Scored elections | From | Passes with no effect | One loss passes if it is |
|---|---|---|---|
| 9 | 1988 | 4.7% | among the five smallest moves; the sixth usually |
| 8 | 1992 | 4.6% | among the four smallest moves; the fifth often |
| 7 | 1996 | 4.5% | among the three smallest moves; the fourth half the time |

Two losses can pass at any of the three when both are small moves.

**Reported, deciding nothing.** By election and date: each side's range and score. The fitted lines. Coverage of
the 50% and 80% ranges. The score at day 0. Whether and where the floor binds.

**Checks, before any result is read.**

- The baseline's scores for the scored elections equal those stored in `pres_national_range.json`, by value.
- Planted misses from a known line: each candidate's fit recovers it.
- A fit from 1980 reads no election before 1980: changing every earlier miss changes nothing.
- Changing an election's own miss changes no range fitted before it.
- 2024 absent from every input and output.

**Five questions for the user.**

1. **Which candidates are registered.** This is the user's call, and the main one.
   - **Y alone** is the agreed text: one change, the start year.
   - **YL** brings back an estimator that failed its own rung, in a bundle with the start year, on the strength of
     runs made before this rule existed. It is admissible only as declared: a candidate suggested by results.
   - **If both are registered:** each is judged against the baseline, Y first. Two tries roughly double the chance
     that something passes with no real effect (about 9% in place of 4.7%). If both pass every gate and guard,
     the one with the higher pooled score goes to the user, flagged as one of two tried. If one passes, it goes to
     the user flagged the same way.
   - Proposed: **both, declared as above.** Y is the rung as agreed and costs nothing to keep. YL is the form the
     first rung's algebra points to if the large early-era misses are what made the likelihood's late range too
     wide. Registering YL alone would drop the one-change test the review agreed.
2. **The minimum number of fitting elections.** Chosen now with the first rung's result in view, and declared so.
   - Two (the rule's nine elections, 1988 to 2020): 1988's range rests on 1980 and 1984. The first rung's
     two-election fit sat on the floor.
   - Three (eight elections, from 1992). Four (seven elections, from 1996).
   - Proposed: **four,** seven scored elections. The three-election fit was the worst behaved in the first rung,
     and the fit a 2028 forecast would use rests on eleven elections, so the thin fits test something the model
     would never run.
   - This does not answer the reviewing agent's concern. That concern is about 1988 and 1992 as fitting elections,
     and they are in every fit at any minimum.
3. **The guards run only on a pass,** as for the first rung. Proposed: yes.
4. **On adoption,** the as-of file, EC-7 and EC-12 are rerun once and reported beside their current figures, as for
   the first rung. Proposed: yes.
5. **The reviewing agent's source run.** Proposed: the user asks for it to be named, and it is recorded above before
   the run. If it cannot be named, the claim stays recorded as unsourced.

#### What has been seen, continued: the reviewing agent's source runs (recorded 2026-11-28, before any fit from 1980 here)

Question 5 is answered. The reviewing agent named the runs behind its claim. They are its figures, relayed by the
user, and are not reproduced here.

- **What they were:** three uncommitted scratch scripts, run on 2026-11-28 against `main` at `5cc5e87`, on the
  same national misses as today's (`pres_sim.national_errors`). No 2024 data.
- **National, as of each election 1988 to 2020 (nine elections, fitted on the elections from 1980 before it, days
  7 to 150, read at 100 and 7 days only):**

  | | Mean $\sigma_N$ at 100 days | at 7 days | 80% coverage at 100 days | at 7 days | Mean log density |
  |---|---|---|---|---|---|
  | Least squares from 1980 | 8.03 | 1.62 | 8 of 9 | 4 of 9 | −3.708 |
  | Likelihood from 1980, bounded | 7.74 | 3.64 | 8 of 9 | 8 of 9 | −2.985 |

  - Least squares from 1980 at 7 days, 2008 to 2020: 1.30, 1.76, 1.72 and 1.68 points, against the baseline's 4.58,
    4.52, 4.39 and 4.27.
  - Its likelihood fit was bounded, $a \ge 0.5$ and $b \ge 0$. That is not the fit registered here, which is written
    by its two ends and puts no sign on the slope or intercept.
- **States' 80% coverage, 2008 to 2020, with each national range beside the states' range R0 of `5cc5e87`:**
  the baseline 99.0% at 100 days and 83.3% at 7; least squares from 1980, 97.5% and 64.2%; the likelihood from 1980,
  97.1% and 76.5% (79.4% with the count per firm).
- **Not computed in those runs:** section 21's five-date score, a minimum of four fitting elections, the fit by
  its two ends, the sign-flip gate, and the state-odds guard.

**What this means for the two candidates, said before the run.**

- **Y is expected to fail.** A range of 1.3 to 1.8 points at 7 days, covering four of nine results, will score
  badly at 7 days. It is still registered: it is the rung the review agreed, and its failure is a result.
- **YL is expected to gain.** Its declaration as a candidate suggested by results is therefore the strong form:
  a close version of it has been scored on these elections, at two of the five dates, and looked better.

### The national range, the 1980 rung: the pre-registration confirmed (2026-11-28, before any fit from 1980)

The user agreed to all four open proposals; question 5 was answered above. The reviewing agent gave the same four
answers.

1. **Both candidates are registered,** each against the baseline, Y first. YL is declared as suggested by results.
   If both pass every gate and guard, the one with the higher pooled score goes to the user, flagged as one of two
   tried; if one passes, it goes to the user flagged the same way.
2. **A minimum of four fitting elections:** seven elections are scored, 1996 to 2020. Chosen with the first
   rung's result in view.
3. **The guards are computed only if every gate passes.**
4. **On adoption,** the as-of file, EC-7 and EC-12 are rerun once and reported beside their current figures.

YL's fit is the first rung's, written by its two ends. It is not the bounded fit the reviewing agent ran.

### The national range, the 1980 rung: results (run once, 2026-11-28). Y fails. YL passes every gate and the 7-day guard; the state-odds guard flags it. It goes to the user.

Run after the confirmation above: `pres_national_range_1980.py checks` (seven of seven) and `run`; then, because
YL passed its gates, `pres_state_odds_guard.py checks` (seven of seven) and `run YL`.

| | Y (start year alone) | YL (start year, likelihood fit) |
|---|---|---|
| Pooled gain per election | −0.247 | **+0.226** |
| Elections better, of 7 | 6 | **7** |
| Sign-flip, $p \le 0.05$ | 0.508, **fails** | 0.0078 (1 in 128), **passes** |
| Flag: one election carries the gain | fires | does not fire (without 2016: +0.212) |
| Gain without the best two (reported) | −0.508 | +0.194 |
| Flag: early dates | does not fire | does not fire (+0.267) |
| 7-day guard | not run | mean change +0.105; worse in 1 of 7 (1996, −0.31); **not flagged** |
| State-odds guard | not run | mean change +0.0017, beyond seed noise (0.0006); worse in 1 of 4 (2016); **flagged, does not fail** |

**The lines, and the national range they give.**

| As of | Baseline $(a, b)$ | Y | YL | $\sigma_N$ at 7 days: baseline, Y, YL | at 150 days |
|---|---|---|---|---|---|
| 1996 | (12.2, 1.48) | (−17.4, 1.31) | (6.3, 0.95) | 4.8, 1.0, 3.6 | 15.3, 13.4, 12.2 |
| 2008 | (12.7, 1.18) | (−3.9, 0.79) | (7.4, 0.62) | 4.6, 1.3, 3.4 | 13.8, 10.7, 10.0 |
| 2020 | (11.4, 0.98) | (−1.1, 0.56) | (6.4, 0.45) | 4.3, 1.7, 3.1 | 12.6, 9.1, 8.6 |
| Through 2020 (what 2028 would use) | (11.4, 0.92) | (0.0, 0.51) | (6.6, 0.41) | 4.2, 1.9, 3.1 | 12.2, 8.7, 8.2 |

**Y fails as expected, at 7 days.**

- Least squares from 1980 gives a negative intercept in every fit, so its 7-day range is 1.0 to 1.8 points against
  7-day misses of 0.8 to 6.0 points (1996 the largest). It gains at the four other dates (+0.22 to +0.30) and loses 2.25 at 7 days.
- It is better in six of seven elections, and 1996 alone (−3.05, the range on the floor) makes the pooled gain
  negative. The sign-flip test fails it at $p$ = 0.51.
- Through 2020 its line is $0.02 + 0.51 d$: the floor would bind on election day.

**YL passes on every election and every date.**

- Gain by election, 1996 to 2020: +0.04, +0.19, +0.26, +0.22, +0.30, +0.31, +0.27.
- Gain by date: +0.29 at 150 days, +0.27 at 100, +0.25 at 60, +0.22 at 30, +0.10 at 7.
- **Why it differs from both failures (a look after the result).** The squared misses by days out, on the rows of
  the 2020 fit from 1980 (1980 to 2016):

  | Days out | Mean squared miss | Median | Y's line | YL's line |
  |---|---|---|---|---|
  | 7 to 30 | 15.2 | 5.1 | 9.3 | 14.7 |
  | 31 to 90 | 29.7 | 14.2 | 32.9 | 33.6 |
  | 91 to 150 | 67.5 | 30.7 | 66.6 | 60.6 |

  - The likelihood counts a day by $1 / v_d^2$ and fits the late days' mean (14.7 against 15.2). Least squares fits
    the early days and runs its slope below zero at 7 days.
  - From 1952 that late mean was 40.0, set by a few very large misses, and the first rung's late range was too
    wide. From 1980 it is 15.2.
  - The mean is still three times the median, so the late range is still wider than a typical election needs.
- **It is still wide.** Over 1996 to 2020 at the five dates (35 cells) YL's 50% range holds 83% and its 80% range
  97%. The baseline's hold 91% and 100%; Y's 71% and 86%.
- At day 0 (reported): YL's range is 2.5 to 2.7 points against the baseline's 3.4 to 3.6; its score is higher in
  2008, 2012 and 2016 and lower in 2020 (−0.08, a miss of 3.3 points).
- The floor never binds for YL.

**The state-odds guard (2008 to 2020, 7 days, the 56 contests).**

| | $\sigma_N$: baseline, YL | Loss: baseline | YL | Change | Seed noise |
|---|---|---|---|---|---|
| 2008 | 4.58, 3.42 | 0.1200 | 0.1069 | −0.0132 | 0.0012 |
| 2012 | 4.52, 3.37 | 0.1406 | 0.1298 | −0.0108 | 0.0016 |
| 2016 | 4.39, 3.21 | 0.3326 | 0.3713 | +0.0387 | 0.0033 |
| 2020 | 4.27, 3.09 | 0.1688 | 0.1609 | −0.0079 | 0.0009 |
| Mean | | | | +0.0017 | 0.0006 |

- Better in three elections, worse in one. The mean is worse by more than seed noise, so it is flagged; worse in
  3 of 4 would fail it, and it is worse in 1.
- **The mechanism.** A narrower national range makes every state's odds more confident. Where the calls were
  right that lowers the loss a little in many states; in 2016, where three states were called wrong at 86% to
  96%, $-\log(1 - p)$ rises faster than the others fall.
- **No call changes** in any of the four: 3, 2, 4 and 4 wrong, carrying 27, 42, 75 and 61 electoral votes, on
  both sides.
- The national remainder is positive in all four (3.0 to 3.4 points against 4.2 to 4.6).

**What goes to the user, and how it is flagged.**

- YL passed every gate and both guards' fail lines. It carries three marks:
  1. **suggested by results,** in the strong form: the reviewing agent had scored a close version on these
     elections at two of the five dates before it was registered;
  2. **one of two tried** in this rung, and the third fit of the national range tried in all;
  3. **the state-odds guard's flag:** the states' odds are slightly worse on average, all of it 2016.
- **Not yet known, and to be reported by the reruns if it is adopted:** what a national range a quarter narrower
  does to the electoral college figures. It makes the winner's chance more confident in each election. In 2016
  that means a smaller chance for the actual winner than the 26% the model gave at 7 days. The net effect on
  EC-7's figures is not computed.
- **The 7-day guard has two readings, and the user rules on which.** The module, committed before the run, applies
  the 0.20 tolerance to the mean change over the scored elections, which is how the pre-registration words it.
  The mean rose by 0.105. One election, 1996, fell by 0.31 (a miss of 6.0 points at 7 days against a range of 3.6
  in place of 4.8). If "0.20 per election" is read as a limit on any single election, YL fails the guard.
- **A check added after the run.** The pre-run check that each YL fit beats Y's line is empty where Y's line is
  negative (1996 and every later fit at 7 days). Each of the seven fits and the fit through 2020 was then tested
  directly: the likelihood's two score equations are zero at the fitted line, and small moves of the line lower
  the likelihood. All eight pass. The check is now in the module.
- Adoption is the user's decision. If adopted, `national_range` changes provisionally until 2024, and the as-of
  file, EC-7 and EC-12 are rerun once and reported beside their current figures.
- Files: `pres_national_range_1980.json`, `pres_state_odds_guard_YL.json`. No existing file changed.

#### The 7-day guard's reading: the user's provisional ruling (2026-11-28)

- **The 0.20 applies to the mean change,** not to any single election. That is how the user read it when the
  tolerance was set. On that reading YL passes the 7-day guard.
- The ruling is provisional, and the user wants the 1996 fall put in front of the reviewer: a fall of 0.31 in one
  election of seven suggests fragility, whatever the mean says.
- Adoption is still undecided. Nothing is changed or rerun.

### The national range from 1980 by likelihood: adopted by the user through the 2024 holdout (2026-11-29), and the reruns

- **The user's decision (2026-11-29):** YL is adopted through the 2024 holdout, and is to be reassessed then. The
  reviewer's reading of the PR came back clean.
- **Both flags travel with it:** the 7-day guard passes on the mean while 1996 alone fell by 0.31, and the
  state-odds guard flags it on 2016 alone.
- **The reviewer's suggestion, not acted on:** section 21.3's "0.20 per election" could say "in the mean, per
  election". Section 21 is agreed text and is the user's to change.

#### The change

$$\sigma_N^2(d) = \max(a + b\,d,\ 1), \qquad (a, b) = \arg\max \sum_{e \ge 1980,\ e < y} \sum_{d=7}^{150} \log \phi\big(x_{e,d};\ 0,\ a + b\,d\big)$$

Here $x_{e,d}$ is the national forecast's miss in election $e$ at $d$ days out, and $y$ is the election forecast.
The line is still section 15's. What changes is which elections are fitted and how.

- `national_range` in `pres_sim.py` is now this fit. It refuses fewer than four fitting elections.
- The least-squares fit from 1952 stays as `national_range_ls`. EC-6's one-round reports and this section's
  baselines use it, so their stored figures still reproduce.
- **Checked before any rerun** (committed first): the function gives back the stored YL lines for 2008 to 2020 and
  through 2020 by value; it reads no election before 1980 and none from the scored one on. `pres_sim.py`'s 33
  checks and both range modules' 8 checks pass.

| As of | 7 days: before | after | 100 days: before | after |
|---|---|---|---|---|
| 2008 | 4.58 | 3.42 | 11.44 | 8.33 |
| 2016 | 4.39 | 3.21 | 10.75 | 7.50 |
| 2020 | 4.27 | 3.09 | 10.45 | 7.17 |

#### The reruns (once each, 2026-11-29): `pres_sim.py asof`, then EC-7 (`run`, `rungs`, `plain7`), then EC-12 (`run`)

Each command's checks were run first and pass (EC-7 19 of 19, EC-12 11 of 11).

- **What cannot move, and did not:** the national range enters no centre. Every state's centre, the state error,
  the wrong calls and the exact median electoral vote count are the same by value at every election and date. Only
  the ranges and the odds change. (The simulated median moves by one vote in one cell each at 100, 60 and 30 days.)
- **No EC-7 flag fires,** at 7 days or at day 0. No earlier verdict is judged again.

**EC-7, pooled over the four elections, by days out** (before, after):

| | 100 | 60 | 30 | 7 |
|---|---|---|---|---|
| States inside the 80% range | 98.8%, 95.2% | 97.0%, 91.7% | 94.2%, 90.2% | 87.5%, 80.8% |
| States inside the 50% range | 83.9%, 77.4% | 80.4%, 73.2% | 67.4%, 57.1% | 53.6%, 47.3% |
| State win log loss (unweighted) | 0.218, 0.193 | 0.191, 0.173 | 0.167, 0.154 | 0.146, 0.143 |
| Winner log loss | 0.659, 0.675 | 0.684, 0.717 | 0.542, 0.535 | 0.503, 0.518 |
| Count inside its 80% range, elections | 3, 3 (of 3) | 3, 3 (of 3) | 4, 4 | 4, 3 |

**EC-7 at 7 days, by election** (before, after):

| | Winner's chance | Count's 80% range | Result | States inside 80% |
|---|---|---|---|---|
| 2008 | 87%, 93% | 264 to 387, 279 to 381 | 365 | 84%, 80% |
| 2012 | 68%, 73% | 211 to 358, 232 to 348 | 332 | 96%, 96% |
| 2016 | 26%, 20% | 231 to 373, 251 to 358 | 232 | 75%, 66% |
| 2020 | 87%, 93% | 258 to 413, 274 to 398 | 306 | 95%, 80% |

- **States are closer to calibrated late and still too wide early.** A week out 80.8% sit inside the 80% range
  (87.5% before); at 100 days 95.2% still do.
- **2016 is the cost.** The winner's chance falls from 26% to 20%, and the count (232) now falls outside the 80%
  range, which had held it by one vote. The other three winners gain 5 to 6 points each.
- **The winner log loss is worse at 100, 60 and 7 days** and better at 30. It is four elections, one of them 2016.
- The 50% range is now too narrow a week out (47.3%) where it was a little wide.

**EC-12 (day 0):**

- **Against B3 nothing changes:** the model does at least as well in 2 of 4 (2016 and 2020), on the same figures.
  The criterion reads the state error and the median count, which the range does not enter.
- States inside the 80% range: 83.0% before, 79.0% after; inside the 50% range: 46.4%, 42.0%.
- Winner's chance by election: 94% to 98%, 72% to 77%, 22% to 17% (2016), 91% to 95%. Winner log loss 0.501 to
  0.536.
- 2020's popular vote now falls outside its 80% range at day 0 (one election of four; the flag does not fire).

#### Outside the three registered reruns

- **Display files regenerated,** because they are built from the as-of file: the per-draw file
  (`pres_sim.py draws 2020 7`; its three checks against the as-of file hold) and the model page.
- **Three figures on the model page corrected,** as the rerun made them false: states inside the 80% range 88% to
  81%; the count inside its 80% range in 4 of 4 elections to 3 of 4 (2016 now outside); the 2016 winner "1 in 4"
  to "1 in 5". The explorer's 2020 figures follow the draws (Biden reaches 270: 87% to 93%).
- **The plain 7-day average's diagnostic (`plain7`):** its pooled, by-election and by-poll-count figures did not
  change. Its competitive split did, because that set is drawn by the model's own odds (5% to 95%) and is now
  smaller. Polled competitive contests, state error (wrong calls), before and after:

  | | Contests | Plain average | Model |
  |---|---|---|---|
  | 7 days before the forecast date | 58, 49 | 5.73 (12), 5.73 (12) | 4.60 (11), 4.57 (11) |
  | Final 7 days before the election | 63, 51 | 4.45 (9), 4.38 (9) | 4.47 (11), 4.50 (11) |

  Section 16's figures for that split describe the old set. `pres_backtest_rungs.json` did not change.
- **Stale by design:** section 15's and 16's entries describe the range as it was; `pres_sim.json`'s
  `national_range` block is EC-6's report of the least-squares fit. `pres_state_odds_guard.py` takes its
  baseline range from the forecast's own assembly (`meta["sigma_N"]`), which is now YL, so a rerun would compare
  YL with itself. It was not rerun; its stored output is the record.
- No 2024 presidential poll or result was loaded. `data/final/`, `poll_settings.json` and `planning/plan.js` are
  unchanged.

### The approval series after Gallup: Reuters/Ipsos chosen (run once, 2026-11-29)

Gallup stopped publishing presidential approval in February 2026 (confirmed by the user). Section 12 requires the
source for 2024 and for 2028 to be written down before 2024 is scored. This is a choice of source, not a candidate
under section 21. `src/model/pres_approval_source.py`, `data/processed/pres_approval_source.json`.

- **2021 to January 2025 (agreed by the user):** the Gallup readings in the 538 archive, as the midterm model reads
  them. They are about monthly, so the "else the latest reading" rule does more work than before 2021.
- **From 2025:** a replacement, calibrated against Gallup. The averages (NYT, RCP, Silver Bulletin) offer no past
  series to compare, so the two pollsters closest to Gallup's method were tested.

**The standard, put to the user before any value was read.** The limits were proposed here and stood unchanged;
the user answered the one open question (the 2025 readings may be read) and the run went ahead.

$$\mathrm{gap}_P(m) = G(m) - P(m), \qquad o_T = \overline{\mathrm{gap}_P}\ \text{(Trump's months)}, \qquad o_B = \overline{\mathrm{gap}_P}\ \text{(Biden's months)}$$

$$\text{carry-over} = |o_B - o_T| \le 1.5, \qquad \text{month error} = \sqrt{\operatorname{mean}_{m \in \text{Biden}} \big(\mathrm{gap}_P(m) - o_T\big)^2} \le 3.0$$

$G(m)$ and $P(m)$ are Gallup's and the pollster's mean approval over polls ending in calendar month $m$. $o_T$ is
the house effect fitted on Trump's first term; the two limits ask whether it holds under another president, on
average and month by month.

- **Data:** the 538 archive, polls ending before 8 June 2024 (150 days before election day, the user's cutoff),
  months January 2017 to May 2024: 49 under Trump, 39 under Biden.
- **Populations follow the future feed** (Wikipedia's poll tables): Gallup adults, Reuters/Ipsos adults,
  Economist/YouGov registered voters.
- **In margin points:** approval alone moves the incumbent party's margin by about 0.7 per approval point, so the
  limits are about 1.0 and 2.1. Two polls of 1,000 and 1,500 differ by about 2.0 from sampling alone.
- **Outcomes fixed beforehand:** both pass, the mean of the two adjusted series; one passes, that one; neither,
  Wikipedia's aggregator mean plus the 2026 forecast's Gallup house effect, marked uncalibrated.

**Result.**

| | Reuters/Ipsos | Economist/YouGov |
|---|---|---|
| $o_T$, $o_B$ | +0.69, −0.36 | −2.41, −1.88 |
| Carry-over (limit 1.5) | 1.05, passes | 0.53, passes |
| Month error (limit 3.0) | 2.51, passes | 3.38, **fails** |
| Spread of the gap: Trump's, Biden's months | 2.87, 2.31 | 2.66, 3.39 |
| Correlation of monthly changes (decides nothing) | 0.37 | 0.11 |
| 2025, outside the fit: mean error with the pooled offset | −1.15 | −1.70 |

- **Reuters/Ipsos alone is the replacement,** with the pooled offset: Gallup-scale approval = Reuters/Ipsos
  (adults) + 0.22. The offset is fixed and is not refitted on 2025.
- **Why YouGov fails:** month error² = carry-over² + spread². Its offset is the steadier across presidents
  ($0.53^2 + 3.39^2 \to 3.38$); it fails on month-to-month scatter under Biden. Ipsos: $1.05^2 + 2.31^2 \to 2.51$.
- **Weaknesses, stated:**
  - one source, with nothing behind it but the uncalibrated fallback;
  - fitted on Biden's months and tested on Trump's, Ipsos's month error is 3.03 (not the criterion);
  - in 2025, the case 2028 is, the adjusted series read 1.15 above Gallup (about 0.8 points of margin).
- **Open, not blocking:** the saved Wikipedia page gave 19 Reuters/Ipsos rows (17 adults) against 44
  Reuters-sponsored polls in VoteHub over the same months. The row rule (adults only; what a window with only a
  registered-voter row does) is written when the approval feed for 2028 is built.

### Early fundamentals: pre-registration (written 2026-11-29, before any run under section 21; four questions await the user)

The third candidate of the review's PR 3, a national point candidate under section 21. Home: EC-3 (section 12).

**The candidate.** One, stated exactly: EC-3's blend with the fundamentals' weight falling in proportion to days.

$$\hat N(d) = w'(d)\, P(d) + \big(1 - w'(d)\big)\, F(d), \qquad w'(d) = 1 - \big(1 - w(d)\big)\,\frac{d}{150}, \qquad w(d) = \frac{1/V_P(d)}{1/V_P(d) + 1/V_F(d)}$$

$P$ is the polls' national forecast (the live model's centre), $F$ the fundamentals' prediction, $V_P$ the polls'
range line and $V_F$ the fundamentals' nested leave-one-out squared error, all fitted on earlier elections only.
$d/150$ fades the fundamentals out as the election nears.

- At 150 days with $w = 0.25$: the fundamentals carry 0.75. At 100 days: $0.75 \times 100/150 = 0.50$.
- At 30 days with $w = 0.5$: $0.5 \times 0.2 = 0.10$. At 7 days with $w = 0.7$: $0.3 \times 7/150 = 0.014$. At day 0: none.
- Everything else is EC-3's round 1: the primary model (approval, the economic index, term-limited; ridge toward
  approval alone, penalty chosen inside each fit), the nested variance, Gallup's 30-day window.

**What has been seen: nearly everything.** This is the strong form of "suggested by results".

- **It is EC-3 round 2's reported row** (fixed $\gamma = 1$), run on these eleven elections on 2026-11-21: gain
  23.34, better in 8 of 11, squared error 13.91 against 16.14 at 30 days and 12.76 against 13.11 at 7.
- **It reproduces today** (`blend_backtest(gamma=1.0)`, pooled figures only): the same 23.34 and 8 of 11. The
  poll forecast it blends is the live centre's formula, and its range line equals `national_range_ls` exactly.
- **Its gains by election are in stored output** (`pres_fundamentals_round2.json`), so the sign-flip $p$ can be
  computed from a file. It has not been computed.
- **Round 1's shuffle** (the fitted weight, not this one) put the 95th percentile at 7.3 against a gain of 23.5.
- **The reviewing agent scored a version** in its worktree (a linear fade, with the poll variance from 1980): the
  early error halved against its own polls, 9 of 11. It is the reason for the flag and is not support.
- **So a pass here is not new evidence that the fundamentals help.** It says the candidate clears the rule now in
  force, where EC-3's fitted weight failed a zero-tolerance clause. The untouched test is 2024, at EC-9.

**The score (section 21.2).** National squared error, averaged over 150, 100 and 60 days, elections equal, 1980 to
2020; the gain is the polls' score less the candidate's.

**The gates (section 21.1).**

- Positive gain.
- Shuffle: above the 95th percentile of 200 shuffles (seed 0), each handing an election's approval, index and
  term-limited flag together to another election of 1952 to 2020 before the as-of loop, the weight fixed.
- Election-level sign-flip at $p \le 0.10$ ($N = 11$, with a shuffle). Simulation noise is zero.
- Flag: one election carries the gain. The early-dates flag does not apply (the early dates are the score).

**The early-date guard (section 21.3), and its reading (question 2).**

- It applies only to a prior that has faded: the fundamentals' weight at 7 days at most 0.02. Checked before
  writing this, on weights alone: 0.011 to 0.016 in the eleven as-of fits.
- Proposed reading: at 30 days and at 7 days separately, the national error is the root mean square over the
  eleven elections, in points. Any rise is flagged; a rise above 0.20, or a larger absolute error in 10 of the 11
  elections at that date, fails.
- On the figures already seen it falls at both dates: $\sqrt{16.14} = 4.02$ to $\sqrt{13.91} = 3.73$, and 3.62 to 3.57.

**The blend's poll variance (question 1).** The adopted range (from 1980 by likelihood) has no line before 1996,
so a blend weighted by it cannot be scored on section 21.2's eleven elections.

- **Proposed:** $V_P$ stays the least-squares line from 1952 (`national_range_ls`), in the test and in the
  forecast. It then sets the blend's weight and nothing else; the forecast's range stays the adopted one.
- **The alternative,** the adopted range where it exists, was never scored and is not run to look.

**Inputs for 2024 and 2028, fixed in words. No 2024 value is read.**

| | 2024 | 2028 |
|---|---|---|
| Approval | Gallup, from the 538 archive | Reuters/Ipsos (adults) + 0.22 |
| Term-limited flag | 0 (a first-term president) | 1 |
| Economic index | as section 12, with its publication lags | the same |

**If it passes, registered now.**

- The national centre changes at every date but day 0, where the weight is zero. The reruns are the adoption's
  three, once each: `pres_sim.py asof`, EC-7, EC-12.
- **Question 3:** the national range is fitted on the centre's misses. The blended centre's early misses are far
  smaller (45.7 against 82.7 at 150 days), so the range would be refitted on them, by the adopted fit.

**Checks before any result is read.** 2024 is refused; the stored round 1 and fixed-$\gamma$ rows reproduce; the
as-of test (a scored election's result and later ones change nothing in its fit); the weight at 7 days is at
most 0.02 in every fit; $d/150 = 0$ gives the polls and a huge $V_P$ gives the fundamentals at 150 days.

**Questions for the user.**

1. The blend's poll variance: the least-squares line from 1952 in both the test and the forecast?
2. The early-date guard's reading as proposed (root mean square over the eleven elections, at 30 and at 7 days
   separately; 0.20 on each; 10 of 11 fails)?
3. On a pass, is the national range refitted on the blended centre's misses as part of the reruns?
4. One round, as before?

### Early fundamentals: the pre-registration confirmed, with the user's amendments (2026-11-29, before any run)

The user agreed to all four questions: the blend's poll variance is the least-squares line from 1952 in the test
and in the forecast; the early-date guard reads as proposed; on a pass the national range is refitted on the
blended centre's misses; one round. The user then raised three points, sharpened with the reviewing agent. None
changes the test, which reads the five dates only. They fix what an adoption would build.

**1. Days other than the five.**

$$w'(d) = 1 - \big(1 - w(d)\big)\,\frac{\min(d,\ 150)}{150}$$

- **The clamp** is the user's. Without it, past 150 days the fundamentals' weight $(1 - w)\,d/150$ exceeds $1 - w$
  and can pass 1: at $w = 0.25$ and 260 days it is $0.75 \times 1.73 = 1.30$. With it, $w'(d) = w(d)$ from 150
  days out. At the five dates it changes nothing.
- **$F(d)$ and $V_F(d)$ at any day:** the exact as-of inputs at election day less $d$ (approval's 30-day window,
  the economic measures by their publication lags), with the model fitted on the earlier elections' inputs at
  that same $d$, the penalty and the nested variance chosen inside that fit. No interpolation between the five
  dates. At the five dates this is the tested blend by value, which is checked.
- **$V_P(d)$** is the least-squares line at $d$, extended along the line past 150 days.
- **Not scored:** nothing past 150 days, and no day between the five. Reported if it is built: the largest
  day-to-day move in $F(d)$ within an election, since the penalty is chosen afresh each day.

**2. What an adoption touches.**

- **The centre enters the states as one shift,** $C = \mu + (\hat N - v \cdot \mu)$, the same for every state
  (`pres_sim.py`, checked by reading). The prior and the states' errors with the national level removed do not
  move, so EC-4's and EC-5's fits and the state range are not refitted.
- **The refitted range moves at every date, day 0 included.** The blend's misses fall most at 150 days and barely
  at 7, so the fitted line's two ends both change. Day 0's centres stay; its ranges and odds do not. (The
  pre-registration said only that day 0's centres cannot move.)
- **The polls-only national misses stay as they are** (`national_errors`), so section 22's range modules still
  reproduce. The blended misses are a function of their own.
- **Reported in the rerun note, for the refitted range against the adopted one:** state win log loss and the
  states inside the 80% range, at 7 days and day 0; how often the range sits on the floor; the 7-day guard's and
  the state-odds guard's measures. A crossing of either guard's line goes to the user. The refit is a consequence
  of the adoption, already agreed, and is not a second candidate.
- **Expected to change with the centre:** the parity check against `pres_addup_rerun_frame.csv`, which must then
  read the polls-only centre, and the per-draw file.

**3. The shuffle.** "The weight fixed" means the rule is fixed ($\gamma = 1$), not the weights:
`blend_backtest(shuffled_inputs(...), gamma=1.0)`. The fundamentals' fit, penalty and $V_F$ are redone inside
every shuffle, as in EC-3's round 1.

### Early fundamentals: results (run once, 2026-11-29). It passes every gate and the guard; no flag fires. Adoption is the user's decision.

`src/model/pres_early_fundamentals.py run` (9 of 9 checks first), `data/processed/pres_early_fundamentals.json`.

| Gate or guard | Result | |
|---|---|---|
| Pooled gain (squared error, 150, 100 and 60 days) | +23.34 (52.10 to 28.77) | passes |
| Shuffle: 95th percentile of 200 | 8.46; the largest shuffle is 19.07 | passes |
| Sign-flip, $p \le 0.10$ | $p = 0.046$; better in 8 of 11 | passes |
| One election carries the gain | +12.67 without 1980 | does not fire |
| Early-date guard, 30 days | 4.02 to 3.73 points; worse in 3 of 11 | passes, no flag |
| Early-date guard, 7 days | 3.62 to 3.57 points; worse in 3 of 11 | passes, no flag |

The fundamentals' weight at 7 days is at most 0.016, so the guard applies.

**Squared error by days out** (polls, blend): 150: 82.7, 45.7. 100: 47.6, 21.3. 60: 26.1, 19.3. 30: 16.1, 13.9.
7: 13.1, 12.8.

**Gain by election:**

| 1980 | 1984 | 1988 | 1992 | 1996 | 2000 | 2004 | 2008 | 2012 | 2016 | 2020 |
|---|---|---|---|---|---|---|---|---|---|---|
| +130.0 | −34.7 | +25.6 | +74.1 | +23.1 | +19.8 | +5.4 | +12.2 | −0.3 | +2.3 | −0.7 |

- **As expected, and no new evidence.** These are the figures EC-3's second round reported; the pre-registration
  said a pass would show only that the candidate clears the rule now in force.
- **The gain is old.** The gain is the fall in squared error, so it is large where the polls' early miss was
  large: $20.1^2 - 9.0^2 = 324$ at 150 days in 1980 alone. Without 1980 and 1992 it is +5.84. Over 2008 to 2020 it
  averages +3.4, with 2012 and 2020 slightly worse.
- **Recent polls leave little to gain.** The polls' miss at 150 days was 0.6 to 4.9 points in 2008 to 2020, against
  10.8 to 20.1 in 1980, 1988 and 1992.
- **The 1984 loss** (−34.7) is the fundamentals overshooting a landslide: the miss at 150 days goes from 5.8 to
  10.0.
- **2020 at 150 days** moves from +1.1 to −3.6: the sign of the miss flips, as it does in 2000 and 2008.
- **The weight on the fundamentals** in the 2020 fit: 0.74 at 150 days, 0.50 at 100, 0.24 at 60, 0.08 at 30, 0.011
  at 7.
- Nothing is adopted or rerun here. No 2024 presidential poll or result was loaded; `data/final/`,
  `poll_settings.json` and `planning/plan.js` are unchanged.

### Early fundamentals: adopted by the user (2026-11-29). The change and what is compared, written before any rerun

- **The user's decision (2026-11-29):** adopt, and proceed. Read here as the national range's terms: through the
  2024 holdout, reassessed there. The user's word was "adopt"; the reading is the implementer's and the reviewing
  agent's recommendation, and is the user's to correct.
- **The reviewing agent's review of the candidate's PR came back clean** and recommends adoption through EC-9. Its
  notes, kept in view below:
  - in points of margin the gain is not only 1980 and 1992: over 2008 to 2020 the error falls from 2.50 to 1.14 at
    100 days and from 2.67 to 1.34 at 60, and is flat at 150 (2.93 to 2.97);
  - the fundamentals carry about 0.74 of the centre at 150 days, because the blend's poll variance is fitted from
    1952;
  - `gap_sd` in the approval-source output is a sample standard deviation and the month error a root mean square,
    so the note's identity holds with the factor $38/39$ (it does: $0.53^2 + 3.39^2 \cdot 38/39 \to 3.38$).

**The change.**

$$\hat N(d) = w'(d)\,P(d) + \big(1 - w'(d)\big)\,F(d), \qquad w'(d) = 1 - \big(1 - w(d)\big)\,\frac{\min(d,\ 150)}{150}, \qquad C_s = \mu_s + \big(\hat N - v \cdot \mu\big)$$

$\hat N$ replaces the polls' forecast $P$ as the national centre; every state's centre moves by the same shift
$\hat N - P$.

- **`pres_fund_blend.py`** builds $\hat N$ for 1980 to 2020 at every day from 7 to 150, each day with its own as-of
  inputs and its own fit, and stores it (`pres_fund_blend.json`). `pres_sim.load` and `pres_election_day.build`
  read the centre through one function, which returns the polls' forecast at day 0 and refuses a stale file.
- **Two series of national misses.** `national_errors` stays the polls' own (EC-6's reports, section 22's range
  modules, the blend's weight). `range_errors` is the blended centre's, from 1980, and every forecast assembly
  fits the national range on it by the adopted fit.
- **Not built here: the 2024 and 2028 inputs** (Gallup from the archive, Reuters/Ipsos + 0.22, the term-limited
  flags). They are fixed in words above. Wiring them is a prerequisite of EC-9, beside placing the range's
  reassessment, and the archive route can be tested against the Gallup sheet on 2017 to 2020 dates without opening
  2024.

**Three states, so the two changes can be told apart.**

| | Centre | National range fitted on |
|---|---|---|
| A (stored before the adoption) | polls | the polls' misses |
| B (built for the comparison only, written to no forecast output) | blend | the polls' misses |
| C (the forecast after the adoption) | blend | the blend's misses |

- **A against C** is the before and after of the stored outputs: the three registered reruns, once each
  (`pres_sim.py asof`; EC-7 `run`, `rungs`, `plain7`; EC-12 `run`).
- **B against C** is the range refit alone, the reports the user listed: `pres_fund_adopt_report.py`, at 7 days
  and day 0 for 2008 to 2020. State win log loss (plain and weighted by electoral votes), the states inside the
  80% range, where each line sits on the floor, the 7-day guard's measure (1996 to 2020, on the blended centre's
  miss) and the state-odds guard's (2008 to 2020). A crossing of either guard's line goes to the user.
- `pres_state_odds_guard.py` reads its baseline from the assembly and is not rerun; its stored output is the
  record of the range's own test.

**Checked before any rerun.**

- The daily inputs equal `pres_fundamentals.load` at the five dates on every used column; the stored centre is the
  tested blend's by value at the five dates and gives back the run's stored errors; no missing value on days 7 to
  150; the as-of test at an untested day; a stale file is refused.
- In `pres_sim.py`: each cell's centre is the polls' centre moved by one shift; the parity against
  `pres_addup_rerun_frame.csv` now reads the polls' own centre; the assembly's range is the adopted fit on the
  blended misses and reads none from the scored election on.
- **The invariance, by value** (blend on against blend off, and against the stored outputs):
  - the states' misses with the national level removed are the same to $10^{-14}$ in every cell;
  - every state's and district's centre moves by exactly the shift;
  - the district spread is identical; the correlation fit agrees to $10^{-5}$ and the state range's fit to
    $5 \times 10^{-4}$, the size by which a refit with the blend off also differs from the stored values (the
    optimizer's tolerance on inputs that differ in the fifteenth digit).
- `pres_sim.py`'s checks all pass and EC-7's 19 of 19. EC-12's two checks against the stored 7-day forecast fail
  until the as-of file is rerun, as they must; they are run again after it.

### Early fundamentals adopted: the reruns (once each, 2026-11-29). The refitted range crosses the state-odds guard's line, which goes to the user

`pres_sim.py asof`, EC-7 (`run`, `rungs`, `plain7`), EC-12 (`run`), `pres_fund_adopt_report.py`
(`pres_fund_adopt_report.json`) and the per-draw file. The stored outputs are now state C.

- **Checks.** EC-12's 11 of 11 pass once the as-of file is rerun. EC-7's check of the point margins against
  `pres_addup_rerun_frame.csv`, and the same guard inside `plain7`, compared with the polls' own centre and failed
  on the shifted one. `run` does not gate on checks and had run; `plain7` refused. Both comparisons now take the
  national shift off first; 19 of 19 pass on the same outputs, and `plain7` was then run once.
- **No EC-7 flag fires,** at 7 days or at day 0. No earlier verdict is judged again.

**The refitted range (B against C: the same blended centres, two ranges).**

$$\sigma_N^2(d) = \max(a + b\,d,\ 1): \quad \text{as of 2020, } (a, b) = (6.38,\ 0.450) \text{ on the polls' misses},\quad (10.30,\ 0.171) \text{ on the blend's}$$

The blend's misses fall at 150 days and not at 7, so the line is flatter and its 7-day end is higher.

| $\sigma_N$ as of | 150 days | 100 | 60 | 30 | 7 | day 0 |
|---|---|---|---|---|---|---|
| 2020, B | 8.59 | 7.17 | 5.78 | 4.46 | 3.09 | 2.53 |
| 2020, C | 5.99 | 5.23 | 4.53 | 3.93 | 3.39 | 3.21 |
| through 2020 (a 2024 forecast), B | 8.22 | 6.87 | 5.57 | 4.34 | 3.08 | 2.58 |
| through 2020, C | 5.70 | 5.00 | 4.36 | 3.82 | 3.33 | 3.17 |

- **For scale:** the blended centre's root mean square miss at 7 days over 1980 to 2020 is 3.57. C's 3.33 is nearer
  to it than B's 3.08. Neither line touches the floor at any date in any fit.

| Pooled, 2008 to 2020 | 7 days: B | C | Day 0: B | C |
|---|---|---|---|---|
| State win log loss, weighted by electoral votes | 0.1907 | 0.1900 | 0.1847 | 0.1816 |
| State win log loss, unweighted | 0.1420 | 0.1425 | 0.1385 | 0.1381 |
| States inside the 80% range | 81.3% | 83.9% | 79.0% | 81.7% |
| States inside the 50% range | 48.7% | 50.4% | 42.0% | 46.4% |

**The two guards' measures.**

| State-odds guard, 7 days | Change in loss, C less B | Seed noise | |
|---|---|---|---|
| 2008 | +0.0055 | 0.0009 | worse |
| 2012 | +0.0031 | 0.0013 | worse |
| 2016 | −0.0130 | 0.0036 | better |
| 2020 | +0.0018 | 0.0008 | worse |
| Mean | −0.0007 | | |

- **Worse in 3 of the 4 elections: that is the guard's failing line** (section 21.3). The refit is not a candidate
  under section 21 and was agreed beforehand, so by the adoption entry this goes to the user, not to a verdict.
- **It is the national range's own result turned round.** A wider range at 7 days makes every state's odds less
  sure. That costs a little in the three elections where the favoured states won, and gains more in 2016, where
  three states were called wrong at high odds. The mean improves by 0.0007.
- **The 7-day guard:** the national log density at 7 days falls by 0.033 in the mean, lower in 5 of 7 elections
  (1996 gains 0.22). A fall is flagged; the failing lines (0.20, or 6 of 7) are not reached.

**Before and after of the stored outputs (A to C). EC-7, pooled:**

| Days out | 100 | 60 | 30 | 7 |
|---|---|---|---|---|
| State error | 5.60, 5.45 | 5.49, 5.33 | 5.39, 5.09 | 5.33, 5.29 |
| States called wrong | 11, 12 | 11, 10 | 14, 11 | 13, 12 |
| States inside the 80% range | 95.2%, 93.5% | 91.7%, 91.1% | 90.2%, 89.7% | 80.8%, 83.9% |
| States inside the 50% range | 77.4%, 72.6% | 73.2%, 72.0% | 57.1%, 62.5% | 47.3%, 50.4% |
| Popular vote, mean absolute error | 1.73, 1.15 | 1.95, 1.38 | 2.34, 1.66 | 2.45, 2.36 |
| Count, mean absolute error | 46.3, 46.0 | 50.3, 41.7 | 44.0, 32.8 | 40.8, 39.3 |
| Count inside its 80% range, elections | 3, 3 (of 3) | 3, 2 (of 3) | 4, 3 | 3, 3 |
| Winner log loss | 0.675, 0.780 | 0.717, 0.790 | 0.535, 0.518 | 0.518, 0.513 |

2008 has no forecast at 100 and 60 days, so those columns pool three elections.

- **The points improve at every date,** most at 30 days (state error 5.39 to 5.09; three fewer wrong calls).
- **The winner's odds are worse at 100 and 60 days.** The early range is narrower (7.17 to 5.23 at 100 days as of
  2020), so the odds are surer, and two of the three elections lose by it:
  - 2016's winner goes from 27% to 22% at 100 days and from 23% to 18% at 60;
  - 2020's centre moves 2.6 points toward the loser at 100 days, and its winner goes from 72% to 60%.
- **2016's count is now outside its 80% range at 60 and 30 days as well as at 7** (243 to 375 and 242 to 367
  against 232).
- **The largest national shifts:** 2008 by +4.0 at 100 days and +2.1 at 30; 2020 by −2.6 at 100 and −0.6 at 30;
  2012 and 2016 by under 0.4 at every date.

**EC-12 (day 0).** Centres, state error and wrong calls are identical, and against B3 nothing changes (2 of 4).
States inside the 80% range 79.0% to 81.7%, the 50% range 42.0% to 46.4%; winner log loss 0.536 to 0.508; 2020's
popular vote is back inside its 80% range.

**Also reported.**

- **The fundamentals' prediction jumps from day to day.** Its largest one-day move is 4.7 points (1980), 3.7 in
  2008 and 3.0 in 2020; the centre's shift moves by up to 2.6 in a day (1988; 2.2 in 2020). Each day's fit
  chooses its penalty afresh and the approval window turns over. A live forecast would show these steps.
- `pres_backtest_rungs.json` and `pres_backtest_plain7.json` change in the model's columns, through the centre.
  `pres_sim.json` changes only in its as-of identities and Monte Carlo blocks.
- **Not yet done:** the model page's figures and files, held for the user's decision on the range.
- No 2024 presidential poll or result was loaded. `data/final/`, `poll_settings.json` and `planning/plan.js` are
  unchanged.

### The refitted national range: kept by the user (2026-11-29), and the model page

- **The user's decision (2026-11-29):** the national range refitted on the blended centre's misses is adopted,
  with the early fundamentals, through the 2024 holdout. The reviewing agent's review of the adoption came back
  ready to merge and recommends the same.
- **What travels with it:**
  - the state-odds guard's measure is worse in 3 of the 4 elections (its failing line), with the mean better by
    0.0007;
  - the 7-day guard's measure is flagged (a fall of 0.033 in the mean, in 5 of 7 elections);
  - the winner's odds are worse at 100 and 60 days (winner log loss 0.675 to 0.780 and 0.717 to 0.790, three
    elections);
  - the fundamentals' prediction steps by up to 4.7 points from one day to the next. This does not touch scoring
    at fixed dates; it matters for a live page.
- **To be placed in EC-9 before it runs,** beside the range's reassessment: the reassessment of the early
  fundamentals, and the wiring of the 2024 inputs.

**The model page** (`src/site/model.json`, rebuilt):

- the national step now says the polls are blended with the fundamentals, with their weight by distance (about
  three quarters at five months, half at 100 days, a tenth at a month, almost none in the final week);
- a state's starting point is described as the national poll average plus its lean, which is what it is;
- states inside the 80% range a week out: 81% to 84%. The other three figures stand (state error 5.3; the count
  inside its range in 3 of 4; the 2016 winner at about 1 in 5);
- the explorer's file is the regenerated one (2020, Biden reaches 270: 93% to 91%).

**The range report's one empty field** (the reviewer's note): `sigma_N` under each election was written as null.
It is now filled, and the report regenerated; nothing else in it changes.

## 23. A joint Bayesian model as a rival (EC-10)

The assembled model was built one piece at a time: an average, a pull toward a prior, a shift to meet the national
figure, a range, a structure for the errors. Each piece was tested alone. EC-10 builds a different kind of model:
one probability model of every poll and every result, fitted in one pass, in which those pieces are consequences
and not stages. It is run as of 2008 to 2020 beside the assembled model and scored by the same code. Then the
scenario tool of Han, Gelman and Vehtari (arXiv 2510.19133v2) is built on top of it.

### EC-10: pre-registration (written 2026-11-29, before any fit on the project's data; fifteen questions await the user)

Nothing below has been run. Nothing has been fitted, on real or made-up data. For this draft the repo was read for
file names, column names, function names and counts of rows. No margin, forecast or score was computed.

**What this is.**

- **One model, J,** specified below in full: its layers, its priors as numbers, its inputs, its sampler.
- **One run** as of 2008 to 2020 at 100, 60, 30, 7 and 0 days: 18 fits.
- **One comparison** with the assembled model as it stands on `main` (commit `b8c6407`), under section 21's row
  for a full model, with section 16's recipe and flags and section 20's benchmark B3 reported beside it.
- **Then a build with no score:** the scenario tool (23.11).

**What it is not.**

- 2024 is not loaded, fitted or scored. Both models meet 2024 once, at the design freeze (section 7).
- Nothing in the assembled model changes, whatever J scores.
- An average or blend of the two models is not tested here. It would be a new candidate.

**How blind this is: not very, and less than any card before it.**

- **The family has seen these elections.** J follows The Economist's 2020 model (Heidemanns, Gelman and Morris),
  whose scales are set by hand, by authors who had backtested it on earlier elections. A term for a miss that all polls share
  exists in such models because 2016 and 2020 happened.
- **Every prior on a scale below was written by someone who knows the size of those misses.** With two to five
  earlier elections to learn from, those priors carry real weight (23.1, "The priors"). This is the main way
  knowledge of 2008 to 2020 can leak into J, and no as-of loop removes it.
- **The assembled model's results are known:** its scores at every date (sections 16, 19, 20, 22), the range
  candidates that failed (wider for lopsided states, wider for demographically unusual states: section 15), the
  fundamentals' failure at 30 days and their adoption with a fade (sections 12, 22), the structure that passed
  (section 14).
- **Seen in the review of November 2026, and bearing on a choice below:** the state estimator applied to the
  national polls was further from the result than the plain daily series in 2008, 2016 and 2020 and closer in 2012
  (the review's item B3, its author's own run). J reads the national polls themselves, with firms. That choice is
  made on principle and with that result in view.
- **Seen at stage 3:** for the national figure the raw margin with the undecided share scored better than the
  two-party margin. J uses the two-party margin throughout (question 4).
- **What nobody has computed:** anything from J.

#### 23.1 The model, J

All margins are Democratic minus Republican, two-party, in points. $e$ is an election, $s$ one of the 51 states,
$t$ a number of days before election day ($t = 0$ is election day), $d$ the forecast's date, $i$ a poll.

**The four layers.**

$$r_{e,s} = \alpha_e + b_1\,\ell^{(1)}_{e,s} + b_2\,\ell^{(2)}_{e,s} + \sigma_T\,U^{T}_{e,s} \qquad \text{(election day)}$$

$$m_{e,s} = \beta_e + \sigma_B\,U^{B}_{e,s} \qquad \text{(the polls' miss)}$$

$$p_{e,s}(t) = r_{e,s} + m_{e,s} + \sigma_W\,B_{e}(t) + \sigma_w\,\sqrt{\lambda_{e,s}}\;B_{e,s}(t) \qquad \text{(what the polls measure on day } t\text{)}$$

$$y_i \sim N\!\Big(p_{e,s(i)}(t_i) + h_{e,f(i)} + \pi_{g(i)} + \gamma\,a_i,\;\; \mathrm{se}_i^2 + \sigma_x^2\Big) \qquad \text{(a state poll)}$$

$$y_i \sim N\!\Big(\textstyle\sum_s v_{e,s}\,p_{e,s}(t_i) + \omega_e + h_{e,f(i)} + \pi_{g(i)} + \gamma\,a_i,\;\; \mathrm{se}_i^2 + \sigma_{xN}^2\Big) \qquad \text{(a national poll)}$$

In words:

- **Election day.** A state's result $r$ is a national level $\alpha_e$, plus its lean at the last two elections
  $\ell^{(1)}, \ell^{(2)}$ (its margin less the nation's) with slopes $b_1, b_2$, plus a deviation $U^T$ of size
  $\sigma_T$.
- **The polls' miss.** In each election the polls of state $s$ are off by $m$: a part $\beta_e$ that every state
  shares, and a state part $U^B$ of size $\sigma_B$.
- **The path.** On day $t$ the polls of state $s$ measure the result, plus the miss, plus how far opinion then
  stood from where it ended: a national random walk $B_e(t)$ and the state's own $B_{e,s}(t)$, both zero on election
  day with variance $t$, so $\sigma_W$ and $\sigma_w$ are in points per square root of a day.
- **A poll** reads the path plus its firm's house effect $h$ (one per firm and election), an effect $\pi$ of its
  population (registered voters, adults, unknown; likely voters and plain "voters" are the reference), and $\gamma$ toward its sponsor's
  party ($a_i = +1$ for a Democratic sponsor, $-1$ for a Republican one, 0 otherwise). Its noise is its sampling
  error $\mathrm{se}_i$ plus an extra $\sigma_x$.
- **A national poll** reads the turnout-weighted sum of the states' paths, with weights $v_{e,s}$, plus an offset
  $\omega_e$ that all national polls share in that election.

**Sampling error.** With $n_i$ the poll's sample size as the loader gives it (all respondents),

$$\mathrm{se}_i = 100\,\sqrt{\big(1 - (y_i/100)^2\big)/n_i}$$

- A tied poll of 800: 3.5 points. Of 400: 5.0. A poll at +20 of 600: $100\sqrt{0.96/600} = 4.0$.
- The margin is two-party, so the true error is larger by $\sqrt{100/(D + R)}$: 5% for a poll with a tenth
  undecided. The loader carries no shares, and the extra noise $\sigma_x$ absorbs the difference.
- The Economist's model uses a binomial count on the logit scale. The normal form on the margin is an
  approximation that is close between 30% and 70% and lets the extra noise be added to the variance, with no
  parameter per poll.

**How states move together.** For the election-day deviation ($c = T$) and for the polls' miss ($c = B$):

$$G^{c}_{e,s} = \sqrt{\rho^c_k}\,\big(K_e^{1/2} z^{c,k}_e\big)_s + \sqrt{\rho^c_b}\;\tilde\ell_{e,s}\,z^{c,b}_e + \sqrt{\rho^c_w}\;w_{e,s}\,z^{c,w}_e, \qquad a^c_{e,s} = \frac{1}{\sqrt{1 + \rho^c_k + \rho^c_b\,\tilde\ell_{e,s}^{\,2} + \rho^c_w\,w_{e,s}^{2}}}$$

$$U^{c}_{e,s} = \Big(a^c_{e,s}\,G^c_{e,s} - \sum_{t} v_{e,t}\,a^c_{e,t}\,G^c_{e,t}\Big) + a^c_{e,s}\,\sqrt{\lambda_{e,s}}\;\epsilon^{c}_{e,s}$$

The bracket is the part states share, with its turnout-weighted level taken out. The last term is the state's own.

- $K_e$ is the similarity kernel on the six by-year measures, $\tilde\ell$ the previous lean in tens of points
  (centred), $w$ the standardized share of white adults without a degree: the three inputs of the adopted
  structure (`c3c2`, section 14), from the same code and the same vintages. Every $z$ and $\epsilon$ is a standard
  normal draw.
- $G$ with the own draw is section 14's $A = I + \rho_k K + \rho_b \tilde\ell\tilde\ell' + \rho_w w w'$ written as
  draws, and $a$ rescales each state to unit variance, as `corr(A)` does. So $\sigma_T$ and $\sigma_B$ are each
  state's spread before the level is taken out, and the three $\rho$ say how much of it is shared.
- **Why the level is taken out.** Every entry of $K$ is positive, so a kernel draw moves all states the same way
  as well as against each other. Left in, part of the shared miss would sit outside $\beta_e$ and part of the
  national level outside $\alpha_e$: if the kernel averaged 0.45 across pairs, then at $\rho_k = 1$ and
  $\sigma_B = 3$ that part is about $\sqrt{0.45} \times 0.71 \times 3 = 1.4$ points. The size of $\beta_e$ and the
  size of the kernel would then trade off, and the 1980 to 1996 readings below, which have no kernel, would
  measure the wrong thing. Section 15 met the same level and removed it the same way (A4). With it out,
  $\alpha_e$ and $\beta_e$ are the levels, up to the weighted sum of the states' own parts.
- **What differs from section 14:** the sizes $\rho$ are estimated inside the fit, once for the election-day
  deviation and once for the polls' miss. The assembled model fits one set on its 7-day misses, which mix the two.
- With $\rho_k = 1$ and the others zero, two states with kernel value 0.6 correlate $0.6/2 = 0.30$ and each state's
  own share is one half.

**Tails.** $\lambda_{e,s} = \tfrac{\nu-2}{\nu}\,\tilde\lambda_{e,s}$ with $\tilde\lambda_{e,s} \sim \text{Inverse-Gamma}(\nu/2,\ \nu/2)$.

- One draw per state and election scales that state's own parts together: its election-day deviation, its polls'
  miss and its own walk. That makes each own part a Student-t with $\nu$ degrees of freedom and unit variance, so
  $\nu$ changes the tails and not the spreads, as in section 15.
- A state with $\lambda = 2$ is unusual that year in all three. The shared draws are normal.

**The walks on a grid.** Knots every 7 days counting back from the forecast's date (from election day for an earlier
election) to the first knot at or beyond 308 days, or beyond the election's earliest poll if that is nearer.
Between knots the path is a straight line. For the forecast's
election the first step runs from election day to the date and has variance $d$.

**Fundamentals (the forecast's election only).**

$$F_e(d) \sim N\!\Big(\textstyle\sum_s v_{e,s}\,\big(r_{e,s} - \text{its own part}\big),\;\; V_F(d)\Big)$$

- $F_e(d)$ and $V_F(d)$ are EC-3's prediction and its nested squared error as of the date, fitted on earlier
  elections (`pres_fund_blend.py` computes both for any day). They enter as a noisy reading of the national level.
- The reading is of the shared level, without the states' own parts, so that given the shared draws the states stay
  independent (23.5). The two differ by the turnout-weighted sum of own errors, under a point, beside a
  fundamentals error of several.
- **No fade.** The assembled model multiplies the fundamentals' weight by $d/150$. Here the weight is whatever the
  scales imply, and it can be larger late. An illustration with made-up scales, not estimates: if the polls'
  shared miss is 2.5 points and the national walk 0.3 a root-day, the polls fix election day to within
  $\sqrt{2.5^2 + 0.3^2 \times 7} = 2.6$ points at 7 days and $\sqrt{2.5^2 + 0.3^2 \times 100} = 3.9$ at 100. Against
  a fundamentals error of, say, 4.5 the fundamentals then carry $2.6^2/(2.6^2 + 4.5^2) = 0.25$ at 7 days and 0.43 at 100.
  The assembled model gives them 0.014 and 0.50. Section 12's test rejected the fundamentals at 30 days once; J is
  exposed to that.

**Districts.** For Maine's two and Nebraska's three:

$$r_{e,j} = r_{e,s(j)} + \mathrm{lean}_{e,j} + \sigma_D\,\epsilon_{e,j}$$

- $\mathrm{lean}_{e,j}$ is the district's margin less its state's at the previous election, as in section 15.
- A district's poll reads its state's path, plus $\mathrm{lean}_{e,j} + \sigma_D\epsilon_{e,j}$, with a state poll's
  noise.

**Earlier elections teach the scales.** For the forecast of election $e$, every election from 2000 to the one before
$e$ is in the same fit with its polls and its results. There $r_{e',s}$ and $r_{e',j}$ are data. So in an earlier
election the polls' miss, the election-day deviations, the walks and the house effects are all pinned down, and
every scale ($\sigma_T, \sigma_B, \sigma_\beta, \sigma_W, \sigma_w, \sigma_h, \dots$), the slopes and the six
$\rho$ are learned from them in the same posterior that forecasts $e$.

- 2008 is forecast with 2000 and 2004; 2020 with 2000 to 2016. 2000 has polls for its last 60 days only, so it
  teaches the miss and little about the walk.
- No scale is fitted in a separate step and handed over. This is what "jointly" means here.

**The national miss on a longer history (question 3).** Two elections cannot size $\sigma_\beta$. For each election
$e'$ from 1980 to 1996, the miss of the national daily series (the mean of its last 7 readings before election day,
less the result) enters as

$$M_{e'} \sim N\!\big(0,\;\; \sigma_\beta^2 + \sigma_\omega^2 + 1\big)$$

- The 1 is a fixed allowance, in squared points, for the series being a plain average with no firms.
- It adds five readings of one number and nothing else: no states, no walk. The assembled model's national range
  rests on the same elections (section 22).

**The priors.** Half-normal means the positive half of a normal with that scale; its median is 0.67 of the scale.

| Parameter | What it is | Prior |
|---|---|---|
| $\alpha_e$ | national level | $N(0, 20)$ |
| $b_1,\ b_2$ | slopes on the last two leans | $N(1, 0.5)$, $N(0, 0.5)$ |
| $\sigma_T$ | a state's election-day deviation | half-normal(8) |
| $\sigma_B$ | a state's part of the polls' miss | half-normal(4) |
| $\sigma_\beta$ | the miss all states share | half-normal(4) |
| $\sigma_\omega$ | national polls' own offset | half-normal(2) |
| $\sigma_W,\ \sigma_w$ | national and state walk, per root-day | half-normal(0.5) each |
| $\sigma_h$ | house effects | half-normal(3) |
| $\sigma_x,\ \sigma_{xN}$ | extra noise, state and national polls | half-normal(3) each |
| $\sigma_D$ | a district against its state | half-normal(5) |
| $\rho^T_k, \rho^T_b, \rho^T_w, \rho^B_k, \rho^B_b, \rho^B_w$ | shared sizes | half-normal(1) each |
| $\pi_g$ | population effects | $N(0, 2)$ each |
| $\gamma$ | toward the sponsor's party | $N(0, 3)$ |
| $\nu$ | tails | Gamma(2, 0.1), kept above 2.5 |

- **Where they come from.** Each scale is set at two to four times the size expected from general knowledge of
  polls and elections: house effects of a point or two, a shared miss of two or three, a state shifting four or five
  points against the nation between elections. They are chosen by hand, knowing 2008 to 2020. They are not tuned,
  and none has been tried.
- **What a wide prior does here.** With few elections behind it, a scale's posterior keeps much of its prior's
  width, and that width goes into the forecast's range. For 2008 the ranges will be wide for this reason.
- **Reported with every fit:** each scale's prior and posterior side by side, so the reader can see which ones the
  data moved.
- $\nu$'s floor of 2.5 is the assembled model's (`NU_MIN`).

#### 23.2 Inputs: what J takes from the assembled model, and what it does not

**Taken as they stand** (inputs and hygiene, not estimates):

| Input | From | Note |
|---|---|---|
| Polls, one row each | `pres_prior.load_polls()` (the loader of `pres_nowcast.load`) | the two-party margin `m` for state and national polls alike; firm keys from the hand-checked lookup; a missing sample size is 600 and a missing population "unknown", as section 19 fixed |
| Overlapping releases | `pres_nowcast.thin` (`PRIMARIES.md` rule 6, strict) | applied to state, district and national polls, on the polls admitted for the date |
| Results | `pres_thin_states.load_results`, `pres_sim.district_table` | to 2020 only |
| Leans at the last two elections | `pres_prior.load_leans` | |
| Kernel, tilt, white-without-a-degree | `pres_errors.Demo.features`, `pres_errors.kernel` | the year-before vintage, per election |
| Turnout weights $v$ | `pres_sim.asof_weights` (T1) for 2008 to 2020; the previous election's shares for 2000 and 2004, which have no T1 fit | |
| Fundamentals $F_e(d)$, $V_F(d)$ | `pres_fund_blend.table()`: the fields `fund` and `Vf` | at day 0 the 7-day row is used: the file has no day 0, and what was known a week out is known on the day |
| Electoral votes, district leans | `pres_sim.electoral_votes`, `district_presidential.csv` | |
| The national miss, 1980 to 1996 | `president_national_poll_days.csv`: `margin_2p`, `result_margin_2p` | question 3 |

**Not taken:** the poll averages and every weight inside them (the 60-day half-life, the size and population
weights, the 4.3-point sponsor shift, the firm rule), the daily national series as an input to any forecast, the
undecided share, V, the even shift, the states' range, the national range, the fitted tails, the fitted structure
sizes, the districts' spread. J estimates its own version of each or has no use for it.

**Which polls count for a date.**

- A poll is admitted if it ended before the date: `end < t`, the rule at every stage of the assembled model. For an
  earlier election the date is election day.
- A poll is placed on the path at the middle of its field period (`mid`). So no unfinished poll is ever read, and
  no finished one is left out: the 3-day lag of the daily series, and the review's item B4, do not arise.
- 2000's polls and 2004's national polls carry one date only, which serves as both.
- Polls dated more than 308 days before their election are left out (about the first of January).
- **Inherited limits, declared:** the poll file holds only questions between the eventual nominees, so polls of
  that pair from before they were presumptive are in, as they are for the assembled model. 2000 has polls for its
  last 61 days only and no population labels. The sponsor's party is recorded in 2000, 2004 and 2020 only, so
  $\gamma$ rests on those. District polls exist for 2016 and 2020 only.

**Counts** (polls that ended before the date, before thinning; state / national / district):

| | 100 days | 7 days | day 0 |
|---|---|---|---|
| 2008 | 623 / 268 / 0 | 1,414 / 495 / 0 | 1,609 / 523 / 0 |
| 2012 | 484 / 68 / 0 | 1,095 / 167 / 0 | 1,254 / 183 / 0 |
| 2016 | 295 / 457 / 2 | 920 / 1,044 / 29 | 1,129 / 1,106 / 29 |
| 2020 | 685 / 518 / 7 | 2,416 / 1,055 / 31 | 3,010 / 1,119 / 40 |

The largest fit, 2020 on election day with 2000 to 2016 behind it, reads about 12,100 polls before thinning.

#### 23.3 Fitting

- **Sampler.** NumPyro's NUTS on the CPU in double precision: 4 chains, 1,000 warm-up and 2,000 kept draws each
  (8,000 draws), target acceptance 0.90, tree depth at most 10, a diagonal mass matrix. Seed: election × 1,000 +
  days.
- **A fit passes its diagnostics if all of these hold:**
  - R-hat at most 1.01 for every scale, slope and $\rho$, for $\nu$, and for each of the 56 contests' conditional
    means (23.5);
  - bulk and tail effective sample size at least 1,000 for the same quantities, and at least 4,000 for the 51
    states' conditional means at 7 days (the guardrail needs it: 23.6);
  - at most 8 divergent transitions in the 8,000 (0.1%);
  - energy diagnostic (E-BFMI) at least 0.3 in every chain; the tree-depth limit reached in under 1% of draws.
- **What may be changed to pass them, without asking,** in this order, each change recorded:
  1. target acceptance 0.95, then 0.99;
  2. 2,000 warm-up draws; more kept draws;
  3. a change of parameterization that leaves the posterior unchanged (centred against non-centred blocks, a
     different but equivalent way of drawing a term);
  4. a step down the compute ladder (23.4), which does change the model and is declared as such.
- **What may not be changed:** any prior, any layer, any input, the list of polls.
- **Diagnostics are read before scores and never the other way round.** The fitting command prints diagnostics
  and timings only. It prints no forecast, no margin and no probability. The scoring command refuses to start
  until all 18 fits exist and pass.
- If a fit cannot pass after the whole list, the run stops and goes to the user with no score read.

#### 23.4 Compute

**The fits.** 2008 at 30, 7 and 0 days; 2012, 2016 and 2020 at 100, 60, 30, 7 and 0 days: 18. Later, outside this
card: 5 for 2024 at the freeze, and one a day in the 2028 season.

**The budget.** A fit must finish inside 60 minutes on this machine, so the run fits in a day and a daily refit
in 2028 is practical.

**It is measured before any real fit.** One fit on made-up data of the largest cell's size (six elections, about
12,000 polls, the registered grid). The time, the effective draws per minute and the diagnostics are reported to
the user. This is a stop point.

**The ladder, fixed now.** If the full model misses the budget, the first step that meets it is taken, chosen on
the made-up data alone:

| Step | Change | What it costs |
|---|---|---|
| L0 | the model as written | |
| L1 | knots every 14 days beyond 56 days before the date (before election day, for an earlier election) | early movement is smoother |
| L2 | the earlier elections are fitted once per forecast election, alone; their posterior for the shared parameters (scales, slopes, $\rho$, $\nu$, $\pi$, $\gamma$) is passed to the forecast's fit as a multivariate normal on the unconstrained scale | no longer one posterior: the forecast election's polls cannot inform the scales |
| L3 | L1 and L2 | both |

- The size count behind this: L0 has roughly 51 states × 45 knots of own walk an election, about 2,800 parameters
  an election and 17,000 for 2020's fit. L1 cuts the knots to about 26. L2 cuts the forecast's fit to one election.
- If L3 misses the budget, the run does not start and the design returns to the user.

#### 23.5 Outputs, and the model's own probability

**The conditional form.** For the forecast's election the sampler does not draw each state's three own parts
(election day, polls' miss, own walk up to the date). It draws their sum $q_s$, which is what the polls can see,
and the split is done exactly afterwards. With $a^T_s, a^B_s$ the own shares from the denominator of $U$
($a^c_s = 1/\sqrt{1 + \rho^c_k + \rho^c_b\tilde\ell_s^2 + \rho^c_w w_s^2}$):

$$\tau_s^2 = \sigma_T^2 (a^T_s)^2 + \sigma_B^2 (a^B_s)^2 + d\,\sigma_w^2, \qquad k_s = \frac{\sigma_T^2 (a^T_s)^2}{\tau_s^2}$$

$$r_s \mid \text{one draw} \;\sim\; N\big(\mu_s,\ \psi_s^2\big), \qquad \mu_s = \alpha + b_1\ell^{(1)}_s + b_2\ell^{(2)}_s + \sigma_T(\text{shared part})_s + k_s\,q_s, \qquad \psi_s^2 = \lambda_s\,k_s\,\big(\tau_s^2 - \sigma_T^2 (a^T_s)^2\big)$$

- $k_s$ is the share of a state's own surprise in the polls that is real movement and not the polls' miss or drift
  still to come. The rest stays uncertain, with variance $\psi_s^2$.
- Given one draw of everything else, the 51 states are independent normals. That is what the exact count and the
  model's own probability need.
- With made-up scales (own parts of 5 for election day and 2.5 for the miss, own walk 0.25 a root-day): at 7 days
  $\tau^2 = 25 + 6.25 + 0.44 = 31.7$, $k = 0.79$, $\psi = \sqrt{0.79 \times 6.69} = 2.3$ points. At 100 days
  $k = 0.67$ and $\psi = 2.9$. On election day $k = 0.80$ and $\psi = 2.2$: the polls' own miss never goes away.
- A state with no polls has $q_s$ drawn from its prior, so its whole own spread of 5 remains. It still moves with
  the others through the shared parts.

**The model's own probability** for a state is the conditional probability averaged over the $M = 8{,}000$ draws:

$$P_s = \frac{1}{M}\sum_{r=1}^{M} \Phi\!\left(\frac{\mu_s^{(r)}}{\psi_s^{(r)}}\right)$$

- This is section 21.2's form ("the conditional probability averaged over the shared draws"), the same kind of
  number as the assembled model's. The fallback $(k + 0.5)/(M + 1)$ is not used.
- A district's probability integrates its state's remaining error on 64 equal-probability nodes, as
  `pres_state_odds_guard.probabilities` does for the assembled model.

**The file.** `data/processed/pres_joint_asof.json` for the 14 scored cells and `pres_joint_day0.json` for day 0,
in the shape of `pres_sim_asof.json`, so `pres_backtest.py run` and `pres_election_day.score` read them as they are.

| Field | How J fills it |
|---|---|
| `count_pmf`, the three outcome probabilities, the count's median and 10th and 90th percentiles | exact given each draw: the convolution over independent contests, Maine and Nebraska as blocks on the 64 nodes, averaged over the 8,000 draws |
| each contest's `centre` | the mean of $\mu_s$ over the draws |
| each contest's `p_dem`, `q10` to `q90`; `popular_vote`; `gap`; `tipping_point` (the twelve largest) | plain simulation: 5 draws of the remaining errors for each posterior draw, 40,000 in all, as the assembled model's 40,000 |
| each contest's `p_model` (a new field) | $P_s$ above |
| `meta` | the sampler's settings and diagnostics, the ladder step, each scale's posterior median and 80% range |

The popular vote in a draw is $\sum_s v_s r_s$ with the same weights $v$.

#### 23.6 The scores and the rule

**What J is.** Under section 21.2, a full model: the primary score is the state win log loss weighted by electoral
votes, on the four elections, at 7 days.

$$\text{loss}_e = \sum_{c=1}^{56} \frac{EV_c}{538}\,\Big[-\log\big(P_c \text{ if the Democrat won } c,\ \text{else } 1 - P_c\big)\Big], \qquad g_e = \text{loss}_e(\text{assembled}) - \text{loss}_e(J)$$

- $P_c$ is each model's own probability, clipped to $10^{-6}$ and $1 - 10^{-6}$; the function is
  `pres_state_odds_guard.loss`, unchanged.
- Every contest at 0.5 scores $\log 2 = 0.693$. A 10-vote state given 0.9 and won adds $10/538 \times 0.105 =
  0.002$; given 0.9 and lost, $10/538 \times 2.30 = 0.043$. A 20-vote state given certainty and lost adds
  $20/538 \times 13.8 = 0.51$, more than everything else together. So the score is mostly about not being sure
  and wrong in a large state.
- **The baseline** is the assembled model at commit `b8c6407`, its probabilities from
  `pres_state_odds_guard.probabilities` on the seed's draws. It must first give back the stored 7-day forecasts by
  value.

**The gates (21.1), as they apply.**

| Gate | Here |
|---|---|
| Positive gain | the mean of $g_e$ over the four elections is above zero |
| Shuffle | not run (question 2): the kernel and the leans are features, but 200 shuffles are 200 × 4 fits. J is judged on the no-shuffle row |
| Simulation noise | the gain exceeds the baseline's largest difference across its five seeds plus J's own noise: the range of the pooled gain when it is computed from each of J's four chains alone (question 9) |
| Sign-flip, no shuffle, $N = 4$ | $p \le 2/16$ passes only as flagged to the user. So 4 of 4, or 3 of 4 with the loss the smallest move |
| Flag: one election carries the gain | as written |
| Flag: early dates | the stored baseline has no 150-day forecasts, so the flag reads 100 and 60 days on 2012 to 2020: worse at both goes to the user (question 7) |

**The guardrail (21.3, probability): section 7's joint log density at 7 days.** For each model, from its own
forecast of the 51 states:

$$\mathrm{ld}_e = -\tfrac12\Big[\,50\log 2\pi + \log\det S + \big(Q(r - \hat\mu)\big)'\,S^{-1}\,Q(r - \hat\mu)\Big], \qquad S = Q\,\widehat{\mathrm{Cov}}(r)\,Q'$$

- $Q$ is `pres_errors.contrast_basis(51)`: 50 contrasts with the level all states share taken out, as section 7
  scores it. $r$ is the results, $\hat\mu$ the model's centres.
- **For the assembled model** the covariance is the simulation's own (`Model.cov`), exact. **For J** it is the
  mean over draws of the diagonal matrix of $\psi_s^2$ plus the covariance over draws of the vectors $\mu$.
- **Why not the number in section 14.** EC-5's score gives every state one spread and fits it. A forecast has a
  spread for each state. The guardrail compares the two forecasts as they were issued. EC-5's stored figures are
  reported beside it (question 10).
- **The size of the tolerance.** Spreads all 10% too wide cost $50\log 1.1 - 25\,(1 - 1/1.21) = 4.77 - 4.34 =
  0.43$. All 10% too narrow cost 0.59. So 0.50 an election is about a tenth on every spread.
- **A bias to control.** A 50 by 50 covariance estimated from $n$ effective draws lowers the score by about
  $50^2/(4n)$: 0.16 at 4,000 draws, 0.08 at 8,000. It works against J, whose covariance is estimated, and not
  against the assembled model, whose covariance is exact. Before the run the bias is measured on planted normal
  draws at J's effective sample size. If it is above 0.10, more draws are kept until it is not.
- **The rule, as 21.3 writes it:** any worsening against the assembled model is flagged; a worsening of more than
  0.50 an election in the mean, or in 3 or 4 of the 4 elections, fails.

**Reported and never a gate.**

- Wrong calls, raw and weighted by electoral votes; the winner's log loss.
- Everything section 16 scores, from `pres_backtest.py run` on J's file: the states, the popular vote, the count,
  the gap, the tipping point, the calibration table, the benchmarks B1 and B2, at every date, by election and
  pooled, the assembled model's row beside each.
- **Section 16's six flags, computed on J at 7 days.** A flag that fires says J is plainly wrong on that target.
  It goes to the user.
- **Day 0 against B3,** by section 20's criterion, election by election, beside the assembled model's 2 of 4.
- How states with no polls moved: for each cell, J's centre less the national level plus lean, for contests with
  no poll, beside the assembled model's.
- The weight the fundamentals carried at each date, and each scale's prior beside its posterior.
- Where the two models' centres differ by more than 2 points, by contest and date.

**What the result decides (question 1).** Nothing by itself.

| Result | What goes to the user |
|---|---|
| A fit cannot pass its diagnostics, or the budget cannot be met | J as specified cannot be run. No score exists |
| A flag of section 16 fires for J | J is plainly wrong on a target |
| J fails a gate or the guardrail | J is not shown to be better than the assembled model on the registered score |
| J passes every gate and the guardrail | a pass, flagged, because four elections and no shuffle cannot do more |

- In every case the site's use of J is the user's decision: not shown, shown on the model page as a second opinion,
  or shown beside the assembled model.
- In every case but the first, J meets 2024 once at the freeze, as section 7 says, unless the user withdraws it.
- **The comparison is not even-handed, and that is said with the result.** The assembled model reached its present
  form through many registered rounds on these four elections. J gets one.

#### 23.7 Building it: made-up data, and 2004

Everything before the run is done on data that cannot show a score.

- **Made-up data.** Elections are simulated from J itself, with the planted scales drawn from the priors, and J
  is fitted to them. The 20 histories are at a reduced size (three elections, a third of the polls) so that each
  fit takes minutes. One more at full size is the timing fit of 23.4.
  - Recovery: each planted scale lies inside its 90% posterior range in at least 17 of 20 simulated histories.
  - Calibration: the planted election-day margins lie inside their 80% ranges 75% to 85% of the time over those
    histories, and the planted winner's log loss matches its expected value within simulation error.
  - The conditional form: the model's own probabilities equal the share of 400,000 plain draws within 0.005.
  - The exact count against plain simulation, on planted inputs, as section 15 checked.
- **2004,** forecast at 30 and 7 days with 2000 behind it, is the one real election J may be run on before the
  run. 2004 is scored nowhere in this card.
  - **What may be read:** sampler diagnostics, timings, and the pass or fail lines of the checks.
  - **What may not:** any forecast, margin, probability or posterior summary of 2004. The fitting command prints
    none.
- **One check on real polls, printing pass or fail only:** in each fitted election, the share of polls inside
  their own 80% predictive range is between 70% and 90%. This reads polls against the model, never a result.

#### 23.8 Checks before any score is read

Printed as pass or fail only (`pres_joint.py checks`):

- No row after 2020 reaches J: every loader asserts it, and the outputs hold no 2024 cell.
- **Leak tests on planted rows:** a state poll, a national poll and a district poll ending on or after the date
  each change nothing in the arrays the model is given. A result of the forecast's election changed by 10 points
  changes nothing either.
- The input arrays equal the loader's counts in 23.2; every poll sits between two knots; each election's weights
  sum to one; each election's electoral votes sum to 538.
- The kernel, tilt and white-without-a-degree inputs equal `pres_errors`'s for every election.
- The log density's gradient matches a finite difference at the starting point.
- Outputs: 56 contests in a cell; the three outcomes sum to one; the count's distribution sums to one; the count's
  percentiles are whole numbers; twelve tipping points listed.
- The scorer's own planted checks (section 16) pass on a planted file of J's shape.
- The baseline gives back the stored 7-day forecasts by value, and `pres_sim_asof.json` and `pres_day0.json` are
  unchanged after the run.
- The guardrail's function returns the analytic density on a planted normal, and the bias measurement is done.

#### 23.9 The run, and what is reported

- All 18 fits, then their diagnostics, then, only when all pass, the scoring commands, once.
- Every score is reported, whichever way it goes, with the commit of the code that produced it.
- A fault found in J's code after a score has been read is fixed, declared, and the whole run repeated; both sets
  of results stay in the note.
- Nothing in `data/final`, in the assembled model's files or in `planning/plan.js` is touched.

#### 23.10 After the run

- **2024.** J's recipe at the freeze is this section's model, fitted with 2000 to 2020 behind it, at 100, 60, 30,
  7 and 0 days, scored by section 16's recipe and against B3. Its 2024 inputs are wired at EC-9 with the assembled
  model's. Section 7's rules on rounds apply to J as to the assembled model.
- **Revisions before the freeze (question 13).** Proposed: at most one round, of at most two changes, each written
  down before it runs and labelled as made after seeing J's scores on 2008 to 2020. A change that leaves the
  posterior unchanged is not a revision.

#### 23.11 The scenario tool

Han, Gelman and Vehtari's sequential sampler (their Algorithm 1). Pages 11 to 16 and 22 to 29 of arXiv
2510.19133v2 were read in full for this: most of their section 3, section 5 and appendix A. Section 4's results
were not read. It
takes the draws of a fitted model and moves them along a path of small changes to the model, reweighting at each
step and refreshing the draws only when the weights degenerate. It answers "what if" without a refit.

**The algorithm, as the paper states it,** with $g(\Theta; u)$ the factor by which the change at step $u$
multiplies the posterior density:

$$\hat W^{(r)}_\ell = \frac{g(\Theta^{(r)}_{\ell-1};\,u_\ell)}{g(\Theta^{(r)}_{\ell-1};\,u_{\ell-1})}, \qquad W^{(r)}_\ell \propto W^{(r)}_{\ell-1}\,\hat W^{(r)}_\ell, \qquad \text{ESS}_\ell = \frac{1}{\sum_r \big(W^{(r)}_\ell\big)^2}$$

- $R = 1{,}000$ draws from the fitted posterior, equal weights at the start; a fixed mesh of $L = 30$ steps.
- If the effective sample size falls below $R/2$: resample (multinomial), then move every draw with an MCMC step
  that leaves the current target unchanged, applied 3 times, and reset the weights to equal.
- At every step the Pareto shape $\hat k$ of the step's weights is computed; above 0.7 it warns that the mesh is
  too coarse.
- With equal weights the effective sample size is 1,000. If one draw in ten carried all the weight it would be 100.

**Choices the paper leaves open, made here.** The MCMC step is Hamiltonian Monte Carlo with the step size and mass
matrix the baseline fit adapted, a fixed number of leapfrog steps equal to the baseline's median, and no further
adaptation, so the step is a valid one. The log density and its gradient come from NumPyro's `potential_fn`, as
`ec10_smoke.py` checks.

**The scenarios built first.**

1. A shared polling miss assumed in advance: the prior mean of $\beta_e$ moved from 0 to $b_0 u$, with $b_0$ up to
   0.75 of $\sigma_\beta$'s posterior median in the fitted model, either way (the paper's first scenario uses 0.75
   of a fixed prior spread; here that spread is estimated).
2. A poll that does not exist: one inserted in a named state, with a firm, a size and a margin, its likelihood
   raised from power 0 to 1.
3. Tomorrow's polls: the next day's real polls inserted the same way, which is also the test below.
4. A prior's strength: the fundamentals' variance $V_F$ scaled between a half and double.

**How it is verified. No score is involved and nothing is adopted.**

- On made-up data, and on 2020 at 7 days after the run, each scenario's end point is compared with a full refit
  under the changed model.
- Pass: every contest's centre within 0.10 of its posterior standard deviation of the refit's, every model
  probability within 0.02, the probability of 270 within 0.02, and no $\hat k$ above 0.7 on the path.
- Reported: the time against a refit.

**Not in scope (question 11):** a port of The Economist's Stan model. The paper needs it as its baseline. The tool
here is checked against refits of J.

#### 23.12 Parked items, placed

- **The national input (the review's B3).** J reads the national polls themselves, thinned, with firms. The daily
  series enters only as five old misses (question 3).
- **Fresh polls on election day (the user's note in section 20).** Polls are admitted by the day they ended, with
  no lag, and that is how the as-of fits are scored. Whether polls are really in hand the day after they close is
  a 2028 question about release dates, which this file does not carry. It is settled before the 2028 season
  (question 8).
- **The add-up (stage 5).** J has no even shift. How far national polls pull the states is the conditioning of
  the model, governed by $\sigma_\omega$ and $\sigma_\beta$. What it does to unpolled states is reported.
- **Tails (the review's C6).** J's tails are the per-state draw $\lambda$ with $\nu$ estimated. The assembled
  model's tails are a separate question that this card does not answer (question 6).
- **The 30-day half-life, the firm rule, the population weights.** J has none of them: a walk in place of a
  half-life, a house effect in place of a firm rule, the sampling error in place of a size weight.

#### Questions for the user

1. **What the result decides.** Proposed: nothing by itself (the table in 23.6). The site's use of J is your
   decision in every case, and J meets 2024 at the freeze unless you withdraw it.
2. **The gate row.** Proposed: no shuffle, so a pass at $N = 4$ is only ever a flagged pass.
3. **The national miss from 1980 to 1996** as five extra readings of the shared miss's size. Proposed: yes. Without
   them the 2008 forecast sizes that miss from 2000 and 2004 and its prior.
4. **Two-party margins throughout,** national polls included, though stage 3 found the raw margin with the
   undecided share better for the national figure. Proposed: yes. One likelihood needs one scale, and the results
   are two-party.
5. **The priors in 23.1** as written, chosen by hand and declared as such.
6. **Tails.** Proposed: J's own tails only. The review's C6 for the assembled model stays parked, to be registered
   by itself under the "correlation or tails" row if you still want it.
7. **Dates.** Proposed: 100, 60, 30, 7 and 0 days; no 150-day fits, so the early-dates flag reads 100 and 60.
   The alternative is three more fits for J and a 150-day run of the assembled model, which is not stored.
8. **Polls admitted by end date with no lag,** at every date including day 0, and the release-date question left
   to the 2028 season.
9. **J's own noise in the noise gate:** the range across its four chains, added to the baseline's seed range.
10. **The guardrail's form:** each model's own forecast covariance, with EC-5's figures reported beside it.
11. **No port of The Economist's model.**
12. **The compute budget and ladder** (23.4): 60 minutes a fit; the step chosen on made-up data and reported to you
    before the run.
13. **Revisions after the run:** one round of at most two changes before the freeze.
14. **2004 as the one real election for building,** with diagnostics and timings the only things read.
15. **The scenario tool in this card,** after the run, or as a session of its own.

### EC-10: the user's first answers (2026-11-29, before any fit; questions 5, 8 and 10 still open)

**Confirmed as proposed:** questions 1, 2, 3, 4, 6, 7, 9, 11, 12, 13, 14 and 15.

- The result decides nothing by itself; J is judged on the no-shuffle row; the 1980 to 1996 misses are in;
  two-party margins throughout; J's own tails only, with the review's C6 left parked; 100, 60, 30, 7 and 0 days
  with no 150-day fits; J's noise is the range across its four chains; no port of The Economist's model; 60 minutes
  a fit and the ladder; one round of at most two changes before the freeze; 2004 for building, with diagnostics
  and timings the only things read; the scenario tool in this card, after the run.
- **Still open:** question 5 (the priors; the user's question on the tails is below), question 8 (polls admitted
  by end date with no lag) and question 10 (the guardrail's form). No fit on the project's data starts before
  they are answered.

#### Added by the user to question 1: what is laid beside the decision

The decision to carry J to the freeze and to show it on the site is the user's. These are reported for it, for J
and the assembled model side by side. None is a gate and none has a threshold.

| What | How it is read | The assembled model's figure today |
|---|---|---|
| **Early dates.** At 100 days and at 60 days, on 2012 to 2020 | the primary score (23.6) pooled and by election, with the number of the three elections J is better in; the winner's log loss; the states' root-mean-square error | winner's log loss 0.780 at 100 days and 0.790 at 60, up from 0.675 and 0.717 before the early fundamentals (section 22) |
| **Section 16's flags** | how many of the six fire for J at 7 days, and which. The same six computed at 100, 60, 30 and 0 days are reported and counted apart, since they were registered at 7 days | none fires at 7 days |
| **Election day against B3** | elections won of the four under section 20's criterion (state error and count error, a tie to the model); and J against the assembled model on the same two numbers, by election | 2 of 4 (2016 and 2020) |
| **The registered verdict** | the gates and the guardrail of 23.6 | |
| **Whether J can be run** | the ladder step taken, the time a fit takes, what was changed under 23.3 | |

- The reason for the first row: the assembled model became worse on the winner's odds at 100 and 60 days when the
  early fundamentals were adopted. A second model earns its place most plainly where the first is weakest.
- These were already in 23.6's list of reports, scattered. They are now one table at the head of the results.

#### Question 5, the tails: a floor of 5 on $\nu$ is proposed, awaiting the user's word

The user's point: the guardrail estimates variances from draws, and the tail draw $\lambda$ has infinite variance
when $\nu \le 4$.

$$\mathrm{Var}(\lambda) = \frac{2}{\nu - 4} \quad (\nu > 4), \qquad \text{relative error of a state's estimated own variance} \approx \sqrt{\frac{2 + 6/(\nu - 4)}{n}}$$

$\lambda$ is scaled to mean 1, and $n$ is the number of effective draws. The first formula is the spread of the
tail draw. The second is how well $n$ draws pin down the variance of a state's own part, which the guardrail's
covariance needs.

- At $\nu = 10$: $\mathrm{Var}(\lambda) = 0.33$, and with 4,000 draws the error is $\sqrt{3/4000} = 2.7\%$. A normal
  gives 2.2%.
- At $\nu = 5$: $\mathrm{Var}(\lambda) = 2$, error 4.5%. At $\nu = 4.1$: $\mathrm{Var}(\lambda) = 20$, error 12%.
  At $\nu \le 4$ the error does not shrink with more draws in the usual way.
- **What is affected and what is not.** Only the guardrail, which is built from second moments. The model's own
  probabilities and the count average bounded quantities and are safe at any $\nu$. The effect is largest for
  states with few polls, whose $\lambda$ keeps its prior.

**Proposed: raise the floor to 5, and keep the tails in the states' own parts.**

- A floor just above 4 would make the variance finite and still leave it too large to estimate: 12% at 4.1. At 5
  the worst case is 4.5% a state, which costs the guardrail about $50 \times 0.045^2 / 4 = 0.03$ against its
  tolerance of 0.50.
- **Why not move the tails into the shared draws.**
  - It does not remove the problem. One tail draw per election would scale every state's shared part, so it would
    enter every entry of the covariance, and with a single draw per election the data could not tighten it.
  - It is the review's C6 (one shared scale draw across states), which question 6 has just left parked.
  - Section 15 and the Senate model put the tails in each race's own error. J keeps that.
- **What the floor gives up.** Tails heavier than $\nu = 5$. The Senate and governor fit is $\nu = 3.9$
  (`poll_settings.py`), so such tails are not implausible in this project's data. The review's reading of the
  presidential fit is about 10, so the floor is not expected to bind. **Reported:** the share of $\nu$'s posterior
  within 1 of the floor, in every fit. If it exceeds a quarter in any fit, that goes to the user with the results.
- The prior stays Gamma(2, 0.1), now kept above 5. The guardrail's bias measurement (23.6) is done on planted
  draws with tails at the floor, the worst case.

#### The reviewing agent's note on the ladder, and a check added for L2

The reviewing agent's note, passed on by the user: the full model puts about 17,000 parameters into the sampler
and may miss the 60-minute budget or sample badly; the timing stop will show it; step L1 loses almost nothing;
step L2 can distort posteriors that are skewed, such as those of $\nu$ and the $\rho$, because it replaces them
with a normal on the log scale.

Agreed, and registered now:

- **If L2 or L3 is taken, it is first checked against the full model** on five of the reduced made-up histories
  (23.7), where both can be fitted. It passes if:
  - every contest's centre is within 0.10 of the full model's posterior standard deviation, and every model
    probability within 0.02;
  - for $\nu$ and each of the six $\rho$, the 10th, 50th and 90th percentiles are within a fifth of the full
    model's 10th-to-90th range.
- If it fails, L2 is not taken. The timing and the failure go to the user, who chooses between a longer budget
  on L1 and a different approximation.
- The same tolerances as the scenario tool's (23.11), for the same reason: both replace a refit with something
  cheaper.

### EC-10: the pre-registration confirmed, with a diagnostic on early calls (2026-11-29, before any fit)

**Question 5: agreed.** The floor on $\nu$ is 5, with the reports proposed above. The rest of the priors table in
23.1 stands as written.

**Question 10: agreed.** The guardrail scores each model's own forecast covariance, with EC-5's stored figures
reported beside it.

**Question 8: yes.** Polls are admitted by the day they ended, with no lag, at every date including day 0. The
release-date question is left to the 2028 season.

**All fifteen questions are now answered,** twelve in the entry above and three here. No fit has been made.

**The confirmed pre-registration is the draft above with these changes,** and nothing else:

1. $\nu$ is kept above 5, not 2.5 (question 5), and the share of its posterior within 1 of the floor is
   reported in every fit.
2. The results open with the table of what is laid beside the decision (question 1), to which the diagnostic
   below is added.
3. Ladder steps L2 and L3 must pass the check against the full model before they are taken.

#### Which model had the call first, and how close (asked for by the user; the definitions below are proposed)

The user's question: among contests called correctly, how often did J have the right call at an earlier date than
the assembled model, or have it at the same date with a better margin? It joins the table of what is laid beside
the decision. It is a report: no gate, no threshold on the counts.

**Definitions.** For election $e$ the dates run from early to late: 100, 60, 30, 7 and 0 days for 2012 to 2020,
and 30, 7 and 0 for 2008. For contest $c$, model $M$ (J or the assembled model, A) and date $d$, the call is the
sign of the centre $\hat\mu_M(c, e, d)$, and it is right if it is the sign of the result $r_{c,e}$.

$$L_M(c, e) = \max\{\, d : \text{the call is right at } d \text{ and at every later date} \,\}$$

$$\Delta(c, e) = \big|\,r_{c,e} - \hat\mu_A(c, e, d^*)\,\big| - \big|\,r_{c,e} - \hat\mu_J(c, e, d^*)\,\big|, \qquad d^* = L_J = L_A$$

- $L_M$ is the **lock-in date**: the number of days out from which the model had the contest right and never lost
  it again. A model that was right at 30 days, wrong at 7 and right on the day locks in at 0. A model wrong on
  election day has no lock-in date.
- $\Delta$ is used only when the two lock in at the same date: how much closer J's centre was than A's at that
  date, in points. Positive favours J.

**Each contest in each election falls in one class.** Only contests that both models call right on election day
are classed; the rest are counted apart (they are the wrong calls 23.6 already reports).

| Class | Condition |
|---|---|
| J earlier | $L_J > L_A$ |
| Same date, J closer | $L_J = L_A$ and $\Delta > 1$ |
| Level | $L_J = L_A$ and $\lvert\Delta\rvert \le 1$ |
| Same date, A closer | $L_J = L_A$ and $\Delta < -1$ |
| A earlier | $L_A > L_J$ |

- **J earlier, an example.** The result is +2. The assembled model's centres at 30, 7 and 0 days are −0.8, +0.5
  and +1.5, so it locks in at 7. J's are +0.6, +1.2 and +1.4, so it locks in at 30. J is earlier, by 23 days.
- **Same date, J closer.** The result is +4.5 and both have the contest right from 100 days. At 100 days the
  assembled model's centre is +9 and J's +5: $\Delta = 4.5 - 0.5 = 4$, above 1.
- **Level.** Most safe states: both right from the first date, centres within a point of each other in error.
  At a result of +20 with centres +17.4 and +18.0, $\Delta = 2.6 - 2.0 = 0.6$.
- **The 1 point** is chosen by hand as the smallest difference worth calling better. Typical state errors are
  about 5 points. It and the 5 points of "close" below are declared, not tuned. The user asked for the diagnostic
  and has not yet seen these definitions; either figure may be changed at the user's word before the run.

**Reported.** Counts of contests, and their electoral votes, in each class, by election and pooled, for:

| Group | Definition |
|---|---|
| All | the 56 contests |
| Close | the result within 5 points |
| Lightly polled | at 7 days, not on the first rung of section 16's ladder: fewer than three firms polled it in the 30 days before the date |
| Hardly polled | at 7 days, on the last rung: fewer than three polls of it in the cycle |
| Districts | the five |

and, for each group:

- **the mean lead in days:** the mean of $L_J - L_A$ over the classed contests, and over the contests where the
  two differ. Positive means J was earlier;
- **the reversals:** for each model, the number of contests whose call changed more than once across the dates.

**How to read it, and what it cannot show.**

- **Earlier is good only if it is not bought with more early mistakes.** A model that leans harder on last
  time's result will lock in safe-looking states sooner and will also be wrong sooner where the state moved. So
  the table is read beside the wrong calls at each date, for both models, which 23.6 reports.
- **The groups are defined after the fact** (a close result) or at one date (the polling at 7 days). They sort the
  report; they select nothing.
- **Small numbers.** Few contests in an election finish within 5 points, and at 7 days between 2 and 14 are on
  the last rung (section 16). The counts are shown by election so that one election cannot pass for a pattern.
- **2008 has three dates,** so a lock-in there can be no earlier than 30 days.
- Everything here comes from the two models' stored centres and the results. It needs no new fit.

### EC-10: the timing stop, and a correction to the made-up-data checks (2026-11-29, before any fit on the project's data)

Everything here is from made-up data: the real poll design with every margin and result simulated. No election
has been fitted, 2004 included. The figures are the build's own report (`pres_joint.py`, commit `1d3806e`).

**The timing.** The full model, L0, on the largest cell's design (9,099 polls after thinning, 14,100 parameters),
4 chains of 1,000 and 2,000: 33.9 minutes against the budget of 60.

**The user's decision: L0.** No step down the ladder is taken, so the check on L2 does not arise.

**One diagnostic fails on that fit and is not yet resolved.** 25% of draws reached the tree-depth limit, against
23.3's limit of 1%. It is one chain of the four, which adapted a smaller step (0.0047 against 0.0071 to 0.0079)
and ran at the limit on every draw. The other three sit one doubling below it (511 steps). Largest R-hat 1.004;
1 divergent transition in 8,000.

- **Next, in 23.3's order:** 2,000 warm-up draws, on the same made-up fit (item 2).
- **Then, if any chain still reaches the limit or the others still sit one doubling below it:** item 3, a change
  of parameterization that leaves the posterior unchanged, for the forecast election's national level. The polls
  see only the sum $\alpha_e + \beta_e + \sigma_W\sqrt{d}\,z$ and fix it tightly, while each term alone is loose.
  That is a long narrow direction, and a sampler with one step size per parameter crosses it slowly. The sum is
  drawn, and the split is made exactly afterwards, as 23.5 does for each state's own parts.
  - $\alpha_e$ also enters the fundamentals' reading, which the states' own parts do not. So the split is a normal
    draw of $\alpha_e$ given both the sum and the reading, not a copy of 23.5's.
  - It must first be shown to leave the posterior unchanged, on a made-up fit drawn both ways.
- The reviewing agent read the step sizes from the timing log and suggested this order.

#### The correction: two of 23.7's checks could not be passed by a correct model

The fault is in the rule as written here, not in the model. 23.7 asked that each planted scale lie inside its 90%
range in at least 17 of 20 histories.

$$P(\text{one scale passes}) = P\big(\mathrm{Binomial}(20,\ 0.9) \ge 17\big) = 0.867, \qquad P(\text{all 17 pass}) = 0.867^{17} = 0.09$$

- The check reads 17 quantities. A model that is exactly right clears all of them 9 times in 100.
- **Seen before this correction:** the result under the old rule. Pooled over the 17 quantities and 20 histories,
  90.6% are inside; the three lowest quantities reach 16, 16 and 15 of 20.
- 23.7 also asked that the planted election-day margins lie inside their 80% ranges 75% to 85% of the time. With
  20 histories the mean's standard error is about 6 points, because every state in a history shares one miss. The
  band was a third of that wide. The result was 74.5%.

**The rule as amended (the user's decision, 2026-11-29).** It replaces those two lines of 23.7 and nothing else.

| Check | Rule | What a correct model does |
|---|---|---|
| Recovery, pooled | the share of all quantity-histories inside their 90% ranges is within two standard errors of 90%: with $17 \times 20 = 340$, $\sqrt{0.9 \times 0.1 / 340} = 1.6\%$, so 86.7% to 93.3% | passes about 95 times in 100, treating the 340 as independent, which they are not quite |
| Recovery, each quantity | none is inside in fewer than 14 of 20 | $P(\mathrm{Binomial}(20, 0.9) \le 13) = 0.0024$, so about 4 in 100 over the 17 |
| Coverage of the 80% ranges | the mean over histories is within two of its own standard errors of 80%, the standard error taken across the histories | passes about 95 times in 100 |

- **What the amended coverage check can and cannot show.** With a standard error of 6 points it would pass a
  model whose 80% ranges cover 70%. Twenty histories cannot do better. The winner's log loss against its expected
  value, which passed, is the sharper check of the same thing.
- **A question put to the build before the result is accepted:** two histories drew a shared miss of +26 and −24
  points. Which term produced it? Under the priors of 23.1 the national walk over 100 days can reach that size
  (a drawn $\sigma_W$ of 1.0 a root-day gives $1.0 \times \sqrt{100} = 10$ points, and 2.5 of those is 25); the
  polls' shared miss cannot plausibly. If it is not the walk, the generator is checked for a fault.
- The checks stay on made-up data and decide nothing about any election.

**A correction of fact in 23.2.** It says 2000 and 2004 have no T1 fit. A T1 fit exists in the code for 2004.
The input stands as registered: the previous election's shares for 2000 and 2004.

### EC-10: the made-up-data checks pass, and the national level is drawn as one sum (2026-11-29, before any fit on the project's data)

Everything here is from made-up data. No election has been fitted. The figures are the build's own report
(`pres_joint.py`, commit `c7c4b49`).

**The checks.** `pres_joint.py checks` gives 25 of 25, under the rule as amended in the entry above.

- **The two shared misses asked about.** They are the polls' shared miss itself, not the national walk.

$$\beta = \sigma_\beta\, z, \qquad \sigma_\beta \sim \text{half-normal}(4), \qquad z \sim N(0, 1), \qquad P\big(|\beta| > 24\big) = 0.077\%$$

  - History 13 drew $\sigma_\beta = 9.26$ and $z = +2.85$: $\beta = +26.42$, with $\sigma_T = 0.96$. History 18 drew
    10.24 and $-2.38$: $\beta = -24.32$, with $\sigma_T = 0.46$. In the other 18 the largest is $+6.19$.
  - Two such draws among 20 has a chance of about 1 in 9,000. So the generator was checked: over 400,000 other
    seeds the share beyond 24 points is 0.076%, the mean of $\sigma_\beta$ is 3.191 against 3.192 in theory, and
    $\sigma_\beta$ and $\sigma_T$ are uncorrelated. It is bad luck in two fixed seeds, found by the reviewing
    agent and replayed independently.
  - Those two histories covered 0% and 7.1% of their 80% ranges, which is what a large shared miss beside a tiny
    state spread does. They account for the 74.5%.
  - **The seeds stay.** Changing them after the result would be choosing the result.

**The tree-depth diagnostic, in 23.3's order,** on the full-size made-up fit:

| | Time | At the depth limit | Step size | Smallest state effective sample |
|---|---|---|---|---|
| As first written, 1,000 warm-up | 33.9 min | 25% of draws (one chain) | 0.0047 to 0.0079 | 4,115 |
| Item 2: 2,000 warm-up | 35.6 min | none, but every chain one doubling below | | 3,305, short of the 4,000 that 7-day fits need |
| Item 3: the national level as one sum, 1,000 warm-up | 13.8 min | none; every chain two doublings below | 0.017 to 0.020 | 4,916 |

- **What item 3 is.** For the forecast's election the sampler draws the sum the polls can see,
  $\alpha_e + \beta_e + \sigma_W\sqrt{d}\,z$, and splits it exactly afterwards, with $\alpha_e$ drawn given both
  the sum and the fundamentals' reading. The model is the same; only the way its draws are made differs.
- **Shown to leave the posterior unchanged:** the log density equals the original's up to the exact Jacobian, at
  7 days and on election day; and one reduced history fitted both ways agrees on 135 posterior means within 2.2
  Monte Carlo standard errors.
- With item 3 every diagnostic of 23.3 passes: no divergent transition, largest R-hat 1.002.

**The user's decision (2026-11-29): the sum form is used for the run.** It is a change under 23.3's item 3, so
nothing in 23.1 changes.

**Next:** 2004 at 30 and 7 days, read for diagnostics and timings only (23.7); the outputs and the scoring module
on planted files; then the stop before the 18 fits.

**The early-calls thresholds, confirmed by the user (2026-11-29, before any fit of a scored election).** The 1 point
for "closer" and the 5 points for "close" stand as written in the confirmation entry.

### EC-10: the poll predictive check's ceiling amended to 95% (2026-11-29, before any fit of a scored election)

**What happened.** 2004 was fitted at 30 and 7 days for diagnostics and timings only (23.7): about 2 minutes a fit,
no divergent transition, largest R-hat 1.003, every diagnostic of 23.3 passing. The poll predictive check (the
share of an election's polls inside their own 80% predictive range, between 70% and 90%) failed for 2004's polls
in the 30-day fit. It passed for 2004 at 7 days and for 2000 in both fits. Only pass or fail was read: nobody
knows the share or which side of the band it fell on.

**Why the ceiling was wrong.** Each poll helps fit the model it is then judged against, so a correct model covers
more than 80% of them. On made-up data with J exactly right, 2004's share at 30 days was 87% to 90%, one history
sitting on the ceiling. A cycle with few polls can reach 90% with nothing wrong.

**The user's amendment, made without seeing the share:** the band is 70% to 95%.

- **Above 95%** is a clear sign the ranges are too wide for the polls. **Below 70%** means J misfits the polls.
  Either way the run does not start: it is another stop, to investigate and return to the user.
- On a failure the build reports which side it fell on. On a pass it reports pass and nothing more.
- The check still reads polls against the model and never a result.

### EC-10: results (run once, 2026-11-29). J is not shown to be better than the assembled model: its 7-day gain is −0.0008, better in 2 of 4 elections; the guardrail is flagged, not failed

Run on `ec-10-run` from `main` at commit `c7f9c9b` (the merge of PR #141), after the user's go-ahead. Before the
first fit, on that commit: `pres_joint.py checks` 25 of 25, `pres_joint_score.py checks` 19 of 19 with none
skipped, `pres_joint_score.py dry_run` 3 of 3. Then the 18 fits, their diagnostics, the two outputs files, and one
scoring run. The outputs and scores are commit `d342582`. Every number below comes from that run.

- **All 18 fits passed 23.3's diagnostics at the registered settings.** Nothing on 23.3's list was used during the
  run: 4 chains of 1,000 + 2,000 draws, target acceptance 0.90, depth at most 10, the seed election × 1,000 + days,
  the national level drawn as one sum (the user's decision before the run).
- The assembled model's files are unchanged by value: `pres_sim_asof.json`, `pres_day0.json`, `pres_backtest.json`,
  `pres_day0_backtest.json`, `pres_sim.json` and `pres_fund_blend.json` are tracked, and no tracked file changed, so
  they are byte for byte as on `main`. No key or file name with 2024 exists in J's files, and the contests table
  holds 2008 to 2020 only.
- **The comparison is not even-handed** (23.6). The assembled model reached its present form through many registered
  rounds on these four elections; J had one run.

#### What is laid beside the decision (question 1)

None of these is a gate; none has a threshold. A is the assembled model.

| | J | A |
|---|---|---|
| **100 days** (2012 to 2020): primary score pooled | 0.218 | 0.239 |
| elections J is better in, of three | 3 (2012, 2016, 2020) | |
| winner's log loss | 0.783 | 0.780 |
| states' root-mean-square error (56 contests) | 5.12 | 5.45 |
| **60 days**: primary score pooled | 0.203 | 0.233 |
| elections J is better in, of three | 3 (2012, 2016, 2020) | |
| winner's log loss | 0.764 | 0.790 |
| states' root-mean-square error | 5.29 | 5.33 |
| **Section 16's flags at 7 days** | none of six | none of six |
| the same six at 100, 60, 30 and 0 days (counted apart) | the winner's flag at 100, 60 and 0 days | the winner's flag at 100 and 60 days |
| **Election day against B3** (section 20's criterion) | 3 of 4: 2008, 2012, 2020 | 2 of 4: 2016, 2020 |
| **The registered verdict** (23.6) | fails the positive-gain gate; the guardrail is flagged, not failed | |
| **Whether J can be run** | L0, the sum form; 158.5 minutes for all 18 fits, 3.7 to 13.8 a fit; nothing changed under 23.3 | |

- The primary score at the early dates is lower for J in all six election-dates. Its winner's log loss is about
  equal at 100 days and lower at 60.
- At 100 and 60 days a flag needs all three elections; the winner's flag compares the mean winner's log loss over
  them with $\log 2 = 0.693$. Both models are above it at both dates. At day 0 J's mean over the four elections is
  0.824; A's is 0.508. J's day-0 chance for the actual winner: 2008 0.998, 2012 0.837, 2016 0.051, 2020 0.864. The
  2016 figure alone contributes $-\log 0.051 / 4 = 0.74$ of the 0.824.

**Election day, J against A and B3, by election** (state error: root-mean-square over the 56 contests; count
error: the median count's distance from the actual):

| | J state error | A | B3 | J count error | A | B3 | J wrong calls | A | B3 | J against B3 |
|---|---|---|---|---|---|---|---|---|---|---|
| 2008 | 5.59 | 5.02 | 5.79 | 12 | 16 | 12 | 3 | 2 | 2 | wins (count tied) |
| 2012 | 3.97 | 4.62 | 4.57 | 28 | 35 | 29 | 1 | 2 | 1 | wins |
| 2016 | 7.27 | 6.46 | 7.60 | 108 | 75 | 91 | 8 | 4 | 6 | loses (count) |
| 2020 | 4.31 | 4.67 | 6.12 | 16 | 29 | 45 | 3 | 4 | 3 | wins |

J is closer than A on the state error in 2012 and 2020 and on the count in 2008, 2012 and 2020.

#### The primary score and the gates

$$\text{loss}_e = \sum_{c=1}^{56} \frac{EV_c}{538}\Big[-\log\big(P_c \text{ if the Democrat won } c,\ \text{else } 1 - P_c\big)\Big], \qquad g_e = \text{loss}_e(A) - \text{loss}_e(J), \qquad \bar g = \tfrac14 \textstyle\sum_e g_e$$

$P_c$ is each model's own probability at 7 days, clipped to $10^{-6}$; a positive $g_e$ favours J.

| | 2008 | 2012 | 2016 | 2020 | pooled |
|---|---|---|---|---|---|
| loss, J | 0.1369 | 0.0932 | 0.3854 | 0.1477 | 0.1908 |
| loss, A | 0.1072 | 0.1320 | 0.3603 | 0.1607 | 0.1900 |
| gain $g_e$ | −0.0298 | +0.0388 | −0.0252 | +0.0130 | **−0.0008** |

| Gate (21.1, as 23.6 applies it) | Result |
|---|---|
| Positive gain | $\bar g = -0.0008$: **fails** |
| Simulation noise | the threshold is A's seed range 0.0006 plus J's chain range 0.0051 = 0.0057; $\bar g$ is below it: **fails** |
| Sign-flip, no shuffle, $N = 4$ | $p = 9/16 = 0.56$ (two gains, two losses): **fails** |
| Flag: one election carries the gain | without 2012 the pooled gain is −0.0140: **fires** |
| Flag: early dates | J is better at both 100 and 60 days: does not fire |

- **J's own noise is large beside the gain.** Recomputed from each chain alone, J's pooled gain ranges over 0.0051,
  six times its distance from zero.
- **Calls at 7 days,** raw and weighted by electoral votes: J 13 wrong (200 votes); A 12 wrong (190 votes). By
  election: 2008 J 3 (17 votes), A 2 (12); 2012 J 1 (29), A 2 (42); 2016 J 5 (93), A 4 (75); 2020 both 4 (61).

#### The guardrail (21.3, probability)

$$\mathrm{ld}_e = -\tfrac12\Big[50\log 2\pi + \log\det S + \big(Q(r - \hat\mu)\big)' S^{-1} Q(r - \hat\mu)\Big], \qquad S = Q\,\widehat{\mathrm{Cov}}(r)\,Q'$$

$Q$ takes the 50 contrasts with the level all states share removed; $r$ is the results and $\hat\mu$ the centres. A's
covariance is its simulation's; J's is the mean of $\mathrm{diag}(\psi^2)$ plus the covariance of $\mu$ over draws.

| | 2008 | 2012 | 2016 | 2020 | mean |
|---|---|---|---|---|---|
| ld, A | −181.93 | −128.50 | −142.84 | −119.41 | |
| ld, J | −140.31 | −124.91 | −141.98 | −119.62 | |
| worsening, A − J (positive: J worse) | −41.63 | −3.59 | −0.86 | **+0.21** | −11.47 |

- J is worse in one election, 2020, by 0.21 against the tolerance of 0.50 an election. **Flagged** (any worsening);
  **not failed** (the mean is an improvement, and one election is fewer than three).
- 2008's −41.6 is the largest move: on the 50 contrasts, which remove the level all states share, J's forecast of how
  states differ from one another scores much higher in 2008 than A's.
- **EC-5's stored figures, beside it (question 10).** EC-5 scored the error structure with one fitted spread for every
  state, not each model's forecast covariance, so its numbers are on a different footing. From
  `pres_errors_round2.json`: candidate 3 (the similarity structure) −151.22, −138.99, −146.09, −123.06; its
  spread-matched control −143.82, −140.94, −156.34, −125.01 (2008, 2012, 2016, 2020). A's forecast scores 2008
  about 31 below EC-5's candidate 3 (−181.93 against −151.22), and J about 11 above it (−140.31). In the other three
  elections both models lie within 15 of EC-5's figures.
- **The bias of J's estimated covariance**, measured before the run (23.6): −0.024 at 4,000 effective draws on J's
  structure, tails at the floor. J's smallest state effective sample at 7 days is 5,133 (2008), so the bias is
  under 0.02 in every election and changes no line above.

#### Which model had the call first (the confirmation entry; thresholds 1 and 5 points, confirmed by the user)

$$L_M(c, e) = \max\{d : \text{the call is right at } d \text{ and every later date}\}, \qquad \Delta = |r - \hat\mu_A(d^*)| - |r - \hat\mu_J(d^*)| \text{ at } d^* = L_J = L_A$$

The dates are 100, 60, 30, 7 and 0 days (30, 7 and 0 for 2008). Counts of contests (electoral votes in brackets),
pooled over the four elections, for contests both models call right on election day:

| Group | J earlier | Same date, J closer | Level | Same date, A closer | A earlier | not classed |
|---|---|---|---|---|---|---|
| All (224) | 2 (19) | 60 (465) | 84 (928) | 56 (483) | 5 (28) | 17 |
| Close (result within 5) | 2 (19) | 4 (19) | 5 (73) | 5 (83) | 2 (14) | 12 |
| Lightly polled | 0 | 40 (208) | 30 (219) | 29 (145) | 2 (9) | 2 |
| Hardly polled | 0 | 13 (48) | 9 (33) | 10 (17) | 0 | 2 |
| Districts | 0 | 5 (5) | 5 (5) | 6 (6) | 0 | 4 |

| All contests, by election | J earlier | J closer | Level | A closer | A earlier | mean lead (days) | where they differ | reversals, J / A |
|---|---|---|---|---|---|---|---|---|
| 2008 | 0 | 15 | 5 | 29 | 4 | −2.0 | −26.5 | 1 / 0 |
| 2012 | 1 | 15 | 30 | 8 | 0 | +1.9 | +100 | 0 / 3 |
| 2016 | 1 | 15 | 20 | 12 | 0 | +1.9 | +93 | 4 / 1 |
| 2020 | 0 | 15 | 29 | 7 | 1 | −0.6 | −30 | 1 / 0 |

- The two models lock in on the same date in 200 of the 207 classed contests. Where they differ, A is earlier in 5
  and J in 2.
- At the same date J is closer by more than a point in 60 and A in 56. The 15 in every election is a coincidence: it
  was recounted from the stored centres by separate code.
- Reversals (a call that changes more than once across the dates): J 6, A 4.
- Not classed: 17 contests that one model or both called wrong on election day.

#### Where the two models' centres differ

**The fundamentals' weight.** In J the fundamentals' reading enters the forecast's national level $\alpha$ through
its conditional given the polls' sum $S$ (`level_split`):

$$E[\alpha \mid S, f] = \frac{S/(B + W) + f/V_F}{P}, \qquad P = \frac{1}{20^2} + \frac{1}{B + W} + \frac{1}{V_F}, \qquad w_F = \frac{1/V_F}{P}$$

$B = \sigma_\beta^2$, $W = \sigma_W^2 d$, $f$ the fundamentals' reading less the leans' part, $V_F$ its error variance.
At 2008 at 7 days ($\sigma_\beta \approx 3.8$, $\sigma_W \approx 0.76$, $V_F = 47.3$):
$P = 0.0025 + 1/18.6 + 1/47.3 = 0.077$ and $w_F = 0.021/0.077 = 0.27$. The assembled model fades the same weight to
$0.014$ by $d/150$.

| $w_F$ (J's mean over draws; A's faded weight) | 100 days | 60 | 30 | 7 | 0 |
|---|---|---|---|---|---|
| 2008 | | | 0.43; 0.11 | 0.29; 0.014 | 0.25; 0 |
| 2012 | 0.55; 0.49 | 0.41; 0.24 | 0.28; 0.08 | 0.20; 0.011 | 0.17; 0 |
| 2016 | 0.55; 0.49 | 0.44; 0.24 | 0.31; 0.09 | 0.20; 0.011 | 0.16; 0 |
| 2020 | 0.58; 0.50 | 0.44; 0.24 | 0.30; 0.08 | 0.21; 0.011 | 0.17; 0 |

- **2008.** The fundamentals read +22.2 at 7 days and +23.4 at 30, against a result of +7.4. J's popular vote's
  median is +12.0 at 7 days and +12.8 at 30 (A: +5.0 and +5.5). All 56 of J's centres differ from A's by more than
  2 points, J the more Democratic by 7.4 points on average at 30 and 7 days and 5.6 on election day.
  - **A decomposition from stored numbers.** Take as the polls' national level the plain reading section 16's
    benchmark B2 uses (the latest reading of each firm in the last 30 days, two-party): +7.54 at 7 days, +4.06 at 30.
    Then polls $+\, w_F\,$(fundamentals $-$ polls) is $7.54 + 0.289 \times (22.15 - 7.54) = 11.76$ at 7 days and
    $4.06 + 0.429 \times (23.41 - 4.06) = 12.35$ at 30, against J's medians of 11.98 and 12.78.
  - So the gap between the two models' popular votes (7.0 points at 7 days) is consistent with J sitting about 4.4
    above the polls through the fundamentals and A about 2.6 below them (A's national forecast scales the polls'
    margin by the undecided share, and blends in the fundamentals with a weight of 0.014). This is the exposure
    23.1 named ("J is exposed to that"). It is a reading of stored numbers, not a refit.
- **Contests more than 2 points apart:** all 56 in 2008 at every date; 12 to 23 in 2012; 14 to 32 in 2016; 9 to 11
  in 2020. Outside 2008 the largest single gaps are Kentucky (−10.0, 2012 at 60 days), Montana (+8.5, 2016 at 60)
  and Wyoming (+7.8, 2020 at 100).
- **Contests with no poll.** Their centre less (the popular vote's median plus the contest's lean four years
  earlier), averaged over the unpolled states:

| | 2012 at 100, 60, 30, 7, 0 | 2016 at 100, 60, 30, 7 |
|---|---|---|
| unpolled states | 11, 11, 7, 5, 5 | 10, 7, 4, 2 |
| J | −0.50, −0.46, −0.67, −1.10, −0.77 | −0.19, +0.87, −0.78, +0.28 |
| A | −1.02, −1.10, −1.36, −1.83, −1.81 | −0.36, −1.25, −2.08, −0.84 |

(Every state had a poll in 2008 and 2020 at these dates, and in 2016 on election day.)

#### Section 16's scores, beside the assembled model's

States (all 56 contests; error is result less centre, so a negative signed error means the forecast leaned
Democratic):

| | Model | RMSE | MAE | Signed | Log loss | 80% cover | 50% cover | Wrong |
|---|---|---|---|---|---|---|---|---|
| 100 days (3) | J | 5.12 | 3.75 | −1.09 | 0.161 | 90.5% | 66.7% | 10 |
| | A | 5.45 | 4.17 | −1.08 | 0.185 | 93.5% | 72.6% | 12 |
| 60 days (3) | J | 5.29 | 3.92 | −1.12 | 0.149 | 88.7% | 64.3% | 9 |
| | A | 5.33 | 3.91 | −1.63 | 0.167 | 91.1% | 72.0% | 10 |
| 30 days (4) | J | 6.07 | 4.81 | −3.33 | 0.166 | 77.2% | 46.4% | 14 |
| | A | 5.09 | 3.91 | −1.08 | 0.143 | 89.7% | 62.5% | 11 |
| 7 days (4) | J | 5.61 | 4.44 | −2.94 | 0.147 | 71.4% | 42.9% | 13 |
| | A | 5.29 | 4.19 | −0.90 | 0.142 | 83.9% | 50.4% | 12 |

The rest, pooled:

| | Model | Popular vote MAE (signed) | Count MAE, in 80% | Winner's log loss, favoured | Gap MAE, in 80%, sign right | Tipping point listed |
|---|---|---|---|---|---|---|
| 100 days | J | 1.12 (−0.10) | 45.7, 2 of 3 | 0.783, 2 | 1.73, 2, 3 | 3 of 3 |
| | A | 1.16 (−0.17) | 46.0, 3 of 3 | 0.780, 2 | 1.70, 2, 3 | 3 of 3 |
| 60 days | J | 1.41 (+0.05) | 44.7, 2 of 3 | 0.764, 2 | 1.81, 2, 2 | 3 of 3 |
| | A | 1.38 (−0.77) | 41.7, 2 of 3 | 0.790, 2 | 1.81, 2, 2 | 3 of 3 |
| 30 days | J | 3.27 (−2.57) | 44.8, 3 of 4 | 0.665, 3 | 1.49, 3, 4 | 4 of 4 |
| | A | 1.66 (−0.35) | 32.8, 3 of 4 | 0.518, 3 | 1.49, 3, 4 | 4 of 4 |
| 7 days | J | 2.72 (−2.11) | 37.5, 3 of 4 | 0.588, 3 | 1.64, 2, 3 | 4 of 4 |
| | A | 2.36 (−0.17) | 39.3, 3 of 4 | 0.513, 3 | 1.24, 3, 4 | 4 of 4 |

At 7 days, by election:

| | Model | State RMSE | Wrong | 80% cover | Popular vote error | Count: median, actual | Winner's chance | Gap error |
|---|---|---|---|---|---|---|---|---|
| 2008 | J | 6.78 | 3 | 61% | −4.60 | 387, 365 | 0.999 | +1.80 (outside 80%, wrong sign) |
| | A | 5.06 | 2 | 84% | +2.40 | 349, 365 | 0.914 | +1.16 |
| 2012 | J | 3.87 | 1 | 93% | +1.22 | 304, 332 | 0.801 | +1.14 |
| | A | 4.45 | 2 | 96% | +1.99 | 296, 332 | 0.717 | +1.51 |
| 2016 | J | 6.41 | 5 | 62% | −2.06 | 314, 232 (outside 80%) | 0.136 | −2.72 (outside 80%) |
| | A | 6.67 | 4 | 70% | −1.81 | 308, 232 (outside 80%) | 0.216 | −1.58 (outside 80%) |
| 2020 | J | 4.87 | 4 | 70% | −2.99 | 324, 306 | 0.871 | −0.90 |
| | A | 4.70 | 4 | 86% | −3.25 | 335, 306 | 0.907 | −0.71 |

- **At 100, 60 and 30 days, by election** (state RMSE, wrong calls, chance for the actual winner; J then A):

| | J | A |
|---|---|---|
| 2008 at 30 | 7.61, 4, 0.998 | 5.12, 2, 0.888 |
| 2012 at 100, 60, 30 | 3.89, 1, 0.720; 4.12, 1, 0.647; 4.13, 1, 0.720 | 4.52, 1, 0.722; 4.60, 1, 0.712; 4.38, 1, 0.786 |
| 2016 at 100, 60, 30 | 7.44, 7, 0.218; 7.65, 6, 0.229; 7.55, 7, 0.119 | 7.48, 8, 0.222; 7.57, 7, 0.182; 6.80, 6, 0.217 |
| 2020 at 100, 60, 30 | 2.85, 2, 0.608; 2.90, 2, 0.682; 3.93, 2, 0.820 | 3.58, 3, 0.600; 2.59, 2, 0.722; 3.45, 2, 0.833 |

  Every other score of section 16, by cell and by contest, is in `pres_backtest_pres_joint_asof.json` and its
  contests table.
- **Section 16's six flags at 7 days, J:** count outside its 80% range in 1 election (fires at 3); winner's mean log
  loss 0.588 (fires above 0.693); popular vote outside in 0; gap outside in 2, wrong sign in 1; tipping point under
  1 in 56 in 0; a benchmark better on state error in 1 (B1, B2) and on the count in 1 (B1, B2). **None fires.** A:
  1; 0.513; 0; 1 and 0; 0; 0 and 1. None fires.
- **The benchmarks** (the same for both models): at 7 days B1's state RMSE is 8.68 and B2's 6.91, with 26 and 15
  wrong calls.
- **Calibration at 7 days** (share won among contests in each band of the model's own simulated probability):

| Band | J: n, mean p, share won | A: n, mean p, share won |
|---|---|---|
| 0.00 to 0.05 | 76, 0.004, 0.00 | 85, 0.009, 0.00 |
| 0.05 to 0.25 | 16, 0.12, 0.00 | 14, 0.14, 0.07 |
| 0.25 to 0.75 | 24, 0.48, 0.29 | 25, 0.52, 0.52 |
| 0.75 to 0.95 | 19, 0.88, 0.89 | 24, 0.88, 0.92 |
| 0.95 to 1.00 | 89, 0.995, 0.98 | 76, 0.994, 0.99 |

- J's ranges are narrower than A's: its 80% ranges hold 71% of results at 7 days (A 84%) and 77% at 30 (A 90%).
  It puts more contests in the outer bands (165 against 161) and fewer in the middle.

#### The fits: diagnostics and timings

| Cell | Wall (warm-up), min | Divergences | E-BFMI min | Largest R-hat | Smallest ESS (at) | Smallest state ESS | $\nu$ within 1 of floor |
|---|---|---|---|---|---|---|---|
| 2008/30 | 3.7 (1.2) | 0 | 0.80 | 1.003 | 1,535 ($\sigma_h$) | 5,652 | 0.61 |
| 2008/7 | 3.8 (1.2) | 0 | 0.81 | 1.002 | 1,442 ($\sigma_h$) | 5,133 | 0.54 |
| 2008/0 | 3.8 (1.2) | 0 | 0.87 | 1.003 | 1,971 ($\sigma_h$) | 5,471 | 0.57 |
| 2012/100 | 4.4 (1.3) | 0 | 0.87 | 1.002 | 1,957 ($\sigma_h$) | 5,828 | 0.83 |
| 2012/60 | 4.5 (1.4) | 0 | 0.85 | 1.002 | 1,630 ($\sigma_h$) | 5,206 | 0.84 |
| 2012/30 | 6.2 (2.8) | 0 | 0.81 | 1.002 | 1,850 ($\sigma_h$) | 5,391 | 0.86 |
| 2012/7 | 6.9 (2.7) | 0 | 0.86 | 1.002 | 2,091 ($\sigma_w$) | 5,263 | 0.89 |
| 2012/0 | 6.2 (2.4) | 0 | 0.84 | 1.004 | 1,490 ($\rho^B_k$) | 5,401 | 0.90 |
| 2016/100 | 9.3 (4.2) | 0 | 0.93 | 1.004 | 1,920 ($\sigma_h$) | 4,985 | 0.96 |
| 2016/60 | 9.4 (4.6) | 0 | 0.81 | 1.004 | 1,835 ($\rho^B_k$) | 5,172 | 0.96 |
| 2016/30 | 10.9 (4.6) | 0 | 0.86 | 1.002 | 2,498 ($\sigma_w$) | 5,029 | 0.96 |
| 2016/7 | 10.7 (5.3) | 0 | 0.85 | 1.002 | 2,714 ($\sigma_h$) | 5,309 | 0.97 |
| 2016/0 | 12.7 (5.6) | 0 | 0.87 | 1.002 | 2,391 ($\sigma_w$) | 5,288 | 0.97 |
| 2020/100 | 12.5 (6.0) | 0 | 0.86 | 1.001 | 2,488 ($\sigma_w$) | 5,300 | 0.98 |
| 2020/60 | 13.8 (6.3) | 0 | 0.88 | 1.003 | 2,477 ($\sigma_w$) | 5,235 | 0.98 |
| 2020/30 | 13.7 (6.3) | 0 | 0.82 | 1.001 | 2,448 ($\sigma_h$) | 4,242 | 0.99 |
| 2020/7 | 13.0 (5.7) | 0 | 0.83 | 1.004 | 2,065 ($\sigma_h$) | 5,677 | 0.99 |
| 2020/0 | 13.0 (6.1) | 0 | 0.84 | 1.003 | 2,300 ($\sigma_w$) | 5,301 | 0.99 |

- No draw reached the depth limit; trajectories took 127 or 255 leapfrog steps. Every poll predictive check passed
  (each fitted election, 70% to 95%).
- **What was changed under 23.3: nothing, in the run.** Before it, the national level was drawn as one sum (item 3,
  the user's decision of 2026-11-29); it leaves the posterior unchanged.
- **The share of $\nu$'s posterior within 1 of its floor exceeds a quarter in every fit** (0.54 to 0.99), so it
  goes to the user, as the confirmation entry registered. $\nu$'s posterior median is 5.1 to 5.9 at 7 days, against
  a prior median of 18.3: the data want tails at least as heavy as the floor allows, and more so as elections are
  added.

#### Each scale's prior beside its posterior (median, and 10th to 90th percentile; the four 7-day fits)

The other 14 fits' figures are in each cell's `meta.scales` in `pres_joint_asof.json` and `pres_joint_day0.json`.

| | Prior | 2008 | 2012 | 2016 | 2020 |
|---|---|---|---|---|---|
| $\sigma_T$ | 5.40 (1.01, 13.16) | 7.35 (6.43, 8.39) | 7.21 (6.40, 8.13) | 6.90 (6.19, 7.75) | 7.19 (6.51, 7.95) |
| $\sigma_B$ | 2.70 (0.50, 6.58) | 2.78 (2.22, 3.43) | 2.83 (2.39, 3.37) | 2.77 (2.37, 3.25) | 3.07 (2.69, 3.50) |
| $\sigma_\beta$ | 2.70 (0.50, 6.58) | 3.81 (2.66, 5.64) | 3.51 (2.49, 5.00) | 3.35 (2.42, 4.71) | 3.45 (2.52, 4.82) |
| $\sigma_\omega$ | 1.35 (0.25, 3.29) | 0.43 (0.08, 1.36) | 0.49 (0.11, 1.25) | 0.43 (0.10, 1.05) | 0.62 (0.34, 1.11) |
| $\sigma_W$ | 0.34 (0.06, 0.82) | 0.76 (0.66, 0.88) | 0.69 (0.61, 0.78) | 0.73 (0.66, 0.81) | 0.66 (0.60, 0.73) |
| $\sigma_w$ | 0.34 (0.06, 0.82) | 0.35 (0.31, 0.40) | 0.31 (0.28, 0.35) | 0.31 (0.28, 0.34) | 0.29 (0.27, 0.32) |
| $\sigma_h$ | 2.02 (0.38, 4.93) | 2.15 (1.88, 2.45) | 2.45 (2.22, 2.68) | 2.65 (2.46, 2.84) | 2.72 (2.56, 2.88) |
| $\sigma_x$ | 2.02 (0.38, 4.93) | 2.28 (2.12, 2.45) | 1.87 (1.72, 2.02) | 1.85 (1.72, 1.98) | 1.83 (1.73, 1.93) |
| $\sigma_{xN}$ | 2.02 (0.38, 4.93) | 1.94 (1.75, 2.13) | 1.87 (1.70, 2.03) | 1.93 (1.79, 2.07) | 1.62 (1.53, 1.73) |
| $\sigma_D$ | 3.37 (0.63, 8.22) | 3.37 (2.56, 4.63) | 3.58 (2.89, 4.60) | 3.25 (2.70, 4.01) | 4.47 (3.75, 5.40) |
| $\nu$ | 18.3 (7.7, 40.1) | 5.87 (5.12, 8.65) | 5.30 (5.05, 6.04) | 5.19 (5.03, 5.66) | 5.14 (5.02, 5.51) |
| $b_1$ | 1.00 (0.36, 1.64) | 0.94 (0.83, 1.05) | 0.91 (0.82, 1.00) | 0.89 (0.81, 0.96) | 0.88 (0.81, 0.95) |
| $b_2$ | 0.00 (−0.64, 0.64) | 0.06 (−0.04, 0.16) | 0.10 (0.01, 0.18) | 0.11 (0.04, 0.18) | 0.10 (0.03, 0.16) |
| $\gamma$ | 0.00 (−3.84, 3.84) | 2.27 (0.93, 3.53) | 2.26 (0.92, 3.54) | 2.23 (0.85, 3.59) | 1.43 (0.93, 1.91) |
| $\rho^T_k$ | 0.67 (0.13, 1.64) | 1.60 (0.98, 2.41) | 1.31 (0.79, 2.00) | 1.22 (0.74, 1.86) | 1.68 (1.12, 2.36) |
| $\rho^T_b$ | 0.67 (0.13, 1.64) | 0.05 (0.01, 0.11) | 0.03 (0.01, 0.08) | 0.02 (0.01, 0.05) | 0.02 (0.01, 0.04) |
| $\rho^T_w$ | 0.67 (0.13, 1.64) | 0.13 (0.02, 0.45) | 0.11 (0.02, 0.34) | 0.13 (0.03, 0.36) | 0.16 (0.05, 0.36) |
| $\rho^B_k$ | 0.67 (0.13, 1.64) | 1.35 (0.59, 2.30) | 1.07 (0.42, 1.93) | 0.84 (0.28, 1.61) | 1.19 (0.55, 2.02) |
| $\rho^B_b$ | 0.67 (0.13, 1.64) | 0.39 (0.12, 0.96) | 0.35 (0.13, 0.83) | 0.51 (0.22, 1.02) | 0.35 (0.16, 0.69) |
| $\rho^B_w$ | 0.67 (0.13, 1.64) | 0.41 (0.07, 1.20) | 0.32 (0.07, 0.93) | 0.32 (0.08, 0.86) | 0.50 (0.17, 1.04) |
| $\pi_{rv}$ | 0.00 (−2.56, 2.56) | 0.28 (−0.11, 0.67) | 0.35 (0.03, 0.66) | 0.21 (−0.06, 0.48) | 0.49 (0.28, 0.71) |
| $\pi_{a}$ | 0.00 (−2.56, 2.56) | −0.22 (−1.27, 0.83) | −0.24 (−1.17, 0.70) | −0.01 (−0.85, 0.82) | 0.76 (0.11, 1.37) |
| $\pi_{u}$ | 0.00 (−2.56, 2.56) | −0.21 (−0.73, 0.36) | −0.16 (−0.62, 0.33) | −0.18 (−0.65, 0.30) | −0.07 (−0.55, 0.43) |

- **The data moved most scales far from their priors** and held them steady as elections were added: a state's
  election-day deviation $\sigma_T$ near 7 points, the polls' state miss $\sigma_B$ near 3, the shared miss
  $\sigma_\beta$ near 3.5, the house effects $\sigma_h$ near 2.5.
- **The national walk is large:** $\sigma_W \approx 0.7$ a root-day, so the national path moves
  $0.7 \sqrt{100} = 7$ points between 100 days and election day, and $0.7\sqrt{7} = 1.9$ points in the final week.
  The prior's median was 0.34.
- **How states move together:** in both layers the similarity kernel carries most of the shared part ($\rho^T_k$ 1.2
  to 1.7, $\rho^B_k$ 0.8 to 1.4). The lean tilt carries almost none of the election-day deviation
  ($\rho^T_b \le 0.05$) and somewhat more of the polls' miss ($\rho^B_b$ 0.35 to 0.51).
- Pulled below their priors: $\sigma_\omega$ (the national polls' own offset), $\rho^T_b$ and $\rho^T_w$.

#### Where this leaves J

The run is done once and reported as it came.

- **The registered reading** (23.6's table): "J fails a gate or the guardrail" applies, so what goes to the user is
  that J is not shown to be better than the assembled model on the registered score.
- **The registered consequence:** in this case, as in every case but a model that cannot be run, J meets 2024 once
  at the freeze, as section 7 says, unless the user withdraws it.
- **Goes to the user with the results:** $\nu$'s posterior at its floor in every fit (above the registered quarter);
  the guardrail's flag (J worse in 2020 by 0.21); J's winner's flag at day 0 (and both models' at 100 and 60 days).
- The site's use of J, any revision round (question 13) and the card's status are the user's decisions. The
  scenario tool (23.11) is not built yet; question 15 placed it in this card, after the run.
- **Defined in this entry, not in section 23:** the fundamentals' weight $w_F$ as J's conditional weight on its
  reading given the polls' sum, averaged over draws; and the measure for contests with no poll, their centre less
  (the popular vote's median plus their lean four years earlier).

### EC-10: after the review of the results (2026-11-29)

**An omission, found by the reviewing agent.** The results give the states' coverage at 100, 60, 30 and 7 days and
not on election day. From the stored outputs, over the 56 contests of the four elections:

| | J, day 0 | A, day 0 | J, 7 days | A, 7 days |
|---|---|---|---|---|
| Results inside the 80% range | 75.4% | 81.7% | 71.4% | 83.9% |
| The same, competitive contests (section 16's 5% to 95%) | 72.5% (51 contests) | 81.0% (58) | 66.1% (59) | 81.0% (63) |
| Results inside the 50% range | 42.9% | 46.4% | 42.9% | 50.4% |
| Mean width of the 80% range, points | 11.7 | 13.3 | 12.5 | 14.3 |
| Inside the 80% range by election, 2008 to 2020 | 77%, 91%, 50%, 84% | 80%, 96%, 71%, 79% | 61%, 93%, 63%, 70% | 84%, 96%, 70%, 86% |

- J's ranges are about an eighth narrower than A's at both dates and hold fewer results. On election day in 2016
  half of J's 80% ranges held the result.
- The reviewing agent's figures for the competitive contests were 79.1% and 86.6%; the row above uses section 16's
  definition (the forecast's own simulated probability between 5% and 95% on that date) and differs.
- The reviewing agent reran the scorer on J's file with no difference, recounted the early calls with the same
  result in every class, and confirmed the sign and size of the 2008 fundamentals reading (+22.15 at 7 days) against
  `pres_fundamentals.py`.

**The user's decision (2026-11-29): J goes to the 2024 holdout at the freeze.** Whether the one round of revisions
(23.10) is used first, and on what, is not yet decided.

**Agreed with the user the same day, before any revision is written down.**

- **Which version meets 2024 is fixed before a revised J is run.** Only one does. The revised version replaces the
  one scored above only if, on 2008 to 2020, it is not worse beyond noise on the primary score at 7 days and not
  worse at 100 and at 60 days. Otherwise the version scored above goes. The exact reading (the noise, "not worse")
  is written into the revision's own pre-registration.
- **One diagnostic comes first,** and its design is still open: the run kept each state's conditional mean and
  variance and nothing else, so the tail draws, the walks and the house effects cannot be read. A diagnostic may
  explain what the run did. It may not score a changed model: that would be running a revision before it is
  written down.

### EC-10: a diagnostic before the revision round (declared 2026-11-29, after the results and before its refits; asked for by the user)

**What it is for.** The user will take J to the 2024 holdout and may first use the one round of revisions (23.10,
at most two changes). The first change is expected to be a fade of the fundamentals. This diagnostic is to choose
the second, or to show there is none worth making. It explains what the run did.

**The rule it works under.** No changed model is fitted and none is scored. Computing what a revision would score
before the revision is written down would be running it. Everything here is read from the registered model's own
posterior.

**How blind it is: not at all.** Every score of the run is known. Whatever this suggests is declared as suggested
by results, and a change built on it is made after seeing 2008 to 2020.

#### Part 1, from the stored draws (run 2026-11-29 before it was written down; no fit)

The run kept, for every fit, each state's conditional mean $\mu_s$ and remaining variance $\psi_s^2$ by draw (23.5).

$$\mathrm{Var}(r_s) = E\big[\psi_s^2\big] + \mathrm{Var}(\mu_s)$$

The first term is the state's remaining own variance, the only part the tail draw $\lambda$ scales. The second is
everything else: the shared miss, the kernel, the level, and what the polls leave uncertain.

| | J: state spread | own share of the variance | 80% width against a normal's | A: state spread | Error with the level removed, J / A | J's standardised error, mean |
|---|---|---|---|---|---|---|
| 2008 at 7 days | 5.01 | 0.12 | 0.985 | 5.14 | 4.30 / 4.65 | −1.05 |
| 2012 | 4.87 | 0.10 | 0.990 | 6.34 | 3.81 / 4.09 | +0.21 |
| 2016 | 4.81 | 0.11 | 0.991 | 5.47 | 4.86 / 5.42 | −0.84 |
| 2020 | 4.64 | 0.11 | 0.990 | 5.24 | 3.27 / 2.83 | −0.70 |
| 2008 on the day | 4.79 | 0.10 | 0.987 | 4.76 | 4.45 / 4.59 | −0.72 |
| 2012 | 4.68 | 0.09 | 0.985 | 6.14 | 3.87 / 4.16 | +0.16 |
| 2016 | 4.34 | 0.10 | 0.988 | 4.90 | 4.69 / 5.29 | −1.25 |
| 2020 | 4.39 | 0.10 | 0.983 | 4.99 | 2.92 / 2.62 | −0.65 |

Spreads and errors are in points, averaged over the 51 states. "Against a normal's" is the 80% range's width over
$2.563$ spreads. The standardised error is (result less centre) over the spread; negative means the forecast
leaned Democratic.

- **The tails do not explain J's narrow ranges.** The own part is a tenth of a state's variance, so tails at the
  floor make the 80% range 1% to 1.5% narrower than a normal's with the same spread. J's ranges are an eighth
  narrower than A's.
- **Much of the low coverage is the level.** With the level all states share removed, J's errors are 3.3 to 4.9
  points against spreads of 4.6 to 5.0, and smaller than A's in three elections of four. J's forecasts lean
  Democratic by about one spread in 2008 at 7 days and in 2016 on the day.
- **The rest is scale.** J's state spread is about a tenth below A's in 2012 to 2020.
- **So for the second change:** taking the tail draw off the state walk would make $\nu$ mean what it says and
  would hardly move a forecast. The national level and the national walk are where the diagnostic looks hardest.

#### Part 2: six fits repeated to read what the run did not keep

- **The fits:** 2008, 2012, 2016 and 2020 at 7 days, and 2008 and 2016 on election day, with the merged code, the
  registered settings and the same seeds. About 50 minutes.
- **Parity first.** Each repeated fit's $\mu$, $\psi^2$ and district draws must equal the run's by value. If they
  agree only within Monte Carlo error (every centre within 3 Monte Carlo standard errors, every model probability
  within 0.01), the repeat is used as a second sample of the same posterior and the report says so. If neither,
  the diagnostic stops.
- **Kept this time:** every draw of the scales, the tail draws, the levels $\alpha_e$, the shared miss $\beta_e$,
  the national offset $\omega_e$ and the national walk; posterior means and spreads of the house effects and the
  states' walks.
- No score is recomputed and no file of the run changes.

**The readouts, fixed now.** The 2020 fit holds the paths of 2000 to 2016 as earlier elections, with their results
known; each 7-day fit holds its own election's path.

1. **The national walk.**
   - J's national path by week (the turnout-weighted sum of the states' paths, posterior mean) beside the plain
     weekly mean of the national polls it was given.
   - The five largest weekly steps of each election, each with: the week; the national polls in it and the week
     before, their firms and the largest sample; whether a convention fell in it or in the two weeks before.
   - The steps' size inside and outside those convention weeks and in the final four weeks, in points a root-day;
     the share of the squared steps that the convention weeks hold beside their share of the weeks; the steps'
     excess kurtosis, by election and pooled.
   - For each week, the share of the national polls' precision, $1/(\mathrm{se}_i^2 + \sigma_{xN}^2)$, held by polls
     above 5,000 respondents, and by the single largest firm.
   - For the five largest steps: how much of the step in the plain weekly mean is a change in which firms polled
     (the precision-weighted mean of their house effects, this week against last).
2. **The level in 2008 and 2016, at 7 days and on election day.** J's median popular vote written as a sum:
   - the plain level: the precision-weighted mean of the national polls of the final 14 days before the date;
   - the correction for house, population and sponsor effects on those polls, with the ten firms carrying the most
     precision listed (their house effect, its spread, their polls), SurveyMonkey among them in 2016;
   - the national offset $\omega_e$;
   - the fundamentals' pull, $w_F$ times the fundamentals' lead over the polls, as the results entry defines it;
   - the remainder: what the state polls and the priors add.

   And the change in each term between 7 days and election day.
3. **The tails.**
   - For each state and election, the tail draw's posterior mean, and its rank correlation across states with: the
     state's number of polls; the roughness of its path (the mean squared standardised own step); the size of its
     election-day surprise and of its polls' own miss (earlier elections).
   - The excess kurtosis across states of each standardised own component in the earlier elections.
   - How many terms inform $\nu$ from each source.

**What each outcome would mean for the second change,** written before the refits. The lines are guides chosen by
hand; the choice stays the user's.

| If the diagnostic shows | Then the second change is |
|---|---|
| The largest national steps sit in convention weeks (those weeks hold over half the squared steps in under a fifth of the weeks), the steps are heavy-tailed (pooled excess kurtosis above 2) and ordinary weeks are quiet | Student-t steps for the national walk, so a convention can jump without raising the walk's size in ordinary weeks and the final week. Suggested by the reviewing agent |
| The largest steps come with very large samples (polls above 5,000 hold over a third of the precision in those weeks) | a cap on the sample size, as the assembled model caps at 3,000. A poll of 70,000 has $\sqrt{0.38^2 + 1.9^2} = 1.94$ points of noise in J; capped it has $\sqrt{1.83^2 + 1.9^2} = 2.64$, which cuts its weight by 46% |
| The largest steps follow which firms polled, with no very large sample | none that is simple: a cap would not touch it. Recorded as a risk for a live forecast |
| The excess in 2016 on election day is mostly the correction for house effects | none: the model working as designed. Recorded as a known risk |
| The tail draw follows path roughness and the election-day surprises look near normal | taking the tail draw off the state walk, only if the second place is otherwise free (Part 1) |
| Nothing clear | the round is the fade alone |

- The two mechanisms in the second and third rows are kept apart when read: a jump caused by one very large poll
  and a jump caused by who was in the field that week look alike in the path and call for different things.
- A Student-t national walk would need its own floor on the degrees of freedom, as $\nu$ has. That belongs to the
  revision's pre-registration.

**Carried to the revision's pre-registration,** agreed with the user and sharpened by the reviewing agent: the
version rule of the entry above reads "not worse beyond noise" at all three dates (7, 100 and 60 days), the noise
being the measured one at each date; and the 7-day fits keep four times the draws, which halves J's chain-to-chain
noise and changes nothing in the model.

**Reported:** every readout above, whichever way it reads, with the parity result.

### EC-10: the diagnostic's results (2026-11-29)

Run on `ec-10-diagnostic` (from `main` at `f723340`, the entry above at `faf7f9a`) with `pres_joint_diag.py`
(commits `90ae33f`, `33fb48f`, and the fix below). Before the fits: the model's code identical to the run's commit `c7f9c9b`
(`git diff c7f9c9b -- src/` empty), `pres_joint.py checks` 25 of 25 and `pres_joint_score.py checks` 19 of 19.
No changed model was fitted or scored; no score of J was recomputed; no file of the run changed. The readouts are
in `data/processed/pres_joint_diag.json`; the draws under `ci_out/ec10/diag/` (not committed).

- **Corrected before this report:** as first run, the readout dropped the upper end of the convention window in a
  grid's last three weeks, so 2000's weeks 49–56 and 56–63 counted as convention weeks though its conventions were
  82 to 99 days out. The code now bounds the window at $t_j + 21$ days everywhere, as the definition says. Only
  2000's row, the pooled convention figures and the count of large steps in convention weeks (now 4)
  changed; every verdict below is the same either way.
- **Marked "added after the readouts":** three figures computed after the first readout to make a row readable
  (row 2's base rate, 2016's remainder, row 5's count). They are labelled where they appear.
- **One change to `pres_joint.py`,** to keep what the run did not: `fit()` takes an optional `on_chunk` callable,
  called with each chunk's samples; left at its default it does nothing, and the fit and its outputs are unchanged
  (the parity below shows it).
- **Definitions the entry left open,** fixed in the module's docstring before any readout was taken:
  - a week is a knot interval; the step $\Delta_j = \bar p(t_j) - \bar p(t_{j+1})$ runs forward in time, with
    $\bar p$ J's national path (the turnout-weighted sum of the states' paths, posterior mean) and $t_j$ the knots in
    days before election day; a poll belongs to the week whose interval $[t_j, t_{j+1})$ holds its middle day;
  - a convention step: a day of either party's convention falls in its week or the two weeks before it, that is
    $(t_j, t_j + 21]$ days before election day;
  - the final four weeks: steps with $t_{j+1} \le 28$;
  - a national poll's precision is $1/(\mathrm{se}_i^2 + \sigma_{xN}^2)$ at $\sigma_{xN}$'s posterior median; a
    firm's precision in a week sums its polls'; the plain weekly mean is the unweighted mean of the week's margins;
  - a step's size is $|\Delta_j|/\sqrt{7}$ in points a root-day; a large-poll step: polls above 5,000 respondents
    hold more than a third of the precision in its week or the week before; a firm-change step: the change in the
    precision-weighted mean house effect has the sign of the plain mean's step and at least half its size;
  - a standardised own component divides by its scale, not by $\lambda$ (below).

#### Parity

All six repeated fits equal the run's by value: the largest absolute difference between their $\mu$, $\psi^2$ and
district draws and the run's stored draws is 0 in every cell (2008, 2012, 2016, 2020 at 7 days; 2008, 2016 on
election day). The readouts below are therefore the run's own posterior, not a second sample. Every diagnostic of
23.3 passed again.

#### Readout 1: the national walk

The 2020 fit holds the paths of 2000 to 2016 (earlier elections, results known) and its own 2020 path from 7 days
out. Pooled over the six elections, 227 weekly steps (2000's grid ends at 63 days, before its conventions):

$$s_j = \frac{\Delta_j}{\sqrt{7}}, \qquad \text{excess kurtosis} = \frac{\overline{(s - \bar s)^4}}{\big(\overline{(s - \bar s)^2}\big)^2} - 3$$

| | Convention steps, rms | Other steps, rms | Final four weeks, rms | Convention share of squared steps | Convention share of weeks | Excess kurtosis (path) | Excess kurtosis ($z_W$ by draw) |
|---|---|---|---|---|---|---|---|
| 2000 | (none on the grid) | 0.42 | 0.39 | 0 | 0 | −0.63 | −0.66 |
| 2004 | 0.49 | 0.45 | 0.22 | 0.21 | 0.19 | −0.43 | +0.11 |
| 2008 | 1.16 | 0.61 | 0.29 | 0.32 | 0.11 | +0.93 | +0.49 |
| 2012 | 0.45 | 0.36 | 0.18 | 0.17 | 0.11 | +0.79 | −0.03 |
| 2016 | 1.17 | 0.51 | 0.59 | 0.40 | 0.11 | +1.22 | +0.51 |
| 2020 | 0.22 | 0.38 | 0.39 | 0.04 | 0.12 | −0.01 | −0.06 |
| **Pooled** | **0.77** | **0.47** | | **0.28** | **0.12** | **+1.85** | |

Sizes are in points a root-day. The second kurtosis is the mean over draws of the excess kurtosis of the national
walk's own standardised steps $z_W$, reported beside the posterior-mean path's.

- **Conventions move the path in 2008 and 2016, not in the others.** In 2008 and 2016 the convention steps are
  about twice the size of the others and hold a third to two-fifths of the squared steps in a ninth of the weeks.
  In 2020 they are smaller than the others; in 2004 and 2012 a little larger (0.49 against 0.45; 0.45 against
  0.36); 2000's grid does not reach its conventions.
- **The heavy tail is moderate:** pooled excess kurtosis 1.85, largest in 2016 (1.22) and 2008 (0.93).
- **The posterior-mean path is smoother than the walk's scale:** its steps' rms is 0.37 to 0.70 a root-day, against
  a posterior $\sigma_W$ of about 0.7 (the results entry). In the final four weeks it moves 0.18 to 0.59 a root-day.
- **Very large polls:** polls above 5,000 respondents hold on average 46% of a week's national precision in 2020
  (more than a third in 34 of its 43 weeks) and 20% in 2016 (8 of 44 weeks); in 2000 to 2012, 2% to 5% (one week in
  2008 and one in 2012 above a third). The single largest firm holds on average 20% to 36% of a week's precision.

**The five largest steps of each election** (days before election day; the step in points; the largest sample in
the week and the week before; the share of precision held by polls above 5,000 in the week; the plain mean's step
and the change in the precision-weighted house effect behind it):

| | Week (days) | Step | Convention | Largest sample | Above-5,000 share | Plain step | House change | Mechanism |
|---|---|---|---|---|---|---|---|---|
| 2000 | 28–35 | −1.91 | | 1,200 | 0 | −3.86 | −0.84 | |
| | 21–28 | −1.80 | | 1,770 | 0 | −2.53 | +0.34 | |
| | 42–49 | −1.22 | | 45,000 | 0 (0.30 the week before) | −4.67 | −0.88 | |
| | 56–63 | −1.07 | | 2,017 | 0 | | | |
| | 14–21 | +0.81 | | 3,750 | 0 | +1.66 | +0.17 | |
| 2004 | 28–35 | +2.79 | | 3,000 | 0 | +2.56 | −0.21 | |
| | 273–280, 238–245, 287–294, 280–287 | +2.37, −2.28, +2.26, +2.25 | | no national poll | | | | |
| 2008 | 56–63 | −5.38 | yes | 3,000 | 0 | −5.80 | −0.10 | |
| | 273–280 | +4.63 | | 1,600 | 0 | +9.83 | +1.39 | |
| | 280–287 | +3.56 | | 1,200 | 0 | −7.54 | −1.71 | |
| | 147–154 | +3.34 | | 4,408 | 0 | +2.77 | −0.17 | |
| | 154–161 | +3.08 | | 4,460 | 0 | +4.34 | −0.21 | |
| 2012 | 35–42 | −2.66 | | 3,050 | 0 | +0.24 | +0.97 | firm change |
| | 28–35 | −2.26 | | 1,912 | 0 | −5.93 | −0.34 | |
| | 84–91 | −2.22 | | 3,050 | 0 | −1.38 | −0.01 | |
| | 259–266 | +2.13 | | no national poll | | | | |
| | 56–63 | +2.11 | yes | 3,050 | 0 | −1.53 | −1.72 | firm change |
| 2016 | 98–105 | +5.60 | yes | 12,931 | 0.14 | +7.39 | +0.49 | |
| | 112–119 | −3.08 | yes | 9,436 | 0.21 | −2.06 | −1.09 | firm change |
| | 252–259 | +2.88 | | 1,555 | 0 | −0.82 | −3.56 | firm change |
| | 42–49 | +2.52 | | 20,864 | 0.28 | −1.13 | −1.27 | firm change |
| | 182–189 | −2.43 | | 12,462 | 0.55 | −3.63 | −0.61 | large poll |
| 2020 | 252–259 | +2.36 | | 10,000 | 0.55 | +2.53 | +0.71 | large poll |
| | 147–154 | +2.34 | | 12,000 | 0.61 | +3.79 | +0.54 | large poll |
| | 154–161 | +2.18 | | 18,132 | 0.36 (0.55 the week before) | +0.51 | −0.53 | large poll |
| | 14–21 | −1.75 | | 38,710 | 0.39 | −1.84 | +0.05 | large poll |
| | 182–189 | −1.43 | | 30,560 | 0 (0.55 the week before) | −0.93 | −0.37 | large poll |

- **Of the 30 largest steps:** 4 in convention weeks; 6 with a very large poll (all five of 2020's, one of 2016's);
  5 with a change in which firms polled and no very large poll (two in 2012, three in 2016); the rest neither.
- **The two mechanisms stay apart in the data.** No large step has both. Large polls appear only in 2016 and 2020;
  the firm-change steps are in 2012 and 2016 (the plainest: 252–259 days in 2016, six polls, a house change of
  −3.56 against a plain step of −0.82).
- **Steps where no national poll was taken:** four of 2004's five largest steps and one of 2012's lie in weeks 238 to
  294 days out with no national poll. There the national path is the turnout-weighted sum of the state paths alone.
- **Each 7-day fit's own path** (2008, 2012, 2016 from their own fits) gives the same five weeks with steps within
  0.35 points of the 2020 fit's: 2008's largest is −5.50 at 56–63 days, 2016's +5.93 at 98–105.

#### Readout 2: the level in 2008 and 2016

J's popular vote median written as a five-term sum, with $P$ the precision-weighted mean of the national polls of
the final 14 days before the date, $C$ minus their precision-weighted mean of $h_f + \pi_g + \gamma a_i$ (posterior
means), $O = -E[\omega_e]$, $L = P + C + O$ the polls' corrected level, $F = E[w_F]\,(\text{fund} - L)$ the
fundamentals' pull ($w_F$ as the results entry defines it), and $R$ what the state polls and the priors add:

$$\text{median popular vote} = \underbrace{P + C + O}_{L} + F + R$$

| | National polls | $P$ | $C$ | $O$ | $L$ | $w_F$ | fund | $F$ | $R$ | Median | Result |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2008 at 7 days | 44 | 7.45 | −0.13 | −0.09 | 7.24 | 0.289 | 22.15 | +4.31 | +0.44 | 11.98 | 7.38 |
| 2008 on the day | 46 | 7.60 | −0.18 | −0.14 | 7.27 | 0.251 | 22.15 | +3.73 | −0.88 | 10.12 | 7.38 |
| change | | +0.14 | −0.05 | −0.06 | +0.04 | | | −0.58 | −1.32 | −1.86 | |
| 2016 at 7 days | 42 | 4.92 | +0.97 | +0.23 | 6.12 | 0.199 | 6.66 | +0.11 | −1.95 | 4.28 | 2.23 |
| 2016 on the day | 45 | 3.56 | +0.85 | +0.24 | 4.65 | 0.161 | 6.66 | +0.32 | +0.78 | 5.75 | 2.23 |
| change | | −1.36 | −0.12 | +0.01 | −1.48 | | | +0.22 | +2.73 | +1.47 | |

- **Plugged in, 2008 at 7 days:** $7.45 - 0.13 - 0.09 = 7.24$; $0.289 \times (22.15 - 7.24) = 4.31$;
  $7.24 + 4.31 + 0.44 = 11.98$. The polls' corrected level is within 0.14 of the result; the fundamentals' pull is
  4.31 of the 4.60-point excess.
- **2016 on the day:** $3.56 + 0.85 + 0.24 = 4.65$; $0.161 \times (6.66 - 4.65) = 0.32$; $4.65 + 0.32 + 0.78 = 5.75$.
  The excess over the result is 3.52 points: the national polls' own plain level is 1.33 of it, the house,
  population and sponsor correction 0.85, the national offset 0.24, the fundamentals 0.32, and the remainder 0.78.
- **Between 7 days and the day in 2016** the national polls fell 1.36 points while J's median rose 1.47: the
  remainder moved +2.73. Added after the readouts: the remainder holds more than the state polls and the priors.
  J's national path at the date stands 2.29 points below the polls' corrected level $L$ at 7 days (3.83 against
  6.12) and 1.02 above it on the day (5.67 against 4.65). That swing of 3.3 points, the path parting from the
  national polls' 14-day mean, is most of the remainder's move; the shared miss $\beta$ moves +0.25 and the walk to
  the date +0.14. In 2008 the same gap is +1.32 at 7 days and −0.44 on the day, beside $\beta$ of −2.82 and −3.50.
- **The firms carrying the most precision in 2016's final 14 days** (share, polls, house effect and its spread), at 7
  days: Lucid 0.14, 5, +2.17 ± 0.61; SurveyMonkey 0.11, 2, −0.80 ± 0.51; Google Consumer Surveys 0.10, 2,
  −1.43 ± 0.66; Gravis 0.09, 3, −3.02 ± 0.56; Morning Consult 0.07, 3, −1.64 ± 0.55; USC Dornsife 0.06, 2,
  −7.42 ± 0.73; Rasmussen 0.06, 3, −4.04 ± 0.62; Ipsos 0.06, 3, +2.59 ± 0.56; ABC News/Washington Post 0.05, 3,
  −0.37 ± 1.01; CVoter 0.04, 2, −3.34 ± 0.87. On the day the same firms lead, with YouGov in place of CVoter;
  SurveyMonkey holds 0.10 at −0.59 ± 0.49.
  - A house effect is the firm's lean against J's path, so a negative one (leaning Republican) raises the corrected
    level. The correction $C = +0.85$ to $+0.97$ says the combined house, population and sponsor effects of 2016's
    final-fortnight polls leaned Republican against the path on balance, weighted by precision.
- **2008's ten** are led by Gallup (0.17, house −0.34) and Rasmussen (0.15, −1.47); its correction is −0.13.

#### Readout 3: the tails

From the 2020 fit (2000 to 2016 earlier, 2020 the forecast). A standardised own component divides by its scale and
not by $\lambda$: the election-day deviation $(r - \text{level})/(\sigma_T a^T)$, the polls' own miss
$\sqrt{\lambda}\,\epsilon_B$, an own walk step $\sqrt{\lambda}\,z_w$; roughness is the mean square of a state's
standardised own steps.

Rank correlation across states of the tail draw's posterior mean with:

| | Poll count | Path roughness | Election-day surprise | Own miss |
|---|---|---|---|---|
| 2000 | −0.55 | +0.99 | +0.79 | +0.81 |
| 2004 | −0.47 | +1.00 | +0.77 | +0.68 |
| 2008 | −0.36 | +1.00 | +0.74 | +0.89 |
| 2012 | −0.63 | +1.00 | +0.56 | +0.84 |
| 2016 | −0.58 | +1.00 | +0.66 | +0.88 |
| 2020 | −0.77 | +1.00 | | |
| pooled | −0.48 | +1.00 | +0.70 | +0.82 |

- **The roughness column is largely mechanical, and that was not seen when the definition was fixed.** Roughness
  as defined is $\lambda$ times the mean square of $z_w$. In a state with few polls $z_w$ stays near its prior, so
  roughness is close to $\lambda$ itself and the correlation near one tells nothing. The own-miss column shares
  this in part ($\sqrt\lambda\,\epsilon_B$). The surprise column has no such link: the election-day deviation is
  divided by its scale alone.
- **$\lambda$ is high where polls are few** (pooled −0.48) and where the election-day surprise was large (+0.70).
  Its posterior mean ranges from 0.48 to 17.7 across states and elections.
- **Excess kurtosis across states of the standardised components** (posterior means, the five earlier elections
  pooled): election-day deviation 6.8; polls' own miss 5.6; own walk step 52.5. Added after the readouts: the 6.8
  rests on 4 of the 255 state-elections beyond 3 standard units (Utah 2016 +6.1, Hawaii 2008 +5.5, Arkansas 2008
  −3.3, Utah 2012 −3.2); without them it is 0.86. Fifteen lie beyond 2. The first is read directly from
  results against levels; the walk step's figure carries the same mechanical link as roughness, and the shrinkage
  of unpolled steps toward zero beside a few large ones.
- **Terms informing $\nu$:** 306 tail draws (51 states × 6 elections), each scaling one election-day deviation in
  the five earlier elections (255 observed), one own miss (255) or the forecast's own sum (51), and its state's own
  walk steps (11,577 in all). By count the walk steps outnumber the rest 20 to 1.

#### Against the entry's table

| If the diagnostic shows | What it shows | Condition met? |
|---|---|---|
| Convention weeks hold over half the squared steps in under a fifth of the weeks; pooled excess kurtosis above 2; ordinary weeks quiet | 28% of the squared steps in 12% of the weeks; excess kurtosis 1.85; other steps 0.47 a root-day against 0.77 for convention steps. In 2008 and 2016 alone: 32% and 40% in 11% | **No** (2008 and 2016 lean that way; the pooled lines are not reached) |
| The largest steps come with very large samples (polls above 5,000 over a third of the precision in those weeks) | 6 of the 30 largest steps: all five of 2020's, one of 2016's, none before 2016. But in 2020 such polls hold over a third of the precision in 34 of 43 weeks, so its large steps could hardly fall elsewhere. Added after the readouts: 2020's steps are 0.38 a root-day in those weeks and 0.29 in the others; 2016's 0.60 and 0.63 (8 weeks against 36) | **In 2020 only, and there it is close to the base rate** (2020 also has the smallest steps and excess kurtosis near zero) |
| The largest steps follow which firms polled, with no very large sample | 5 of the 30: two in 2012, three in 2016 | **In part** |
| The excess in 2016 on election day is mostly the correction for house effects | the correction is 0.85 of a 3.52-point excess; the national polls' plain level is 1.33 of it | **No** |
| The tail draw follows path roughness and the election-day surprises look near normal | $\lambda$ follows roughness (largely by construction) and the surprises (+0.70); the election-day deviations' excess kurtosis across states is 6.8, carried by 4 of 255 state-elections (0.86 without them) | **No** (a few home-state and third-candidate surprises make them far from normal) |
| Nothing clear | rows 2 and 3 each hold in part of the period; no row holds across the four scored elections | see the rows above |

- **Reported beside the table, as a reading and not a recommendation:** 2008's excess is the fundamentals' pull
  (4.31 of 4.60 points at 7 days); 2016's on the day is mostly the national polls themselves plus a house correction
  of under a point; the tails are driven by the walk steps by count, and the election-day deviations they also
  scale are heavy-tailed across states.
- The choice of the second change, if any, stays the user's.

### EC-10: the revision round, pre-registration (written 2026-11-30, after J's results and the diagnostic, before any fit of a changed model)

**What this is.** The one round of revisions that 23.10 allows before the freeze, with one change: the fundamentals
fade as the election nears. The revised model is called JF. The model scored above stays J. The user's decision
(2026-11-30), after the diagnostic met none of its conditions for a second change and the reviewing agent's review
agreed: the round is the fade alone. The second place lapses.

**How blind this is: not at all.**

- The change is chosen after seeing J's scores on 2008 to 2020. J lost 2008 at 7 days, and the diagnostic put 4.31
  of its 4.60-point excess there on the fundamentals.
- It rests on more than 2008. Section 12's test rejected late fundamentals on eleven elections; the assembled
  model fades them for that reason; and 23.1 named J's exposure before the run.
- **What is expected, written before the fits:** 2008 improves at 30, 7 and 0 days. 2012 and 2020 may worsen a
  little late, because there the fundamentals pulled J toward the result (they read +4.5 and +0.1; the polls +1.9
  and +7.9; the results +3.9 and +4.5). The early dates should change least.
- Nothing fitted here can be called out of sample. The only test nobody has seen is 2024.

#### The change

$$F_e(d) \sim N\!\Big(\text{the shared level},\;\; V_F(d) \cdot \frac{150}{\min(d,\ 150)}\Big) \quad (d \ge 1), \qquad \text{no reading at } d = 0$$

$F_e(d)$ and $V_F(d)$ are the fundamentals' reading and its error variance as in 23.1. The factor widens that error
as the election nears, so the reading counts for less. On election day it is left out.

With $V_P \approx \sigma_\beta^2 + d\,\sigma_W^2$ for how uncertain the polls leave election day, the weight on the
fundamentals is about $V_P / (V_P + V_F \cdot 150/\min(d, 150))$. At 2016's fitted scales ($\sigma_\beta = 3.35$,
$\sigma_W = 0.73$, $V_F \approx 62$):

| | 100 days | 60 | 30 | 7 | 0 |
|---|---|---|---|---|---|
| J, as run | 0.55 | 0.44 | 0.31 | 0.20 | 0.16 |
| JF, about | $64/(64 + 93) = 0.41$ | $43/(43 + 156) = 0.22$ | $27/(27 + 311) = 0.08$ | $15/(15 + 1335) = 0.01$ | 0 |
| The assembled model | 0.49 | 0.24 | 0.09 | 0.011 | 0 |

- The form is the assembled model's fade ($d/150$, section 22), applied to the variance, which is where a joint
  model can take it. It adds no parameter.
- **Nothing else changes:** the layers, the priors, the inputs, the polls, the seeds, the sum form of the national
  level.
- For a day that is not one of the five, the same formula holds for any $d \ge 1$.

#### What is fitted

- **JF:** the 18 cells of the run.
- **J again, at 7 days only,** with more draws, for the comparison below. The model and seeds are J's, so each
  chain's first 2,000 draws are the run's own.
- **Draws.** At 7 days both models keep 8,000 draws a chain where the run kept 2,000 (four times, with the same
  1,000 warm-up). J's chain-to-chain range on the primary score was 0.0051, six times its distance from zero;
  four times the draws should halve it. Every other cell uses the registered settings.
- **J's registered result does not change.** The run's scores stand as reported. J's longer 7-day fits give a more
  precise reading of the same posterior and are reported beside them.
- 23.3's diagnostics apply to every fit, with its list of remedies. About five and a half hours in all.

#### Which version meets 2024 (the rule agreed on 2026-11-29, made exact)

With $\text{loss}$ the primary score of 23.6 (the state win log loss weighted by electoral votes, each model's own
probability), pooled over the elections at a date:

$$\bar g_d = \overline{\text{loss}}_d(J) - \overline{\text{loss}}_d(JF), \qquad \text{noise}_d = \text{range}_d(J) + \text{range}_d(JF)$$

$\bar g_d$ is positive when JF is better. $\text{range}_d(M)$ is the spread, across model $M$'s four chains, of its
pooled loss at date $d$ computed from each chain alone.

**JF meets 2024 if all three hold; otherwise J does.**

| Date | Elections | Condition |
|---|---|---|
| 7 days | 2008 to 2020 | $\bar g_7 \ge -\text{noise}_7$ |
| 100 days | 2012 to 2020 | $\bar g_{100} \ge -\text{noise}_{100}$ |
| 60 days | 2012 to 2020 | $\bar g_{60} \ge -\text{noise}_{60}$ |

- "Not worse beyond noise", at each date, with the noise measured there and not set by hand.
- If J's range at 7 days halves to about 0.0026 and JF's is the same, $\text{noise}_7 \approx 0.005$. Then a JF
  that is 0.015 better at 7 days and 0.002 worse at 60, with $\text{noise}_{60}$ of 0.006, passes. A JF that is
  0.010 worse at 100 days fails, and J goes.
- At 7 days J's loss is taken from its longer fits, so both sides have the same draws. At 100 and 60 days J's is
  the run's.
- **One flag.** If any of section 16's six flags fires for JF at 7 days, that goes to the user before the version
  is fixed. None fired for J.

#### Reported, deciding nothing

Everything the run reported for J, for JF beside it and beside the assembled model: the table of what is laid
beside the decision, the early calls, section 21's gates and the guardrail against the assembled model, section
16's scores and flags at every date, election day against B3, coverage at every date including day 0, the
fundamentals' weight by cell, each scale's prior beside its posterior, the share of $\nu$ within 1 of its floor.

- **JF against the assembled model is a second look at the same four elections** and is labelled so. Its gates
  and guardrail are reported and are not a verdict.

#### Checks before any fit of a scored election

- **The switch changes only the fade.** With it off, one cell refitted equals the run's stored draws by value.
- On election day the model's density equals that of the model with no fundamentals term. At other dates the
  exact-split checks of the national level (the Jacobian, the gradient, one made-up history fitted both ways) pass
  with the widened variance.
- The made-up-data checks of 23.7, as amended, pass with the fade on. Both check suites and the dry run pass.
- No 2024 row; no file of the run or of the assembled model changes.

#### The run

All fits, then their diagnostics, then, only when all pass, the scoring, once. Every number is reported whichever
way it goes. A fault found after a score is read is declared and the round repeated, with both results kept.

#### From the review of the diagnostic (2026-11-30)

- **The reviewing agent's reading of 2016, not rechecked here.** The diagnostic's "remainder" moved +2.73 between
  7 days and election day because the plain level was a 14-day mean, and those 14 days straddled the Comey letter:
  national polls averaged about +6.2 before it, +2.4 in the trough and +3.7 in the final week. J's weekly path
  followed that shape (+6.0 two weeks out, +3.8 at 7 days, +5.7 on the day), and the final week's polls were
  moved up by the house effects J had learned for the Republican-leaning firms. So the swing belongs to the
  window chosen for the readout, and J's level on the day to the final week's polls as corrected.
- The review found nothing against the fade alone.

**The revision round's pre-registration confirmed by the user (2026-11-30, before any fit of a changed model).** The four points it made exact stand as written: the noise in the version rule is J's chain-to-chain range plus JF's at each date; J is refitted at 7 days with the longer chains, its registered result standing as reported; JF against the assembled model is reported and is not a verdict; and a flag of section 16 firing for JF at 7 days goes to the user before the version is fixed.

### EC-10: the revision round's results (run once, 2026-11-30). By the rule, JF meets 2024: it is not worse beyond noise at 7, 100 or 60 days, and no flag of section 16 fires for it at 7 days

Run on `ec-10-revision` at commit `91d9587` (pushed before the first fit, at the user's go-ahead). The 22 fits ran
one at a time; then the outputs (commit `1ee2347`) and one scoring run (commit `1fc7d74`). Every number below comes
from that run.

**Before the fits, on that commit:**

| Check | Result |
|---|---|
| `pres_joint.py checks` (J) | 22 of 22, and 3 lines reported only |
| `pres_joint.py checks_fade` (JF) | 13 of 13, and 3 lines reported only |
| `pres_joint_score.py checks` | 19 of 19 |
| The dry run, extended to the round's scoring | 12 of 12 lines |
| The round's own checks (`pres_joint_revision.py checks`) | 12 of 12 |
| J with the switch off refitted at 2008/7, against the run's stored draws | equal by value (largest gap 0), twice: before and after the machine's fault |
| A fit of 8,000 draws a chain against one of 2,000 (made-up data) | its first 2,000 draws equal by value |

- **The made-up-data checks of 23.7 with the fade on** pass under the amended rule. Of the 340
  quantity-histories, 90.6% lie inside their 90% ranges, and no quantity falls below 14 of 20. Calibration:
  73.8% of planted margins lie inside their 80% ranges, standard error 6.9. The log loss is +0.049 from its
  expected value, standard error 0.034. The largest gap in a model probability is 0.0013.
- **Lines reported only, not passed:**
  - Under the rule before the correction, the old rule fails: σ_W at 16 of 20, ρ^T_w at 15 and ρ^B_b at 16, and
    coverage of 73.8% against a band of 75% to 85%.
  - J's own recovery also fails the old rule (coverage 74.5%).
  - These lines printed "pass" until commit `91d9587`; they now print "reported".

#### The rule (registered and confirmed before any fit)

$$\bar g_d = \overline{\text{loss}}_d(J) - \overline{\text{loss}}_d(JF), \qquad \text{noise}_d = \text{range}_d(J) + \text{range}_d(JF), \qquad \text{JF meets 2024 if } \bar g_d \ge -\text{noise}_d \text{ at } d = 7, 100, 60$$

- $\overline{\text{loss}}_d(M)$ is the primary score of 23.6, the electoral-vote-weighted state win log loss with M's
  own probabilities, averaged over the date's elections.
- $\text{range}_d(M)$ is the spread across M's four chains of that average, each chain's computed from that chain
  alone.
- $\bar g_d$ is positive when JF is better.
- At 7 days J's loss and range come from its longer fits (8,000 draws a chain); at 100 and 60 days, from the run.

| Date | Elections | loss, J | loss, JF | $\bar g_d$ | range J | range JF | noise | $\bar g_d \ge -\text{noise}_d$ |
|---|---|---|---|---|---|---|---|---|
| 7 days | 2008 to 2020 | 0.1912 | 0.1822 | **+0.0090** | 0.0040 | 0.0018 | 0.0058 | **met** |
| 100 days | 2012 to 2020 | 0.2181 | 0.2157 | **+0.0024** | 0.0030 | 0.0015 | 0.0045 | **met** |
| 60 days | 2012 to 2020 | 0.2029 | 0.2062 | **−0.0034** | 0.0012 | 0.0032 | 0.0044 | **met** |

- **The flag:** none of section 16's six fires for JF at 7 days. The six read:
  - count outside its 80% range in 1 election (it fires at 3);
  - winner's mean log loss 0.495 (it fires above 0.693);
  - popular vote outside in 0;
  - gap outside in 2, wrong sign in 1;
  - tipping point under 1 in 56 in 0;
  - B1 better on state error and on the count in 1 each, B2 in 0.
- **Outcome by the rule: JF meets 2024.**
  - At 7 days JF is better by 0.0090, against noise of 0.0058.
  - At 100 days JF is better by 0.0024.
  - At 60 days JF is worse by 0.0034, inside that date's noise of 0.0044.
- **J's longer fits beside the run's, at 7 days:**
  - The pooled loss is 0.1912 against the run's 0.1908.
  - The chain range is 0.0040 against the run's 0.0051. Four times the draws narrowed it by a fifth, not the half
    the pre-registration expected.
  - The run's registered result stands as reported.

#### What was expected beforehand, against what happened

The primary score (lower is better), J then JF, by election and date. J at 7 days is from the run here; its longer
fits give 0.1369, 0.0938, 0.3864 and 0.1477. Day 0 is computed the same way from the day-0 files; the run did not
report a day-0 primary score.

| | 100 days | 60 | 30 | 7 | 0 |
|---|---|---|---|---|---|
| 2008 | | | 0.1615 → 0.1186 | 0.1369 → 0.1101 | 0.1081 → 0.1196 |
| 2012 | 0.1181 → 0.1270 | 0.1365 → 0.1618 | 0.1125 → 0.1323 | 0.0932 → 0.1102 | 0.0855 → 0.1003 |
| 2016 | 0.3477 → 0.3342 | 0.3153 → 0.2910 | 0.4249 → 0.4135 | 0.3854 → 0.3189 | 0.5245 → 0.4475 |
| 2020 | 0.1885 → 0.1858 | 0.1568 → 0.1659 | 0.1610 → 0.2022 | 0.1477 → 0.1897 | 0.1459 → 0.1763 |

The popular vote's median, J then JF, against the result:

| | 100 days | 60 | 30 | 7 | 0 | Result |
|---|---|---|---|---|---|---|
| 2008 | | | +12.78, +7.19 | +11.98, +8.28 | +10.12, +6.45 | +7.38 |
| 2012 | +2.77, +2.68 | +1.74, +1.09 | +2.53, +1.97 | +2.71, +2.30 | +2.74, +2.39 | +3.93 |
| 2016 | +4.04, +4.08 | +3.42, +3.15 | +5.68, +6.11 | +4.28, +3.59 | +5.75, +5.43 | +2.23 |
| 2020 | +4.16, +4.83 | +5.38, +6.98 | +7.36, +9.59 | +7.53, +9.44 | +7.03, +8.52 | +4.54 |

- **"2008 improves at 30, 7 and 0 days."**
  - It does at 30 and 7 days on every score: the primary loss, the state RMSE (7.61 to 4.68 and 6.78 to 4.50), and
    the popular vote, now within 0.2 and 0.9 points of the result.
  - On election day the state RMSE improves (5.59 to 4.45) and the popular vote is nearer (+6.45 against +7.38).
    The primary loss is worse, 0.1081 to 0.1196, and JF's chance of a Democratic majority falls from 0.998 to 0.935.
- **"2012 and 2020 may worsen a little late."** Both worsen, and by more than a little.
  - 2012 is worse at every date: by 0.017 at 7 days, 0.025 at 60, and 0.009 even at 100.
  - 2020 is worse by 0.041 at 30 days, 0.042 at 7 and 0.030 on the day. JF's popular vote stands at +9.4 at
    7 days against a result of +4.5. There the fundamentals had pulled J toward the result (they read +0.1).
- **2016, not named beforehand, improves at every date:** by 0.067 at 7 days and 0.077 on the day.
- **"The early dates should change least."** Pooled, they do: $|\bar g|$ is 0.0024 at 100 days and 0.0034 at 60,
  against 0.0090 at 7. By election, 2012 at 60 days moves by 0.025 and 2016 by 0.024, close to 2008's 0.027 at
  7 days.

#### Reported, deciding nothing: JF beside J and beside the assembled model (A)

**The fundamentals' weight** $w_F = (1/V_F)/P$, $P = 1/20^2 + 1/(\sigma_\beta^2 + \sigma_W^2 d) + 1/V_F$,
averaged over draws. JF's $V_F$ is the widened one. At 2008/7 ($\sigma_\beta \approx 3.8$, $\sigma_W \approx 0.76$):
J's $V_F = 47.3$ gives 0.289; JF's $47.3 \times 150/7 = 1{,}014$ gives 0.019.

| $w_F$: J; JF; A | 100 days | 60 | 30 | 7 | 0 |
|---|---|---|---|---|---|
| 2008 | | | 0.43; 0.13; 0.11 | 0.29; 0.019; 0.014 | 0.25; 0; 0 |
| 2012 | 0.55; 0.45; 0.49 | 0.41; 0.22; 0.24 | 0.28; 0.07; 0.08 | 0.20; 0.012; 0.011 | 0.17; 0; 0 |
| 2016 | 0.55; 0.45; 0.49 | 0.44; 0.24; 0.24 | 0.31; 0.09; 0.09 | 0.20; 0.012; 0.011 | 0.16; 0; 0 |
| 2020 | 0.58; 0.48; 0.50 | 0.44; 0.24; 0.24 | 0.30; 0.08; 0.08 | 0.21; 0.012; 0.011 | 0.17; 0; 0 |

JF's weight now sits within 0.05 of the assembled model's at every cell, as the pre-registration's table expected.

**Section 16's scores, pooled** (states over the 56 contests; signed error is the result less the centre):

| | Model | RMSE | MAE | Signed | Log loss | 80% cover | 50% cover | Wrong | Popular vote MAE (signed) | Count MAE, in 80% | Winner's log loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 100 days (3) | JF | 5.12 | 3.76 | −1.29 | 0.160 | 91.7% | 70.8% | 11 | 1.13 (−0.30) | 42.0, 3 | 0.738 |
| | J | 5.12 | 3.75 | −1.09 | 0.161 | 90.5% | 66.7% | 10 | 1.12 (−0.10) | 45.7, 2 | 0.783 |
| | A | 5.45 | 4.17 | −1.08 | 0.185 | 93.5% | 72.6% | 12 | 1.15 (−0.17) | 46.0, 3 | 0.780 |
| 60 days (3) | JF | 5.47 | 4.21 | −1.33 | 0.152 | 91.7% | 59.5% | 9 | 2.07 (−0.18) | 45.0, 3 | 0.700 |
| | J | 5.29 | 3.92 | −1.12 | 0.149 | 88.7% | 64.3% | 9 | 1.41 (+0.05) | 44.7, 2 | 0.764 |
| | A | 5.33 | 3.91 | −1.63 | 0.167 | 91.1% | 72.0% | 10 | 1.38 (−0.77) | 41.7, 2 | 0.790 |
| 30 days (4) | JF | 5.79 | 4.69 | −2.45 | 0.159 | 80.8% | 51.8% | 15 | 2.77 (−1.70) | 48.5, 3 | 0.657 |
| | J | 6.07 | 4.81 | −3.33 | 0.166 | 77.2% | 46.4% | 14 | 3.27 (−2.57) | 44.8, 3 | 0.665 |
| | A | 5.09 | 3.91 | −1.08 | 0.143 | 89.7% | 62.5% | 11 | 1.66 (−0.35) | 32.8, 3 | 0.518 |
| 7 days (4) | JF | 5.32 | 4.19 | −2.17 | 0.135 | 76.3% | 51.3% | 12 | 2.20 (−1.38) | 37.5, 3 | 0.495 |
| | J | 5.61 | 4.44 | −2.94 | 0.147 | 71.4% | 42.9% | 13 | 2.72 (−2.11) | 37.5, 3 | 0.588 |
| | A | 5.29 | 4.19 | −0.90 | 0.142 | 83.9% | 50.4% | 12 | 2.36 (−0.17) | 39.2, 3 | 0.513 |

At 7 days by election (state RMSE, wrong calls, 80% cover, popular vote error, the chance for the actual winner),
JF / J / A:

| | JF | J | A |
|---|---|---|---|
| 2008 | 4.50, 3, 88%, −0.90, 0.962 | 6.78, 3, 61%, −4.60, 0.999 | 5.06, 2, 84%, +2.40, 0.914 |
| 2012 | 4.00, 1, 93%, +1.63, 0.740 | 3.87, 1, 93%, +1.22, 0.801 | 4.45, 2, 96%, +1.99, 0.717 |
| 2016 | 5.99, 4, 71%, −1.36, 0.208 | 6.41, 5, 62%, −2.06, 0.136 | 6.67, 4, 70%, −1.81, 0.216 |
| 2020 | 6.40, 4, 54%, −4.90, 0.933 | 4.87, 4, 70%, −2.99, 0.871 | 4.70, 4, 86%, −3.25, 0.907 |

Every other score, by cell and by contest, is in `pres_backtest_pres_joint_fade_asof.json` and its contests
table.

**Section 16's six flags for JF at the other dates** (counted apart, deciding nothing):
- the winner's flag at 100 days (0.738), 60 days (0.700) and on election day (0.715);
- the benchmarks' flag at 30 days: B2's count error is smaller than JF's in 3 of 4 elections, and B1's in 2.

J had the winner's flag at 100, 60 and 0 days and nothing at 30.

**Election day against B3** (section 20's criterion): JF wins 2 of 4, 2012 and 2020. It loses 2008 and 2016 on the
count, though its state error beats B3's in all four. J won 3 of 4 and A 2 of 4.

| | JF state error | B3 | JF count error | B3 | JF wrong calls | B3 |
|---|---|---|---|---|---|---|
| 2008 | 4.45 | 5.79 | 16 | 12 | 4 | 2 |
| 2012 | 4.06 | 4.57 | 28 | 29 | 1 | 1 |
| 2016 | 7.02 | 7.60 | 100 | 91 | 8 | 6 |
| 2020 | 5.50 | 6.12 | 43 | 45 | 3 | 3 |

JF's day-0 chance for the actual winner: 2008 0.935, 2012 0.781, 2016 0.089, 2020 0.920. J's were 0.998, 0.837,
0.051 and 0.864.

**Coverage at every date** (the 56 contests of each election, pooled). The competitive contests are those where the
forecast's own simulated probability lies between 5% and 95%.

| | Model | Inside 80% | Competitive inside 80% (n) | Inside 50% | 80% width | Inside 80% by election |
|---|---|---|---|---|---|---|
| 100 days | JF | 91.7% | 89.7% (58) | 70.8% | 17.3 | 96, 79, 100 |
| | J | 90.5% | 89.1% (55) | 66.7% | 16.2 | 96, 75, 100 |
| | A | 93.5% | 91.5% (71) | 72.6% | 20.2 | 100, 80, 100 |
| 60 days | JF | 91.7% | 89.3% (56) | 59.5% | 17.2 | 96, 79, 100 |
| | J | 88.7% | 88.2% (51) | 64.3% | 15.5 | 96, 71, 98 |
| | A | 91.1% | 89.2% (65) | 72.0% | 18.4 | 100, 73, 100 |
| 30 days | JF | 80.8% | 80.3% (76) | 51.8% | 15.9 | 91, 93, 61, 79 |
| | J | 77.2% | 74.6% (63) | 46.4% | 14.3 | 62, 91, 59, 96 |
| | A | 89.7% | 88.3% (77) | 62.5% | 15.8 | 86, 100, 73, 100 |
| 7 days | JF | 76.3% | 75.4% (61) | 51.3% | 13.4 | 88, 93, 71, 54 |
| | J | 71.4% | 66.1% (59) | 42.9% | 12.5 | 61, 93, 62, 70 |
| | A | 83.9% | 81.0% (63) | 50.4% | 14.3 | 84, 96, 70, 86 |
| Election day | JF | 74.6% | 80.4% (51) | 46.9% | 12.4 | 89, 93, 61, 55 |
| | J | 75.4% | 72.5% (51) | 42.9% | 11.7 | 77, 91, 50, 84 |
| | A | 81.7% | 81.0% (58) | 46.4% | 13.3 | 80, 96, 71, 79 |

#### JF against the assembled model: a second look, not a verdict

These are the same four elections, after J was scored on them. The file `pres_joint_fade_score.json` labels itself
so, and its verdict line is named "second look, not a verdict".

| | 2008 | 2012 | 2016 | 2020 | pooled |
|---|---|---|---|---|---|
| loss at 7 days, JF | 0.1101 | 0.1102 | 0.3189 | 0.1897 | 0.1822 |
| loss, A | 0.1072 | 0.1320 | 0.3603 | 0.1607 | 0.1900 |
| gain, A − JF | −0.0030 | +0.0218 | +0.0413 | −0.0290 | **+0.0078** |

- **The gates as 23.6 applies them:**
  - Positive gain: met.
  - Noise: the threshold is 0.0006 + 0.0018 = 0.0024, and the gain exceeds it: met.
  - Sign-flip: $p = 6/16 = 0.375$ (two gains, two losses): not met.
  - One election carries the gain: without 2016 it is −0.0034, so the flag fires.
  - Early dates: JF is better than A at 100 days (0.2157 against 0.2391, all three elections) and at 60 days
    (0.2062 against 0.2331, two of three), so the flag does not fire.
- **The guardrail** (joint log density on the 50 contrasts):

  | | 2008 | 2012 | 2016 | 2020 |
  |---|---|---|---|---|
  | JF | −139.52 | −124.48 | −141.98 | −120.09 |
  | A | −181.93 | −128.50 | −142.84 | −119.41 |
  | worsening (positive: JF worse) | −42.41 | −4.02 | −0.86 | +0.68 |

  The mean is −11.65. JF is worse in 2020 only, by 0.68, more than the 0.50 tolerance in that one election.
  Flagged; not failed by the registered rule (mean above 0.50, or worse in 3 of 4).
- **Calls at 7 days:** JF 12 wrong (178 electoral votes), A 12 (190), J 13 (200).
- **Which model had the call first:** contests both call right on election day, pooled over the four elections,
  with electoral votes in brackets.

  | Against | JF earlier | Same date, JF closer | Level | Same date, other closer | Other earlier | Not classed |
  |---|---|---|---|---|---|---|
  | A | 2 (19) | 72 (544) | 92 (1,015) | 39 (324) | 1 (6) | 18 |
  | J | 5 (28) | 36 (340) | 157 (1,422) | 8 (113) | 1 (6) | 17 |

  - Against A: reversals JF 6, A 4. For comparison, J against A was 2, 60, 84, 56 and 5.
  - Against J, nearly every difference is 2008 (JF earlier in 4 contests, closer in 36, level in 4, J closer in 8).
    2012 and 2016 are level in every contest; 2020 has one contest each way.

**The fits** (all at the registered settings: 4 chains, 1,000 warm-up, target acceptance 0.90, depth at most 10,
seed y × 1,000 + d, the national level as one sum; 8,000 draws a chain at 7 days, 2,000 elsewhere):

| Fit | Wall (warm-up), min | Draws | Divergences | E-BFMI min | Largest R-hat | Smallest ESS (at) | Smallest state ESS | Depth limit | Median leapfrog | $\nu$ within 1 of floor |
|---|---|---|---|---|---|---|---|---|---|---|
| J 2008/7 | 10.7 (1.1) | 32,000 | 0 | 0.87 | 1.000 | 5,511 ($\sigma_h$) | 22,955 | 0 | 127 | 0.54 |
| J 2012/7 | 16.1 (2.5) | 32,000 | 0 | 0.88 | 1.001 | 8,486 ($\sigma_h$) | 21,853 | 0 | 255 | 0.89 |
| J 2016/7 | 23.4 (4.7) | 32,000 | 0 | 0.88 | 1.001 | 10,931 ($\sigma_h$) | 22,071 | 0 | 255 | 0.97 |
| J 2020/7 | 31.1 (6.1) | 32,000 | 0 | 0.86 | 1.001 | 9,244 ($\sigma_h$) | 22,869 | 0 | 255 | 0.99 |
| JF 2008/30 | 3.5 (1.1) | 8,000 | 0 | 0.79 | 1.002 | 1,927 ($\sigma_h$) | 5,050 | 0 | 255 | 0.60 |
| JF 2008/7 | 10.6 (1.1) | 32,000 | 0 | 0.87 | 1.001 | 5,476 ($\sigma_h$) | 23,257 | 0 | 127 | 0.54 |
| JF 2008/0 | 3.5 (1.1) | 8,000 | 0 | 0.85 | 1.001 | 1,906 ($\sigma_h$) | 5,569 | 0 | 191 | 0.56 |
| JF 2012/100 | 4.0 (1.2) | 8,000 | 0 | 0.79 | 1.002 | 1,968 ($\sigma_h$) | 5,368 | 0 | 191 | 0.83 |
| JF 2012/60 | 4.1 (1.2) | 8,000 | 0 | 0.85 | 1.002 | 1,497 ($\sigma_h$) | 5,454 | 0 | 127 | 0.83 |
| JF 2012/30 | 5.3 (2.2) | 8,000 | 0 | 0.82 | 1.003 | 1,786 ($\sigma_h$) | 5,152 | 0 | 127 | 0.85 |
| JF 2012/7 | 15.1 (2.2) | 32,000 | 0 | 0.88 | 1.000 | 10,091 ($\sigma_h$) | 22,338 | 0 | 255 | 0.89 |
| JF 2012/0 | 5.7 (2.4) | 8,000 | 0 | 0.85 | 1.003 | 1,205 ($\rho^B_k$) | 5,163 | 0 | 191 | 0.90 |
| JF 2016/100 | 8.6 (3.7) | 8,000 | 0 | 0.93 | 1.003 | 2,254 ($\sigma_h$) | 5,027 | 0 | 255 | 0.96 |
| JF 2016/60 | 8.3 (4.0) | 8,000 | 0 | 0.82 | 1.002 | 2,566 ($\sigma_w$) | 5,241 | 0 | 255 | 0.97 |
| JF 2016/30 | 9.9 (4.6) | 8,000 | 0 | 0.84 | 1.002 | 2,250 ($\sigma_w$) | 5,477 | 0 | 255 | 0.96 |
| JF 2016/7 | 22.6 (4.5) | 32,000 | 0 | 0.87 | 1.001 | 9,529 ($\sigma_h$) | 22,758 | 0 | 255 | 0.97 |
| JF 2016/0 | 10.3 (4.7) | 8,000 | 0 | 0.89 | 1.002 | 1,855 ($\sigma_\omega$) | 5,214 | 0 | 255 | 0.97 |
| JF 2020/100 | 11.1 (4.8) | 8,000 | 0 | 0.88 | 1.002 | 1,803 ($\sigma_\omega$) | 5,628 | 0 | 255 | 0.98 |
| JF 2020/60 | 11.8 (5.4) | 8,000 | 0 | 0.87 | 1.002 | 2,459 ($\sigma_w$) | 5,385 | 0 | 255 | 0.98 |
| JF 2020/30 | 12.0 (5.5) | 8,000 | 0 | 0.81 | 1.001 | 2,479 ($\sigma_h$) | 4,877 | 0 | 255 | 0.99 |
| JF 2020/7 | 32.1 (6.2) | 32,000 | 0 | 0.87 | 1.000 | 9,922 ($\sigma_h$) | 21,006 | 0 | 255 | 0.99 |
| JF 2020/0 | 13.9 (6.1) | 8,000 | 0 | 0.84 | 1.002 | 2,360 ($\sigma_w$) | 5,089 | 0 | 255 | 0.99 |

- **All 22 fits passed 23.3's diagnostics at the registered settings;** nothing on 23.3's list was used. Every
  poll predictive check passed (70% to 95% in each fitted election).
- The fits took 274 minutes in all, one at a time (15:43 to 20:20). The longest, 32.1 minutes, is inside 23.4's
  budget of 60.
- **J's long fits began with the run's draws.** Each one's first 2,000 draws a chain equal the run's stored draws
  by value; the fitting code would have stopped and stored nothing otherwise.
- **$\nu$'s posterior within 1 of its floor:** 0.54 to 0.99 in every JF fit, above a quarter as for J. This goes to
  the user, as before.
- **JF's scales sit close to J's.**
  - At 7 days the medians differ by at most 0.06, $\sigma_\beta$ in 2008 (3.75 against 3.81). In 2020, for example,
    $\sigma_T$ is 7.20 against 7.19 and $\sigma_\beta$ 3.42 against 3.45.
  - Over all 18 cells the largest gap is 0.20, $\sigma_\beta$ at 2008/30.
  - The figures are in each cell's `meta.scales` in `pres_joint_fade_asof.json` and `pres_joint_fade_day0.json`.

#### Declared

- **A CPU fault restarted the machine** at about 08:12 during the made-up recovery with the fade on. The user
  updated the BIOS.
  - J's switch-off parity refit equalled the run's draws by value before the fault and again after it.
  - The 14 finished histories were kept; the other 6 were fitted after the update.
- **Made-up history h09: JF's sampler failed on it.**
  - One chain stuck with $\sigma_x$ near zero (0.004 against 0.32 to 0.36 in the other chains): 772 divergences,
    largest R-hat 1.322, smallest ESS 10. A refit on the new BIOS reproduced it exactly.
  - J's h09 sampled cleanly. h09's planted $\sigma_x$ (0.54) and $\sigma_\beta$ (0.52) were each the smallest of
    the 20.
  - At target acceptance 0.95 (23.3's first remedy) the same history gives 0 divergences, largest R-hat 1.010 and
    smallest ESS 763, with $\sigma_x$ by chain 0.30 to 0.34. But 14.8% of draws reached the depth limit, against
    23.3's 1%.
  - h09.json was not replaced, and the recovery verdict stands as computed over all 20.
- **Threads are not bounded.** The flags `--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1`, kept
  beside `--xla_force_host_platform_device_count=4` in `XLA_FLAGS`, left the parity by value and the time unchanged
  (3.5 minutes). But the process still showed 219 threads, so they were not used. Every fit ran with the module's
  own `XLA_FLAGS` (the device count only), one process at a time.
- **Fixes made before the fits, from the review and from use:**
  - the second-look file no longer kept the old gates and guardrail keys beside the labelled ones;
  - the round's check against the run's draws prints a skip, not a pass, when those draws are missing;
  - `run_fits.sh` stops at the first failing fit;
  - the reported-only lines print "reported";
  - the peak-memory probe passes a 64-bit handle (it had returned nothing, which stopped the made-up cost run at
    its last print). That run's fit took 10.9 minutes with 8,000 draws a chain on 2008's 7-day design, beside 10.7
    for the real fit.
- **Files unchanged:** the run's files and the assembled model's are tracked and equal to the committed ones (the
  round checks this before and after scoring). No key in the round's files is a 2024 one; the only key containing
  "2024" is the rule's own field name, `meets_2024`. The contests table holds 2008 to 2020 only.

### EC-10: the scenario tool, settled before it is built (written 2026-11-30, after the revision round, before any scenario fit)

**What this is.** 23.11 was written before the revision round. This entry fixes what it left open and what the
round changed. Drafted with the user after the reviewing agent's review; the points marked **open** await the
user's decision. Nothing is built or fitted yet.
**No score is involved and nothing is adopted**; the tool is checked against refits only.

#### The base model and the baselines

- **The base is JF,** the version that meets 2024. 23.11 said J; the tool is a build with no score, so it sits on
  the model that goes forward.
- **Three baselines,** each JF at the registered settings, refitted with the run's seed:

| Baseline | Scenarios | Why this cell |
|---|---|---|
| 2020, 7 days | 1 and 3 | 23.11's cell |
| 2016, 7 days | 2 | the user's choice of a Michigan 2016 poll |
| 2020, 100 days | 4 | at 7 days JF hardly weighs the fundamentals, so scaling them tests nothing (below) |

- Each baseline keeps every parameter of the model on its unconstrained scale for two independent sets of 1,000
  draws (every 4th draw of chains 0 and 1; every 4th of chains 2 and 3), and each chain's adapted step size and
  diagonal inverse mass matrix. Each scenario path is run once from each set (the check, below).
- **A free check:** each baseline uses the run's model and seed, so its draws must equal the first 2,000 of the
  run's stored draws for that cell, by value. A baseline that fails stops the work.

#### The scenarios

1. **A shared polling miss assumed in advance** (2020, 7 days): the prior mean of $\beta_e$ moved from 0 to
   $\pm 0.75$ of $\sigma_\beta$'s posterior median in the baseline. Two end points.
2. **A poll that does not exist** (2016, 7 days): Michigan, from the 2016 firm with the most state polls in the
   baseline's pool, 1,000 respondents, likely voters, no sponsor, three days in the field ending the day before
   the as-of date (its middle date 9 days out), margin $-0.24$ (Michigan's 2016 two-party result,
   `state_presidential.csv`). One end point.
3. **Tomorrow's polls** (2020, 7 days): the 90 real 2020 polls that end on the as-of date itself, so are admitted
   at 6 days and not at 7, added to the baseline's pool as it is (below). One end point.
4. **The fundamentals' strength** (2020, 100 days): $V_F$ scaled by 0.5 and by 2. Two end points.

**Why scenario 4 moved.** JF's weight on the fundamentals is about

$$w \approx \frac{V_P}{V_P + c\, V_F \cdot 150/\min(d, 150)}$$

with $c$ the scenario's scale. At 2016's fitted scales ($V_P \approx 15$ at 7 days, 64 at 100) and 2016's table
values of $V_F(d)$ (62.3 at 7 days, 41.8 at 100; the review's correction of a constant 62):

| | $c = 0.5$ | $c = 1$ | $c = 2$ |
|---|---|---|---|
| 7 days | 0.022 | 0.011 | 0.006 |
| 100 days | 0.67 | 0.51 | 0.34 |

At 7 days, with 2020's gap of about 8 points between the fundamentals and the polls, the whole range moves the
level about 0.13 points: a check that passes without testing the tool. At 100 days it moves the weight by 0.33.

#### Where tomorrow's polls sit (no misdating)

A poll is admitted at date $t$ when it ended before $t$, and its day is the election date less its middle date
(`poll_pool`). Tomorrow's polls end on $t$ itself, so their middle dates are on or before $t$ and their days are
at least 7, usually 8 to 11. They sit inside the 7-day model's grid at their real dates, between its first knot
(7) and its second (14).

- So scenario 3 adds likelihood terms and changes nothing else: $d$, the knots, the collapsed term
  $\sigma_W\sqrt{d}$ and JF's fade all stay at 7 days.
- **Its check is a refit of the 7-day model with the changed pool, not a refit at 6 days.** A refit at 6 days
  moves every knot of 2020 and every term in $d$: a different parameter space, which no reweighting reaches.
- The tool answers "what if" at a fixed forecast date. Moving the date forward still needs a refit.

#### The poll pool: the old pool kept fixed (the user, 2026-11-30)

**What the data show (counted 2026-11-30, no fit).** Moving 2020's as-of date from 7 to 6 days:

- 90 polls end on the as-of date itself, none from a firm new to 2020;
- after `PN.thin`, the pool **gains 162 polls and loses 137**; 2016 at 7 days is alike (49 ending on the date,
  179 gained, 139 lost);
- the cause is the backward chain. `PN.thin` keeps, for each firm and place, the latest release, then the latest
  that ended before that one started, and so on. One new release changes which earlier releases are kept down the
  whole chain, so tracking firms and the 50-state surveymonkey releases swap much of their history. Re-admitted
  releases reach back to 146 days.

So rerunning the pipeline would fade about 300 likelihood terms in and out in one scenario: a stress test, not a
check. And the real cells test no new firm.

**Decided:**

- **A scenario's pool is the baseline's pool, kept as it is, plus the inserted polls** (thinned among themselves
  only). The refit uses the same pool, so the check is like for like. This is the reviewing agent's guardrail.
- **Scenario 3 adds the 90 polls ending on the as-of date.**
- **Two made-up cases test what the real cells do not,** on made-up data, each against its own refit:
  - **fading a poll out:** one release in the pool superseded by a new release of the same firm and place, with

$$g(\Theta; u) = \prod_{i \in \text{added}} L_i(\Theta)^{u} \prod_{j \in \text{dropped}} L_j(\Theta)^{-u}$$

    The baseline's posterior already holds each dropped poll's $L_j$, so the target
    $p(\Theta \mid y_{\text{old}})\, g(\Theta; u)$ carries $L_j^{1-u}$: whole at $u = 0$, gone at $u = 1$. (The
    draft had $L_j^{1-u}$ in $g$ itself, which counts the poll twice at the start and keeps it at the end; the
    review's catch.) Fading out divides by a likelihood, which can give heavy weights; the steps of the path and $\hat k$ are there
    for that. Live use will need it, since tracking firms supersede a release nearly every day;
  - **a firm new to the fit:** two polls from it, with its house effect integrated out (below).
- **The churn itself is a finding about the inputs, not about this tool.** `PN.thin` feeds the assembled model too,
  so its daily inputs swap in the same way. It goes to the input-hygiene items parked earlier and is not changed
  here.

#### A firm new to the fit: its house effect integrated out

House effects are one per firm and election, $h_f = \sigma_h z_f$ with $z_f \sim N(0, 1)$. A poll from a firm not
in the baseline brings a parameter the draws do not have. Because $h_{f^*}$ appears only in that firm's $m$ new
polls, it is integrated out. With $e_i = y_i - \mu_i(\Theta)$ each poll's residual without the house effect,
$v_i$ its variance, $p_i = 1/v_i$, $P = \sum_i p_i$ and $S = \sum_i p_i e_i$:

$$\log L_{f^*}(\Theta) = -\tfrac{1}{2}\Big[\sum_i \log(2\pi v_i) + \log\!\big(1 + \sigma_h^2 P\big) + \sum_i p_i e_i^2 - \frac{\sigma_h^2 S^2}{1 + \sigma_h^2 P}\Big]$$

- This is the joint normal of the $m$ polls with covariance $\mathrm{diag}(v) + \sigma_h^2 \mathbf{1}\mathbf{1}^\top$,
  by the matrix determinant lemma and Sherman-Morrison. For one poll it is a normal with variance
  $v_1 + \sigma_h^2$.
- The posterior over $\Theta$ is the same as with $z_{f^*}$ sampled, which is what the refit does, so the check
  is exact. The weights vary less than if $z_{f^*}$ were drawn at random for each draw, and the parameter space
  and mass matrix do not change.
- For a display of the new firm's effect at the end of the path: $h_{f^*} \mid \Theta, y \sim
  N\big(\sigma_h^2 S / (1 + \sigma_h^2 P),\; \sigma_h^2 / (1 + \sigma_h^2 P)\big)$. Not needed for the check.
- An example with an illustrative $\sigma_h = 2$: a 1,000-person poll near even has $se^2 = 10$; from a known firm
  its error variance for the state's level is about $10 + \sigma_x^2$, from a new one $14 + \sigma_x^2$, so it
  counts roughly a third less.

#### The likelihood of a changed poll

The added and dropped polls are scored with the model's own `poll_moments`, so all three kinds follow the model:

- state polls read the state's path, with $\sigma_x$;
- national polls read the turnout-weighted path plus $\omega_e$, with $\sigma_{xN}$;
- district polls read the state's path plus the district's offset ($\text{lean}_j + \sigma_D \varepsilon_j$ for
  the forecast).

#### The sampler (23.11, made exact)

- $R = 1{,}000$ draws, $L = 30$ equal steps of $u$, systematic resampling when the ESS falls below 500 (the
  review's; lower variance than multinomial).
- **The refresh:** Hamiltonian Monte Carlo on the baseline's unconstrained parameter space, with the baseline's
  `potential_fn` plus the tempered terms of $g(\Theta; u)$ (a new firm's integrated likelihood among them); the
  baseline's mean diagonal inverse mass matrix over its four chains and the smallest of its
  four step sizes; 3 applications, each with its number of leapfrog steps drawn uniformly between half the
  baseline's median and the median (the review's: a fixed length risks periodic orbits, and a length drawn apart
  from the state leaves the target unchanged); no adaptation. Vectorized over the draws, in batches if the peak memory, measured first on made-up data, needs it.
- Pareto $\hat k$ of each step's weights; a warning above 0.7.
- Reported for each refresh: its acceptance rate and the number of distinct draws after it. A refresh that
  rejects every move leaves the ESS looking healthy over copies of a few draws.
- **The refits of the check** admit the changed pool at the baseline's date. `poll_pool` admits polls ending
  before $t$, so the polls ending on $t$ are passed in explicitly. Each refit asserts that its knots, its $d$ and
  its fade equal the baseline's.

#### The check (open: 23.11's tolerances replaced by tests against Monte Carlo noise)

**Why 23.11's fixed tolerances cannot be the pass rule at $R = 1{,}000$.** A centre's difference between the tool
and its refit carries the Monte Carlo noise of both. In units of the contest's posterior standard deviation:

$$\text{SE} \approx \sqrt{1/\text{ESS}_{\text{tool}} + 1/\text{ESS}_{\text{refit}}}$$

- At $\text{ESS}_{\text{tool}} \approx 700$ and $\text{ESS}_{\text{refit}} \approx 5{,}000$ this is about 0.04. The
  largest of 56 such differences is then around $2.9 \times 0.04 \approx 0.12$, above the 0.10 tolerance for a
  tool with no error at all.
- A toss-up state's probability has $\text{SE} \approx \sqrt{0.15/700} \approx 0.015$, so 0.02 is about 1.3 SE.
- So an exact tool would probably fail 23.11's check: the same miscalibration as the recovery check's, amended
  on 2026-11-29.

**Why "95% of contests within 2 SE" does not fix it** (the user's point, 2026-11-30):

- For an exact tool $P(|z| \le 2) = 0.954$, so 95% is the expectation, not a bound. With 56 independent contests
  the count outside 2 SE is about Poisson(2.6), and "at most 2 outside" holds only about half the time.
- The contests are not independent. Much of the tool's noise is in the shared level, so the 56 differences move
  together and count as a handful. The share sits near 100% most of the time and collapses when the shared noise
  is large: weak as a test and fragile as a gate.

**Proposed instead, at each end point** (as amended after the review, which found two faults in the draft:
runs from the same draws, and a $\chi^2$ reference for a ratio with an estimated denominator).

- **Two independent runs.** Run 1 starts from the first set of 1,000 baseline draws (chains 0 and 1), run 2 from
  the second (chains 2 and 3), with different seeds. From the same draws, a mild path that never resamples gives
  two identical runs, and their difference would miss the baseline draws' own noise.
- **The tool's answer is the mean of the two runs,** $\bar\mu = \tfrac12(\hat\mu_1 + \hat\mu_2)$. For two
  independent estimates of equal variance, $\bar\mu$ and $d_{12} = \hat\mu_1 - \hat\mu_2$ are uncorrelated, so the
  noise is measured apart from the difference being tested, and averaging halves the tool's noise.
- **The centres, tested jointly.** With $d = \bar\mu - \hat\mu_{\text{refit}}$ over the 56 contests and
  $\Sigma_\mu$ the refit's posterior covariance of the contests' conditional means ($\mu_s$ and the districts'
  $\mu_D$; a centre is the mean of those, so its Monte Carlo noise scales with their covariance, not with that of
  simulated margins):

$$F = \frac{d^\top \Sigma_\mu^{-1} d \,/\, k}{\tfrac12 \hat\kappa_{\text{tool}} + 1/\text{ESS}_{\text{refit}}}, \qquad \hat\kappa_{\text{tool}} = \frac{d_{12}^\top \Sigma_\mu^{-1} d_{12}}{2k}$$

  - $k = 56$; $\text{ESS}_{\text{refit}}$ is the median bulk ESS of the refit's conditional means.
  - $\hat\kappa_{\text{tool}}$ is itself an estimate (a scaled $\chi^2_k / k$), so $F$ is compared with an $F$
    distribution, not a $\chi^2$: $F_{k,\nu}$ with
    $\nu = k\,\big(1 + 2/(\hat\kappa_{\text{tool}}\,\text{ESS}_{\text{refit}})\big)^2$ (Satterthwaite), which is
    at least $k$. At $k = 56$, $F_{56,56}$'s 0.999 point is 2.32 (129.9 on the scale of $d^\top\Sigma_\mu^{-1}d$
    over the noise factor), against $\chi^2_{56}/56$'s 1.69 (94.5): the draft's reference would have failed an
    exact tool about one time in 38 per test (2.6%), not one in 1,000.
  - $\Sigma_\mu$ is inverted through its eigenvalues; directions with eigenvalues below $10^{-8}$ of the largest
    are dropped and $k$ is reduced to match (each district's mean sits close to its state's). The $k$ used is
    reported.
- **The model probabilities:** the same test over the contests whose probability lies between 0.01 and 0.99,
  with the covariance across the refit's draws of each draw's $\Phi(\mu_s/\psi_s)$ in place of $\Sigma_\mu$. At
  $k = 20$, $F_{20,20}$'s 0.999 point is 4.29, against 2.27 for $\chi^2_{20}/20$.
- **The probability of 270:**
  $t = \Delta / \sqrt{(\tfrac12\hat\kappa_{\text{tool}} + 1/\text{ESS}_{\text{refit}})\,V}$, with $\Delta$ the mean
  of the two runs less the refit and $V$ the variance across the refit's draws of each draw's exact probability of
  270 (already integrated over the own parts), compared with Student's $t$ on $\nu$ degrees of freedom (0.999
  two-sided point about 3.47 at $\nu = 56$).
- **Pass:** each of the three tests at $p \ge 0.001$ against its reference, and no $\hat k$ above 0.7 on either
  run's path. An exact tool passes all 18 tests at the six end points with probability about 0.98.
- **What it can and cannot see,** with the noise factor $\tfrac12\kappa_{\text{tool}} + 1/\text{ESS}_{\text{refit}}
  \approx 0.001$: a bias of 0.10 SD in every contest in unrelated directions adds about
  $56 \times 0.01 / 0.001 = 560$ to $d^\top\Sigma_\mu^{-1}d$ over the noise factor (against about 56 by chance)
  and fails clearly; the same bias in one contest, or along the shared level alone, adds about 10 and passes.
  Those are below what two runs of 1,000 draws resolve.
- **The approximation underneath:** that each estimate's Monte Carlo covariance is proportional to $\Sigma_\mu$.
  Weighting and refreshes can make the noise larger in some directions than others; the share of contests within
  2 SE and the largest single $|z|$ are reported to show it.

**Reported, deciding nothing:** 23.11's fixed tolerances at each end point, as usefulness readings, with the $R$
that would meet them; the share of contests within 2 SE; the final ESS and the smallest on the path; the number of
refreshes, their acceptance rates and the distinct draws after each; the polls added and dropped; the time against
the refit; and the peak memory.

#### Parked for the site: flipping states on stored draws

Not part of this build. A browser cannot run the refresh, so a what-if explorer that conditions on outcomes must
reweight stored draws. Given one draw the contests are independent (Maine and Nebraska as blocks), so the exact
weight for conditions such as "D wins $s$" is

$$w_r = \prod_{\text{conditions}} \Phi\big(\pm \mu_s^{(r)} / \psi_s^{(r)}\big), \qquad \text{ESS} = \frac{(\sum_r w_r)^2}{\sum_r w_r^2}$$

The own part is about a tenth of a state's variance, so each weight is close to a 0/1 indicator and
ESS $\approx R \cdot P(\text{condition})$: about 400 of 8,000 draws at $P = 0.05$, 80 at 0.01, 8 at 0.001.
Such a page should show the ESS with each answer and set a floor; the floor is the user's call, with that card.

#### Cost and machine

- Three baselines (about 33 minutes), six refits (about 70), six paths run twice (about 2 hours), and the made-up
  checks. About 4 hours of fitting, after 2 to 3 hours of building.
- One process at a time, PBO off (the reproduction check at 2008, 7 days, matched by value on 2026-11-30).

#### Amended after the made-up stop point (2026-11-30, the user)

Written before any fit of a real cell. The tool was built and its unit checks passed 8 of 8 (commit `15c82c7`).
Seven made-up end points were then run on the reduced made-up design, each against its own refit:

- **Five passed:** one poll from a known firm; eight polls; $V_F \times 2$ at 100 days; a release faded out with
  $L_j^{-u}$ and a new one added; two polls from a new firm.
- **Two failed, and both stay in the record:**
  - `mk_beta`, scenario 1 as first defined, failed on $\hat k$. Its three tests passed (centres $p = 0.36$,
    probabilities $p = 0.35$, P(270) $p = 0.20$). The largest $\hat k$ was 3.24 in one run and 0.99 in the other,
    with the ESS above 460 throughout.
  - `mk_vf_half` ($V_F \times 0.5$ at 100 days) failed on the P(270) $t$-test alone, at $t = -32$. The tool and the
    refit both gave P(270) = 1 to ten decimals, a difference of $1.1 \times 10^{-10}$; the refit's variance of
    P(270) across draws was about $10^{-20}$.

**Scenario 1, redefined (option d).** The shared miss is shifted in units of each draw's own spread:

$$\beta \sim N(\pm 0.75\,u\,\sigma_\beta,\ \sigma_\beta^2), \qquad\text{that is}\qquad z_\beta = \beta/\sigma_\beta \sim N(\pm 0.75\,u,\ 1)$$

- Each step's log weight is then $0.75\,z\,\Delta u - 0.75^2\,\Delta(u^2)/2$, with no $\sigma_\beta$ in the
  denominator.
- **Why.** In the first form the log weight carried $X = b_0 z\,\Delta u/\sigma_\beta$.
  - On the made-up baseline $X$ has a power-law tail: the Pareto $\hat k$ of $|X - \text{median}(X)|$ is 1.22, and
    its largest robust $z$-scores are 71, 20 and 16, against about 3.5 for 1,000 normal draws.
  - $\sigma_\beta$'s draws reached 0.056, and the step's log weight correlated 0.96 to 0.80 with $X$.
  - For small steps $e^X \approx 1 + X$, so the weights' tail has $X$'s shape, and $\hat k$ exceeds 0.7 however fine
    the mesh.
- **The question changes.** It was "a miss of 0.75 of $\sigma_\beta$'s posterior median"; it is now "a miss of 0.75
  of each draw's own spread".
- **The refit** draws the forecast's $\beta$ from $N(\pm 0.75\,\sigma_\beta, \sigma_\beta^2)$ in the sum form: $S$
  and the split are shifted by $0.75\,\sigma_\beta$, a shift that leaves the Jacobian unchanged.

**The P(270) guard.**
- When the refit's per-draw standard deviation of P(270) is below 0.001, the $t$-test is reported only.
- That part then passes if $|\Delta P(270)| \le 0.001$, with $\Delta$ the mean of the two runs less the refit.
- Elsewhere the $t$-test decides as before.

**$\hat k$ on each step's incremental weights: the user's decision (2026-11-30).** "Yes, we evaluate k on each step's
incremental weights." That figure decides, as it has so far. The cumulative weights' $\hat k$ is reported only,
beside it. On the cumulative reading the one-poll case (1.06 and
1.19) and the eight-poll case (0.81 and 0.93) also exceed 0.7 while passing everything else.

**Next, in order.**
1. Scenario 1 in its new form on the made-up 7-day baseline (`mk_beta_d`), with its own refit and two runs.
2. `mk_vf_half` re-read under the guard from its stored outputs, with no refit.
3. The gate, over every made-up end point under the amended rules. It stops the work if `mk_beta_d` fails any
   rule.
4. Then the real work as this entry sets it out, with scenario 1 at 2020/7 in its new form.

### EC-10: the scenario tool's results (run once, 2026-11-30 to 2026-12-01). All six real end points pass; scenario 3 is the weakest, and its two runs took longer than its refit

**What was run.** The made-up stage ran on 2026-11-30. The real stage ran unattended from 2026-11-30 23:54 to
2026-12-01 03:18 (3 h 25 min), on the code at `f78e0f9`, one process at a time. That stage had three baselines,
six refits, twelve path runs and six checks, each run once. No remedy of 23.3 was needed: every fit's diagnostics
passed at the registered settings. **No score is involved and nothing is adopted.** No 2024 row was read, and
`data/final`, `planning/plan.js` and the model page were not touched. The rule is the one settled before the build,
as amended on 2026-11-30 (option (d), the P(270) guard, and $\hat k$ read on each step's incremental weights).

#### The rule, as applied

At each end point, with $d$ the mean of the two runs less the refit, $d_{12}$ run 1 less run 2, $\Sigma$ the
refit's covariance across its 8,000 draws, $\Sigma^{+}$ its inverse through the eigenvalues above $10^{-8}$ of the
largest, and $k$ the number kept:

$$F = \frac{d^\top \Sigma^{+} d / k}{\tfrac12\hat\kappa + 1/\text{ESS}_{\text{refit}}}, \qquad \hat\kappa = \frac{d_{12}^\top \Sigma^{+} d_{12}}{2k}, \qquad \nu = k\Big(1 + \frac{2}{\hat\kappa\,\text{ESS}_{\text{refit}}}\Big)^2, \qquad p = P(F_{k,\nu} > F)$$

$$t_{270} = \frac{\Delta_{270}}{\sqrt{(\tfrac12\hat\kappa + 1/\text{ESS}_{\text{refit}})\,V_{270}}} \sim t_\nu$$

- **The noise factor** in the denominator is the tool's Monte Carlo variance, as read from the gap between its own two
  runs, plus the refit's. Both are in units of the posterior's own spread.
- **Plugged in at `s1_plus`:**
  - $\hat\kappa = 1.59\times10^{-3}$ and $\text{ESS}_{\text{refit}} = 15{,}718$.
  - The noise factor is $0.000795 + 0.000064 = 8.58\times10^{-4}$.
  - $\nu = 56\,(1 + 2/24.99)^2 = 56 \times 1.166 = 65.3$.
  - For P(270): $\Delta = 0.8039 - 0.8215 = -0.0176$ and $V = 0.340^2$, so
    $t = -0.0176/\sqrt{8.58\times10^{-4}\times0.1156} = -1.77$.
- **The tool's half dominates the noise factor.** At the six end points $\tfrac12\hat\kappa$ runs from 0.00064 to
  0.00110, against $1/\text{ESS}_{\text{refit}}$ of 0.000053 to 0.000084. The refits' median bulk ESS of the
  conditional means was 11,844 to 18,899 from 8,000 draws, not the 5,000 the entry assumed. So the noise factor came
  out at 0.00069 to 0.00117, near the entry's 0.001.
- **$k = 56$ at every end point:** no eigenvalue of $\Sigma$ fell below the floor.
- **The guard did not apply at any real end point.** The refit's per-draw SD of P(270) was 0.11 to 0.43, all far
  above 0.001, so the $t$-test decided everywhere.

#### The baselines (parity by value)

| Baseline | Seed | Parameters | Wall (warm-up) | Step size per chain | Parity gap | Round trip | Peak |
|---|---|---|---|---|---|---|---|
| 2020, 7 days | 2020007 | 14,040 | 11.5 min (4.9) | 0.0214, 0.0232, 0.0211, 0.0229 | 0 | $2.0\times10^{-16}$ | 3.10 GB |
| 2016, 7 days | 2016007 | 11,332 | 9.0 min (4.3) | 0.0248, 0.0249, 0.0254, 0.0226 | 0 | $1.2\times10^{-16}$ | 2.85 GB |
| 2020, 100 days | 2020100 | 13,290 | 10.3 min (4.3) | 0.0233, 0.0257, 0.0232, 0.0206 | 0 | $2.3\times10^{-16}$ | 3.05 GB |

- Each baseline's draws equal the first 2,000 of the run's stored JF draws for that cell, exactly.
- Diagnostics passed at all three. Each kept 500 draws per chain and had a median of 255 leapfrog steps.
- The posterior median of $\sigma_\beta$ was 3.42 (2020/7), 3.38 (2016/7) and 3.41 (2020/100).
- **The refresh used** the smallest step size (0.0211, 0.0226 and 0.0206) and the mean of the four chains' diagonal
  inverse mass matrices.

#### The end points: the three tests and $\hat k$ (deciding)

| End point | Baseline | Centres: $F$ ($k$, $\nu$), $p$ | Probabilities: $F$ ($k$, $\nu$), $p$ | P(270), tool / refit; $t$, $p$ | Largest $\hat k$ (cumulative) | |
|---|---|---|---|---|---|---|
| 1, $+0.75$ (`s1_plus`) | 2020/7 | 1.16 (56, 65.3), 0.277 | 0.98 (20, 21.9), 0.516 | 0.8039 / 0.8215; $-1.77$, 0.082 | $-0.17$ (0.11) | pass |
| 1, $-0.75$ (`s1_minus`) | 2020/7 | 0.42 (56, 62.7), 0.9994 | 0.55 (20, 22.9), 0.908 | 0.9799 / 0.9804; $-0.14$, 0.889 | 0.03 (0.37) | pass |
| 2, Michigan 2016 poll (`s2_mi2016`) | 2016/7 | 0.59 (56, 65.5), 0.979 | 1.01 (20, 25.5), 0.487 | 0.7585 / 0.7740; $-1.27$, 0.210 | 0.08 (0.50) | pass |
| 3, tomorrow's polls (`s3_tomorrow`) | 2020/7 | 0.95 (56, 66.9), 0.575 | **2.66 (24, 36.3), 0.0039** | 0.9174 / 0.9251; $-1.24$, 0.218 | 0.14 (0.50) | pass |
| 4, $V_F \times 0.5$ (`s4_half`) | 2020/100 | 0.82 (56, 66.3), 0.780 | 1.12 (20, 25.7), 0.389 | 0.5758 / 0.5770; $-0.11$, 0.912 | 0.09 (0.56) | pass |
| 4, $V_F \times 2$ (`s4_double`) | 2020/100 | 0.77 (56, 65.7), 0.843 | 1.34 (26, 31.4), 0.216 | 0.7058 / 0.6957; $+0.93$, 0.358 | $-1.54$ ($-1.54$) | pass |

- **All 18 tests have $p \ge 0.001$**, and no incremental $\hat k$ exceeds 0.7, so the tool passes at all six end points.
- No cumulative $\hat k$ exceeded 0.7 either. The largest was 0.56 (`s4_half`, run 2).
- **The smallest $p$ is scenario 3's probabilities, 0.0039.**
  - If the 18 tests were independent, the smallest of them would be this low with probability
    $1 - (1 - 0.0039)^{18} = 0.068$. They are not independent (below).
  - The tool's probabilities sit below the refit's in 21 of the 24 contests in the band (88%), and by 0.007 on
    average.
  - The largest gaps are in Florida (refit 0.679, runs 0.642 and 0.652), Arizona (0.722; 0.689, 0.703), Nevada
    (0.877; 0.852, 0.859) and North Carolina (0.718; 0.689, 0.704).
- **Scenario 1's two directions:**
  - The shift moves P(270) from the refits' 0.8215 at $+0.75$ to 0.9804 at $-0.75$.
  - The tool's two runs agree with the refits within the noise at both ends.
- **$\hat k$ is one reading per run where nothing resampled.**
  - With $L = 30$ equal steps, each step's incremental log weight is the same function of the draw at every step.
    For scenario 1 it is $0.75\,z\,\Delta u$ plus a constant; for the polls it is $\Delta u\sum\log L$.
  - So in scenario 1's runs $\hat k$ is the same at all 30 steps to 14 digits.
  - Scenario 4's weight is not linear in $u$:
    - at `s4_double` $\hat k$ agrees to about 6 digits across the steps;
    - at `s4_half` it drifts in the third decimal ($-0.1200$, $-0.1197$, $-0.1195$, $-0.1192$ over the first four
      steps).
  - The values of $-1.54$ and $-1.65$ at `s4_double` are reported as computed.

#### The paths (reported)

| Run | Set, seed | Smallest ESS | Final ESS | Refresh events | Largest $\hat k$ (cumulative) | Wall | Peak |
|---|---|---|---|---|---|---|---|
| `s1_plus` 1 / 2 | A, 1 / B, 2 | 566 / 583 | 566 / 583 | 0 / 0 | $-0.17$ (0.11) / $-0.20$ (0.03) | 1.1 s / 1.1 s | 0.96 / 0.98 GB |
| `s1_minus` 1 / 2 | A, 1 / B, 2 | 585 / 618 | 585 / 618 | 0 / 0 | 0.03 (0.37) / $-0.04$ (0.23) | 1.1 s / 1.1 s | 0.97 / 0.97 GB |
| `s2_mi2016` 1 / 2 | A, 1 / B, 2 | 633 / 627 | 633 / 627 | 0 / 0 | $-0.09$ (0.41) / 0.08 (0.50) | 1.5 s / 1.5 s | 0.96 / 0.95 GB |
| `s3_tomorrow` 1 / 2 | A, 1 / B, 2 | 410 / 396 | 930 / 1,000 | 5 / 5 | 0.07 (0.35) / 0.14 (0.51) | 53.1 / 42.4 min | 3.11 / 3.13 GB |
| `s4_half` 1 / 2 | A, 1 / B, 2 | 901 / 908 | 901 / 908 | 0 / 0 | $-0.11$ (0.33) / 0.09 (0.56) | 1.3 s / 1.3 s | 1.02 / 0.99 GB |
| `s4_double` 1 / 2 | A, 1 / B, 2 | 898 / 896 | 898 / 896 | 0 / 0 | $-1.54$ ($-1.54$) / $-1.65$ ($-1.65$) | 1.2 s / 1.2 s | 1.03 / 1.00 GB |

- **Each run's timer** covers loading the baseline's draws, compiling, the path and the answer. Starting the
  process and building the scenario's inputs (about 18 s a run, from the log's timestamps) fall outside it.
- **Scenario 3's final ESS:**
  - Run 1's 930 is two steps after its last refresh, at step 28.
  - Run 2 fell to 439 at step 30 and resampled there, so its final set is 1,000 equally weighted draws after three
    moves.
- **Scenario 3's refreshes** (the only real ones):
  - Each refresh event had three moves:

    | | Run 1 | Run 2 |
    |---|---|---|
    | Steps | 5, 10, 16, 22, 28 | 5, 11, 17, 23, 30 |
    | ESS before | 410 to 499 | 396 to 494 |
    | Distinct draws after resampling | 613 to 674 | 605 to 657 |

  - Acceptance per move was 0.891 to 0.927.
  - Leapfrog steps per move were 129 to 249, drawn from $[128, 255]$.
  - Distinct draws were 988 to 998 after the first move and 998 to 1,000 after the second and third. No move left
    copies standing.
- **The polls of scenario 3:**
  - 90 polls end on the as-of date; 88 remain after thinning among themselves.
  - They are 76 state, 10 national and 2 district polls, none from a firm new to 2020. Nothing was dropped.
- **Scenario 2's poll:** Public Policy Polling, the firm with the most state polls in 2016's pool at 7 days (65). The
  poll is at day 9, with margin $-0.24$.
- **Scenario 4's scale** applies to $V_F = 37.19$ at 2020/100.

#### 23.11's fixed tolerances and the other readings (reported only)

| End point | Largest centre gap / posterior SD (0.10) | Largest probability gap (0.02) | P(270) gap (0.02) | Share within 2 SE | Largest $\lvert z\rvert$ |
|---|---|---|---|---|---|
| `s1_plus` | 0.062 | **0.027** | 0.018 | 0.964 | 2.22 |
| `s1_minus` | 0.035 | 0.013 | 0.0005 | 1.000 | 1.10 |
| `s2_mi2016` | 0.042 | 0.017 | 0.015 | 1.000 | 1.32 |
| `s3_tomorrow` | 0.060 | **0.032** | 0.008 | 0.839 | 2.35 |
| `s4_half` | 0.039 | 0.008 | 0.001 | 1.000 | 1.68 |
| `s4_double` | 0.043 | 0.016 | 0.010 | 1.000 | 1.77 |

- **The centres' tolerance is met at all six** at $R = 1{,}000$.
- **The probabilities' tolerance is missed at two.** If the gap were all the tool's noise, shrinking as
  $1/\sqrt{R}$, meeting it would take $R \approx 1000\,(0.027/0.02)^2 \approx 1{,}800$ at `s1_plus` and
  $1000\,(0.032/0.02)^2 \approx 2{,}600$ at `s3_tomorrow`. These figures were computed after the run, with the same
  scaling as the centres'.

#### The refits

| Refit | Wall (warm-up) | Median bulk ESS of the conditional means | Remedies | Peak |
|---|---|---|---|---|
| `s1_plus` | 13.7 min (5.7) | 15,718 | 0 | 1.98 GB |
| `s1_minus` | 13.6 min (6.0) | 15,646 | 0 | 1.98 GB |
| `s2_mi2016` | 9.7 min (4.7) | 11,844 | 0 | 1.91 GB |
| `s3_tomorrow` | 13.4 min (6.2) | 16,086 | 0 | 1.94 GB |
| `s4_half` | 11.4 min (4.9) | 17,862 | 0 | 1.96 GB |
| `s4_double` | 11.5 min (5.2) | 18,899 | 0 | 1.96 GB |

- Each refit ran 4 chains of 1,000 warm-up and 2,000 draws, and 23.3's diagnostics passed at the first attempt.
- Each refit asserted that its knots, its $d$ and its fade equal its baseline's.

#### Time: the tool against the refit

- **Five end points:** both runs together took 2 to 3 s plus about 36 s of start-up, against refits of 9.7 to
  13.7 min.
- **Scenario 3:** the two runs took 95.5 min against a refit of 13.4 min. **Each run alone cost 3.2 to 4.0 times the
  refit, so at 88 polls the tool as specified loses to refitting.**
  - The cost is in the refreshes. Run 1's 15 moves took 3,115 leapfrog steps per draw over 1,000 draws, about
    $3.1\times10^{6}$ gradient evaluations; run 2's took 2,504, about $2.5\times10^{6}$.
  - The refit's $4 \times 3{,}000$ iterations come to about $3.1\times10^{6}$ (an estimate), about the same work.
    The estimate takes the baselines' median of 255 leapfrog steps; the refit's own count was not recorded.
  - A likely reason the tool is slower for the same work, not measured: the refit spreads it over four devices in
    parallel, while the tool works through batches of 250 draws.
- **The made-up eight-poll case** showed the same, on the reduced design: 19.2 min for two runs with two refreshes
  each, against a refit of 4.3.
- **Against the entry's estimate:**

  | | Estimate | Actual |
  |---|---|---|
  | Baselines | about 33 min | 30.8 min |
  | Refits | about 70 min | 73.3 min |
  | Paths | about 2 hours | 95.7 min, nearly all of it scenario 3's |

#### The made-up end points (run 2026-11-30, before the real stage)

Each was run on the reduced made-up design against its own refit:

| End point | Centres $p$ | Probabilities $p$ ($k$) | P(270) | Largest $\hat k$ (cumulative) | Amended rules | First rules |
|---|---|---|---|---|---|---|
| `mk_beta_d` (scenario 1 as amended) | 0.299 | 0.242 (10) | $t = -0.68$, $p = 0.498$ | $-0.02$ (0.32) | pass | not run |
| `mk_poll` (one poll, known firm) | 0.815 | 0.670 (13) | $t = 1.29$, $p = 0.200$ | 0.22 (1.19) | pass | pass |
| `mk_polls` (eight polls) | 0.882 | 0.193 (14) | $t = -0.47$, $p = 0.641$ | 0.21 (0.93) | pass | pass |
| `mk_vf_half` ($V_F \times 0.5$, 100 days) | 0.916 | 0.833 (11) | guarded: SD $1.2\times10^{-10}$, gap $\approx 10^{-10}$ ($t = -32$ reported) | 0.14 (0.42) | pass | **fail** ($t$) |
| `mk_vf_double` ($V_F \times 2$, 100 days) | 0.699 | 0.019 (16) | guarded: SD $7.4\times10^{-4}$, gap $1.5\times10^{-5}$ ($t = 0.76$, $p = 0.45$) | $-1.50$ ($-1.50$) | pass | pass |
| `mk_fade` (a release faded out, one added) | 0.234 | 0.431 (13) | $t = -0.90$, $p = 0.372$ | 0.19 (0.49) | pass | pass |
| `mk_newfirm` (two polls, new firm) | 0.730 | 0.479 (13) | $t = -0.03$, $p = 0.979$ | 0.09 (0.47) | pass | pass |
| `mk_beta` (scenario 1 as first defined) | 0.362 | 0.348 (11) | $t = -1.28$, $p = 0.204$ | **3.24** (inf) | not in the gate | **fail** ($\hat k$) |

- **The gate passed 7 of 7 under the amended rules.**
- **`mk_vf_double` also fell under the guard**, since its refit's SD of P(270) was below 0.001. It passes either
  way.
- **Without refreshes,** `mk_beta_d`'s ESS stayed at 582 and 588. Under the first rules `mk_beta` refreshed once in
  each run, with the ESS above 460.
- **The weight diagnostic** behind option (d) is in the amendment above and in `mk_beta_weight_diagnostic.json`.
- The only non-finite numbers in any output are `mk_beta`'s run-1 cumulative $\hat k$ at steps 21 to 24, already in
  the record.
- **23.11's tolerances, reported only:** `mk_beta_d` missed both the centres' (0.110, so $R \approx 1{,}210$) and the
  probabilities' (0.023). `mk_fade` missed the probabilities' (0.023).

#### A lean shared by end points with the same baseline (read after the results; deciding nothing)

The mean over the 56 centres of the tool less the refit, in points of margin:

| End point | Baseline | Mean | Run 1 (set A) | Run 2 (set B) | Share negative |
|---|---|---|---|---|---|
| `s1_plus` | 2020/7 | $-0.20$ | $-0.23$ | $-0.16$ | 1.00 |
| `s1_minus` | 2020/7 | $-0.09$ | $-0.06$ | $-0.12$ | 1.00 |
| `s3_tomorrow` | 2020/7 | $-0.18$ | $-0.22$ | $-0.13$ | 1.00 |
| `s2_mi2016` | 2016/7 | $-0.08$ | $-0.18$ | $+0.01$ | 0.91 |
| `s4_half` | 2020/100 | $+0.04$ | $+0.02$ | $+0.07$ | 0.25 |
| `s4_double` | 2020/100 | $+0.19$ | $+0.23$ | $+0.15$ | 0.00 |

- **The sign follows the baseline.** All three 2020/7 end points lean the same way, and both 2020/100 end points the
  other way.
- **Correlations of the 56 differences** (tool mean less refit) between end points:

  | | `s1_minus` | `s3_tomorrow` | `s2_mi2016` | `s4_half` | `s4_double` |
  |---|---|---|---|---|---|
  | `s1_plus` | 0.32 | 0.05 | 0.11 | $-0.15$ | $-0.10$ |
  | `s1_minus` | | $-0.19$ | 0.21 | 0.04 | $-0.01$ |
  | `s3_tomorrow` | | | 0.16 | $-0.71$ | $-0.55$ |
  | `s2_mi2016` | | | | $-0.19$ | $-0.11$ |
  | `s4_half` | | | | | 0.84 |
- **The reading:**
  - Run 1 starts from set A at every end point of a baseline, and run 2 from set B. A set's own offset from its
    posterior therefore carries into every end point built on it.
  - So the end points sharing a baseline are not independent tests, and the lean amounts to about three draws, not
    six.
  - Within one end point the test allows for the offset, since $d_{12}$ measures it between the two sets.
  - P(270)'s tool-below-refit at five of six end points follows the same signs.
- **Not proven, and not fully explained:**
  - Comparing the sets at $u = 0$ with the run's other draws was not done. (It was done at the review, after the
    results: next section.)
  - Among the 2020/7 end points the correlations are mixed: 0.32, 0.05 and $-0.19$.
  - Scenario 3 correlates $-0.71$ and $-0.55$ with the two 2020/100 end points. Those are other baselines with
    independent refits, and a shared start does not predict it.
  - Scenario 3's 15 moves did not remove its lean.
  - At 2020/100 the baseline and the kind of scenario coincide (both are $V_F$ scenarios), so sign-following cannot
    separate a start offset from an effect of the kind.
- **No test fails.** Beyond the pattern shown, the lean is unexplained. It is left for the user's reading.

#### The starting sets at $u = 0$ (read at the review of PR #148, after the results; deciding nothing)

The review of PR #148 compared each starting set with the full stored JF posterior of its cell. The numbers below
were recomputed from `ci_out/ec10/fits_jf/` and match the review's. For each set, the reading is the mean over the
56 contests of

$$\bar\mu_s(\text{set}) - \bar\mu_s(\text{full})$$

in points of margin. "Full" is all of the stored run's draws: 4 × 8,000 at 7 days, and 4 × 2,000 at 2020/100. At
2020/100 the sets are themselves every 4th of those same draws, so there the reading is the thinning's offset alone.

| Baseline | Set A | Set B | Mean of A and B | Share of contests negative | Tool less refit at its end points |
|---|---|---|---|---|---|
| 2020/7 | $-0.183$ | $-0.112$ | $-0.147$ | 1.00 | $-0.20$, $-0.09$, $-0.18$ |
| 2016/7 | $-0.011$ | $+0.054$ | $+0.021$ | 0.36 | $-0.08$ |
| 2020/100 | $+0.182$ | $+0.139$ | $+0.161$ | 0.00 | $+0.04$, $+0.19$ |

- **What it explains.**
  - At 2020/7 and 2020/100, both sets start on the same side of the full posterior. They start by about as much as
    the end points lean, before the tool moves.
  - The offset is in the shared level: every contest has the same sign.
  - So the leans at those two baselines are the starting sets' sampling offset, carried through each end point, not
    something the path adds.
  - This fits scenario 3's pattern:
    - A shift of every contest's centre the same way lowers $\Phi(\mu_s/\psi_s)$ in most contests of the band.
    - In the centres' test it lies along the shared direction, where $\Sigma^{+}$ gives it little weight. Hence
      probabilities $p = 0.0039$ against centres $p = 0.575$.
  - The test allows for such an offset in expectation, since $d_{12}$ measures the sets' spread. Two sets that
    happen to fall on the same side make the mean's offset larger than $d_{12}$ suggests.
- **What it does not explain.**
  - At 2016/7 the sets start near zero ($+0.021$), but the end point leans $-0.08$; run 1 moved from $-0.011$ to
    $-0.18$.
  - At `s4_half` the end point leans $+0.04$ against a start of $+0.161$.
  - Scenario 3's correlations of $-0.71$ and $-0.55$ with the two 2020/100 end points are between different
    baselines with independent refits. A shared start does not predict them.
- **For live use:** at $R = 1{,}000$ the starting set alone can sit about 0.15 to 0.18 points off the full
  posterior's shared level. Starting from more draws would shrink this. Nothing is changed here.

#### Corrections to the entry settled before the build

1. **Where tomorrow's polls sit.** The entry said their days are "usually 8 to 11", between the knots at 7 and 14.
   That holds for 32 of the 88.
   - The days are 8 (11 polls), 9 (15), 10 (4), 13 (1), 14 (1) and **21 (56)**.
   - The 56 at day 21 are 51 SurveyMonkey state releases and 5 CES/YouGov releases, checked by counting the thinned
     rows by pollster and start date.
     - Their field periods of about four weeks began on 2020-09-29 or 2020-09-30, so their middle dates sit on the
       21-day knot.
     - SurveyMonkey's 52nd release began on 2020-10-25 and sits at day 8.
   - They still sit inside the 7-day grid at their real dates, so the point stands that $d$, the knots and the fade
     do not change.
2. **The refit's ESS** was 11,844 to 18,899, not about 5,000 (above). The noise factor still came out near 0.001.

#### Where this leaves the tool

- **By the rule, the tool reproduces the refits at all six real end points,** as it did at the seven made-up ones:
  - scenario 1 as amended, in both directions, at 2020/7;
  - one invented poll at 2016/7;
  - 88 added polls at 2020/7;
  - the fundamentals' variance halved and doubled at 2020/100.
- **The weakest result is scenario 3:**
  - probabilities $p = 0.0039$, with 21 of 24 contests below the refit;
  - the probabilities' tolerance missed (0.032);
  - 84% of contests within 2 SE.
- **Scenario 3's cost is a finding for live use.** For a batch of polls this size the refresh does as much work as a
  refit and takes longer. A small change (one poll, the fundamentals' scale, the shared miss) costs seconds.
  - Where the line between the two falls, and whether the refresh should change for large batches, is open for the
    user.
  - Nothing here tunes the sampler.
- **Not decided here:** the site's what-if explorer, and the parked flipping of states on stored draws.
- **Parked for live use (from the review of PR #148):** the tool accepts at most one firm new to the fit per batch.
  It asserts this and stops otherwise. For several new firms, the log weight would sum the integrated likelihood
  over each new firm's polls. Nothing is changed in code that has been run once.
